import re
import time
import cv2
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Response, Query, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import require_admin, require_staff_or_above
from app.database.database import get_db
from app.database.models import Camera, Exam
from app.services.camera_service import camera_service, open_source_capture
from app.utils.logger import record_system_log

router = APIRouter(prefix="/cameras", tags=["Camera Management"])

DEFAULT_DESK_ROIS = {
    "Desk 01": [[0.08, 0.20], [0.32, 0.20], [0.32, 0.52], [0.08, 0.52]],
    "Desk 02": [[0.38, 0.20], [0.62, 0.20], [0.62, 0.52], [0.38, 0.52]],
    "Desk 03": [[0.68, 0.20], [0.92, 0.20], [0.92, 0.52], [0.68, 0.52]],
    "Desk 04": [[0.08, 0.58], [0.32, 0.58], [0.32, 0.90], [0.08, 0.90]],
    "Desk 05": [[0.38, 0.58], [0.62, 0.58], [0.62, 0.90], [0.38, 0.90]],
    "Desk 06": [[0.68, 0.58], [0.92, 0.58], [0.92, 0.90], [0.68, 0.90]],
}

class SwitchSourceRequest(BaseModel):
    source_type: str  # 'webcam', 'demo', or 'custom'
    stream_url: Optional[str] = None

class CameraCreate(BaseModel):
    camera_name: str
    hall: str
    stream_url: str
    exam_id: Optional[int] = None

class CameraUpdate(BaseModel):
    camera_name: Optional[str] = None
    hall: Optional[str] = None
    stream_url: Optional[str] = None
    exam_id: Optional[int] = None

class CameraOut(BaseModel):
    camera_id: int
    exam_id: Optional[int]
    hall: str
    camera_name: str
    stream_url_masked: str
    connection_status: str
    current_fps: float
    resolution: str
    roi_configured: bool
    desk_count: int

def mask_stream_url(url: str) -> str:
    """Mask credentials in RTSP urls like rtsp://user:pass@ip:port/stream to protect security."""
    if "@" in url:
        return re.sub(r"://([^:]+):([^@]+)@", r"://\1:***@", url)
    return url

