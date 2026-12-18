import logging
import sys
from datetime import datetime
from typing import Optional
from app.database.database import SessionLocal
from app.database.models import SystemLog

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

def get_logger(name: str):
    return logging.getLogger(name)

logger = get_logger("IVA-Guard")

def record_system_log(
    component: str,
    level: str,
    message: str,
    fps: Optional[float] = None,
    latency_ms: Optional[float] = None
):
    try:
        db = SessionLocal()
        log_entry = SystemLog(
            timestamp=datetime.utcnow(),
            component=component,
            level=level.upper(),
            message=message,
            fps=fps,
            latency_ms=latency_ms
        )
        db.add(log_entry)
        db.commit()
        db.close()
    except Exception as e:
        logger.error(f"Failed to record system log to DB: {e}")
