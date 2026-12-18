import time
from typing import Dict, List, Optional, Tuple, Any
from app.core.config import settings
from app.vision.student_tracker import DeskActivityRecord, DeskTrackerManager
from app.utils.logger import get_logger

logger = get_logger("BehaviourRuleEngine")

class BehaviourRuleEngine:
    """
    Explainable rule-based behavioural analysis and desk-level risk scoring.
    Formula: R_d = w_h * P_d + w_m * H_d + w_r * A_d + w_o * O_d
    
    Adheres strictly to academic guidelines:
    - Suspicious behaviours are indicators for invigilator review, not confirmed cheating.
    - Every score calculation is fully explainable with component breakdowns.
    - Evaluated across a configurable sliding time window with persistence verification.
    """
    INSTITUTIONAL_DISCLAIMER = "Visual indicator for invigilator review only. Does not constitute confirmed misconduct."

    def __init__(
        self,
        w_head: float = settings.WEIGHT_HEAD_PEEK,
        w_hand: float = settings.WEIGHT_HAND_DROP,
        w_reach: float = settings.WEIGHT_NEIGHBOUR_REACH,
        w_obj: float = settings.WEIGHT_PROHIBITED_OBJECT,
        elevated_thresh: float = settings.RISK_ELEVATED_THRESHOLD,
        alert_thresh: float = settings.RISK_ALERT_THRESHOLD,
        persistence_frames: int = settings.PERSISTENCE_FRAMES,
        cooldown_sec: float = settings.ALERT_COOLDOWN_SEC,
        min_head_turn_sec: float = settings.MIN_HEAD_TURN_DURATION_SEC,
        min_hand_drop_sec: float = settings.HAND_DROP_DURATION_SEC
    ):
        self.w_head = w_head
        self.w_hand = w_hand
        self.w_reach = w_reach
        self.w_obj = w_obj
        self.elevated_thresh = elevated_thresh
        self.alert_thresh = alert_thresh
        self.persistence_frames = persistence_frames
        self.cooldown_sec = cooldown_sec
        self.min_head_turn_sec = min_head_turn_sec
        self.min_hand_drop_sec = min_hand_drop_sec

    def update_config(self, config_dict: Dict[str, Any]):
        if "weight_head" in config_dict:
            self.w_head = float(config_dict["weight_head"])
        if "weight_hand" in config_dict:
            self.w_hand = float(config_dict["weight_hand"])
        if "weight_reach" in config_dict:
            self.w_reach = float(config_dict["weight_reach"])
        if "weight_obj" in config_dict:
            self.w_obj = float(config_dict["weight_obj"])
        if "elevated_thresh" in config_dict:
            self.elevated_thresh = float(config_dict["elevated_thresh"])
        if "alert_thresh" in config_dict:
            self.alert_thresh = float(config_dict["alert_thresh"])
        if "persistence_frames" in config_dict:
            self.persistence_frames = int(config_dict["persistence_frames"])
        if "cooldown_sec" in config_dict:
            self.cooldown_sec = float(config_dict["cooldown_sec"])
        if "min_head_turn_duration_sec" in config_dict:
            self.min_head_turn_sec = float(config_dict["min_head_turn_duration_sec"])
        if "hand_drop_duration_sec" in config_dict:
            self.min_hand_drop_sec = float(config_dict["hand_drop_duration_sec"])

    def evaluate_desk(
        self,
        desk_id: str,
        tracker: DeskActivityRecord,
        head_pose: Optional[Dict[str, Any]],
        hand_status: Optional[Dict[str, Any]],
        objects_in_desk: List[Dict[str, Any]],
        roi_processor = None,
        force_now: Optional[float] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Evaluates student behavioral patterns for a given desk at the current frame.
        Applies duration thresholds, sliding window aggregation, weighted scoring,
        consecutive frame persistence validation, and duplicate alert cooldown.
        """
        current_time = force_now if force_now is not None else time.time()
        tracker.clean_old_events(current_time)
        signals: List[str] = []
        detected_event_type = None

        # 1. Evaluate Head Pose with Duration Check
        if head_pose and head_pose.get("valid"):
            yaw = head_pose.get("yaw_deg", 0.0)
            pitch = head_pose.get("pitch_deg", 0.0)
            direction = head_pose.get("direction", "FORWARD")

            if not tracker.baseline_established:
                tracker.calibrate_baseline(yaw, pitch)

            # Update head episode
            peek_event = tracker.update_head_orientation(
                current_time, direction, yaw, min_duration_sec=self.min_head_turn_sec
            )
            if peek_event or len(tracker.peek_events) > 0:
                count = len(tracker.peek_events)
                signals.append(f"Repeated {direction.lower()}ward head turns: {count} episodes within {int(tracker.sliding_window_sec)}s window (yaw: {abs(yaw):.1f}°)")
                detected_event_type = "REPEATED_PEEKING"
        else:
            # End turn episode if pose is forward or unavailable
            tracker.update_head_orientation(current_time, "FORWARD", 0.0)

        # 2. Evaluate Hand Under Desk with Duration Check
        if hand_status and hand_status.get("valid"):
            hands_under = hand_status.get("hands_under_desk", False)
            hand_event = tracker.update_hand_position(
                current_time, hands_under, min_duration_sec=self.min_hand_drop_sec
            )
            if hand_event or len(tracker.hand_drop_events) > 0:
                drop_count = len(tracker.hand_drop_events)
                signals.append(f"Student hands positioned below desk edge ({drop_count} sustained episodes)")
                if not detected_event_type:
                    detected_event_type = "HAND_UNDER_DESK"

            # 3. Evaluate Neighbour Reaching
            left_w = hand_status.get("left_wrist")
            right_w = hand_status.get("right_wrist")
            target_neighbor = None

            for wrist in [left_w, right_w]:
                if wrist and roi_processor:
                    wx, wy = wrist["x"], wrist["y"]
                    wrist_desk = roi_processor.point_in_desk(wx, wy)
                    if wrist_desk and wrist_desk != desk_id:
                        target_neighbor = wrist_desk
                        break

            reach_event = tracker.update_neighbour_reach(current_time, target_neighbor)
            if reach_event or len(tracker.neighbour_reach_events) > 0:
                last_target = target_neighbor or (tracker.neighbour_reach_events[-1][1] if tracker.neighbour_reach_events else "neighbour")
                signals.append(f"Hand reaching into boundary of {last_target}")
                detected_event_type = "NEIGHBOUR_REACHING"
        else:
            tracker.update_hand_position(current_time, False)
            tracker.update_neighbour_reach(current_time, None)

        # 4. Evaluate Prohibited Object Persistence (3+ consecutive frames required)
        obj_event = tracker.update_prohibited_objects(current_time, objects_in_desk, min_consecutive_frames=3)
        if obj_event or len(tracker.prohibited_detections) > 0:
            cname = tracker.last_seen_object_class or (tracker.prohibited_detections[-1][1] if tracker.prohibited_detections else "item")
            conf = tracker.last_seen_object_conf or (tracker.prohibited_detections[-1][2] if tracker.prohibited_detections else 0.5)
            signals.append(f"Persistent detection of prohibited item: {cname} (confidence: {conf:.2f}, verified across frames)")
            detected_event_type = "POSSIBLE_HIDDEN_DEVICE"

        # 5. Composite Multimodal Rules
        P_d = len(tracker.peek_events)
        H_d = len(tracker.hand_drop_events)
        A_d = len(tracker.neighbour_reach_events)
        O_d = sum(item[2] for item in tracker.prohibited_detections)

        # Composite: Possible Chit Passing
        if A_d > 0 and H_d > 0:
            detected_event_type = "POSSIBLE_CHIT_PASSING"
            signals.append("Correlated reaching into adjacent desk with hand concealed below desk surface")

        # Composite: Possible Communication
        if P_d >= 2 and A_d > 0:
            detected_event_type = "POSSIBLE_COMMUNICATION"
            signals.append("Synchronized lateral head peeking and cross-desk neighbour interaction")

        # 6. Calculate Explainable Weighted Risk Score (R_d)
        norm_P = min(1.0, P_d / 2.0)
        norm_H = min(1.0, H_d / 2.0)
        norm_A = min(1.0, A_d / 1.0)
        norm_O = min(1.0, O_d / 0.50 if O_d > 0 else 0.0)

        contrib_head = round(self.w_head * norm_P, 3)
        contrib_hand = round(self.w_hand * norm_H, 3)
        contrib_reach = round(self.w_reach * norm_A, 3)
        contrib_obj = round(self.w_obj * norm_O, 3)

        raw_score = contrib_head + contrib_hand + contrib_reach + contrib_obj
        total_weight = self.w_head + self.w_hand + self.w_reach + self.w_obj
        base_weighted = round(min(1.0, raw_score / (total_weight if total_weight > 0 else 1.0)), 3)

        # Behaviour-specific floor calibration: single critical malpractice events must reach actionable thresholds
        specific_risk = 0.0
        if O_d >= 0.40:
            # Prohibited device (cell phone, cheat book, laptop) on desk is a direct ALERT level event
            specific_risk = max(specific_risk, 0.72 + 0.20 * min(1.0, O_d))
        if A_d >= 1 and H_d >= 1:
            # Chit passing: reaching neighbor + hand below desk
            specific_risk = max(specific_risk, 0.88)
        elif A_d >= 1:
            # Reaching into adjacent desk
            specific_risk = max(specific_risk, 0.75)
        if P_d >= 2:
            # Repeated peeking (2+ sustained head turns in window)
            specific_risk = max(specific_risk, 0.72 + 0.08 * (P_d - 2))
        elif P_d == 1:
            # Single sustained head turn -> Elevated
            specific_risk = max(specific_risk, 0.48)
        if H_d >= 2:
            # Repeated hand concealment below desk
            specific_risk = max(specific_risk, 0.70)
        elif H_d == 1:
            specific_risk = max(specific_risk, 0.45)

        risk_score = round(min(1.0, max(base_weighted, specific_risk)), 3)

        tracker.score_contributions = {
            "head_peek_contribution": contrib_head,
            "hand_drop_contribution": contrib_hand,
            "neighbour_reach_contribution": contrib_reach,
            "prohibited_object_contribution": contrib_obj,
            "total_score": risk_score
        }

        # 7. Update Risk State
        tracker.current_risk_score = risk_score
        tracker.last_contributing_signals = signals
        if detected_event_type:
            tracker.latest_detected_event = detected_event_type

        if risk_score >= self.alert_thresh:
            tracker.current_risk_state = "ALERT"
            tracker.consecutive_alert_frames += 1
        elif risk_score >= self.elevated_thresh:
            tracker.current_risk_state = "ELEVATED"
            tracker.consecutive_alert_frames = 0
        else:
            tracker.current_risk_state = "NORMAL"
            tracker.consecutive_alert_frames = 0

        # 8. Check Consecutive-Frame Persistence & Cooldown Suppression
        can_trigger_alert = (
            tracker.current_risk_state == "ALERT" and
            tracker.consecutive_alert_frames >= self.persistence_frames and
            (current_time - tracker.last_alert_time) >= self.cooldown_sec and
            detected_event_type is not None
        )

        if can_trigger_alert:
            tracker.last_alert_time = current_time
            # Reset consecutive count upon alert issuance
            tracker.consecutive_alert_frames = 0

            return {
                "desk_id": desk_id,
                "event_type": detected_event_type or "ELEVATED_RISK_BEHAVIOUR",
                "risk_score": risk_score,
                "score_contributions": tracker.score_contributions,
                "signals": signals if signals else ["Sustained anomalous movement pattern across sliding window"],
                "disclaimer": self.INSTITUTIONAL_DISCLAIMER,
                "timestamp": current_time
            }

        return None
