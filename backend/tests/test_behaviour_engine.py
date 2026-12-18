import pytest
import time
from app.vision.student_tracker import DeskActivityRecord, DeskTrackerManager
from app.vision.rule_engine import BehaviourRuleEngine
from app.vision.roi_processor import ROIProcessor

@pytest.fixture
def test_setup():
    engine = BehaviourRuleEngine(
        w_head=0.35,
        w_hand=0.25,
        w_reach=0.40,
        w_obj=0.60,
        elevated_thresh=0.25,
        alert_thresh=0.35,
        persistence_frames=3,
        cooldown_sec=10.0,
        min_head_turn_sec=1.0,
        min_hand_drop_sec=1.5
    )
    tracker = DeskActivityRecord(desk_id="Desk 01", sliding_window_sec=15.0)
    rois = {
        "Desk 01": [[0.1, 0.1], [0.4, 0.1], [0.4, 0.4], [0.1, 0.4]],
        "Desk 02": [[0.5, 0.1], [0.8, 0.1], [0.8, 0.4], [0.5, 0.4]]
    }
    roi_proc = ROIProcessor(rois)
    return engine, tracker, roi_proc

def test_repeated_head_turn_detection(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0

    # 1. Momentary glance (0.3s) -> should NOT register peek episode
    head_pose = {"valid": True, "yaw_deg": 35.0, "pitch_deg": 0.0, "direction": "RIGHT"}
    engine.evaluate_desk("Desk 01", tracker, head_pose, None, [], roi_proc, force_now=base_t)
    engine.evaluate_desk("Desk 01", tracker, head_pose, None, [], roi_proc, force_now=base_t + 0.3)
    assert len(tracker.peek_events) == 0

    # 2. Sustained turn (1.2s) -> SHOULD register first peek episode
    engine.evaluate_desk("Desk 01", tracker, head_pose, None, [], roi_proc, force_now=base_t + 1.2)
    assert len(tracker.peek_events) == 1

    # 3. Second sustained turn episode after returning forward
    engine.evaluate_desk("Desk 01", tracker, {"valid": True, "direction": "FORWARD", "yaw_deg": 0.0}, None, [], roi_proc, force_now=base_t + 2.0)
    engine.evaluate_desk("Desk 01", tracker, head_pose, None, [], roi_proc, force_now=base_t + 3.0)
    engine.evaluate_desk("Desk 01", tracker, head_pose, None, [], roi_proc, force_now=base_t + 4.2)
    assert len(tracker.peek_events) == 2

def test_hand_under_desk_detection(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0

    # 1. Momentary hand dip (0.5s) -> should NOT register
    hand_status = {"valid": True, "hands_under_desk": True, "left_wrist": {"x": 0.2, "y": 0.38, "conf": 0.8}}
    engine.evaluate_desk("Desk 01", tracker, None, hand_status, [], roi_proc, force_now=base_t)
    engine.evaluate_desk("Desk 01", tracker, None, hand_status, [], roi_proc, force_now=base_t + 0.5)
    assert len(tracker.hand_drop_events) == 0

    # 2. Sustained hand below desk (1.8s >= 1.5s) -> SHOULD register
    engine.evaluate_desk("Desk 01", tracker, None, hand_status, [], roi_proc, force_now=base_t + 1.8)
    assert len(tracker.hand_drop_events) == 1

def test_neighbour_reaching_detection(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0

    # Left wrist extends into Desk 02 polygon [0.5, 0.8]
    reaching_hand = {
        "valid": True,
        "hands_under_desk": False,
        "left_wrist": {"x": 0.55, "y": 0.25, "conf": 0.9}, # in Desk 02
        "right_wrist": {"x": 0.25, "y": 0.25, "conf": 0.9}
    }
    engine.evaluate_desk("Desk 01", tracker, None, reaching_hand, [], roi_proc, force_now=base_t)
    engine.evaluate_desk("Desk 01", tracker, None, reaching_hand, [], roi_proc, force_now=base_t + 0.2)
    assert len(tracker.neighbour_reach_events) > 0
    assert tracker.neighbour_reach_events[0][1] == "Desk 02"

def test_possible_chit_passing_composite(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0

    # Reaching into Desk 02 + Hand concealed below desk
    chit_hand = {
        "valid": True,
        "hands_under_desk": True,
        "left_wrist": {"x": 0.55, "y": 0.25, "conf": 0.9}, # in Desk 02
        "right_wrist": {"x": 0.25, "y": 0.38, "conf": 0.9}
    }
    # Simulate sustained reaching and hand drop
    engine.evaluate_desk("Desk 01", tracker, None, chit_hand, [], roi_proc, force_now=base_t)
    engine.evaluate_desk("Desk 01", tracker, None, chit_hand, [], roi_proc, force_now=base_t + 1.6)

    assert tracker.latest_detected_event == "POSSIBLE_CHIT_PASSING"
    assert any("reaching" in s.lower() for s in tracker.last_contributing_signals)

def test_prohibited_object_persistence(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0

    phone_obj = [{"class_name": "cell phone", "confidence": 0.92}]

    # Frame 1: Sight phone -> persistence counter = 1 (not registered yet)
    engine.evaluate_desk("Desk 01", tracker, None, None, phone_obj, roi_proc, force_now=base_t)
    assert len(tracker.prohibited_detections) == 0

    # Frame 2: Sight phone -> persistence counter = 2
    engine.evaluate_desk("Desk 01", tracker, None, None, phone_obj, roi_proc, force_now=base_t + 0.1)
    assert len(tracker.prohibited_detections) == 0

    # Frame 3: Sight phone -> persistence counter = 3 >= 3 -> REGISTERED!
    engine.evaluate_desk("Desk 01", tracker, None, None, phone_obj, roi_proc, force_now=base_t + 0.2)
    assert len(tracker.prohibited_detections) == 1
    assert tracker.prohibited_detections[0][1] == "cell phone"

def test_sliding_window_expiration(test_setup):
    engine, tracker, roi_proc = test_setup
    t1 = 1000.0

    # Record peek event at t1
    head_pose = {"valid": True, "yaw_deg": 35.0, "pitch_deg": 0.0, "direction": "RIGHT"}
    engine.evaluate_desk("Desk 01", tracker, head_pose, None, [], roi_proc, force_now=t1)
    engine.evaluate_desk("Desk 01", tracker, head_pose, None, [], roi_proc, force_now=t1 + 1.2)
    assert len(tracker.peek_events) == 1

    # Jump forward in time by 20 seconds (greater than sliding window of 15s)
    engine.evaluate_desk("Desk 01", tracker, {"valid": True, "direction": "FORWARD", "yaw_deg": 0.0}, None, [], roi_proc, force_now=t1 + 20.0)
    # Old peek event must be cleanly purged!
    assert len(tracker.peek_events) == 0
    assert tracker.current_risk_score == 0.0

def test_explainable_weighted_risk_formula(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0

    # Manually populate tracker events to test exact formula:
    # R_d = w_h*P_d + w_m*H_d + w_r*A_d + w_o*O_d
    # normalized: norm_P = min(1, P/5), norm_H = min(1, H/4), norm_A = min(1, A/3), norm_O = min(1, O)
    tracker.peek_events.append((base_t, "RIGHT", 30.0, 1.2)) # 1 peek -> norm_P = 1/5 = 0.2
    tracker.hand_drop_events.append((base_t, 1.6))            # 1 drop -> norm_H = 1/4 = 0.25
    tracker.prohibited_detections.append((base_t, "cell phone", 0.90, 3)) # norm_O = 0.90

    engine.evaluate_desk("Desk 01", tracker, None, None, [], roi_proc, force_now=base_t + 0.1)

    # Check score contributions breakdown
    contribs = tracker.score_contributions
    assert "head_peek_contribution" in contribs
    assert "hand_drop_contribution" in contribs
    assert "prohibited_object_contribution" in contribs
    assert contribs["total_score"] > 0.30

def test_consecutive_frame_persistence_verification(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0

    # High risk inputs: Cell phone (0.95 conf) + Hand under desk
    phone = [{"class_name": "cell phone", "confidence": 0.95}]
    hand = {"valid": True, "hands_under_desk": True}

    # Frame 1 & 2: Object persistence building (not registered yet -> score 0)
    res_f1 = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=base_t)
    assert res_f1 is None
    assert tracker.consecutive_alert_frames == 0

    res_f2 = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=base_t + 0.1)
    assert res_f2 is None
    assert tracker.consecutive_alert_frames == 0

    # Frame 3: Object registered! Risk score reaches ALERT threshold -> consecutive_alert_frames = 1 < 3
    res_f3 = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=base_t + 0.2)
    assert res_f3 is None
    assert tracker.consecutive_alert_frames == 1

    # Frame 4: Second frame in ALERT threshold -> consecutive_alert_frames = 2 < 3
    res_f4 = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=base_t + 0.3)
    assert res_f4 is None
    assert tracker.consecutive_alert_frames == 2

    # Frame 5: Third frame in ALERT threshold -> consecutive_alert_frames = 3 >= 3 -> ALERT TRIGGERED!
    res_f5 = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=base_t + 0.4)
    assert res_f5 is not None
    assert res_f5["desk_id"] == "Desk 01"
    assert res_f5["risk_score"] >= 0.35
    assert "disclaimer" in res_f5
    assert tracker.consecutive_alert_frames == 0  # Reset upon triggering

def test_duplicate_alert_prevention_cooldown(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0
    phone = [{"class_name": "cell phone", "confidence": 0.95}]
    hand = {"valid": True, "hands_under_desk": True}

    # Run frames until alert triggers (requires 3 frames for object + 3 alert frames)
    alert_event = None
    trigger_time = base_t
    for i in range(6):
        t = base_t + (i * 0.2)
        res = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=t)
        if res is not None:
            alert_event = res
            trigger_time = t
            break

    assert alert_event is not None
    assert alert_event["desk_id"] == "Desk 01"

    # Immediate frames during 10-second cooldown period (e.g. 2s, 4s, 6s later) -> MUST BE SUPPRESSED!
    for step in [1.0, 3.0, 5.0, 8.0]:
        res_cooldown = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=trigger_time + step)
        assert res_cooldown is None

    # After cooldown period expires (11 seconds later) + 3 persistence frames -> Can alert again!
    alert_event2 = None
    for step in range(3):
        t2 = trigger_time + 11.0 + (step * 0.2)
        res2 = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=t2)
        if res2 is not None:
            alert_event2 = res2

    assert alert_event2 is not None
    assert alert_event2["desk_id"] == "Desk 01"

def test_desk_association_and_non_accusatory_framing(test_setup):
    engine, tracker, roi_proc = test_setup
    base_t = 1000.0
    phone = [{"class_name": "cell phone", "confidence": 0.95}]
    hand = {"valid": True, "hands_under_desk": True}

    alert_event = None
    for i in range(6):
        res = engine.evaluate_desk("Desk 01", tracker, None, hand, phone, roi_proc, force_now=base_t + (i * 0.2))
        if res is not None:
            alert_event = res
            break

    assert alert_event is not None
    assert alert_event["desk_id"] == "Desk 01"
    # Verify non-accusatory institutional disclaimer
    assert "indicator" in alert_event["disclaimer"].lower()
    assert "misconduct" in alert_event["disclaimer"].lower()
