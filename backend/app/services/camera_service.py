import cv2
import time
from pathlib import Path
from typing import Dict, Optional, Tuple, Generator
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database.models import Camera, Exam
from app.workers.camera_worker import CameraWorker
from app.workers.inference_worker import InferenceWorker
from app.utils.logger import get_logger, record_system_log

logger = get_logger("CameraService")

def open_source_capture(stream_url: str) -> Optional[cv2.VideoCapture]:
    """Helper to open VideoCapture for webcam indices, RTSP URLs, or local video files."""
    cleaned = str(stream_url).strip()
    if cleaned.isdigit():
        source = int(cleaned)
        cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        if not cap or not cap.isOpened():
            cap = cv2.VideoCapture(source)
        return cap

    target = cleaned
    p = Path(cleaned)
    if not p.is_absolute() and not cleaned.startswith(("rtsp://", "http://", "https://")):
        candidate = settings.MODELS_PATH.parent / cleaned
        if candidate.exists():
            target = str(candidate)
        elif (settings.MODELS_PATH / cleaned).exists():
            target = str(settings.MODELS_PATH / cleaned)
        elif (settings.UPLOADS_PATH / cleaned).exists():
            target = str(settings.UPLOADS_PATH / cleaned)

    return cv2.VideoCapture(target)

class CameraManagerService:
    def __init__(self):
        self.camera_workers: Dict[int, CameraWorker] = {}
        self.inference_workers: Dict[int, InferenceWorker] = {}

    def test_connection(self, stream_url: str) -> Tuple[bool, str, str]:
        """
        Tests if a camera or video stream can be opened without keeping worker alive.
        Returns (success: bool, resolution: str, message: str)
        """
        try:
            cap = open_source_capture(stream_url)
            if cap is None or not cap.isOpened():
                cleaned = str(stream_url).strip()
                if cleaned.isdigit():
                    return False, "0x0", f"Could not acquire hardware webcam (index {cleaned}). Make sure camera is connected and not in use by another app."
                return False, "0x0", f"Could not open stream: {stream_url}"

            ret, frame = cap.read()
            if not ret or frame is None:
                cap.release()
                return False, "0x0", "Stream opened but failed to retrieve frame. Camera may be busy."

            h, w = frame.shape[:2]
            cap.release()
            return True, f"{w}x{h}", "Connection successful"
        except Exception as e:
            return False, "0x0", str(e)

    def get_or_create_worker(self, camera: Camera) -> CameraWorker:
        if camera.camera_id not in self.camera_workers:
            worker = CameraWorker(
                camera_id=camera.camera_id,
                stream_url=camera.stream_url,
                roi_config=camera.roi_config or {}
            )
            worker.start()
            self.camera_workers[camera.camera_id] = worker
        return self.camera_workers[camera.camera_id]

    def stop_worker(self, camera_id: int):
        if camera_id in self.inference_workers:
            try:
                self.inference_workers[camera_id].stop()
            except Exception:
                pass
            del self.inference_workers[camera_id]
        if camera_id in self.camera_workers:
            try:
                self.camera_workers[camera_id].stop()
            except Exception:
                pass
            del self.camera_workers[camera_id]

    def get_still_snapshot(self, camera: Camera) -> Optional[bytes]:
        """
        Returns JPEG bytes for still frame snapshot (used by Desk ROI configuration).
        """
        worker = self.get_or_create_worker(camera)
        # Give worker a brief moment if just started
        for _ in range(10):
            frame = worker.get_latest_frame()
            if frame is not None:
                ret, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                if ret:
                    return buf.tobytes()
            time.sleep(0.1)

        # Fallback to direct read if buffer not populated
        cap = open_source_capture(camera.stream_url)
        if cap and cap.isOpened():
            ret, frame = cap.read()
            cap.release()
            if ret and frame is not None:
                ret, buf = cv2.imencode(".jpg", frame)
                if ret:
                    return buf.tobytes()
        return None

    def start_exam_monitoring(self, db: Session, exam_id: int) -> bool:
        exam = db.query(Exam).filter(Exam.exam_id == exam_id).first()
        if not exam:
            return False

        cameras = db.query(Camera).filter(Camera.exam_id == exam_id).all()
        for cam in cameras:
            cam_worker = self.get_or_create_worker(cam)
            if cam.camera_id not in self.inference_workers:
                inf_worker = InferenceWorker(cam_worker, exam_id)
                inf_worker.start()
                self.inference_workers[cam.camera_id] = inf_worker

        exam.status = "Monitoring"
        db.commit()
        record_system_log("MONITORING", "INFO", f"Monitoring started for exam #{exam_id} ({exam.exam_name})")
        return True

    def stop_exam_monitoring(self, db: Session, exam_id: int) -> bool:
        exam = db.query(Exam).filter(Exam.exam_id == exam_id).first()
        if not exam:
            return False

        cameras = db.query(Camera).filter(Camera.exam_id == exam_id).all()
        for cam in cameras:
            if cam.camera_id in self.inference_workers:
                self.inference_workers[cam.camera_id].stop()
                del self.inference_workers[cam.camera_id]

        exam.status = "Completed"
        db.commit()
        record_system_log("MONITORING", "INFO", f"Monitoring stopped for exam #{exam_id}")
        return True

    def generate_mjpeg_stream(self, camera_id: int, show_overlays: bool = True) -> Generator[bytes, None, None]:
        """
        Generates multipart MJPEG stream for real-time video display in frontend.
        """
        worker = self.camera_workers.get(camera_id)
        inf_worker = self.inference_workers.get(camera_id)

        while True:
            if not worker:
                time.sleep(0.5)
                continue

            detections = inf_worker.latest_detections if inf_worker else None
            desk_states = inf_worker.desk_states if inf_worker else None

            if show_overlays:
                frame_to_stream = worker.get_annotated_frame(detections=detections, active_alerts=desk_states)
            else:
                frame_to_stream = worker.get_latest_frame()

            if frame_to_stream is None:
                time.sleep(0.04)
                continue

            ret, jpeg = cv2.imencode(".jpg", frame_to_stream, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if not ret:
                time.sleep(0.04)
                continue

            yield (b"--frame\r\n"
                   b"Content-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n")
            time.sleep(0.04) # ~25 fps

camera_service = CameraManagerService()
