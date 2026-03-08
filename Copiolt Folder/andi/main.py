# Main orchestrator for Andi
import threading
import uuid

from decision import DecisionEngine
from events import EventHandler
from tasks import TaskManager
from storage import Storage
from api import APIClient
from gui import AndiGUI
from security import check_permission
from vision import Vision
from audio import Audio

class Andi:
    def __init__(self):
        self.decision_engine = DecisionEngine()
        self.event_handler = EventHandler()
        self.task_manager = TaskManager()
        self.storage = Storage()
        self.api_client = APIClient()
        self.gui = AndiGUI()
        self.vision = None
        self.audio = Audio()
        self.running = False
        self.state = self.storage.load()

    def _command_loop(self):
        while self.running:
            # Avoid camera conflict while GUI is running (GUI owns camera feed).
            if self.gui is None:
                if self.vision is None:
                    self.vision = Vision()
                print("Andi's eyes are seeing...")
                self.vision.see()

            print("Andi's ears are listening...")
            user_input = self.audio.listen(timeout=1.0, phrase_time_limit=5.0)
            if not user_input:
                typed_input = input('Enter command (or press Enter to continue): ').strip()
                if not typed_input:
                    continue
                user_input = typed_input
            decision = self.decision_engine.decide({
                'user_input': user_input,
                'state': self.state,
                'session_id': self._session_id,
            })

            if check_permission(decision):
                outcome = self.event_handler.handle_event(decision, state=self.state)
                if outcome.get('set_active_mode'):
                    self.storage.set_active_mode(self.state, outcome['set_active_mode'])
                if outcome.get('memory_note'):
                    self.storage.add_memory_note(self.state, outcome['memory_note'])
                self.storage.append_interaction(self.state, user_input, decision, outcome)
                self.storage.update_intent_stats(
                    self.state,
                    decision.get('intent', 'idle'),
                    bool(outcome.get('success', False)),
                )
                self.storage.update_mode_stats(
                    self.state,
                    self.state.get('active_mode', 'swarm'),
                    bool(outcome.get('success', False)),
                )
                self.state['last_action'] = decision.get('action', 'idle')
                self.storage.save(self.state)
            else:
                denied_outcome = {'success': False, 'message': 'Permission denied'}
                self.storage.append_interaction(self.state, user_input, decision, denied_outcome)
                self.storage.update_intent_stats(self.state, decision.get('intent', 'idle'), False)
                self.storage.update_mode_stats(
                    self.state,
                    self.state.get('active_mode', 'swarm'),
                    False,
                )
                self.storage.save(self.state)
                print('Permission denied for action:', decision)

            if decision.get('intent') == 'quit':
                self.running = False
                if self.vision is not None:
                    self.vision.release()
                    self.vision = None
                if self.gui is not None:
                    try:
                        self.gui.root.after(0, self.gui.close)
                    except Exception:
                        pass
                break

    def run(self):
        # Load state, run command loop in background, keep GUI on main thread.
        self.state = self.storage.load()
        self.running = True
        # Session boundary — each run() is one session.
        self._session_id = f"sess-{uuid.uuid4().hex[:8]}"
        self.state["session_id"] = self._session_id
        command_thread = threading.Thread(target=self._command_loop, daemon=True)
        command_thread.start()

        if self.gui is not None:
            self.gui.run()

        self.running = False
        command_thread.join(timeout=1.0)
        if self.vision is not None:
            self.vision.release()
            self.vision = None

if __name__ == '__main__':
    andi = Andi()
    andi.run()
