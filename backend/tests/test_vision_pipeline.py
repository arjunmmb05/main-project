import pytest
import numpy as np
import cv2
from fastapi.testclient import TestClient
from app.main import app, seed_database
from app.vision.frame_buffer import CircularFrameBuffer
from app.vision.frame_skipper import DynamicFrameSkipper
from app.vision.roi_processor import ROIProcessor
from app.vision.object_detector import ObjectDetector
from app.vision.pose_estimator import PoseEstimator
from app.vision.feature_extractor import FeatureExtractor
from app.vision.rule_engine import BehaviourRuleEngine

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    seed_database()

def test_opencv_circular_ram_buffer():
    # 1. Circular RAM buffer: volatile memory only, no disk writing
    buf = CircularFrameBuffer(max_size=10)
    for i in range(15):
        frame = np.full((100, 100, 3), i, dtype=np.uint8)
        buf.push(frame, timestamp=float(i))

    assert buf.size() == 10
    stats = buf.stats()
    assert stats["current_size"] == 10
    assert stats["total_pushed"] == 15

    # Extract clip around event
    clip_frames = buf.get_frames_around(12.0, before_sec=2.0, after_sec=2.0)
    assert len(clip_frames) > 0

def test_dynamic_motion_frame_skipping():
    skipper = DynamicFrameSkipper(min_skip=1, max_skip=6, motion_thresh=0.02)
    static_frame1 = np.ones((120, 160, 3), dtype=np.uint8) * 100
    static_frame2 = np.ones((120, 160, 3), dtype=np.uint8) * 100
    motion_frame = np.zeros((120, 160, 3), dtype=np.uint8) # large difference

    # First frame always processes
    assert skipper.should_process(static_frame1) is True

    # Low motion static frame should increase skip interval
    skipper.compute_motion(static_frame2)
    stats = skipper.get_stats()
    assert stats["last_motion_score"] == 0.0

    # High motion frame
    m_score = skipper.compute_motion(motion_frame)
    assert m_score > 0.05

def test_desk_roi_masking_and_association():
    roi_config = {
        "Desk 01": [[0.1, 0.1], [0.4, 0.1], [0.4, 0.4], [0.1, 0.4]],
        "Desk 02": [[0.6, 0.1], [0.9, 0.1], [0.9, 0.4], [0.6, 0.4]]
    }
    processor = ROIProcessor(roi_config)

    # Desk point test
    assert processor.point_in_desk(0.2, 0.2) == "Desk 01"
    assert processor.point_in_desk(0.7, 0.2) == "Desk 02"
    assert processor.point_in_desk(0.5, 0.5) is None

    # Bbox association
    person_bbox = [0.15, 0.15, 0.35, 0.35]
    assert processor.find_associated_desk(person_bbox) == "Desk 01"

    # Masking
    dummy_img = np.ones((100, 100, 3), dtype=np.uint8) * 255
    masked = processor.apply_mask(dummy_img)
    assert masked.shape == dummy_img.shape
    # Background outside desks should be 0
    assert masked[80, 80, 0] == 0

def test_real_yolo_object_detection():
    detector = ObjectDetector(conf_threshold=0.30)
    assert detector.is_loaded is True

    # Generate test image with a human silhouette
    test_img = np.ones((640, 640, 3), dtype=np.uint8) * 200
    cv2.circle(test_img, (320, 200), 40, (150, 120, 100), -1) # head
    cv2.ellipse(test_img, (320, 350), (70, 100), 0, 0, 360, (100, 50, 40), -1) # torso

    detections = detector.detect(test_img, camera_id=1)
    assert isinstance(detections, list)
    # Metadata capabilities
    caps = detector.get_capabilities()
    assert caps["loaded"] is True
    assert "person" in caps["classes"]

def test_real_yolo_pose_estimation_and_features():
    estimator = PoseEstimator(conf_threshold=0.25)
    assert estimator.is_loaded is True

    test_img = np.ones((640, 640, 3), dtype=np.uint8) * 220
    # Draw simple stick figure for keypoint detector
    cv2.circle(test_img, (320, 150), 30, (200, 180, 160), -1)
    cv2.line(test_img, (320, 180), (320, 360), (50, 50, 50), 6) # spine
    cv2.line(test_img, (270, 230), (370, 230), (50, 50, 50), 6) # shoulders
    cv2.line(test_img, (270, 230), (240, 320), (50, 50, 50), 4) # left arm
    cv2.line(test_img, (370, 230), (400, 320), (50, 50, 50), 4) # right arm

    results = estimator.estimate(test_img, camera_id=1)
    assert isinstance(results, list)

def test_head_yaw_pitch_and_hand_tracking():
    extractor = FeatureExtractor(min_kpt_conf=0.4)

    # Synthetic keypoints simulating head turned right
    kpts_turned_right = {
        "nose": {"x": 0.65, "y": 0.35, "conf": 0.90},
        "left_shoulder": {"x": 0.40, "y": 0.55, "conf": 0.90},
        "right_shoulder": {"x": 0.60, "y": 0.55, "conf": 0.90},
        "left_eye": {"x": 0.58, "y": 0.32, "conf": 0.85},
        "right_eye": {"x": 0.66, "y": 0.32, "conf": 0.85},
        "left_wrist": {"x": 0.42, "y": 0.82, "conf": 0.88}, # hand low / under desk
        "right_wrist": {"x": 0.58, "y": 0.60, "conf": 0.88}
    }

    # Head Pose calculation
    head_res = extractor.extract_head_pose(kpts_turned_right)
    assert head_res["valid"] is True
    assert head_res["direction"] == "RIGHT"
    assert head_res["yaw_deg"] > 25.0

    # Hand Movement tracking
    desk_box = (0.35, 0.45, 0.65, 0.80) # desk bottom is at 0.80
    hand_res = extractor.extract_hand_position(kpts_turned_right, desk_box)
    assert hand_res["valid"] is True
    # Left wrist at y=0.82 is below desk boundary (0.80 - 0.05 = 0.75)
    assert hand_res["hands_under_desk"] is True

def test_vision_inspection_api_endpoint():
    token = client.post("/api/auth/login", data={"username": "admin@ivaguard.ac.in", "password": "Admin@IVA2026"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Vision status
    res_status = client.get("/api/vision/status", headers=headers)
    assert res_status.status_code == 200
    data = res_status.json()
    assert data["object_detection"]["loaded"] is True
    assert data["pose_estimation"]["loaded"] is True

    # 2. Inspect synthetic test frame
    dummy_frame = np.ones((480, 640, 3), dtype=np.uint8) * 200
    _, img_encoded = cv2.imencode(".jpg", dummy_frame)

    files = {"file": ("test.jpg", img_encoded.tobytes(), "image/jpeg")}
    res_inspect = client.post("/api/vision/inspect-frame", files=files, headers=headers)
    assert res_inspect.status_code == 200
    inspect_data = res_inspect.json()
    assert inspect_data["status"] == "SUCCESS"
    assert "inference_telemetry" in inspect_data
    assert "annotated_image_base64" in inspect_data
    assert inspect_data["annotated_image_base64"].startswith("data:image/jpeg;base64,")
