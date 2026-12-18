from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import require_admin, require_staff_or_above
from app.database.database import get_db
from app.database.models import SystemLog, SystemSetting, Camera, User
from app.services.camera_service import camera_service
from app.utils.metrics import get_system_health
from app.utils.logger import record_system_log

router = APIRouter(prefix="/system", tags=["System Management & Telemetry"])

class SettingUpdateRequest(BaseModel):
    category: str
    settings: Dict[str, Any]

@router.get("/health")
def system_health(user: User = Depends(require_staff_or_above)):
    health = get_system_health()
    active_cams = len([c for c in camera_service.camera_workers.values() if c.connection_status == "CONNECTED"])
    health["connected_cameras"] = active_cams
    health["active_workers"] = len(camera_service.camera_workers)
    health["active_inference_pipelines"] = len(camera_service.inference_workers)
    return health

@router.get("/performance")
def system_performance(user: User = Depends(require_staff_or_above)):
    health = get_system_health()
    camera_perf = []

    for cam_id, cworker in camera_service.camera_workers.items():
        inf_worker = camera_service.inference_workers.get(cam_id)
        buf_stats = cworker.frame_buffer.stats()
        skip_stats = inf_worker.skipper.get_stats() if inf_worker else {}

        camera_perf.append({
            "camera_id": cam_id,
            "connection_status": cworker.connection_status,
            "resolution": cworker.resolution,
            "capture_fps": cworker.current_fps,
            "inference_fps": inf_worker.analysed_fps if inf_worker else 0.0,
            "inference_latency_ms": inf_worker.last_inference_time_ms if inf_worker else 0.0,
            "buffer_utilization_percent": buf_stats.get("utilization_percent", 0.0),
            "buffer_current_size": buf_stats.get("current_size", 0),
            "analysed_frames": skip_stats.get("analysed_frames", 0),
            "skipped_frames": skip_stats.get("skipped_frames", 0),
            "skip_rate_percent": skip_stats.get("skip_rate_percent", 0.0)
        })

    return {
        "system_health": health,
        "camera_performance": camera_perf,
        "model_runtime": "YOLOv8-Nano (PyTorch / ONNX CPU Optimized)",
        "hardware_target": "Standard Multi-Core CPU"
    }

@router.get("/logs")
def get_system_logs(
    component: Optional[str] = None,
    level: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    query = db.query(SystemLog)
    if component:
        query = query.filter(SystemLog.component == component)
    if level:
        query = query.filter(SystemLog.level == level.upper())

    total = query.count()
    logs = query.order_by(SystemLog.timestamp.desc()).offset((page - 1) * limit).limit(limit).all()

    return {
        "items": [
            {
                "log_id": l.log_id,
                "timestamp": l.timestamp.isoformat(),
                "component": l.component,
                "level": l.level,
                "message": l.message,
                "fps": l.fps,
                "latency_ms": l.latency_ms
            }
            for l in logs
        ],
        "total": total,
        "page": page,
        "limit": limit
    }

@router.get("/settings")
def get_settings(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """
    Returns current active configuration across General, Processing, Behaviour, Risk, Evidence, Notifications.
    """
    db_settings = {s.key: s.value for s in db.query(SystemSetting).all()}

    return {
        "general": {
            "app_name": db_settings.get("app_name", settings.APP_NAME),
            "version": settings.VERSION,
            "retention_days": db_settings.get("retention_days", settings.EVIDENCE_RETENTION_DAYS),
        },
        "processing": {
            "frame_skip_min": db_settings.get("frame_skip_min", settings.FRAME_SKIP_MIN),
            "frame_skip_max": db_settings.get("frame_skip_max", settings.FRAME_SKIP_MAX),
            "max_buffer_frames": db_settings.get("max_buffer_frames", settings.MAX_BUFFER_FRAMES),
            "detection_confidence": db_settings.get("detection_confidence", settings.DETECTION_CONFIDENCE),
            "pose_confidence": db_settings.get("pose_confidence", settings.POSE_CONFIDENCE),
            "model_resolution": db_settings.get("model_resolution", settings.MODEL_RESOLUTION),
        },
        "behaviour": {
            "head_yaw_threshold": db_settings.get("head_yaw_threshold", settings.HEAD_YAW_THRESHOLD),
            "head_pitch_threshold": db_settings.get("head_pitch_threshold", settings.HEAD_PITCH_THRESHOLD),
            "min_head_turn_duration_sec": db_settings.get("min_head_turn_duration_sec", settings.MIN_HEAD_TURN_DURATION_SEC),
            "hand_drop_duration_sec": db_settings.get("hand_drop_duration_sec", settings.HAND_DROP_DURATION_SEC),
            "sliding_window_sec": db_settings.get("sliding_window_sec", settings.SLIDING_WINDOW_SEC),
            "persistence_frames": db_settings.get("persistence_frames", settings.PERSISTENCE_FRAMES),
            "alert_cooldown_sec": db_settings.get("alert_cooldown_sec", settings.ALERT_COOLDOWN_SEC),
        },
        "risk_weights": {
            "weight_head": db_settings.get("weight_head", settings.WEIGHT_HEAD_PEEK),
            "weight_hand": db_settings.get("weight_hand", settings.WEIGHT_HAND_DROP),
            "weight_reach": db_settings.get("weight_reach", settings.WEIGHT_NEIGHBOUR_REACH),
            "weight_obj": db_settings.get("weight_obj", settings.WEIGHT_PROHIBITED_OBJECT),
            "elevated_thresh": db_settings.get("elevated_thresh", settings.RISK_ELEVATED_THRESHOLD),
            "alert_thresh": db_settings.get("alert_thresh", settings.RISK_ALERT_THRESHOLD),
        },
        "evidence": {
            "clip_duration_before": settings.CLIP_DURATION_BEFORE_SEC,
            "clip_duration_after": settings.CLIP_DURATION_AFTER_SEC,
            "retention_days": settings.EVIDENCE_RETENTION_DAYS
        }
    }

@router.put("/settings")
def update_settings(data: SettingUpdateRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    for key, val in data.settings.items():
        existing = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if existing:
            existing.value = val
            existing.category = data.category
            existing.updated_by = admin.email
        else:
            new_s = SystemSetting(
                key=key,
                value=val,
                category=data.category,
                updated_by=admin.email
            )
            db.add(new_s)

    db.commit()
    record_system_log("SETTINGS", "INFO", f"Admin {admin.email} updated {data.category} settings")
    return {"message": f"{data.category} settings updated successfully"}
