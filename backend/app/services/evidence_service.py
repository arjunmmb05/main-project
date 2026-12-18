import os
import cv2
import uuid
import datetime
from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database.models import Evidence, Event
from app.utils.logger import get_logger, record_system_log

logger = get_logger("EvidenceService")

class EvidenceService:
    @staticmethod
    def save_snapshot(frame: np.ndarray, event_id: int, desk_id: str) -> str:
        """
        Saves a JPEG snapshot for an event and returns the relative file path.
        """
        timestamp_str = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"event_{event_id}_desk_{desk_id}_{timestamp_str}_{uuid.uuid4().hex[:6]}.jpg"
        full_path = settings.EVIDENCE_PATH / filename

        # Annotate header stamp onto snapshot for institutional audit
        annotated = frame.copy()
        h, w = annotated.shape[:2]
        banner_text = f"IVA-GUARD AUDIT EVIDENCE | Event #{event_id} | Desk: {desk_id} | UTC: {timestamp_str}"
        cv2.rectangle(annotated, (0, 0), (w, 28), (32, 42, 50), -1)
        cv2.putText(annotated, banner_text, (10, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

        cv2.imwrite(str(full_path), annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        logger.info(f"Saved event snapshot to {full_path}")
        return filename

    @staticmethod
    def create_video_clip(frames: List[np.ndarray], event_id: int, desk_id: str, fps: float = 15.0) -> Optional[str]:
        """
        Encodes buffered frames surrounding an event into an MP4 clip.
        Returns the relative file path.
        """
        if not frames:
            return None

        timestamp_str = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"clip_{event_id}_desk_{desk_id}_{timestamp_str}_{uuid.uuid4().hex[:6]}.mp4"
        full_path = settings.EVIDENCE_PATH / filename

        h, w = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        writer = cv2.VideoWriter(str(full_path), fourcc, max(1.0, fps), (w, h))

        for f in frames:
            writer.write(f)
        writer.release()

        logger.info(f"Saved evidence video clip ({len(frames)} frames) to {full_path}")
        return filename

    @staticmethod
    def capture_evidence(
        db: Session,
        event: Event,
        current_frame: np.ndarray,
        buffered_frames: List[np.ndarray],
        fps: float = 15.0
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Captures both snapshot and clip, and inserts records into Evidence table.
        """
        snap_file = EvidenceService.save_snapshot(current_frame, event.event_id, event.desk_id)
        clip_file = EvidenceService.create_video_clip(buffered_frames, event.event_id, event.desk_id, fps)

        # Create Evidence DB records
        snap_record = Evidence(
            event_id=event.event_id,
            file_path=snap_file,
            evidence_type="SNAPSHOT",
            created_at=datetime.datetime.utcnow()
        )
        db.add(snap_record)

        if clip_file:
            clip_record = Evidence(
                event_id=event.event_id,
                file_path=clip_file,
                evidence_type="VIDEO_CLIP",
                created_at=datetime.datetime.utcnow()
            )
            db.add(clip_record)

        event.snapshot_path = snap_file
        event.clip_path = clip_file
        db.commit()

        return snap_file, clip_file

    @staticmethod
    def cleanup_expired_evidence(db: Session, retention_days: int = 30) -> int:
        """
        Deletes physical evidence files older than retention policy.
        Preserves Event metadata and audit log according to requirements!
        """
        cutoff_date = datetime.datetime.utcnow() - datetime.timedelta(days=retention_days)
        expired = db.query(Evidence).filter(Evidence.created_at < cutoff_date).all()
        deleted_count = 0

        for item in expired:
            try:
                p = settings.EVIDENCE_PATH / item.file_path
                if p.exists():
                    p.unlink()
                db.delete(item)
                deleted_count += 1
            except Exception as e:
                logger.error(f"Failed to delete expired evidence file {item.file_path}: {e}")

        db.commit()
        record_system_log("EVIDENCE", "INFO", f"Retention policy cleaned up {deleted_count} expired files")
        return deleted_count
