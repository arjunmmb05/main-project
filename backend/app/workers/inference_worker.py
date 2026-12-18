import time
import asyncio
import threading
from typing import Optional, Dict, Any, List
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.database import SessionLocal
from app.database.models import Event, Exam, Camera
from app.vision.frame_skipper import DynamicFrameSkipper
from app.vision.object_detector import ObjectDetector
from app.vision.pose_estimator import PoseEstimator
from app.vision.feature_extractor import FeatureExtractor
from app.vision.student_tracker import DeskTrackerManager
from app.vision.rule_engine import BehaviourRuleEngine
from app.services.evidence_service import EvidenceService
from app.websocket.manager import ws_manager
from app.utils.logger import get_logger, record_system_log

logger = get_logger("InferenceWorker")

class InferenceWorker:
    def __init__(self, camera_worker, exam_id: int):
        self.camera_worker = camera_worker
        self.exam_id = exam_id
        self.camera_id = camera_worker.camera_id

        self.skipper = DynamicFrameSkipper(
            min_skip=settings.FRAME_SKIP_MIN,
            max_skip=settings.FRAME_SKIP_MAX,
            motion_thresh=settings.MOTION_THRESHOLD
        )
        self.detector = ObjectDetector(conf_threshold=settings.DETECTION_CONFIDENCE)
        self.pose_estimator = PoseEstimator(conf_threshold=settings.POSE_CONFIDENCE)
        self.feature_extractor = FeatureExtractor(min_kpt_conf=settings.POSE_CONFIDENCE)
        self.tracker_mgr = DeskTrackerManager(sliding_window_sec=settings.SLIDING_WINDOW_SEC)
        self.rule_engine = BehaviourRuleEngine()

        self._running = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        # Statistics & telemetry
        self.last_inference_time_ms = 0.0
        self.analysed_fps = 0.0
        self.latest_detections: List[dict] = []
        self.desk_states: Dict[str, str] = {} # {desk_id: NORMAL | ELEVATED | ALERT}
        self.desk_scores: Dict[str, float] = {}
        self.total_alerts_generated = 0

    def start(self):
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._inference_loop, daemon=True, name=f"Inference-{self.camera_id}")
        self._thread.start()
        logger.info(f"InferenceWorker started for Camera {self.camera_id}, Exam {self.exam_id}")

    def stop(self):
        self._running = False
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.5)
        logger.info(f"InferenceWorker stopped for Camera {self.camera_id}")

    def _inference_loop(self):
        fps_start = time.time()
        fps_count = 0
        last_ws_broadcast = time.time()

        while self._running:
            # 1. Retrieve latest frame from RAM buffer
            latest = self.camera_worker.frame_buffer.get_latest()
            if latest is None:
                self._stop_event.wait(0.04)
                continue

            frame_ts, frame = latest

            # 2. Dynamic Frame Skipping based on ROI motion
            if not self.skipper.should_process(frame):
                self._stop_event.wait(0.02)
                continue

            start_t = time.perf_counter()

            # 3. Object Detection (Person & Prohibited Items)
            detections = self.detector.detect(
                frame,
                self.camera_id,
                self.camera_worker.roi_processor
            )
            self.latest_detections = detections

            # Group detections by desk
            objects_by_desk: Dict[str, List[dict]] = {}
            for d in detections:
                did = d.get("desk_id")
                if did:
                    objects_by_desk.setdefault(did, []).append(d)

            # 4. Pose Estimation & Feature Extraction
            pose_results = self.pose_estimator.estimate(
                frame,
                self.camera_id,
                self.camera_worker.roi_processor
            )
            pose_by_desk: Dict[str, dict] = {}
            for p in pose_results:
                did = p.get("desk_id")
                if did:
                    pose_by_desk[did] = p

            # 5. Evaluate Behaviour and Desk Risk Scores across all configured desks
            configured_desks = list(self.camera_worker.roi_processor.roi_config.keys())
            current_states = {}
            current_scores = {}

            for desk_id in configured_desks:
                tracker = self.tracker_mgr.get_or_create(desk_id)
                p_data = pose_by_desk.get(desk_id)
                kpts = p_data.get("keypoints", {}) if p_data else {}

                # Head pose
                head_pose = self.feature_extractor.extract_head_pose(
                    kpts,
                    baseline={"base_yaw": tracker.baseline_yaw, "base_pitch": tracker.baseline_pitch}
                ) if kpts else None

                # Hand status
                hand_status = self.feature_extractor.extract_hand_position(
                    kpts,
                    desk_bbox=p_data.get("bbox") if p_data else None
                ) if kpts else None

                # Objects
                objs = objects_by_desk.get(desk_id, [])

                # Run rule evaluation
                alert_result = self.rule_engine.evaluate_desk(
                    desk_id=desk_id,
                    tracker=tracker,
                    head_pose=head_pose,
                    hand_status=hand_status,
                    objects_in_desk=objs,
                    roi_processor=self.camera_worker.roi_processor
                )

                current_states[desk_id] = tracker.current_risk_state
                current_scores[desk_id] = tracker.current_risk_score

                # 6. If Alert Triggered: Store in DB, capture evidence, broadcast WS
                if alert_result:
                    self._handle_alert_trigger(alert_result, frame, frame_ts)

            self.desk_states = current_states
            self.desk_scores = current_scores

            # Telemetry
            latency_ms = (time.perf_counter() - start_t) * 1000.0
            self.last_inference_time_ms = round(latency_ms, 1)
            fps_count += 1
            now = time.time()
            if now - fps_start >= 1.0:
                self.analysed_fps = round(fps_count / (now - fps_start), 1)
                fps_count = 0
                fps_start = now

            # Broadcast live monitoring status via WebSocket (~2-3 times per second)
            if now - last_ws_broadcast >= 0.4:
                last_ws_broadcast = now
                monitoring_payload = {
                    "type": "MONITORING_UPDATE",
                    "camera_id": self.camera_id,
                    "exam_id": self.exam_id,
                    "fps": self.analysed_fps,
                    "capture_fps": self.camera_worker.current_fps,
                    "latency_ms": self.last_inference_time_ms,
                    "desk_states": self.desk_states,
                    "desk_scores": self.desk_scores,
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")
                }
                ws_manager.broadcast_monitoring_from_thread(monitoring_payload)

            time.sleep(0.01) # Yield CPU slightly

    def _handle_alert_trigger(self, alert_info: dict, current_frame: np.ndarray, frame_ts: float):
        db = SessionLocal()
        try:
            self.total_alerts_generated += 1
            desk_id = alert_info["desk_id"]
            event_type = alert_info["event_type"]
            risk_score = alert_info["risk_score"]
            signals = alert_info["signals"]

            # Create Event DB Record
            event = Event(
                exam_id=self.exam_id,
                camera_id=self.camera_id,
                desk_id=desk_id,
                event_type=event_type,
                risk_score=risk_score,
                reviewed_status="PENDING_REVIEW",
                signals=signals
            )
            db.add(event)
            db.flush() # Populate event_id

            # Retrieve buffered frames for clip extraction (volatile RAM only)
            buffered_frames = self.camera_worker.frame_buffer.get_frames_around(
                frame_ts,
                before_sec=settings.CLIP_DURATION_BEFORE_SEC,
                after_sec=settings.CLIP_DURATION_AFTER_SEC
            )

            # Save Evidence files
            snap_path, clip_path = EvidenceService.capture_evidence(
                db, event, current_frame, buffered_frames, fps=max(10.0, self.analysed_fps)
            )

            record_system_log(
                "ALERT", "WARNING",
                f"Alert triggered: {event_type} at {desk_id} (Risk: {risk_score})",
                fps=self.analysed_fps,
                latency_ms=self.last_inference_time_ms
            )

            # Broadcast WebSocket Alert
            alert_payload = {
                "type": "NEW_ALERT",
                "event_id": event.event_id,
                "exam_id": self.exam_id,
                "camera_id": self.camera_id,
                "desk_id": desk_id,
                "event_type": event_type,
                "risk_score": risk_score,
                "timestamp": event.timestamp.isoformat(),
                "status": "PENDING_REVIEW",
                "signals": signals,
                "evidence_available": True,
                "snapshot_url": f"/api/evidence/{event.event_id}/file?type=snapshot"
            }
            ws_manager.broadcast_alert_from_thread(alert_payload)
            logger.info(f"Broadcasted new alert #{event.event_id} for desk {desk_id}")

        except Exception as e:
            logger.error(f"Error handling alert trigger: {e}")
            db.rollback()
        finally:
            db.close()
