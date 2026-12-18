import io
import time
import base64
import cv2
import numpy as np
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import require_staff_or_above, require_admin
from app.database.database import get_db
from app.database.models import Camera, User
from app.vision.object_detector import ObjectDetector
from app.vision.pose_estimator import PoseEstimator
from app.vision.feature_extractor import FeatureExtractor
from app.vision.roi_processor import ROIProcessor
from app.vision.frame_skipper import DynamicFrameSkipper
from app.vision.student_tracker import DeskTrackerManager
from app.vision.rule_engine import BehaviourRuleEngine
from app.utils.logger import get_logger

logger = get_logger("VisionTestAPI")
router = APIRouter(prefix="/vision", tags=["Computer Vision Pipeline Diagnostics"])

# Singleton test instances for testing interface
test_detector = ObjectDetector(conf_threshold=settings.DETECTION_CONFIDENCE)
test_pose = PoseEstimator(conf_threshold=settings.POSE_CONFIDENCE)
test_extractor = FeatureExtractor(min_kpt_conf=settings.POSE_CONFIDENCE)
test_rule_engine = BehaviourRuleEngine()

@router.get("/status")
def get_vision_status(user: User = Depends(require_staff_or_above)):
    """Returns AI model loading status and CPU edge optimization telemetry."""
    return {
        "object_detection": test_detector.get_capabilities(),
        "pose_estimation": {
            "model_type": "YOLOv8-Pose 2D (CPU Edge)",
            "loaded": test_pose.is_loaded,
            "keypoints_count": 17,
            "confidence_threshold": settings.POSE_CONFIDENCE
        },
        "frame_buffer_storage": "VOLATILE_RAM_ONLY (Student privacy preserved)",
        "edge_target": "Standard Multi-Core CPU (No cloud GPU required)"
    }