@router.get("", response_model=List[CameraOut])
def list_cameras(user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    cams = db.query(Camera).all()
    results = []
    for c in cams:
        worker = camera_service.camera_workers.get(c.camera_id)
        fps = worker.current_fps if worker else c.current_fps
        status_str = worker.connection_status if worker else c.connection_status
        res_str = worker.resolution if worker else c.resolution
        desk_count = len(c.roi_config or {})

        results.append(
            CameraOut(
                camera_id=c.camera_id,
                exam_id=c.exam_id,
                hall=c.hall,
                camera_name=c.camera_name,
                stream_url_masked=mask_stream_url(c.stream_url),
                connection_status=status_str,
                current_fps=fps,
                resolution=res_str,
                roi_configured=desk_count > 0,
                desk_count=desk_count
            )
        )
    return results

@router.get("/{camera_id}", response_model=CameraOut)
def get_camera(camera_id: int, user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    c = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Camera not found")

    worker = camera_service.camera_workers.get(c.camera_id)
    fps = worker.current_fps if worker else c.current_fps
    status_str = worker.connection_status if worker else c.connection_status
    res_str = worker.resolution if worker else c.resolution
    desk_count = len(c.roi_config or {})

    return CameraOut(
        camera_id=c.camera_id,
        exam_id=c.exam_id,
        hall=c.hall,
        camera_name=c.camera_name,
        stream_url_masked=mask_stream_url(c.stream_url),
        connection_status=status_str,
        current_fps=fps,
        resolution=res_str,
        roi_configured=desk_count > 0,
        desk_count=desk_count
    )

@router.post("", response_model=CameraOut, status_code=status.HTTP_201_CREATED)
def create_camera(data: CameraCreate, admin=Depends(require_admin), db: Session = Depends(get_db)):
    cam = Camera(
        camera_name=data.camera_name,
        hall=data.hall,
        stream_url=data.stream_url,
        exam_id=data.exam_id,
        roi_config={},
        connection_status="DISCONNECTED",
        current_fps=0.0,
        resolution="1280x720"
    )
    db.add(cam)
    db.commit()
    db.refresh(cam)
    record_system_log("CAMERAS", "INFO", f"Registered camera #{cam.camera_id}: {cam.camera_name}")

    return CameraOut(
        camera_id=cam.camera_id,
        exam_id=cam.exam_id,
        hall=cam.hall,
        camera_name=cam.camera_name,
        stream_url_masked=mask_stream_url(cam.stream_url),
        connection_status=cam.connection_status,
        current_fps=0.0,
        resolution=cam.resolution,
        roi_configured=False,
        desk_count=0
    )

@router.put("/{camera_id}", response_model=CameraOut)
def update_camera(camera_id: int, data: CameraUpdate, admin=Depends(require_admin), db: Session = Depends(get_db)):
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    if data.camera_name is not None:
        cam.camera_name = data.camera_name
    if data.hall is not None:
        cam.hall = data.hall
    if data.stream_url is not None:
        cam.stream_url = data.stream_url
        camera_service.stop_worker(camera_id)  # Restart worker with new stream URL
    if data.exam_id is not None:
        cam.exam_id = data.exam_id

    db.commit()
    db.refresh(cam)
    record_system_log("CAMERAS", "INFO", f"Updated camera #{cam.camera_id}")

    return CameraOut(
        camera_id=cam.camera_id,
        exam_id=cam.exam_id,
        hall=cam.hall,
        camera_name=cam.camera_name,
        stream_url_masked=mask_stream_url(cam.stream_url),
        connection_status=cam.connection_status,
        current_fps=cam.current_fps,
        resolution=cam.resolution,
        roi_configured=len(cam.roi_config or {}) > 0,
        desk_count=len(cam.roi_config or {})
    )

@router.delete("/{camera_id}")
def delete_camera(camera_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    camera_service.stop_worker(camera_id)
    db.delete(cam)
    db.commit()
    record_system_log("CAMERAS", "WARNING", f"Deleted camera #{camera_id}")
    return {"message": "Camera removed successfully"}

@router.post("/{camera_id}/test")
def test_camera(camera_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    success, resolution, msg = camera_service.test_connection(cam.stream_url)
    cam.connection_status = "CONNECTED" if success else "ERROR"
    if success:
        cam.resolution = resolution
    db.commit()

    return {
        "success": success,
        "resolution": resolution,
        "message": msg,
        "connection_status": cam.connection_status
    }

@router.get("/{camera_id}/snapshot")
def get_camera_snapshot(camera_id: int, user=Depends(require_staff_or_above), db: Session = Depends(get_db)):
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    jpeg_bytes = camera_service.get_still_snapshot(cam)
    if not jpeg_bytes:
        raise HTTPException(status_code=503, detail="Unable to acquire frame from camera source")

    return Response(content=jpeg_bytes, media_type="image/jpeg")

@router.get("/{camera_id}/live-stream")
def live_stream(
    camera_id: int,
    overlays: bool = Query(True),
    user=Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    """
    Live video streaming endpoint returning MJPEG.
    Used by the live monitoring video player in frontend.
    """
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    # Ensure worker is running
    camera_service.get_or_create_worker(cam)

    return StreamingResponse(
        camera_service.generate_mjpeg_stream(camera_id, show_overlays=overlays),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@router.get("/devices/probe")
def probe_devices(user=Depends(require_staff_or_above)):
    """
    Tests whether local webcams or video inputs are currently available.
    """
    devices = []
    for idx in [0, 1]:
        cap = open_source_capture(str(idx))
        opened = cap is not None and cap.isOpened()
        can_read = False
        res = "0x0"
        if opened:
            ret, frame = cap.read()
            if ret and frame is not None:
                can_read = True
                h, w = frame.shape[:2]
                res = f"{w}x{h}"
            cap.release()

        devices.append({
            "index": str(idx),
            "label": f"Local Device Webcam (Index {idx})",
            "available": opened and can_read,
            "resolution": res,
            "message": "Ready" if (opened and can_read) else "In use by another application or not connected"
        })
    return {"devices": devices}

@router.post("/upload", response_model=CameraOut, status_code=status.HTTP_201_CREATED)
async def upload_examination_video(
    file: UploadFile = File(...),
    camera_name: Optional[str] = Form(None),
    hall: Optional[str] = Form("Examination Hall A-101"),
    exam_id: Optional[int] = Form(None),
    user=Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    """
    Uploads a pre-recorded examination video (.mp4, .avi, .mov, .mkv) and registers it
    as an active camera stream with standard 6-desk normalized ROIs ready for monitoring.
    """
    if not file.filename.lower().endswith(('.mp4', '.avi', '.mov', '.mkv', '.webm')):
        raise HTTPException(status_code=400, detail="Only video files (.mp4, .avi, .mov, .mkv, .webm) are supported.")

    timestamp = int(time.time())
    safe_basename = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', file.filename)
    safe_filename = f"exam_{timestamp}_{safe_basename}"
    save_path = settings.UPLOADS_PATH / safe_filename

    contents = await file.read()
    with open(save_path, "wb") as f:
        f.write(contents)

    # Probe resolution & FPS of uploaded video
    res_str = "1280x720"
    fps_val = 25.0
    cap = cv2.VideoCapture(str(save_path))
    if cap.isOpened():
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if w > 0 and h > 0:
            res_str = f"{w}x{h}"
        detected_fps = cap.get(cv2.CAP_PROP_FPS)
        if detected_fps and detected_fps > 0:
            fps_val = round(detected_fps, 1)
        cap.release()

    # Determine assigned exam: if None, associate with first active or any exam
    assigned_exam_id = exam_id
    if assigned_exam_id is None:
        first_exam = db.query(Exam).order_by(Exam.exam_id.asc()).first()
        if first_exam:
            assigned_exam_id = first_exam.exam_id

    display_name = camera_name.strip() if camera_name and camera_name.strip() else f"Uploaded: {file.filename}"

    cam = Camera(
        camera_name=display_name,
        hall=hall or "Examination Hall A-101",
        stream_url=str(save_path),
        exam_id=assigned_exam_id,
        roi_config=DEFAULT_DESK_ROIS,
        connection_status="CONNECTED",
        current_fps=fps_val,
        resolution=res_str
    )
    db.add(cam)
    db.commit()
    db.refresh(cam)

    # Initialize worker immediately so live-stream and snapshots are instantly ready
    worker = camera_service.get_or_create_worker(cam)

    # If exam is currently in 'Monitoring' state, spin up inference worker as well
    if assigned_exam_id:
        exam = db.query(Exam).filter(Exam.exam_id == assigned_exam_id).first()
        if exam and exam.status == "Monitoring":
            from app.workers.inference_worker import InferenceWorker
            if cam.camera_id not in camera_service.inference_workers:
                inf_worker = InferenceWorker(worker, assigned_exam_id)
                inf_worker.start()
                camera_service.inference_workers[cam.camera_id] = inf_worker

    record_system_log("CAMERAS", "INFO", f"Registered uploaded video camera #{cam.camera_id}: {cam.camera_name}")

    return CameraOut(
        camera_id=cam.camera_id,
        exam_id=cam.exam_id,
        hall=cam.hall,
        camera_name=cam.camera_name,
        stream_url_masked=mask_stream_url(cam.stream_url),
        connection_status=cam.connection_status,
        current_fps=fps_val,
        resolution=cam.resolution,
        roi_configured=True,
        desk_count=len(DEFAULT_DESK_ROIS)
    )

@router.put("/{camera_id}/switch-source", response_model=CameraOut)
def switch_camera_source(
    camera_id: int,
    payload: SwitchSourceRequest,
    user=Depends(require_staff_or_above),
    db: Session = Depends(get_db)
):
    cam = db.query(Camera).filter(Camera.camera_id == camera_id).first()
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    new_url = payload.stream_url
    if payload.source_type == "webcam":
        new_url = "0"
    elif payload.source_type == "demo":
        new_url = str(settings.MODELS_PATH / "demo_exam.mp4")

    if not new_url:
        raise HTTPException(status_code=400, detail="stream_url is required")

    cam.stream_url = new_url
    # Stop existing worker so it will be restarted cleanly with the new stream
    camera_service.stop_worker(camera_id)

    # Auto-populate default ROIs if empty
    if not cam.roi_config or len(cam.roi_config) == 0:
        cam.roi_config = DEFAULT_DESK_ROIS

    db.commit()
    db.refresh(cam)

    # Restart worker
    worker = camera_service.get_or_create_worker(cam)
    if cam.exam_id:
        exam = db.query(Exam).filter(Exam.exam_id == cam.exam_id).first()
        if exam and exam.status == "Monitoring":
            from app.workers.inference_worker import InferenceWorker
            if cam.camera_id not in camera_service.inference_workers:
                inf_worker = InferenceWorker(worker, cam.exam_id)
                inf_worker.start()
                camera_service.inference_workers[cam.camera_id] = inf_worker

    return CameraOut(
        camera_id=cam.camera_id,
        exam_id=cam.exam_id,
        hall=cam.hall,
        camera_name=cam.camera_name,
        stream_url_masked=mask_stream_url(cam.stream_url),
        connection_status=cam.connection_status,
        current_fps=cam.current_fps,
        resolution=cam.resolution,
        roi_configured=len(cam.roi_config or {}) > 0,
        desk_count=len(cam.roi_config or {})
    )
