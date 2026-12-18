import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database.database import Base

class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, default="INVIGILATOR")  # ADMINISTRATOR, INVIGILATOR, AUTHORIZED_STAFF
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    reviews = relationship("Event", back_populates="reviewer", foreign_keys="Event.reviewed_by")

class Exam(Base):
    __tablename__ = "exams"

    exam_id = Column(Integer, primary_key=True, index=True)
    hall = Column(String(100), nullable=False)
    exam_name = Column(String(200), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    status = Column(String(30), default="Scheduled")  # Scheduled, Ready, Monitoring, Completed, Interrupted
    assigned_invigilators = Column(JSON, default=list)  # List of user_ids
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    cameras = relationship("Camera", back_populates="exam")
    events = relationship("Event", back_populates="exam")

class Camera(Base):
    __tablename__ = "cameras"

    camera_id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.exam_id"), nullable=True)
    hall = Column(String(100), nullable=False)
    camera_name = Column(String(100), nullable=False)
    stream_url = Column(String(500), nullable=False)  # RTSP URL, device index "0", or test video file path
    roi_config = Column(JSON, default=dict)  # Polygons: {"Desk 01": [[x,y],...], "Desk 02": ...}
    connection_status = Column(String(30), default="DISCONNECTED")  # CONNECTED, DISCONNECTED, ERROR
    current_fps = Column(Float, default=0.0)
    resolution = Column(String(50), default="1280x720")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    exam = relationship("Exam", back_populates="cameras")
    events = relationship("Event", back_populates="camera")

class Event(Base):
    __tablename__ = "events"

    event_id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.exam_id"), nullable=False, index=True)
    camera_id = Column(Integer, ForeignKey("cameras.camera_id"), nullable=False, index=True)
    desk_id = Column(String(50), nullable=False, index=True)
    event_type = Column(String(50), nullable=False, index=True)  # REPEATED_PEEKING, HAND_UNDER_DESK, etc.
    risk_score = Column(Float, nullable=False)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    reviewed_status = Column(String(30), default="PENDING_REVIEW", index=True)  # PENDING_REVIEW, REVIEWED, DISMISSED
    reviewed_by = Column(Integer, ForeignKey("users.user_id"), nullable=True)
    review_notes = Column(Text, nullable=True)
    signals = Column(JSON, default=list)  # List of contributing signal strings
    snapshot_path = Column(String(500), nullable=True)
    clip_path = Column(String(500), nullable=True)

    # Relationships
    exam = relationship("Exam", back_populates="events")
    camera = relationship("Camera", back_populates="events")
    reviewer = relationship("User", back_populates="reviews", foreign_keys=[reviewed_by])
    evidence_items = relationship("Evidence", back_populates="event", cascade="all, delete-orphan")

class Evidence(Base):
    __tablename__ = "evidence"

    evidence_id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.event_id"), nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    evidence_type = Column(String(30), nullable=False)  # SNAPSHOT, VIDEO_CLIP
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    event = relationship("Event", back_populates="evidence_items")

class SystemLog(Base):
    __tablename__ = "system_logs"

    log_id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    component = Column(String(50), nullable=False)  # INGESTION, DETECTION, POSE, RISK, API, WEBSOCKET
    level = Column(String(20), nullable=False, default="INFO")  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    message = Column(Text, nullable=False)
    fps = Column(Float, nullable=True)
    latency_ms = Column(Float, nullable=True)

class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True)
    value = Column(JSON, nullable=False)
    category = Column(String(50), default="GENERAL")
    updated_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_by = Column(String(100), default="SYSTEM")
