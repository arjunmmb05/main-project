import time
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database.database import SessionLocal
from app.database.models import Camera, Exam, Event, Evidence, User
from app.workers.camera_worker import CameraWorker
from app.workers.inference_worker import InferenceWorker
from app.services.camera_service import camera_service
from app.services.evidence_service import EvidenceService

client = TestClient(app)

def get_auth_token(email: str, password: str = None):
    if password is None:
        if "admin" in email:
            password = "Admin@IVA2026"
        elif "invigilator" in email:
            password = "Invig@IVA2026"
        else:
            password = "Staff@IVA2026"
    resp = client.post("/api/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]

def test_full_pipeline_on_recorded_exam_video():
    db = SessionLocal()
    try:
        cam = db.query(Camera).first()
        assert cam is not None
        assert cam.stream_url.endswith("demo_exam.mp4")

        exam = db.query(Exam).filter(Exam.exam_id == cam.exam_id).first()
        assert exam is not None

        # 1. Start Camera Worker on recorded examination video
        cam_worker = CameraWorker(
            camera_id=cam.camera_id,
            stream_url=cam.stream_url,
            roi_config=cam.roi_config
        )
        cam_worker.start()
        time.sleep(1.0)
        assert cam_worker.connection_status == "CONNECTED"
        assert cam_worker.frame_count > 0

        # Verify volatile RAM buffer
        latest = cam_worker.frame_buffer.get_latest()
        assert latest is not None
        assert latest[1].shape == (720, 1280, 3)

        # 2. Start Inference Worker
        inf_worker = InferenceWorker(cam_worker, exam.exam_id)
        inf_worker.start()

        # Let pipeline process video frames with warmup tolerance
        for _ in range(100):
            if len(inf_worker.latest_detections) > 0 and len(inf_worker.desk_states) > 0:
                break
            time.sleep(0.1)

        # 3. Verify Vision Pipeline outputs
        assert len(inf_worker.latest_detections) > 0
        detected_classes = [d["class_name"] for d in inf_worker.latest_detections]
        assert "person" in detected_classes

        # Verify desk-level risk scores calculated by RuleEngine
        assert "Desk 01" in inf_worker.desk_states
        assert "Desk 02" in inf_worker.desk_states
        assert isinstance(inf_worker.desk_scores.get("Desk 01"), float)
        assert isinstance(inf_worker.desk_scores.get("Desk 02"), float)

        # 4. Verify Annotated Video Stream Generation
        annotated_frame = cam_worker.get_annotated_frame(
            detections=inf_worker.latest_detections,
            active_alerts=inf_worker.desk_states
        )
        assert annotated_frame is not None
        assert annotated_frame.shape == (720, 1280, 3)

        # Clean shutdown
        inf_worker.stop()
        cam_worker.stop()

    finally:
        db.close()

def test_alert_evidence_generation_and_invigilator_review():
    db = SessionLocal()
    try:
        exam = db.query(Exam).first()
        cam = db.query(Camera).filter(Camera.exam_id == exam.exam_id).first()

        # 1. Simulate AI Alert Trigger
        alert_info = {
            "desk_id": "Desk 01",
            "event_type": "POSSIBLE_HIDDEN_DEVICE",
            "risk_score": 0.85,
            "signals": ["Persistent detection of prohibited item: cell phone (confidence: 0.95)"],
            "disclaimer": "Visual indicator for invigilator review only. Does not constitute confirmed misconduct."
        }

        # Setup worker and frame buffer
        cam_worker = CameraWorker(cam.camera_id, cam.stream_url, cam.roi_config)
        cam_worker.start()
        time.sleep(0.5)

        inf_worker = InferenceWorker(cam_worker, exam.exam_id)
        current_ts, current_frame = cam_worker.frame_buffer.get_latest()

        # Trigger alert handling (creates DB event, snapshot, and MP4 clip)
        inf_worker._handle_alert_trigger(alert_info, current_frame, current_ts)

        # 2. Verify Event and Evidence in Database
        event = db.query(Event).filter(Event.desk_id == "Desk 01").order_by(Event.timestamp.desc()).first()
        assert event is not None
        assert event.event_type == "POSSIBLE_HIDDEN_DEVICE"
        assert event.risk_score == 0.85
        assert event.reviewed_status == "PENDING_REVIEW"
        assert event.snapshot_path is not None
        assert event.clip_path is not None

        evidence_records = db.query(Evidence).filter(Evidence.event_id == event.event_id).all()
        assert len(evidence_records) >= 1

        # 3. Test RBAC: Administrator cannot review or dismiss (MUST be HTTP 403)
        admin_token = get_auth_token("admin@ivaguard.ac.in")
        resp_admin_review = client.post(
            f"/api/events/{event.event_id}/review",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"notes": "Admin attempting review"}
        )
        assert resp_admin_review.status_code == 403
        assert "Only assigned invigilators can mark alerts as reviewed" in resp_admin_review.json()["detail"]

        # 4. Test Invigilator Review
        invig_token = get_auth_token("invigilator@ivaguard.ac.in")
        resp_invig_review = client.post(
            f"/api/events/{event.event_id}/review",
            headers={"Authorization": f"Bearer {invig_token}"},
            json={"notes": "Reviewed by assigned invigilator. Confirmed student holding mobile device."}
        )
        assert resp_invig_review.status_code == 200
        assert resp_invig_review.json()["status"] == "REVIEWED"

        # 5. Verify Evidence file retrieval via API
        resp_snap = client.get(
            f"/api/evidence/{event.event_id}/file?type=snapshot",
            headers={"Authorization": f"Bearer {invig_token}"}
        )
        assert resp_snap.status_code == 200
        assert resp_snap.headers["content-type"] == "image/jpeg"
        assert len(resp_snap.content) > 1000

        cam_worker.stop()
    finally:
        db.close()

def test_system_performance_telemetry_endpoint():
    invig_token = get_auth_token("invigilator@ivaguard.ac.in")
    resp = client.get("/api/system/performance", headers={"Authorization": f"Bearer {invig_token}"})
    assert resp.status_code == 200
    data = resp.json()

    assert "system_health" in data
    assert "cpu_usage_percent" in data["system_health"]
    assert "memory" in data["system_health"]
    assert "active_threads" in data["system_health"]
    assert "hardware_target" in data
    assert "model_runtime" in data
