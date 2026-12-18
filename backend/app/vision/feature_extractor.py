import math
from typing import Dict, Any, Optional, Tuple
from app.core.config import settings

class FeatureExtractor:
    """
    Extracts geometric movement features from 2D pose keypoints:
    - Head yaw angle (degrees)
    - Head pitch angle (degrees)
    - Wrist positions relative to desk edge
    - Relative reach towards adjacent desks
    Excludes unreliable features when keypoint confidence is below threshold.
    """
    def __init__(self, min_kpt_conf: float = 0.40):
        self.min_kpt_conf = min_kpt_conf

    def extract_head_pose(self, kpts: Dict[str, Dict[str, float]], baseline: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        """
        Estimates yaw and pitch angles relative to shoulder/ear references.
        Returns {"valid": bool, "yaw_deg": float, "pitch_deg": float, "direction": str}
        """
        nose = kpts.get("nose")
        l_sh = kpts.get("left_shoulder")
        r_sh = kpts.get("right_shoulder")
        l_ear = kpts.get("left_ear")
        r_ear = kpts.get("right_ear")
        l_eye = kpts.get("left_eye")
        r_eye = kpts.get("right_eye")

        # Confidence check
        if not nose or nose.get("conf", 0) < self.min_kpt_conf:
            return {"valid": False, "yaw_deg": 0.0, "pitch_deg": 0.0, "direction": "UNKNOWN"}

        # Reference midpoints
        ref_x = None
        ref_width = None

        if l_sh and r_sh and l_sh.get("conf", 0) >= self.min_kpt_conf and r_sh.get("conf", 0) >= self.min_kpt_conf:
            ref_x = (l_sh["x"] + r_sh["x"]) / 2.0
            ref_width = abs(r_sh["x"] - l_sh["x"])
        elif l_ear and r_ear and l_ear.get("conf", 0) >= self.min_kpt_conf and r_ear.get("conf", 0) >= self.min_kpt_conf:
            ref_x = (l_ear["x"] + r_ear["x"]) / 2.0
            ref_width = abs(r_ear["x"] - l_ear["x"])

        if ref_x is None or ref_width is None or ref_width < 0.01:
            return {"valid": False, "yaw_deg": 0.0, "pitch_deg": 0.0, "direction": "UNKNOWN"}

        # Normalized horizontal offset from midpoint
        offset_x = (nose["x"] - ref_x) / ref_width
        # Approximate yaw: offset * 90 degrees
        yaw_deg = offset_x * 90.0

        # Pitch estimation
        pitch_deg = 0.0
        if l_eye and r_eye and l_eye.get("conf", 0) >= self.min_kpt_conf and r_eye.get("conf", 0) >= self.min_kpt_conf:
            eye_y = (l_eye["y"] + r_eye["y"]) / 2.0
            pitch_offset = (nose["y"] - eye_y) / (ref_width * 0.5)
            pitch_deg = pitch_offset * 60.0

        # Adjust for baseline if available
        if baseline:
            yaw_deg -= baseline.get("base_yaw", 0.0)
            pitch_deg -= baseline.get("base_pitch", 0.0)

        # Direction classification
        direction = "FORWARD"
        if yaw_deg > settings.HEAD_YAW_THRESHOLD:
            direction = "RIGHT"
        elif yaw_deg < -settings.HEAD_YAW_THRESHOLD:
            direction = "LEFT"

        return {
            "valid": True,
            "yaw_deg": round(yaw_deg, 1),
            "pitch_deg": round(pitch_deg, 1),
            "direction": direction
        }

    def extract_hand_position(
        self,
        kpts: Dict[str, Dict[str, float]],
        desk_bbox: Optional[Tuple[float, float, float, float]] = None
    ) -> Dict[str, Any]:
        """
        Calculates wrist positions and detects hand below desk or reaching.
        """
        l_wrist = kpts.get("left_wrist")
        r_wrist = kpts.get("right_wrist")

        left_valid = l_wrist and l_wrist.get("conf", 0) >= self.min_kpt_conf
        right_valid = r_wrist and r_wrist.get("conf", 0) >= self.min_kpt_conf

        if not left_valid and not right_valid:
            return {"valid": False, "hands_under_desk": False, "left_wrist": None, "right_wrist": None}

        hands_under = False
        # If desk bounding box is available, test if wrist y exceeds desk bottom / sitting level
        if desk_bbox:
            _, _, _, desk_y2 = desk_bbox
            threshold_y = desk_y2 - 0.05
            if left_valid and l_wrist["y"] > threshold_y:
                hands_under = True
            if right_valid and r_wrist["y"] > threshold_y:
                hands_under = True

        return {
            "valid": True,
            "hands_under_desk": hands_under,
            "left_wrist": l_wrist if left_valid else None,
            "right_wrist": r_wrist if right_valid else None
        }
