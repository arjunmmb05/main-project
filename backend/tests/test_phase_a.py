import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from app.main import app, seed_database
from app.database.database import SessionLocal
from app.database.models import User, Exam, Camera

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    seed_database()

def test_seeded_accounts_authentication():
    # 1. Admin login
    res_admin = client.post("/api/auth/login", data={"username": "admin@ivaguard.ac.in", "password": "Admin@IVA2026"})
    assert res_admin.status_code == 200
    admin_data = res_admin.json()
    assert admin_data["role"] == "ADMINISTRATOR"
    assert "access_token" in admin_data

    # 2. Invigilator login
    res_invig = client.post("/api/auth/login", data={"username": "invigilator@ivaguard.ac.in", "password": "Invig@IVA2026"})
    assert res_invig.status_code == 200
    assert res_invig.json()["role"] == "INVIGILATOR"

    # 3. Staff login
    res_staff = client.post("/api/auth/login", data={"username": "staff@ivaguard.ac.in", "password": "Staff@IVA2026"})
    assert res_staff.status_code == 200
    assert res_staff.json()["role"] == "AUTHORIZED_STAFF"

    # 4. Invalid login attempt
    res_invalid = client.post("/api/auth/login", data={"username": "admin@ivaguard.ac.in", "password": "WrongPassword"})
    assert res_invalid.status_code == 401

def test_user_management_and_role_permissions():
    # Admin Token
    admin_token = client.post("/api/auth/login", data={"username": "admin@ivaguard.ac.in", "password": "Admin@IVA2026"}).json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Staff Token
    staff_token = client.post("/api/auth/login", data={"username": "staff@ivaguard.ac.in", "password": "Staff@IVA2026"}).json()["access_token"]
    staff_headers = {"Authorization": f"Bearer {staff_token}"}

    # Staff trying to list users -> MUST FAIL (403 Forbidden)
    res_forbidden = client.get("/api/users", headers=staff_headers)
    assert res_forbidden.status_code == 403

    # Admin listing users -> MUST SUCCEED (200 OK)
    res_users = client.get("/api/users", headers=admin_headers)
    assert res_users.status_code == 200
    users = res_users.json()
    assert len(users) >= 3

    # Admin creating new invigilator
    new_user_data = {
        "name": "Dr. Alan Turing",
        "email": f"turing_{datetime.utcnow().timestamp()}@ivaguard.ac.in",
        "password": "SecurePassword123!",
        "role": "INVIGILATOR",
        "is_active": True
    }
    res_create = client.post("/api/users", json=new_user_data, headers=admin_headers)
    assert res_create.status_code == 201
    created_user = res_create.json()
    assert created_user["name"] == "Dr. Alan Turing"
    assert created_user["role"] == "INVIGILATOR"

    # Test login with newly created user
    res_new_login = client.post("/api/auth/login", data={"username": new_user_data["email"], "password": new_user_data["password"]})
    assert res_new_login.status_code == 200
    assert res_new_login.json()["role"] == "INVIGILATOR"

    # Admin cannot delete their own account
    admin_me = client.get("/api/auth/me", headers=admin_headers).json()
    res_self_delete = client.delete(f"/api/users/{admin_me['user_id']}", headers=admin_headers)
    assert res_self_delete.status_code == 400

    # Admin deleting the newly created user
    res_delete = client.delete(f"/api/users/{created_user['user_id']}", headers=admin_headers)
    assert res_delete.status_code == 200

def test_examination_session_management():
    admin_token = client.post("/api/auth/login", data={"username": "admin@ivaguard.ac.in", "password": "Admin@IVA2026"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Create an exam
    now = datetime.utcnow()
    exam_payload = {
        "hall": "Examination Hall C-303",
        "exam_name": "Mid-Term: Operating Systems (CS-204)",
        "start_time": now.isoformat(),
        "end_time": (now + timedelta(hours=3)).isoformat(),
        "assigned_invigilators": []
    }
    res_exam = client.post("/api/exams", json=exam_payload, headers=headers)
    assert res_exam.status_code == 201
    exam = res_exam.json()
    assert exam["exam_name"] == exam_payload["exam_name"]
    assert exam["status"] == "Scheduled"
    exam_id = exam["exam_id"]

    # 2. Try starting monitoring on exam with NO cameras attached -> MUST FAIL with 400
    res_start_fail = client.post(f"/api/exams/{exam_id}/start", headers=headers)
    assert res_start_fail.status_code == 400
    assert "No cameras attached" in res_start_fail.json()["detail"]

    # 3. Attach a camera to the exam without ROI -> MUST FAIL on start
    cam_payload = {
        "camera_name": "Hall C-303 Front Cam",
        "hall": "Examination Hall C-303",
        "stream_url": "0",
        "exam_id": exam_id
    }
    res_cam = client.post("/api/cameras", json=cam_payload, headers=headers)
    assert res_cam.status_code == 201
    cam = res_cam.json()
    cam_id = cam["camera_id"]

    res_start_no_roi = client.post(f"/api/exams/{exam_id}/start", headers=headers)
    assert res_start_no_roi.status_code == 400
    assert "Desk ROI polygons have not been configured" in res_start_no_roi.json()["detail"]

    # 4. Configure desk ROIs for the camera
    rois = {
        "Desk 01": [[0.1, 0.1], [0.3, 0.1], [0.3, 0.4], [0.1, 0.4]],
        "Desk 02": [[0.5, 0.1], [0.7, 0.1], [0.7, 0.4], [0.5, 0.4]]
    }
    res_roi = client.put(f"/api/cameras/{cam_id}/roi", json={"rois": rois}, headers=headers)
    assert res_roi.status_code == 200
    assert len(res_roi.json()["roi_config"]) == 2

    # 5. Now starting monitoring MUST succeed!
    res_start_ok = client.post(f"/api/exams/{exam_id}/start", headers=headers)
    assert res_start_ok.status_code == 200
    assert res_start_ok.json()["status"] == "Monitoring"

    # 6. Stop monitoring
    res_stop = client.post(f"/api/exams/{exam_id}/stop", headers=headers)
    assert res_stop.status_code == 200
    assert res_stop.json()["status"] == "Completed"

def test_camera_management_and_credential_masking():
    admin_token = client.post("/api/auth/login", data={"username": "admin@ivaguard.ac.in", "password": "Admin@IVA2026"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Register camera with credentials in RTSP URL
    rtsp_url = "rtsp://security_admin:SuperSecretPass123@192.168.1.120:554/stream1"
    cam_payload = {
        "camera_name": "Main Hall Dome 01",
        "hall": "Main Hall",
        "stream_url": rtsp_url
    }
    res = client.post("/api/cameras", json=cam_payload, headers=headers)
    assert res.status_code == 201
    cam = res.json()

    # Verify credentials are strictly masked
    assert "SuperSecretPass123" not in cam["stream_url_masked"]
    assert "***" in cam["stream_url_masked"]
    assert "security_admin:***@" in cam["stream_url_masked"]

    # Clean up
    client.delete(f"/api/cameras/{cam['camera_id']}", headers=headers)
