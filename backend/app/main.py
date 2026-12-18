import asyncio
import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.security import get_password_hash
from app.database.database import Base, engine, SessionLocal
from app.database.models import User, Exam, Camera, Event, SystemSetting
from app.services.camera_service import camera_service
from app.websocket.manager import ws_manager
from app.utils.logger import get_logger, record_system_log

# Import API Routers
from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.exams import router as exams_router
from app.api.cameras import router as cameras_router
from app.api.roi import router as roi_router
from app.api.monitoring import router as monitoring_router
from app.api.events import router as events_router
from app.api.evidence import router as evidence_router
from app.api.reports import router as reports_router
from app.api.system import router as system_router
from app.api.vision import router as vision_router

logger = get_logger("Main")

def seed_database():
    """
    Seeds initial administrator, invigilator, authorized staff, default exam,
    and demo camera with realistic desk ROIs.
    """
    db = SessionLocal()
    try:
        # Create Tables
        Base.metadata.create_all(bind=engine)

        # 1. Seed Users
        if db.query(User).count() == 0:
            admin_user = User(
                name="Chief Administrator",
                email="admin@ivaguard.ac.in",
                password_hash=get_password_hash("Admin@IVA2026"),
                role="ADMINISTRATOR",
                is_active=True
            )
            invigilator_user = User(
                name="Prof. Sarah Jenkins",
                email="invigilator@ivaguard.ac.in",
                password_hash=get_password_hash("Invig@IVA2026"),
                role="INVIGILATOR",
                is_active=True
            )
            staff_user = User(
                name="Auditor Michael Scott",
                email="staff@ivaguard.ac.in",
                password_hash=get_password_hash("Staff@IVA2026"),
                role="AUTHORIZED_STAFF",
                is_active=True
            )
            db.add_all([admin_user, invigilator_user, staff_user])
            db.commit()
            logger.info("Database seeded with default role accounts.")

        # 2. Seed Default Exam
        if db.query(Exam).count() == 0:
            invig = db.query(User).filter(User.role == "INVIGILATOR").first()
            now = datetime.datetime.utcnow()
            exam = Exam(
                hall="Examination Hall A-101",
                exam_name="End-Semester Examination: Advanced Computer Networks (CS-401)",
                start_time=now.replace(hour=9, minute=0, second=0),
                end_time=now.replace(hour=12, minute=0, second=0),
                status="Monitoring",
                assigned_invigilators=[invig.user_id] if invig else []
            )
            db.add(exam)
            db.commit()
            db.refresh(exam)

            # 3. Seed Default Camera with Normalized Desk ROIs
            demo_vid_path = str(settings.MODELS_PATH / "demo_exam.mp4")
            stream_source = demo_vid_path if (settings.MODELS_PATH / "demo_exam.mp4").exists() else "0"

            cam1 = Camera(
                exam_id=exam.exam_id,
                hall="Examination Hall A-101",
                camera_name="Hall A-101 North Cam",
                stream_url=stream_source,
                roi_config={
                    "Desk 01": [[0.08, 0.20], [0.32, 0.20], [0.32, 0.52], [0.08, 0.52]],
                    "Desk 02": [[0.38, 0.20], [0.62, 0.20], [0.62, 0.52], [0.38, 0.52]],
                    "Desk 03": [[0.68, 0.20], [0.92, 0.20], [0.92, 0.52], [0.68, 0.52]],
                    "Desk 04": [[0.08, 0.58], [0.32, 0.58], [0.32, 0.90], [0.08, 0.90]],
                    "Desk 05": [[0.38, 0.58], [0.62, 0.58], [0.62, 0.90], [0.38, 0.90]],
                    "Desk 06": [[0.68, 0.58], [0.92, 0.58], [0.92, 0.90], [0.68, 0.90]]
                },
                connection_status="CONNECTED",
                current_fps=24.5,
                resolution="1280x720"
            )
            db.add(cam1)
            db.commit()
            logger.info("Database seeded with default exam and camera ROIs.")

        record_system_log("SYSTEM", "INFO", "IVA-Guard application started successfully")
    except Exception as e:
        logger.error(f"Error during database initialization: {e}")
    finally:
        db.close()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Initializing IVA-Guard Backend System...")
    seed_database()
    loop = asyncio.get_running_loop()
    ws_manager.set_loop(loop)

    # Initialize monitoring for active exams
    db = SessionLocal()
    try:
        active_exams = db.query(Exam).filter(Exam.status.in_(["Monitoring", "Ready"])).all()
        for e in active_exams:
            logger.info(f"Auto-resuming monitoring for active exam #{e.exam_id} ({e.exam_name})")
            camera_service.start_exam_monitoring(db, e.exam_id)
    except Exception as err:
        logger.error(f"Error auto-starting active exams: {err}")
    finally:
        db.close()

    yield
    # Shutdown
    logger.info("Shutting down IVA-Guard...")
    for cam_id in list(camera_service.camera_workers.keys()):
        try:
            camera_service.stop_worker(cam_id)
        except Exception as stop_err:
            logger.error(f"Error stopping camera worker {cam_id}: {stop_err}")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="Edge-Optimized Intelligent Video Analytics System for Real-Time Examination Fraud Detection",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register REST Routers
app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(exams_router, prefix="/api")
app.include_router(cameras_router, prefix="/api")
app.include_router(roi_router, prefix="/api")
app.include_router(monitoring_router, prefix="/api")
app.include_router(events_router, prefix="/api")
app.include_router(evidence_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(system_router, prefix="/api")
app.include_router(vision_router, prefix="/api")

# WebSocket Endpoints
@app.websocket("/ws/monitoring")
async def websocket_monitoring_endpoint(websocket: WebSocket):
    await ws_manager.connect_monitoring(websocket)
    try:
        while True:
            # Keep socket open and receive any ping/pong
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_monitoring(websocket)
    except Exception:
        ws_manager.disconnect_monitoring(websocket)

@app.websocket("/ws/alerts")
async def websocket_alerts_endpoint(websocket: WebSocket):
    await ws_manager.connect_alerts(websocket)
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_alerts(websocket)
    except Exception:
        ws_manager.disconnect_alerts(websocket)

@app.get("/")
def root():
    return {
        "system": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "OPERATIONAL",
        "timestamp": datetime.datetime.utcnow().isoformat()
    }
