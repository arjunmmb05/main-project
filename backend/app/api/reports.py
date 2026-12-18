import io
import csv
from datetime import datetime
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.permissions import require_staff_or_above
from app.database.database import get_db
from app.database.models import Exam, Camera, Event, User, SystemLog
from app.utils.metrics import get_system_health

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])

@router.get("/exam/{exam_id}")
def get_exam_summary_report(exam_id: int, user: User = Depends(require_staff_or_above), db: Session = Depends(get_db)):
    exam = db.query(Exam).filter(Exam.exam_id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found")

    cameras = db.query(Camera).filter(Camera.exam_id == exam_id).all()
    total_desks = sum(len(c.roi_config or {}) for c in cameras)

    events = db.query(Event).filter(Event.exam_id == exam_id).all()
    total_alerts = len(events)
    pending_alerts = sum(1 for e in events if e.reviewed_status == "PENDING_REVIEW")
    reviewed_alerts = sum(1 for e in events if e.reviewed_status == "REVIEWED")
    dismissed_alerts = sum(1 for e in events if e.reviewed_status == "DISMISSED")

    # Event distribution by type
    type_counts: Dict[str, int] = {}
    desk_counts: Dict[str, int] = {}
    for e in events:
        type_counts[e.event_type] = type_counts.get(e.event_type, 0) + 1
        desk_counts[e.desk_id] = desk_counts.get(e.desk_id, 0) + 1

    # Average risk score
    avg_risk = round(sum(e.risk_score for e in events) / total_alerts, 2) if total_alerts > 0 else 0.0

    return {
        "exam_id": exam.exam_id,
        "exam_name": exam.exam_name,
        "hall": exam.hall,
        "status": exam.status,
        "start_time": exam.start_time.isoformat(),
        "end_time": exam.end_time.isoformat(),
        "cameras_count": len(cameras),
        "total_monitored_desks": total_desks,
        "total_alerts": total_alerts,
        "pending_alerts": pending_alerts,
        "reviewed_alerts": reviewed_alerts,
        "dismissed_alerts": dismissed_alerts,
        "average_risk_score": avg_risk,
        "event_distribution": [{"type": k, "count": v} for k, v in type_counts.items()],
        "desk_distribution": [{"desk": k, "count": v} for k, v in desk_counts.items()]
    }

@router.get("/events")
def get_events_analytics(exam_id: Optional[int] = None, user: User = Depends(require_staff_or_above), db: Session = Depends(get_db)):
    query = db.query(Event)
    if exam_id:
        query = query.filter(Event.exam_id == exam_id)

    events = query.all()

    # By Type
    by_type: Dict[str, int] = {}
    by_desk: Dict[str, int] = {}
    by_status = {"PENDING_REVIEW": 0, "REVIEWED": 0, "DISMISSED": 0}
    risk_distribution = {"0.4-0.6 (Moderate)": 0, "0.6-0.8 (Elevated)": 0, "0.8-1.0 (Critical)": 0}

    for e in events:
        by_type[e.event_type] = by_type.get(e.event_type, 0) + 1
        by_desk[e.desk_id] = by_desk.get(e.desk_id, 0) + 1
        st = e.reviewed_status
        if st in by_status:
            by_status[st] += 1

        score = e.risk_score
        if score >= 0.8:
            risk_distribution["0.8-1.0 (Critical)"] += 1
        elif score >= 0.6:
            risk_distribution["0.6-0.8 (Elevated)"] += 1
        else:
            risk_distribution["0.4-0.6 (Moderate)"] += 1

    return {
        "total_events": len(events),
        "events_by_type": [{"name": k, "count": v} for k, v in by_type.items()],
        "events_by_desk": [{"desk": k, "count": v} for k, v in sorted(by_desk.items())],
        "events_by_status": [{"status": k, "count": v} for k, v in by_status.items()],
        "risk_distribution": [{"range": k, "count": v} for k, v in risk_distribution.items()]
    }

@router.get("/export/csv")
def export_csv_report(exam_id: Optional[int] = None, user: User = Depends(require_staff_or_above), db: Session = Depends(get_db)):
    query = db.query(Event)
    if exam_id:
        query = query.filter(Event.exam_id == exam_id)

    events = query.order_by(Event.timestamp.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Event ID", "Exam ID", "Camera ID", "Desk ID",
        "Event Type", "Risk Score", "Timestamp", "Status",
        "Reviewer ID", "Notes", "Signals"
    ])

    for e in events:
        writer.writerow([
            e.event_id, e.exam_id, e.camera_id, e.desk_id,
            e.event_type, e.risk_score, e.timestamp.isoformat(),
            e.reviewed_status, e.reviewed_by or "N/A",
            e.review_notes or "", "; ".join(e.signals or [])
        ])

    csv_data = output.getvalue()
    filename = f"iva_guard_audit_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
