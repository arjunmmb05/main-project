import os
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
import cv2
import numpy as np
from app.core.config import settings
from app.utils.logger import get_logger

logger = get_logger("ObjectDetector")

class ObjectDetector:
    """
    Dedicated edge object detector supporting:
    1. ONNX Runtime CPU inference with quantized/slimmmed YOLOv8-Nano ONNX.
    2. Ultralytics YOLOv8-Nano PyTorch CPU inference.
    3. Custom class mapping with explicit operational vs experimental status.
    """
    CLASS_CAPABILITIES = {
        "person": {"id": 0, "trained": True, "status": "OPERATIONAL"},
        "cell phone": {"id": 67, "trained": True, "status": "OPERATIONAL"},
        "book": {"id": 73, "trained": True, "status": "OPERATIONAL"},
        "laptop": {"id": 63, "trained": True, "status": "OPERATIONAL"},
        "paper chit": {"id": 101, "trained": False, "status": "EXPERIMENTAL_REQUIRES_CUSTOM_WEIGHTS"},
        "smartwatch": {"id": 102, "trained": False, "status": "EXPERIMENTAL_REQUIRES_CUSTOM_WEIGHTS"}
    }

    COCO_CLASSES = {
        0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 4: 'airplane', 5: 'bus', 6: 'train', 7: 'truck',
        8: 'boat', 9: 'traffic light', 10: 'fire hydrant', 11: 'stop sign', 12: 'parking meter', 13: 'bench',
        14: 'bird', 15: 'cat', 16: 'dog', 17: 'horse', 18: 'sheep', 19: 'cow', 20: 'elephant', 21: 'bear',
        22: 'zebra', 23: 'giraffe', 24: 'backpack', 25: 'umbrella', 26: 'handbag', 27: 'tie', 28: 'suitcase',
        29: 'frisbee', 30: 'skis', 31: 'snowboard', 32: 'sports ball', 33: 'kite', 34: 'baseball bat',
        35: 'baseball glove', 36: 'skateboard', 37: 'surfboard', 38: 'tennis racket', 39: 'bottle',
        40: 'wine glass', 41: 'cup', 42: 'fork', 43: 'knife', 44: 'spoon', 45: 'bowl', 46: 'banana',
        47: 'apple', 48: 'sandwich', 49: 'orange', 50: 'broccoli', 51: 'carrot', 52: 'hot dog', 53: 'pizza',
        54: 'donut', 55: 'cake', 56: 'chair', 57: 'couch', 58: 'potted plant', 59: 'bed', 60: 'dining table',
        61: 'toilet', 62: 'tv', 63: 'laptop', 64: 'mouse', 65: 'remote', 66: 'keyboard', 67: 'cell phone',
        68: 'microwave', 69: 'oven', 70: 'toaster', 71: 'sink', 72: 'refrigerator', 73: 'book', 74: 'clock',
        75: 'vase', 76: 'scissors', 77: 'teddy bear', 78: 'hair drier', 79: 'toothbrush'
    }

    def __init__(self, model_path: Optional[str] = None, conf_threshold: float = 0.40, use_onnx: bool = False):
        self.conf_threshold = conf_threshold
        self.model_path = model_path
        self.use_onnx = use_onnx
        self.ort_session = None
        self.yolo_model = None
        self.runtime = "CPU"
        self.is_loaded = False
        self._load_model()

    def _load_model(self):
        onnx_candidate = Path(self.model_path or (settings.MODELS_PATH / "yolov8n.onnx"))
        pt_candidate = Path(self.model_path or (settings.MODELS_PATH / "yolov8n.pt"))

        # Try ONNX Runtime first if requested or if onnx file exists
        if self.use_onnx and onnx_candidate.exists():
            try:
                import onnxruntime as ort
                opts = ort.SessionOptions()
                opts.intra_op_num_threads = 4
                self.ort_session = ort.InferenceSession(str(onnx_candidate), opts, providers=["CPUExecutionProvider"])
                self.runtime = "ONNX Runtime (CPU)"
                self.is_loaded = True
                logger.info(f"YOLOv8-Nano initialized with ONNX Runtime CPU: {onnx_candidate}")
                return
            except Exception as e:
                logger.warning(f"Could not initialize ONNX Runtime session: {e}. Falling back to PyTorch.")

        # PyTorch YOLO fallback
        try:
            from ultralytics import YOLO
            target_pt = str(pt_candidate if pt_candidate.exists() else "yolov8n.pt")
            self.yolo_model = YOLO(target_pt)
            self.runtime = "PyTorch YOLOv8-Nano (CPU)"
            self.is_loaded = True
            logger.info(f"YOLOv8-Nano initialized via PyTorch CPU: {target_pt}")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            self.is_loaded = False

    def detect(self, frame: np.ndarray, camera_id: int, desk_roi_processor=None) -> List[Dict[str, Any]]:
        """
        Runs object detection on frame (BGR uint8).
        Returns detections with normalized bounding boxes [x1, y1, x2, y2],
        confidence score, class name, and desk association.
        """
        timestamp = time.time()
        detections: List[Dict[str, Any]] = []
        if not self.is_loaded:
            return detections

        h, w = frame.shape[:2]

        # Route to ONNX Runtime inference if active
        if self.ort_session is not None:
            return self._detect_onnx(frame, camera_id, desk_roi_processor, timestamp)

        # PyTorch YOLO inference
        if self.yolo_model is not None:
            try:
                results = self.yolo_model(frame, conf=self.conf_threshold, verbose=False, device="cpu")
                for r in results:
                    for box in r.boxes:
                        cls_id = int(box.cls[0].item())
                        conf = float(box.conf[0].item())
                        xyxy = box.xyxy[0].tolist()

                        norm_bbox = [
                            max(0.0, min(1.0, xyxy[0] / w)),
                            max(0.0, min(1.0, xyxy[1] / h)),
                            max(0.0, min(1.0, xyxy[2] / w)),
                            max(0.0, min(1.0, xyxy[3] / h))
                        ]

                        class_name = self.COCO_CLASSES.get(cls_id, f"class_{cls_id}")
                        relevant_classes = {"person", "cell phone", "book", "laptop"}
                        if class_name not in relevant_classes and not class_name.startswith("chit"):
                            continue

                        assigned_desk = None
                        if desk_roi_processor:
                            assigned_desk = desk_roi_processor.find_associated_desk(norm_bbox)

                        detections.append({
                            "class_name": class_name,
                            "confidence": round(conf, 3),
                            "bbox": norm_bbox,
                            "camera_id": camera_id,
                            "timestamp": timestamp,
                            "desk_id": assigned_desk
                        })
            except Exception as e:
                logger.error(f"Error during PyTorch object detection: {e}")

        return detections

    def _detect_onnx(self, frame: np.ndarray, camera_id: int, desk_roi_processor, timestamp: float) -> List[Dict[str, Any]]:
        """Direct ONNX Runtime forward pass & non-maximum suppression (NMS) on CPU."""
        h, w = frame.shape[:2]
        detections = []
        try:
            # Preprocess letterbox/resize to (640, 640)
            img_resized = cv2.resize(frame, (640, 640))
            img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)
            input_tensor = np.transpose(img_rgb, (2, 0, 1)).astype(np.float32) / 255.0
            input_tensor = np.expand_dims(input_tensor, axis=0)

            input_name = self.ort_session.get_inputs()[0].name
            outputs = self.ort_session.run(None, {input_name: input_tensor})
            # Output shape: (1, 84, 8400) -> transpose to (8400, 84)
            preds = np.transpose(outputs[0][0])

            boxes = []
            scores = []
            class_ids = []

            for row in preds:
                cls_scores = row[4:]
                max_score_idx = np.argmax(cls_scores)
                max_score = cls_scores[max_score_idx]

                if max_score >= self.conf_threshold:
                    cx, cy, bw, bh = row[0], row[1], row[2], row[3]
                    # Convert to absolute pixel coordinates in original frame
                    x1 = int((cx - bw / 2) * (w / 640.0))
                    y1 = int((cy - bh / 2) * (h / 640.0))
                    box_w = int(bw * (w / 640.0))
                    box_h = int(bh * (h / 640.0))

                    boxes.append([x1, y1, box_w, box_h])
                    scores.append(float(max_score))
                    class_ids.append(int(max_score_idx))

            indices = cv2.dnn.NMSBoxes(boxes, scores, self.conf_threshold, 0.45)
            if len(indices) > 0:
                for idx in indices.flatten():
                    bx, by, bw_px, bh_px = boxes[idx]
                    cls_id = class_ids[idx]
                    conf = scores[idx]

                    norm_bbox = [
                        max(0.0, min(1.0, bx / w)),
                        max(0.0, min(1.0, by / h)),
                        max(0.0, min(1.0, (bx + bw_px) / w)),
                        max(0.0, min(1.0, (by + bh_px) / h))
                    ]

                    class_name = self.COCO_CLASSES.get(cls_id, f"class_{cls_id}")
                    if class_name not in {"person", "cell phone", "book", "laptop"}:
                        continue

                    assigned_desk = None
                    if desk_roi_processor:
                        assigned_desk = desk_roi_processor.find_associated_desk(norm_bbox)

                    detections.append({
                        "class_name": class_name,
                        "confidence": round(conf, 3),
                        "bbox": norm_bbox,
                        "camera_id": camera_id,
                        "timestamp": timestamp,
                        "desk_id": assigned_desk
                    })
        except Exception as e:
            logger.error(f"Error during ONNX detection: {e}")

        return detections

    def get_capabilities(self) -> Dict[str, Any]:
        return {
            "model_type": "YOLOv8-Nano (CPU Edge Optimized)",
            "runtime": self.runtime,
            "loaded": self.is_loaded,
            "classes": self.CLASS_CAPABILITIES,
            "confidence_threshold": self.conf_threshold,
            "custom_weights_supported": True
        }
