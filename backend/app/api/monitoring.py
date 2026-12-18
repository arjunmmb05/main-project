import time
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.permissions import require_staff_or_above
from app.database.database import get_db
from app.database.models import Exam, Camera, Event
from app.services.camera_service import camera_service

router = APIRouter(prefix="/monitoring", tags=["Live Monitoring"])

@router.get("/status")
def get_monitoring_status(exam_id: Optional[int] = None, user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    """
    Returns high-level status for active monitoring session.
    """
    query = db.query(Exam)
    if exam_id:
        exam = query.filter(Exam.exam_id == exam_id).first()
    else:
        # Default to first active monitoring or scheduled session
        exam = query.filter(Exam.status == "Monitoring").first() or query.order_by(Exam.start_time.desc()).first()

    if not exam:
        return {
            "session_active": False,
            "exam": None,
            "cameras": [],
            "total_monitored_desks": 0
        }

    cameras = db.query(Camera).filter(Camera.exam_id == exam.exam_id).all()
    cam_data = []
    total_desks = 0

    for cam in cameras:
        worker = camera_service.camera_workers.get(cam.camera_id)
        inf_worker = camera_service.inference_workers.get(cam.camera_id)

        desk_count = len(cam.roi_config or {})
        total_desks += desk_count

        cam_data.append({
            "camera_id": cam.camera_id,
            "camera_name": cam.camera_name,
            "hall": cam.hall,
            "connection_status": worker.connection_status if worker else cam.connection_status,
            "fps": inf_worker.analysed_fps if inf_worker else (worker.current_fps if worker else 0.0),
            "capture_fps": worker.current_fps if worker else 0.0,
            "latency_ms": inf_worker.last_inference_time_ms if inf_worker else 0.0,
            "resolution": worker.resolution if worker else cam.resolution,
            "desk_count": desk_count
        })

    return {
        "session_active": exam.status == "Monitoring",
        "exam": {
            "exam_id": exam.exam_id,
            "exam_name": exam.exam_name,
            "hall": exam.hall,
            "status": exam.status,
            "start_time": exam.start_time.isoformat(),
            "end_time": exam.end_time.isoformat(),
        },
        "cameras": cam_data,
        "total_monitored_desks": total_desks
    }

@router.get("/desks")
def get_monitoring_desks(camera_id: int, user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    """
    Returns real-time risk states, scores, and activity times for all desks in a camera view.
    """
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    inf_worker = camera_service.inference_workers.get(camera_id)
    # Auto-start inference worker if not yet active so desk monitoring is always live
    if inf_worker is None:
        cam_worker = camera_service.get_or_create_worker(cam)
        from app.workers.inference_worker import InferenceWorker
        inf_worker = InferenceWorker(cam_worker, cam.exam_id or 1)
        inf_worker.start()
        camera_service.inference_workers[camera_id] = inf_worker

    roi_config = cam.roi_config or {}
    results = []

    for desk_id in roi_config.keys():
        state = "NORMAL"
        score = 0.0
        latest_event = "None"
        last_active = "Active"

        if inf_worker and desk_id in inf_worker.tracker_mgr.desks:
            tracker = inf_worker.tracker_mgr.desks[desk_id]
            state = tracker.current_risk_state
            score = tracker.current_risk_score
            latest_event = tracker.latest_detected_event
            elapsed = time.time() - tracker.last_activity_time
            last_active = f"{int(elapsed)}s ago" if elapsed > 0 else "Just now"

        results.append({
            "desk_id": desk_id,
            "risk_state": state,
            "risk_score": score,
            "latest_event": latest_event,
            "last_activity": last_active
        })

    return results

@router.post("/start")
def start_monitoring_session(exam_id: Optional[int] = None, user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    """Starts or resumes AI monitoring across all cameras in the exam session."""
    target_exam = None
    if exam_id:
        target_exam = db.query(Exam).filter(Exam.exam_id == exam_id).first()
    if not target_exam:
        target_exam = db.query(Exam).order_by(Exam.exam_id.asc()).first()
    if not target_exam:
        raise HTTPException(status_code=404, detail="No exam session found to monitor.")

    success = camera_service.start_exam_monitoring(db, target_exam.exam_id)
    return {"success": success, "message": f"AI monitoring active for Exam #{target_exam.exam_id}", "status": "Monitoring"}

@router.post("/stop")
def stop_monitoring_session(exam_id: Optional[int] = None, user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    """Pauses AI monitoring across all cameras."""
    target_exam = None
    if exam_id:
        target_exam = db.query(Exam).filter(Exam.exam_id == exam_id).first()
    if not target_exam:
        target_exam = db.query(Exam).filter(Exam.status == "Monitoring").first()
    if not target_exam:
        return {"success": True, "message": "No active monitoring session.", "status": "Completed"}

    success = camera_service.stop_exam_monitoring(db, target_exam.exam_id)
    return {"success": success, "message": f"Monitoring paused for Exam #{target_exam.exam_id}", "status": "Completed"}
