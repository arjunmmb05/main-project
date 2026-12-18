import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.permissions import require_invigilator, require_staff_or_above, get_current_user
from app.database.database import get_db
from app.database.models import Event, User, Exam, Camera
from app.websocket.manager import ws_manager
from app.utils.logger import record_system_log

router = APIRouter(prefix="/events", tags=["Alerts and Events"])

class ReviewActionRequest(BaseModel):
    notes: Optional[str] = None

class DismissActionRequest(BaseModel):
    reason: str

class EventOut(BaseModel):
    event_id: int
    exam_id: int
    exam_name: str
    camera_id: int
    camera_name: str
    desk_id: str
    event_type: str
    risk_score: float
    timestamp: datetime.datetime
    reviewed_status: str
    reviewed_by: Optional[int]
    reviewer_name: Optional[str]
    review_notes: Optional[str]
    signals: List[str]
    snapshot_path: Optional[str]
    clip_path: Optional[str]

@router.get("", response_model=Dict[str, Any] if False else Any)
def list_events(
    exam_id: Optional[int] = None,
    camera_id: Optional[int] = None,
    desk_id: Optional[str] = None,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    min_risk: Optional[float] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    query = db.query(Event)

    if exam_id:
        query = query.filter(Event.exam_id == exam_id)
    if camera_id:
        query = query.filter(Event.camera_id == camera_id)
    if desk_id:
        query = query.filter(Event.desk_id == desk_id)
    if event_type:
        query = query.filter(Event.event_type == event_type)
    if status:
        query = query.filter(Event.reviewed_status == status)
    if min_risk is not None:
        query = query.filter(Event.risk_score >= min_risk)

    total = query.count()
    events = query.order_by(Event.timestamp.desc()).offset((page - 1) * limit).limit(limit).all()

    items = []
    for ev in events:
        reviewer = db.query(User).filter(User.user_id == ev.reviewed_by).first() if ev.reviewed_by else None
        exam = db.query(Exam).filter(Exam.exam_id == ev.exam_id).first()
        cam = db.query(Camera).filter(Camera.camera_id == ev.camera_id).first()

        items.append({
            "event_id": ev.event_id,
            "exam_id": ev.exam_id,
            "exam_name": exam.exam_name if exam else f"Exam #{ev.exam_id}",
            "camera_id": ev.camera_id,
            "camera_name": cam.camera_name if cam else f"Camera #{ev.camera_id}",
            "desk_id": ev.desk_id,
            "event_type": ev.event_type,
            "risk_score": ev.risk_score,
            "timestamp": ev.timestamp.isoformat(),
            "reviewed_status": ev.reviewed_status,
            "reviewed_by": ev.reviewed_by,
            "reviewer_name": reviewer.name if reviewer else None,
            "review_notes": ev.review_notes,
            "signals": ev.signals or [],
            "snapshot_path": ev.snapshot_path,
            "clip_path": ev.clip_path
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "pages": (total + limit - 1) // limit if limit > 0 else 1
    }

@router.get("/{event_id}")
def get_event(event_id: int, user: User = Depends(require_staff_or_above), db: Session = Depends(get_db)):
    ev = db.query(Event).filter(Event.event_id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Event record not found")

    reviewer = db.query(User).filter(User.user_id == ev.reviewed_by).first() if ev.reviewed_by else None
    exam = db.query(Exam).filter(Exam.exam_id == ev.exam_id).first()
    cam = db.query(Camera).filter(Camera.camera_id == ev.camera_id).first()

    return {
        "event_id": ev.event_id,
        "exam_id": ev.exam_id,
        "exam_name": exam.exam_name if exam else f"Exam #{ev.exam_id}",
        "camera_id": ev.camera_id,
        "camera_name": cam.camera_name if cam else f"Camera #{ev.camera_id}",
        "desk_id": ev.desk_id,
        "event_type": ev.event_type,
        "risk_score": ev.risk_score,
        "timestamp": ev.timestamp.isoformat(),
        "reviewed_status": ev.reviewed_status,
        "reviewed_by": ev.reviewed_by,
        "reviewer_name": reviewer.name if reviewer else None,
        "review_notes": ev.review_notes,
        "signals": ev.signals or [],
        "snapshot_path": ev.snapshot_path,
        "clip_path": ev.clip_path
    }

@router.post("/{event_id}/review")
def review_event(
    event_id: int,
    data: ReviewActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # CRITICAL ROLE RESTRICTION: Section 5
    if current_user.role != "INVIGILATOR":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Security Policy: Only assigned invigilators can mark alerts as reviewed. Role '{current_user.role}' is prohibited."
        )

    ev = db.query(Event).filter(Event.event_id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Event record not found")

    ev.reviewed_status = "REVIEWED"
    ev.reviewed_by = current_user.user_id
    ev.review_notes = data.notes or "Reviewed and acknowledged by invigilator"
    db.commit()

    record_system_log(
        "REVIEW", "INFO",
        f"Alert #{event_id} reviewed by Invigilator {current_user.name} ({current_user.email})"
    )

    return {"message": "Alert marked as reviewed", "status": "REVIEWED"}

@router.post("/{event_id}/dismiss")
def dismiss_event(
    event_id: int,
    data: DismissActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # CRITICAL ROLE RESTRICTION: Section 5
    if current_user.role != "INVIGILATOR":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Security Policy: Only assigned invigilators can dismiss alerts. Role '{current_user.role}' is prohibited."
        )

    ev = db.query(Event).filter(Event.event_id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Event record not found")

    ev.reviewed_status = "DISMISSED"
    ev.reviewed_by = current_user.user_id
    ev.review_notes = f"Dismissed: {data.reason}"
    db.commit()

    record_system_log(
        "REVIEW", "INFO",
        f"Alert #{event_id} dismissed by Invigilator {current_user.name}: {data.reason}"
    )

    return {"message": "Alert marked as dismissed", "status": "DISMISSED"}
