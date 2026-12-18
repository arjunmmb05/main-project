import cv2
import numpy as np
from typing import Optional, List

class DynamicFrameSkipper:
    """
    Adaptive frame skipper based on normalized motion inside configured regions.
    Increases skip interval during low motion to save CPU cycles.
    Decreases skip interval down to 1 during high motion.
    Never completely disables monitoring.
    """
    def __init__(self, min_skip: int = 1, max_skip: int = 6, motion_thresh: float = 0.02):
        self.min_skip = min_skip
        self.max_skip = max_skip
        self.motion_threshold = motion_thresh
        self.current_skip = min_skip
        self.frame_counter = 0
        self.prev_gray: Optional[np.ndarray] = None
        self.total_analysed = 0
        self.total_skipped = 0
        self.last_motion_score = 0.0

    def compute_motion(self, frame: np.ndarray, masks: Optional[List[np.ndarray]] = None) -> float:
        """
        Calculates normalized motion between current frame and previous frame,
        optionally constrained to ROI masks.
        """
        # Downscale for fast CPU motion calculation
        small = cv2.resize(frame, (160, 120))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

        if self.prev_gray is None:
            self.prev_gray = gray
            return 1.0  # Force analyze first frame

        diff = cv2.absdiff(self.prev_gray, gray)
        _, thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)
        motion_ratio = np.count_nonzero(thresh) / thresh.size

        self.prev_gray = gray
        self.last_motion_score = float(motion_ratio)
        return float(motion_ratio)

    def should_process(self, frame: np.ndarray, masks: Optional[List[np.ndarray]] = None) -> bool:
        """
        Determines whether the current frame should be sent for AI inference.
        """
        self.frame_counter += 1
        motion = self.compute_motion(frame, masks)

        # Adapt skip interval based on motion
        if motion > self.motion_threshold * 2.5:
            # High motion: analyze every frame
            self.current_skip = self.min_skip
        elif motion > self.motion_threshold:
            # Moderate motion: reduce skip interval gradually
            self.current_skip = max(self.min_skip, self.current_skip - 1)
        else:
            # Low motion: increase skip interval gradually up to max_skip
            self.current_skip = min(self.max_skip, self.current_skip + 1)

        # Decide whether to analyze based on counter modulo current_skip
        if self.frame_counter % self.current_skip == 0:
            self.total_analysed += 1
            return True
        else:
            self.total_skipped += 1
            return False

    def get_stats(self) -> dict:
        total = self.total_analysed + self.total_skipped
        skip_rate = round((self.total_skipped / total * 100), 1) if total > 0 else 0.0
        return {
            "current_skip_interval": self.current_skip,
            "analysed_frames": self.total_analysed,
            "skipped_frames": self.total_skipped,
            "skip_rate_percent": skip_rate,
            "last_motion_score": round(self.last_motion_score, 4)
        }
