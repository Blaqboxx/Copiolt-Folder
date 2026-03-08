# Persistent storage for Andi
import json
from datetime import datetime


class Storage:
    def __init__(self, filename="andi_data.json"):
        self.filename = filename

    def _default_state(self):
        return {
            "history": [],
            "intent_stats": {},
            "mode_stats": {},
            "mode_history": [],
            "active_mode": "swarm",
            "memory_notes": [],
            "last_action": "idle",
            "updated_at": datetime.utcnow().isoformat(),
        }

    def load(self):
        try:
            with open(self.filename, "r", encoding="utf-8") as file_handle:
                data = json.load(file_handle)
                if not isinstance(data, dict):
                    return self._default_state()
                state = self._default_state()
                state.update(data)
                return state
        except FileNotFoundError:
            return self._default_state()
        except json.JSONDecodeError:
            return self._default_state()

    def save(self, data):
        state = self._default_state()
        if isinstance(data, dict):
            state.update(data)
        state["updated_at"] = datetime.utcnow().isoformat()
        with open(self.filename, "w", encoding="utf-8") as file_handle:
            json.dump(state, file_handle, indent=2)

    def append_interaction(self, state, user_input, decision, outcome):
        if "history" not in state or not isinstance(state["history"], list):
            state["history"] = []

        item = {
            "timestamp": datetime.utcnow().isoformat(),
            "session_id": (decision or {}).get("session_id", ""),
            "trace_id": (decision or {}).get("trace_id", ""),
            "user_input": user_input,
            "intent": (decision or {}).get("intent", "idle"),
            "entities": (decision or {}).get("entities", {}),
            "confidence": float((decision or {}).get("confidence", 0.0) or 0.0),
            "confidence_band": (decision or {}).get("confidence_band", ""),
            "success": bool((outcome or {}).get("success", False)),
            "message": (outcome or {}).get("message", ""),
        }
        state["history"].append(item)
        state["history"] = state["history"][-200:]

    def update_intent_stats(self, state, intent, success):
        if "intent_stats" not in state or not isinstance(state["intent_stats"], dict):
            state["intent_stats"] = {}

        bucket = state["intent_stats"].setdefault(intent, {"attempts": 0, "successes": 0})
        bucket["attempts"] = int(bucket.get("attempts", 0) or 0) + 1
        if success:
            bucket["successes"] = int(bucket.get("successes", 0) or 0) + 1

    def update_mode_stats(self, state, mode, success):
        if "mode_stats" not in state or not isinstance(state["mode_stats"], dict):
            state["mode_stats"] = {}

        bucket = state["mode_stats"].setdefault(mode, {"attempts": 0, "successes": 0})
        bucket["attempts"] = int(bucket.get("attempts", 0) or 0) + 1
        if success:
            bucket["successes"] = int(bucket.get("successes", 0) or 0) + 1

    def set_active_mode(self, state, mode):
        if not isinstance(state, dict):
            return
        current_mode = state.get("active_mode", "swarm")
        new_mode = (mode or "swarm").strip().lower()
        state["active_mode"] = new_mode

        if "mode_history" not in state or not isinstance(state["mode_history"], list):
            state["mode_history"] = []

        if current_mode != new_mode:
            state["mode_history"].append({
                "timestamp": datetime.utcnow().isoformat(),
                "from": current_mode,
                "to": new_mode,
            })
            state["mode_history"] = state["mode_history"][-100:]

    def add_memory_note(self, state, note):
        if not note:
            return
        if "memory_notes" not in state or not isinstance(state["memory_notes"], list):
            state["memory_notes"] = []
        state["memory_notes"].append({
            "timestamp": datetime.utcnow().isoformat(),
            "note": str(note).strip(),
        })
        state["memory_notes"] = state["memory_notes"][-100:]

    def get_recent_history(self, state, limit=5):
        history = state.get("history", []) if isinstance(state, dict) else []
        return history[-max(1, int(limit)):]
