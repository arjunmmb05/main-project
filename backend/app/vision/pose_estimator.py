import time
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
from app.core.config import settings
from app.utils.logger import get_logger

logger = get_logger("PoseEstimator")

class PoseEstimator:
    """
    Lightweight 2D pose estimator extracting standard 17 COCO keypoints:
    0: nose, 1: left_eye, 2: right_eye, 3: left_ear, 4: right_ear,
    5: left_shoulder, 6: right_shoulder, 7: left_elbow, 8: right_elbow,
    9: left_wrist, 10: right_wrist, 11: left_hip, 12: right_hip, ...
    Computes keypoint confidence, head yaw/pitch, and hand positions.
    """
    KP_NAMES = [
        "nose", "left_eye", "right_eye", "left_ear", "right_ear",
        "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
        "left_wrist", "right_wrist", "left_hip", "right_hip",
        "left_knee", "right_knee", "left_ankle", "right_ankle"
    ]

    def __init__(self, model_path: Optional[str] = None, conf_threshold: float = 0.40):
        self.conf_threshold = conf_threshold
        self.model_path = model_path
        self.model = None
        self.is_loaded = False
        self._load_model()

    def _load_model(self):
        target_path = Path(self.model_path or (settings.MODELS_PATH / "yolov8n-pose.pt"))
        try:
            from ultralytics import YOLO
            model_file = str(target_path if target_path.exists() else "yolov8n-pose.pt")
            logger.info(f"Loading YOLOv8-Pose model from {model_file}...")
            self.model = YOLO(model_file)
            self.is_loaded = True
            logger.info("YOLOv8-Pose model loaded successfully on CPU.")
        except Exception as e:
            logger.warning(f"Could not load YOLOv8-Pose model: {e}")
            self.model = None
            self.is_loaded = False

    def estimate(self, frame: np.ndarray, camera_id: int, desk_roi_processor=None) -> List[Dict[str, Any]]:
        """
        Runs pose estimation on the frame.
        Returns extracted keypoints and normalized features for each detected student.
        """
        results_list: List[Dict[str, Any]] = []
        if not self.is_loaded or self.model is None:
            return results_list

        h, w = frame.shape[:2]

        try:
            res = self.model(frame, conf=self.conf_threshold, verbose=False, device="cpu")
            for r in res:
                if r.keypoints is None:
                    continue

                keypoints_data = r.keypoints.data # Shape (N, 17, 3)
                boxes_data = r.boxes.xyxy.cpu().numpy() if r.boxes else []

                for i, kpts in enumerate(keypoints_data):
                    kpts_np = kpts.cpu().numpy()

                    normalized_kpts: Dict[str, Dict[str, float]] = {}
                    for idx, name in enumerate(self.KP_NAMES):
                        kx, ky, conf = float(kpts_np[idx][0]), float(kpts_np[idx][1]), float(kpts_np[idx][2])
                        normalized_kpts[name] = {
                            "x": round(max(0.0, min(1.0, kx / w)), 4),
                            "y": round(max(0.0, min(1.0, ky / h)), 4),
                            "conf": round(conf, 3)
                        }

                    if len(boxes_data) > i:
                        bx1, by1, bx2, by2 = boxes_data[i]
                        bbox_norm = [
                            max(0.0, min(1.0, bx1 / w)),
                            max(0.0, min(1.0, by1 / h)),
                            max(0.0, min(1.0, bx2 / w)),
                            max(0.0, min(1.0, by2 / h))
                        ]
                    else:
                        bbox_norm = [0.0, 0.0, 1.0, 1.0]

                    assigned_desk = None
                    if desk_roi_processor:
                        assigned_desk = desk_roi_processor.find_associated_desk(bbox_norm)

                    results_list.append({
                        "camera_id": camera_id,
                        "desk_id": assigned_desk,
                        "bbox": bbox_norm,
                        "keypoints": normalized_kpts,
                        "timestamp": time.time()
                    })

        except Exception as e:
            logger.error(f"Error in pose estimation: {e}")

        return results_list