@router.post("/inspect-frame")
async def inspect_frame(
    file: Optional[UploadFile] = File(None),
    camera_id: Optional[int] = Form(None),
    user: User = Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    """
    Diagnostic workbench endpoint: runs the entire computer vision pipeline on a frame
    and returns annotated visualization along with complete feature extraction telemetry.
    Normal frames are held strictly in RAM and discarded immediately after response.
    """
    frame = None

    if file:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if frame is None and camera_id:
        cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
        if cam:
            from app.services.camera_service import camera_service
            raw_bytes = camera_service.get_still_snapshot(cam)
            if raw_bytes:
                nparr = np.frombuffer(raw_bytes, np.uint8)
                frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if frame is None:
        # Fallback: load demo exam frame from models/demo_exam.mp4 if present
        demo_path = settings.MODELS_PATH / "demo_exam.mp4"
        if demo_path.exists():
            cap = cv2.VideoCapture(str(demo_path))
            ret, frame = cap.read()
            cap.release()

    if frame is None:
        raise HTTPException(status_code=400, detail="Could not retrieve frame for inspection.")

    h, w = frame.shape[:2]
    annotated = frame.copy()

    # Load desk ROI config if camera_id provided
    roi_config = {}
    if camera_id:
        cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
        if cam and cam.roi_config:
            roi_config = cam.roi_config
    if not roi_config:
        # Standard default 6-desk arrangement
        roi_config = {
            "Desk 01": [[0.08, 0.20], [0.32, 0.20], [0.32, 0.52], [0.08, 0.52]],
            "Desk 02": [[0.38, 0.20], [0.62, 0.20], [0.62, 0.52], [0.38, 0.52]],
            "Desk 03": [[0.68, 0.20], [0.92, 0.20], [0.92, 0.52], [0.68, 0.52]],
            "Desk 04": [[0.08, 0.58], [0.32, 0.58], [0.32, 0.90], [0.08, 0.90]],
            "Desk 05": [[0.38, 0.58], [0.62, 0.58], [0.62, 0.90], [0.38, 0.90]],
            "Desk 06": [[0.68, 0.58], [0.92, 0.58], [0.92, 0.90], [0.68, 0.90]]
        }

    roi_processor = ROIProcessor(roi_config)

    # 1. Measure motion
    skipper = DynamicFrameSkipper()
    motion_score = skipper.compute_motion(frame)

    # 2. Draw Desk ROIs on annotated image
    polys = roi_processor.get_desk_polygons(w, h)
    for did, poly in polys.items():
        cv2.polylines(annotated, [poly], isClosed=True, color=(106, 131, 67), thickness=2)
        cv2.putText(annotated, did, (poly[0][0] + 5, poly[0][1] + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (106, 131, 67), 1, cv2.LINE_AA)

    # 3. Object Detection (YOLOv8-Nano)
    start_det = time.perf_counter()
    detections = test_detector.detect(frame, camera_id or 1, roi_processor)
    det_time_ms = round((time.perf_counter() - start_det) * 1000, 1)

    for d in detections:
        bbox = d["bbox"]
        x1, y1 = int(bbox[0] * w), int(bbox[1] * h)
        x2, y2 = int(bbox[2] * w), int(bbox[3] * h)
        label = f"{d['class_name']} {d['confidence']:.2f} [{d.get('desk_id') or 'Unassigned'}]"
        cv2.rectangle(annotated, (x1, y1), (x2, y2), (220, 180, 50), 2)
        cv2.putText(annotated, label, (x1, max(18, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 180, 50), 1, cv2.LINE_AA)

    # 4. Pose Estimation (YOLOv8-Pose)
    start_pose = time.perf_counter()
    pose_results = test_pose.estimate(frame, camera_id or 1, roi_processor)
    pose_time_ms = round((time.perf_counter() - start_pose) * 1000, 1)

    pose_telemetry = []

    # Skeleton connections to draw: (pt1, pt2)
    skeleton_pairs = [
        ("left_shoulder", "right_shoulder"),
        ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"),
        ("right_shoulder", "right_elbow"), ("right_elbow", "right_wrist"),
        ("left_eye", "right_eye"), ("nose", "left_eye"), ("nose", "right_eye"),
        ("left_eye", "left_ear"), ("right_eye", "right_ear")
    ]

    for p in pose_results:
        kpts = p["keypoints"]
        head_feat = test_extractor.extract_head_pose(kpts)
        hand_feat = test_extractor.extract_hand_position(kpts, tuple(p["bbox"]))

        # Draw Skeleton lines
        for p1_name, p2_name in skeleton_pairs:
            pt1 = kpts.get(p1_name)
            pt2 = kpts.get(p2_name)
            if pt1 and pt2 and pt1.get("conf", 0) >= 0.35 and pt2.get("conf", 0) >= 0.35:
                cv2.line(annotated, (int(pt1["x"] * w), int(pt1["y"] * h)),
                         (int(pt2["x"] * w), int(pt2["y"] * h)), (80, 200, 120), 2)

        # Draw Keypoint circles
        for name, kp in kpts.items():
            if kp.get("conf", 0) >= 0.35:
                color = (0, 0, 255) if "wrist" in name else (0, 255, 255)
                cv2.circle(annotated, (int(kp["x"] * w), int(kp["y"] * h)), 4, color, -1)

        # Draw Head Yaw vector
        nose = kpts.get("nose")
        if nose and head_feat.get("valid"):
            nx, ny = int(nose["x"] * w), int(nose["y"] * h)
            yaw_deg = head_feat.get("yaw_deg", 0.0)
            vector_dx = int(yaw_deg * 1.5)
            cv2.arrowedLine(annotated, (nx, ny), (nx + vector_dx, ny), (0, 165, 255), 2, tipLength=0.3)
            cv2.putText(annotated, f"Yaw: {yaw_deg:.1f}deg ({head_feat['direction']})",
                        (nx - 40, ny - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 165, 255), 1, cv2.LINE_AA)

        pose_telemetry.append({
            "desk_id": p.get("desk_id"),
            "head_features": head_feat,
            "hand_features": {
                "valid": hand_feat.get("valid"),
                "hands_under_desk": hand_feat.get("hands_under_desk"),
                "left_wrist": hand_feat.get("left_wrist"),
                "right_wrist": hand_feat.get("right_wrist")
            }
        })

    # Encode annotated frame to Base64 (Held in volatile RAM, never saved to disk!)
    _, buffer = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    b64_frame = base64.b64encode(buffer).decode("utf-8")

    return {
        "status": "SUCCESS",
        "frame_dimensions": f"{w}x{h}",
        "motion_score": round(motion_score, 4),
        "inference_telemetry": {
            "detection_latency_ms": det_time_ms,
            "pose_latency_ms": pose_time_ms,
            "total_latency_ms": round(det_time_ms + pose_time_ms, 1),
            "detections_count": len(detections),
            "persons_detected": len(pose_results)
        },
        "detections": detections,
        "pose_features": pose_telemetry,
        "annotated_image_base64": f"data:image/jpeg;base64,{b64_frame}"
    }

@router.post("/upload-video")
async def upload_examination_video(
    file: UploadFile = File(...),
    camera_name: str = Form("Uploaded Examination Video"),
    hall: str = Form("Examination Hall A-101"),
    exam_id: Optional[int] = Form(None),
    user: User = Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    """
    Uploads a pre-recorded examination video (.mp4) and registers it as an active camera feed.
    """
    if not file.filename.lower().endswith(('.mp4', '.avi', '.mov', '.mkv', '.webm')):
        raise HTTPException(status_code=400, detail="Only video files (.mp4, .avi, .mov, .mkv, .webm) are supported.")

    timestamp = int(time.time())
    safe_filename = f"exam_video_{timestamp}_{file.filename}"
    save_path = settings.UPLOADS_PATH / safe_filename

    contents = await file.read()
    with open(save_path, "wb") as f:
        f.write(contents)

    default_rois = {
        "Desk 01": [[0.08, 0.20], [0.32, 0.20], [0.32, 0.52], [0.08, 0.52]],
        "Desk 02": [[0.38, 0.20], [0.62, 0.20], [0.62, 0.52], [0.38, 0.52]],
        "Desk 03": [[0.68, 0.20], [0.92, 0.20], [0.92, 0.52], [0.68, 0.52]],
        "Desk 04": [[0.08, 0.58], [0.32, 0.58], [0.32, 0.90], [0.08, 0.90]],
        "Desk 05": [[0.38, 0.58], [0.62, 0.58], [0.62, 0.90], [0.38, 0.90]],
        "Desk 06": [[0.68, 0.58], [0.92, 0.58], [0.92, 0.90], [0.68, 0.90]],
    }

    # Register camera record
    new_cam = Camera(
        camera_name=camera_name,
        hall=hall,
        stream_url=str(save_path),
        exam_id=exam_id,
        roi_config=default_rois,
        connection_status="CONNECTED",
        current_fps=25.0,
        resolution="1280x720"
    )
    db.add(new_cam)
    db.commit()
    db.refresh(new_cam)

    return {
        "message": "Video successfully uploaded and registered as camera source.",
        "camera_id": new_cam.camera_id,
        "camera_name": new_cam.camera_name,
        "video_path": safe_filename
    }
