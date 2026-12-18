import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.permissions import require_admin, require_staff_or_above
from app.database.database import get_db
from app.database.models import Exam, Camera, User, Event
from app.services.camera_service import camera_service
from app.utils.logger import record_system_log

router = APIRouter(prefix="/exams", tags=["Examination Sessions"])

class ExamCreate(BaseModel):
    hall: str
    exam_name: str
    start_time: datetime.datetime
    end_time: datetime.datetime
    assigned_invigilators: List[int] = []

class ExamUpdate(BaseModel):
    hall: Optional[str] = None
    exam_name: Optional[str] = None
    start_time: Optional[datetime.datetime] = None
    end_time: Optional[datetime.datetime] = None
    assigned_invigilators: Optional[List[int]] = None
    status: Optional[str] = None

class ExamOut(BaseModel):
    exam_id: int
    hall: str
    exam_name: str
    start_time: datetime.datetime
    end_time: datetime.datetime
    status: str
    assigned_invigilators: List[int]
    camera_count: int
    desk_count: int
    alert_count: int

@router.get("", response_model=List[ExamOut])
def list_exams(user: User = Depends(require_staff_or_above), db: Session = Depends(get_db)):
    exams = db.query(Exam).order_by(Exam.start_time.desc()).all()
    results = []
    for e in exams:
        cameras = db.query(Camera).filter(Camera.exam_id == e.exam_id).all()
        desk_count = sum(len(c.roi_config or {}) for c in cameras)
        alert_count = db.query(Event).filter(Event.exam_id == e.exam_id).count()
        results.append(
            ExamOut(
                exam_id=e.exam_id,
                hall=e.hall,
                exam_name=e.exam_name,
                start_time=e.start_time,
                end_time=e.end_time,
                status=e.status,
                assigned_invigilators=e.assigned_invigilators or [],
                camera_count=len(cameras),
                desk_count=desk_count,
                alert_count=alert_count
            )
        )
    return results

@router.get("/{exam_id}", response_model=ExamOut)
def get_exam(exam_id: int, user: User = Depends(require_staff_or_above), db: Session = Depends(get_db)):
    e = db.query(Exam).filter(Exam.exam_id == exam_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Exam not found")
    cameras = db.query(Camera).filter(Camera.exam_id == e.exam_id).all()
    desk_count = sum(len(c.roi_config or {}) for c in cameras)
    alert_count = db.query(Event).filter(Event.exam_id == e.exam_id).count()
    return ExamOut(
        exam_id=e.exam_id,
        hall=e.hall,
        exam_name=e.exam_name,
        start_time=e.start_time,
        end_time=e.end_time,
        status=e.status,
        assigned_invigilators=e.assigned_invigilators or [],
        camera_count=len(cameras),
        desk_count=desk_count,
        alert_count=alert_count
    )

@router.post("", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
def create_exam(data: ExamCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    exam = Exam(
        hall=data.hall,
        exam_name=data.exam_name,
        start_time=data.start_time,
        end_time=data.end_time,
        assigned_invigilators=data.assigned_invigilators,
        status="Scheduled"
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)
    record_system_log("EXAMS", "INFO", f"Admin {admin.email} created exam #{exam.exam_id}: {exam.exam_name}")
    return ExamOut(
        exam_id=exam.exam_id,
        hall=exam.hall,
        exam_name=exam.exam_name,
        start_time=exam.start_time,
        end_time=exam.end_time,
        status=exam.status,
        assigned_invigilators=exam.assigned_invigilators or [],
        camera_count=0,
        desk_count=0,
        alert_count=0
    )

@router.put("/{exam_id}", response_model=ExamOut)
def update_exam(exam_id: int, data: ExamUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    e = db.query(Exam).filter(Exam.exam_id == exam_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Exam not found")

    if data.hall is not None:
        e.hall = data.hall
    if data.exam_name is not None:
        e.exam_name = data.exam_name
    if data.start_time is not None:
        e.start_time = data.start_time
    if data.end_time is not None:
        e.end_time = data.end_time
    if data.assigned_invigilators is not None:
        e.assigned_invigilators = data.assigned_invigilators
    if data.status is not None:
        e.status = data.status

    db.commit()
    db.refresh(e)
    cameras = db.query(Camera).filter(Camera.exam_id == e.exam_id).all()
    desk_count = sum(len(c.roi_config or {}) for c in cameras)
    alert_count = db.query(Event).filter(Event.exam_id == e.exam_id).count()
    return ExamOut(
        exam_id=e.exam_id,
        hall=e.hall,
        exam_name=e.exam_name,
        start_time=e.start_time,
        end_time=e.end_time,
        status=e.status,
        assigned_invigilators=e.assigned_invigilators or [],
        camera_count=len(cameras),
        desk_count=desk_count,
        alert_count=alert_count
    )

@router.post("/{exam_id}/start")
def start_monitoring(exam_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    e = db.query(Exam).filter(Exam.exam_id == exam_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Exam not found")

    # Rigorous validation required by Section 7
    cameras = db.query(Camera).filter(Camera.exam_id == exam_id).all()
    if not cameras:
        raise HTTPException(
            status_code=400,
            detail="Cannot start monitoring: No cameras attached to this examination session."
        )

    # Check ROI configuration
    has_rois = any(c.roi_config and len(c.roi_config) > 0 for c in cameras)
    if not has_rois:
        raise HTTPException(
            status_code=400,
            detail="Cannot start monitoring: Desk ROI polygons have not been configured for attached cameras."
        )

    success = camera_service.start_exam_monitoring(db, exam_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to initialize video ingestion and inference workers")

    return {"message": "Examination monitoring successfully started", "status": "Monitoring"}

@router.post("/{exam_id}/stop")
def stop_monitoring(exam_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    e = db.query(Exam).filter(Exam.exam_id == exam_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Exam not found")

    success = camera_service.stop_exam_monitoring(db, exam_id)
    return {"message": "Examination monitoring stopped", "status": "Completed"}
