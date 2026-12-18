import pytest
import numpy as np
from app.core.security import verify_password, get_password_hash, create_access_token, decode_token
from app.vision.frame_buffer import CircularFrameBuffer
from app.vision.frame_skipper import DynamicFrameSkipper
from app.vision.roi_processor import ROIProcessor
from app.vision.feature_extractor import FeatureExtractor
from app.vision.student_tracker import DeskTrackerManager
from app.vision.rule_engine import BehaviourRuleEngine

def test_password_and_token():
    plain = "TestPassword@123"
    hashed = get_password_hash(plain)
    assert verify_password(plain, hashed) is True
    assert verify_password("wrong", hashed) is False

    token = create_access_token(subject=1, role="ADMINISTRATOR")
    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == "1"
    assert payload["role"] == "ADMINISTRATOR"

def test_circular_frame_buffer():
    buf = CircularFrameBuffer(max_size=5)
    assert buf.size() == 0

    # Push 8 frames to test circular overwrite
    for i in range(8):
        dummy_frame = np.ones((10, 10, 3), dtype=np.uint8) * i
        buf.push(dummy_frame, timestamp=float(i))

    assert buf.size() == 5
    ts, latest = buf.get_latest()
    assert ts == 7.0
    assert latest[0, 0, 0] == 7

    # Test extracting frames around timestamp 5.0
    around = buf.get_frames_around(5.0, before_sec=1.5, after_sec=1.5)
    assert len(around) > 0

def test_dynamic_frame_skipper():
    skipper = DynamicFrameSkipper(min_skip=1, max_skip=5)
    frame1 = np.zeros((120, 160, 3), dtype=np.uint8)
    frame2 = np.ones((120, 160, 3), dtype=np.uint8) * 255 # Massive motion

    # First frame always processes
    p1 = skipper.should_process(frame1)
    assert p1 is True

    # High motion frame
    p2 = skipper.should_process(frame2)
    assert p2 is True

def test_roi_processor():
    # Desk 01 covers normalized [0.2, 0.2] to [0.4, 0.4]
    rois = {
        "Desk 01": [[0.2, 0.2], [0.4, 0.2], [0.4, 0.4], [0.2, 0.4]],
        "Desk 02": [[0.6, 0.2], [0.8, 0.2], [0.8, 0.4], [0.6, 0.4]]
    }
    processor = ROIProcessor(rois)

    # Test point in desk
    assert processor.point_in_desk(0.3, 0.3) == "Desk 01"
    assert processor.point_in_desk(0.7, 0.3) == "Desk 02"
    assert processor.point_in_desk(0.1, 0.1) is None

    # Test bbox association
    bbox = [0.25, 0.25, 0.35, 0.35]
    assert processor.find_associated_desk(bbox) == "Desk 01"

def test_feature_extractor_confidence_filter():
    extractor = FeatureExtractor(min_kpt_conf=0.5)

    # Keypoints with low confidence should be marked invalid
    low_conf_kpts = {
        "nose": {"x": 0.5, "y": 0.5, "conf": 0.2},
        "left_shoulder": {"x": 0.4, "y": 0.6, "conf": 0.2},
        "right_shoulder": {"x": 0.6, "y": 0.6, "conf": 0.2}
    }
    res = extractor.extract_head_pose(low_conf_kpts)
    assert res["valid"] is False

    # Keypoints with high confidence
    high_conf_kpts = {
        "nose": {"x": 0.65, "y": 0.4, "conf": 0.9}, # nose turned right
        "left_shoulder": {"x": 0.45, "y": 0.6, "conf": 0.9},
        "right_shoulder": {"x": 0.55, "y": 0.6, "conf": 0.9}
    }
    res_high = extractor.extract_head_pose(high_conf_kpts)
    assert res_high["valid"] is True
    assert res_high["direction"] == "RIGHT"

def test_rule_engine_and_persistence():
    engine = BehaviourRuleEngine(
        elevated_thresh=0.25,
        alert_thresh=0.35,
        persistence_frames=2,
        cooldown_sec=5.0
    )
    tracker_mgr = DeskTrackerManager(sliding_window_sec=10.0)
    tracker = tracker_mgr.get_or_create("Desk 01")

    # Frame 1: Head peek right (momentary glance)
    head_pose = {"valid": True, "yaw_deg": 35.0, "pitch_deg": 0.0, "direction": "RIGHT"}
    res1 = engine.evaluate_desk("Desk 01", tracker, head_pose, None, [])
    # Persistence requires consecutive alert frames, so 1st frame shouldn't trigger alert yet
    assert res1 is None

    # Add prohibited object to elevate score above alert threshold (requires 3 frames of persistence)
    objs = [{"class_name": "cell phone", "confidence": 0.95}]
    res2 = engine.evaluate_desk("Desk 01", tracker, head_pose, None, objs)
    res3 = engine.evaluate_desk("Desk 01", tracker, head_pose, None, objs)
    res4 = engine.evaluate_desk("Desk 01", tracker, head_pose, None, objs)
    res5 = engine.evaluate_desk("Desk 01", tracker, head_pose, None, objs)

    # After persistence frames satisfied, alert triggers
    assert tracker.current_risk_score >= 0.35
    assert tracker.current_risk_state == "ALERT"
    assert res5 is not None
    assert res5["desk_id"] == "Desk 01"
    assert res5["risk_score"] >= 0.35
    assert len(res5["signals"]) > 0
