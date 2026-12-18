import time
from collections import deque
from typing import Dict, List, Optional, Tuple, Any
from app.core.config import settings

class DeskActivityRecord:
    """
    Maintains temporal behavioral state for an individual desk over a sliding time window.
    Tracks ongoing episode durations (e.g. sustained head turn, hand concealed below desk,
    consecutive prohibited object sightings) to ensure explainable, empirically grounded detection.
    """
    def __init__(self, desk_id: str, sliding_window_sec: float = 15.0):
        self.desk_id = desk_id
        self.sliding_window_sec = sliding_window_sec

        # Baseline Posture
        self.baseline_established = False
        self.baseline_yaw = 0.0
        self.baseline_pitch = 0.0
        self.baseline_samples: List[Tuple[float, float]] = []

        # Ongoing episode states (for duration thresholding)
        self.current_turn_direction: Optional[str] = None
        self.turn_start_time: float = 0.0
        self.hand_below_start_time: float = 0.0
        self.reaching_start_time: float = 0.0
        self.current_reach_target: Optional[str] = None
        self.consecutive_object_frames: int = 0
        self.last_seen_object_class: Optional[str] = None
        self.last_seen_object_conf: float = 0.0

        # Event histories inside sliding window: (timestamp, metadata...)
        self.peek_events = deque()            # (timestamp, direction, yaw_deg, duration)
        self.hand_drop_events = deque()       # (timestamp, duration)
        self.neighbour_reach_events = deque() # (timestamp, target_desk, duration)
        self.prohibited_detections = deque()  # (timestamp, class_name, confidence, persistence_count)

        # Risk and Persistence Tracking
        self.consecutive_alert_frames = 0
        self.last_alert_time = 0.0
        self.current_risk_score = 0.0
        self.current_risk_state = "NORMAL"   # NORMAL, ELEVATED, ALERT
        self.latest_detected_event = "None"
        self.last_activity_time = time.time()
        self.last_contributing_signals: List[str] = []
        self.score_contributions: Dict[str, float] = {}

    def calibrate_baseline(self, yaw: float, pitch: float):
        """Establishes student resting posture baseline over 10 initial samples."""
        if len(self.baseline_samples) < 10:
            self.baseline_samples.append((yaw, pitch))
            if len(self.baseline_samples) == 10:
                self.baseline_yaw = sum(s[0] for s in self.baseline_samples) / 10.0
                self.baseline_pitch = sum(s[1] for s in self.baseline_samples) / 10.0
                self.baseline_established = True

    def clean_old_events(self, current_time: float):
        """Discards events outside the sliding time window."""
        cutoff = current_time - self.sliding_window_sec
        while self.peek_events and self.peek_events[0][0] < cutoff:
            self.peek_events.popleft()
        while self.hand_drop_events and self.hand_drop_events[0][0] < cutoff:
            self.hand_drop_events.popleft()
        while self.neighbour_reach_events and self.neighbour_reach_events[0][0] < cutoff:
            self.neighbour_reach_events.popleft()
        while self.prohibited_detections and self.prohibited_detections[0][0] < cutoff:
            self.prohibited_detections.popleft()

    def update_head_orientation(
        self,
        current_time: float,
        direction: str,
        yaw: float,
        min_duration_sec: float = 1.0
    ) -> Optional[Tuple[str, float, float]]:
        """
        Tracks head turns over time. Registers an official peek event ONLY when
        the turn persists for at least min_duration_sec.
        Returns (direction, yaw, duration) if an event is registered, else None.
        """
        if direction in ("LEFT", "RIGHT"):
            if self.current_turn_direction != direction:
                self.current_turn_direction = direction
                self.turn_start_time = current_time
            else:
                duration = current_time - self.turn_start_time
                if duration >= min_duration_sec:
                    # Prevent spamming: only register once every min_duration_sec
                    if not self.peek_events or (current_time - self.peek_events[-1][0]) >= min_duration_sec:
                        self.peek_events.append((current_time, direction, yaw, round(duration, 1)))
                        self.last_activity_time = current_time
                        return (direction, yaw, duration)
        else:
            self.current_turn_direction = None
            self.turn_start_time = 0.0

        return None

    def update_hand_position(
        self,
        current_time: float,
        hands_below_desk: bool,
        min_duration_sec: float = 1.5
    ) -> Optional[float]:
        """
        Tracks wrist descent. Registers an official hand-drop event ONLY when
        hands remain concealed below the desk surface for min_duration_sec.
        """
        if hands_below_desk:
            if self.hand_below_start_time == 0.0:
                self.hand_below_start_time = current_time
            else:
                duration = current_time - self.hand_below_start_time
                if duration >= min_duration_sec:
                    if not self.hand_drop_events or (current_time - self.hand_drop_events[-1][0]) >= min_duration_sec:
                        self.hand_drop_events.append((current_time, round(duration, 1)))
                        self.last_activity_time = current_time
                        return duration
        else:
            self.hand_below_start_time = 0.0

        return None

    def update_neighbour_reach(
        self,
        current_time: float,
        target_desk: Optional[str]
    ) -> Optional[str]:
        """Tracks reaching into an adjacent desk polygon boundary."""
        if target_desk:
            if self.current_reach_target != target_desk:
                self.current_reach_target = target_desk
                self.reaching_start_time = current_time
            else:
                # Registered event
                if not self.neighbour_reach_events or (current_time - self.neighbour_reach_events[-1][0]) >= 1.0:
                    self.neighbour_reach_events.append((current_time, target_desk, round(current_time - self.reaching_start_time, 1)))
                    self.last_activity_time = current_time
                    return target_desk
        else:
            self.current_reach_target = None
            self.reaching_start_time = 0.0

        return None

    def update_prohibited_objects(
        self,
        current_time: float,
        objects_in_desk: List[Dict[str, Any]],
        min_consecutive_frames: int = 2
    ) -> Optional[Tuple[str, float]]:
        """
        Tracks prohibited item persistence over consecutive analyzed frames.
        Filters out fleeting single-frame false detections.
        """
        found_prohibited = None
        for obj in objects_in_desk:
            cname = obj.get("class_name", "")
            conf = obj.get("confidence", 0.0)
            if cname in ("cell phone", "book", "smartwatch", "paper chit", "laptop"):
                found_prohibited = (cname, conf)
                break

        if found_prohibited:
            self.consecutive_object_frames += 1
            self.last_seen_object_class, self.last_seen_object_conf = found_prohibited
            if self.consecutive_object_frames >= min_consecutive_frames:
                self.prohibited_detections.append((
                    current_time,
                    found_prohibited[0],
                    found_prohibited[1],
                    self.consecutive_object_frames
                ))
                self.last_activity_time = current_time
                return found_prohibited
        else:
            self.consecutive_object_frames = max(0, self.consecutive_object_frames - 1)
            if self.consecutive_object_frames == 0:
                self.last_seen_object_class = None

        return None

class DeskTrackerManager:
    """Manages tracking states across all desks in a camera view."""
    def __init__(self, sliding_window_sec: float = 15.0):
        self.sliding_window_sec = sliding_window_sec
        self.desks: Dict[str, DeskActivityRecord] = {}

    def get_or_create(self, desk_id: str) -> DeskActivityRecord:
        if desk_id not in self.desks:
            self.desks[desk_id] = DeskActivityRecord(desk_id, self.sliding_window_sec)
        return self.desks[desk_id]

    def reset(self):
        self.desks.clear()
