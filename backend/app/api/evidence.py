import os
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import require_staff_or_above, require_admin, get_current_user
from app.database.database import get_db
from app.database.models import Evidence, Event, User, Exam, Camera
from app.utils.logger import record_system_log

router = APIRouter(prefix="/evidence", tags=["Evidence Management"])

@router.get("")
def list_evidence(
    exam_id: Optional[int] = None,
    camera_id: Optional[int] = None,
    evidence_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    query = db.query(Evidence).join(Event, Evidence.event_id == Event.event_id)

    if exam_id:
        query = query.filter(Event.exam_id == exam_id)
    if camera_id:
        query = query.filter(Event.camera_id == camera_id)
    if evidence_type:
        query = query.filter(Evidence.evidence_type == evidence_type)

    total = query.count()
    items = query.order_by(Evidence.created_at.desc()).offset((page - 1) * limit).limit(limit).all()

    evidence_list = []
    for ev in items:
        event = ev.event
        exam = db.query(Exam).filter(Exam.exam_id == event.exam_id).first() if event else None
        cam = db.query(Camera).filter(Camera.camera_id == event.camera_id).first() if event else None
        evidence_list.append({
            "evidence_id": ev.evidence_id,
            "event_id": ev.event_id,
            "evidence_type": ev.evidence_type,
            "file_name": ev.file_path,
            "created_at": ev.created_at.isoformat(),
            "desk_id": event.desk_id if event else "N/A",
            "event_type": event.event_type if event else "N/A",
            "risk_score": event.risk_score if event else 0.0,
            "exam_name": exam.exam_name if exam else "Unknown Exam",
            "camera_name": cam.camera_name if cam else "Unknown Camera"
        })

    return {
        "items": evidence_list,
        "total": total,
        "page": page,
        "limit": limit,
        "pages": (total + limit - 1) // limit if limit > 0 else 1
    }

@router.get("/{event_id}/file")
def get_evidence_file(
    event_id: int,
    type: str = Query("snapshot", pattern="^(snapshot|clip)$"),
    download: bool = Query(False),
    user: User = Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    """
    Secure evidence file streaming endpoint with RBAC.
    Supports inline browser preview or attachment download.
    """
    event = db.query(Event).filter(Event.event_id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event record not found")

    rel_path = event.snapshot_path if type == "snapshot" else event.clip_path
    if not rel_path:
        raise HTTPException(status_code=404, detail=f"No {type} available for this event")

    file_path = settings.EVIDENCE_PATH / rel_path
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Evidence file missing on disk")

    media_type = "image/jpeg" if type == "snapshot" else "video/mp4"
    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=file_path,
        media_type=media_type,
        content_disposition_type=disposition,
        filename=rel_path if download else None
    )

@router.delete("/{evidence_id}")
def delete_evidence(
    evidence_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Deletes physical evidence file adhering to institutional policy.
    Preserves Event metadata and audit log according to requirements!
    """
    evidence = db.query(Evidence).filter(Evidence.evidence_id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence item not found")

    file_path = settings.EVIDENCE_PATH / evidence.file_path
    if file_path.exists():
        try:
            file_path.unlink()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to delete file from disk: {e}")

    event_id = evidence.event_id
    db.delete(evidence)
    db.commit()

    record_system_log(
        "EVIDENCE", "WARNING",
        f"Admin {admin.email} deleted evidence #{evidence_id} associated with event #{event_id}"
    )

    return {"message": "Evidence file deleted successfully. Event metadata preserved."}
