import cv2
import time
import threading
from pathlib import Path
from typing import Optional, Dict, Any, List
import numpy as np
from app.core.config import settings
from app.vision.frame_buffer import CircularFrameBuffer
from app.vision.roi_processor import ROIProcessor
from app.utils.logger import get_logger, record_system_log

logger = get_logger("CameraWorker")

class CameraWorker:
    """
    Dedicated worker thread per camera.
    Manages OpenCV VideoCapture, circular RAM buffer, FPS calculation,
    and automatic reconnection.
    """
    def __init__(self, camera_id: int, stream_url: str, roi_config: Optional[dict] = None, max_buffer: int = 150):
        self.camera_id = camera_id
        self.stream_url = stream_url
        self.roi_processor = ROIProcessor(roi_config)
        self.frame_buffer = CircularFrameBuffer(max_size=max_buffer)

        self._running = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._cap: Optional[cv2.VideoCapture] = None
        self._reconnect_failures = 0

        self.connection_status = "DISCONNECTED"  # CONNECTED, DISCONNECTED, ERROR
        self.current_fps = 0.0
        self.resolution = "Unknown"
        self.frame_count = 0
        self.last_frame_time = 0.0
        self.last_error = ""

    def update_roi_config(self, roi_config: dict):
        self.roi_processor.update_config(roi_config)

    def start(self):
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._capture_loop, daemon=True, name=f"CamWorker-{self.camera_id}")
        self._thread.start()
        logger.info(f"CameraWorker {self.camera_id} started for {self.stream_url}")

    def stop(self):
        self._running = False
        self._stop_event.set()
        self._release_capture()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.5)
        self.connection_status = "DISCONNECTED"
        logger.info(f"CameraWorker {self.camera_id} stopped")

    def _release_capture(self):
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def _open_stream(self) -> bool:
        self._release_capture()
        if not self._running:
            return False
        try:
            cleaned = str(self.stream_url).strip()
            # Handle webcam index (e.g. "0", "1")
            if cleaned.isdigit():
                source = int(cleaned)
                if source > 4:
                    self.last_error = f"Webcam index {source} out of physical range (0-4)"
                    self.connection_status = "ERROR"
                    return False

                # Try DirectShow first on Windows, fallback to default (MSMF)
                self._cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
                if not self._cap or not self._cap.isOpened():
                    self._cap = cv2.VideoCapture(source)
            else:
                target = cleaned
                # Resolve relative local file paths if necessary
                p = Path(cleaned)
                if not p.is_absolute() and not cleaned.startswith(("rtsp://", "http://", "https://")):
                    candidate = settings.MODELS_PATH.parent / cleaned
                    if candidate.exists():
                        target = str(candidate)
                    elif (settings.MODELS_PATH / cleaned).exists():
                        target = str(settings.MODELS_PATH / cleaned)
                    elif (settings.UPLOADS_PATH / cleaned).exists():
                        target = str(settings.UPLOADS_PATH / cleaned)
                self._cap = cv2.VideoCapture(target)

            if self._cap and self._cap.isOpened():
                w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                self.resolution = f"{w}x{h}" if w > 0 and h > 0 else "1280x720"
                self.connection_status = "CONNECTED"
                self._reconnect_failures = 0
                record_system_log("INGESTION", "INFO", f"Camera {self.camera_id} connected ({self.resolution})")
                return True
        except Exception as e:
            self.last_error = str(e)
            logger.error(f"Failed to open camera stream {self.camera_id}: {e}")

        self._reconnect_failures += 1
        self.connection_status = "ERROR"
        return False

    def _capture_loop(self):
        fps_start_time = time.time()
        fps_counter = 0

        while self._running:
            if self._cap is None or not self._cap.isOpened():
                if self._reconnect_failures > 5:
                    backoff = min(20.0, 5.0 * (self._reconnect_failures - 4))
                else:
                    backoff = 3.0

                if self._reconnect_failures <= 3 or self._reconnect_failures % 5 == 0:
                    logger.info(f"Attempting to connect/reconnect camera {self.camera_id} (attempt {self._reconnect_failures + 1})...")

                if not self._open_stream():
                    self._stop_event.wait(backoff)
                    continue

            if not self._running:
                break

            ret, frame = self._cap.read()
            now = time.time()

            if not ret or frame is None:
                cleaned = str(self.stream_url).strip()
                # If pre-recorded video ended, rewind or mark disconnected
                if not cleaned.startswith(("rtsp://", "http://", "https://")) and not cleaned.isdigit():
                    self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    self._stop_event.wait(0.05)
                    continue

                self.connection_status = "DISCONNECTED"
                self._release_capture()
                self._stop_event.wait(2.0)
                continue

            self.connection_status = "CONNECTED"
            self.frame_count += 1
            fps_counter += 1
            self.last_frame_time = now

            # Push directly to volatile RAM circular buffer
            self.frame_buffer.push(frame, now)

            # Calculate FPS every 1 second
            elapsed = now - fps_start_time
            if elapsed >= 1.0:
                self.current_fps = round(fps_counter / elapsed, 1)
                fps_counter = 0
                fps_start_time = now

            # Throttle read slightly if from file to simulate natural fps (~25-30 fps)
            cleaned = str(self.stream_url).strip()
            if not cleaned.startswith(("rtsp://", "http://", "https://")) and not cleaned.isdigit():
                self._stop_event.wait(0.033)

        self._release_capture()

        self._release_capture()

    def get_latest_frame(self) -> Optional[np.ndarray]:
        res = self.frame_buffer.get_latest()
        if res is not None:
            return res[1]
        return None

    def get_annotated_frame(self, detections: Optional[List[dict]] = None, active_alerts: Optional[Dict[str, str]] = None) -> Optional[np.ndarray]:
        """
        Renders desk ROI polygons, labels, bounding boxes, and risk colors on frame for live monitoring.
        """
        raw = self.get_latest_frame()
        if raw is None:
            return None

        display_frame = raw.copy()
        h, w = display_frame.shape[:2]

        # Draw Desk ROIs
        polys = self.roi_processor.get_desk_polygons(w, h)
        for desk_id, poly in polys.items():
            state = active_alerts.get(desk_id, "NORMAL") if active_alerts else "NORMAL"
            color = (106, 131, 67) # muted green BGR
            if state == "ALERT":
                color = (77, 77, 182) # muted red BGR
            elif state == "ELEVATED":
                color = (54, 138, 194) # muted amber BGR

            # Draw polygon overlay
            overlay = display_frame.copy()
            cv2.fillPoly(overlay, [poly], color)
            cv2.addWeighted(overlay, 0.25, display_frame, 0.75, 0, display_frame)
            cv2.polylines(display_frame, [poly], isClosed=True, color=color, thickness=2)

            # Desk Label
            M = cv2.moments(poly)
            if M["m00"] != 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                cv2.putText(display_frame, f"{desk_id} [{state}]", (cx - 30, cy),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

        # Draw detections if provided
        if detections:
            for det in detections:
                bbox = det.get("bbox", [])
                if len(bbox) == 4:
                    x1 = int(bbox[0] * w)
                    y1 = int(bbox[1] * h)
                    x2 = int(bbox[2] * w)
                    y2 = int(bbox[3] * h)
                    cname = det.get("class_name", "")
                    conf = det.get("confidence", 0.0)
                    cv2.rectangle(display_frame, (x1, y1), (x2, y2), (227, 225, 220), 1)
                    cv2.putText(display_frame, f"{cname} {conf:.2f}", (x1, max(15, y1 - 4)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (227, 225, 220), 1, cv2.LINE_AA)

        return display_frame
