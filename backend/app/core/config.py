import os
from pathlib import Path
from typing import List, Dict, Any
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent.parent
EVIDENCE_DIR = BASE_DIR / "evidence"
MODELS_DIR = BASE_DIR / "models"
UPLOADS_DIR = BASE_DIR / "uploads"

# Ensure directories exist
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

class Settings(BaseModel):
    APP_NAME: str = "IVA-Guard"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "iva-guard-super-secure-production-secret-key-2026")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12  # 12 hours
    
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'ivaguard.db'}")
    
    # Evidence & Paths
    EVIDENCE_PATH: Path = EVIDENCE_DIR
    MODELS_PATH: Path = MODELS_DIR
    UPLOADS_PATH: Path = UPLOADS_DIR
    
    # Video Ingestion & Processing Defaults
    MAX_BUFFER_FRAMES: int = 60  # ~3 seconds of buffer at 20 fps (RAM-conservative)
    MOTION_THRESHOLD: float = 0.02
    FRAME_SKIP_MIN: int = 1
    FRAME_SKIP_MAX: int = 6
    
    # AI Detection & Pose Settings
    DETECTION_CONFIDENCE: float = 0.35
    POSE_CONFIDENCE: float = 0.30
    MODEL_RESOLUTION: int = 640
    
    # Behaviour Analysis Config
    HEAD_YAW_THRESHOLD: float = 20.0  # degrees normalized (calibrated for real exam peeking)
    HEAD_PITCH_THRESHOLD: float = 18.0
    MIN_HEAD_TURN_DURATION_SEC: float = 0.6
    HAND_DROP_DURATION_SEC: float = 1.0
    SLIDING_WINDOW_SEC: float = 15.0
    PERSISTENCE_FRAMES: int = 2
    ALERT_COOLDOWN_SEC: float = 8.0
    
    # Risk Scoring Weights (R_d = w_h*P_d + w_m*H_d + w_r*A_d + w_o*O_d)
    WEIGHT_HEAD_PEEK: float = 0.35
    WEIGHT_HAND_DROP: float = 0.25
    WEIGHT_NEIGHBOUR_REACH: float = 0.40
    WEIGHT_PROHIBITED_OBJECT: float = 0.60
    
    # Risk Thresholds
    RISK_ELEVATED_THRESHOLD: float = 0.45
    RISK_ALERT_THRESHOLD: float = 0.70

    # Evidence retention policy in days
    EVIDENCE_RETENTION_DAYS: int = 30
    
    # Video clip capture duration (seconds before and after event)
    CLIP_DURATION_BEFORE_SEC: float = 2.0
    CLIP_DURATION_AFTER_SEC: float = 2.0

settings = Settings()
