# Event handling for Andi
import ast
import hashlib
import operator as op
import os
import subprocess
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path


class EventHandler:
    MODES = {
        "clone": "Mirrors your style and recently successful patterns.",
        "swarm": "Ranks multiple action candidates.",
        "neural": "Prioritizes memory/context continuity.",
        "coach": "Goal-first and proactive guidance.",
        "pleaser_guard": "Prevents unsafe over-compliance.",
    }

    # Governed sandbox root (keep in sync with V.A.L server.py _SANDBOX_ROOT)
    _SANDBOX_ROOT = Path(__file__).resolve().parent.parent / "sandbox"
    _MAX_CONTENT_BYTES = 51200  # 50 KB contract limit (v1)

    def __init__(self):
        self._handlers = {
            "greet": self._handle_greet,
            "time": self._handle_time,
            "date": self._handle_date,
            "help": self._handle_help,
            "version": self._handle_version,
            "status": self._handle_status,
            "open_app": self._handle_open_app,
            "web_search": self._handle_web_search,
            "remember": self._handle_remember,
            "recall": self._handle_recall,
            "calculate": self._handle_calculate,
            "set_mode": self._handle_set_mode,
            "list_modes": self._handle_list_modes,
            "mode_status": self._handle_mode_status,
            "filesystem_write": self._handle_filesystem_write,
            "filesystem_append": self._handle_filesystem_append,
            "filesystem_overwrite": self._handle_filesystem_overwrite,
            "filesystem_read": self._handle_filesystem_read,
            "clarify": self._handle_clarify,
            "quit": self._handle_quit,
            "idle": self._handle_idle,
        }

    def handle_event(self, event, state=None):
        """Execute an event/decision and return a structured outcome."""
        if isinstance(event, str):
            decision = {"intent": event, "entities": {}, "message": ""}
        else:
            decision = event or {}

        intent = decision.get("intent", "idle")
        handler = self._handlers.get(intent, self._handle_idle)
        outcome = handler(decision, state or {})

        if not isinstance(outcome, dict):
            outcome = {"success": bool(outcome), "message": str(outcome)}

        outcome.setdefault("intent", intent)
        outcome.setdefault("success", True)
        outcome.setdefault("message", "")
        print(f"Handling event: {intent} | {outcome['message']}")
        return outcome

    def _handle_greet(self, decision, _state):
        hour = datetime.now().hour
        if hour < 12:
            greeting = "Good morning"
        elif hour < 18:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"
        return {"success": True, "message": f"{greeting}. I am ready."}

    def _handle_time(self, _decision, _state):
        return {"success": True, "message": f"Current time is {datetime.now().strftime('%H:%M:%S')}"}

    def _handle_date(self, _decision, _state):
        return {"success": True, "message": f"Today is {datetime.now().strftime('%Y-%m-%d')}"}

    def _handle_help(self, _decision, _state):
        commands = [
            "hello",
            "time",
            "date",
            "open <app>",
            "search <query>",
            "remember <note>",
            "recall",
            "calculate <expression>",
            "status",
            "version",
            "about",
            "mode <name>",
            "list modes",
            "mode status",
            "quit",
        ]
        return {"success": True, "message": "Commands: " + ", ".join(commands)}

    def _handle_version(self, _decision, _state):
        version_file = Path(__file__).resolve().parent / "VERSION"
        version = "unknown"
        try:
            content = version_file.read_text(encoding="utf-8").strip()
            if content:
                version = content
        except OSError:
            pass
        return {
            "success": True,
            "message": f"ANDIE version {version}. Use CHANGELOG.md to review upgrades.",
        }

    def _handle_status(self, _decision, state):
        history = state.get("history", []) if isinstance(state, dict) else []
        notes = state.get("memory_notes", []) if isinstance(state, dict) else []
        mode = state.get("active_mode", "swarm") if isinstance(state, dict) else "swarm"
        return {
            "success": True,
            "message": f"Status OK. Mode: {mode} | Interactions: {len(history)} | Notes: {len(notes)}",
        }

    def _handle_set_mode(self, decision, _state):
        requested_mode = ((decision.get("entities") or {}).get("mode", "") or "").strip().lower()
        if requested_mode not in self.MODES:
            names = ", ".join(sorted(self.MODES.keys()))
            return {
                "success": False,
                "message": f"Unknown mode '{requested_mode}'. Available: {names}",
            }
        return {
            "success": True,
            "message": f"Mode changed to {requested_mode}: {self.MODES[requested_mode]}",
            "set_active_mode": requested_mode,
        }

    def _handle_list_modes(self, _decision, _state):
        message = " | ".join([f"{name}: {desc}" for name, desc in self.MODES.items()])
        return {"success": True, "message": message}

    def _handle_mode_status(self, _decision, state):
        if not isinstance(state, dict):
            return {"success": True, "message": "Current mode: swarm"}

        mode = state.get("active_mode", "swarm")
        mode_stats = state.get("mode_stats", {}) if isinstance(state.get("mode_stats"), dict) else {}
        stat = mode_stats.get(mode, {"attempts": 0, "successes": 0})
        attempts = int(stat.get("attempts", 0) or 0)
        successes = int(stat.get("successes", 0) or 0)
        success_rate = (successes / attempts * 100.0) if attempts > 0 else 0.0

        return {
            "success": True,
            "message": f"Current mode: {mode} | Attempts: {attempts} | Success rate: {success_rate:.1f}%",
        }

    def _handle_open_app(self, decision, _state):
        app_name = (decision.get("entities") or {}).get("app", "").strip()
        if not app_name:
            return {"success": False, "message": "No app name provided."}

        try:
            # Start app command on Windows without blocking.
            subprocess.Popen(["cmd", "/c", "start", "", app_name], shell=False)
            return {"success": True, "message": f"Opening app: {app_name}"}
        except Exception as error:
            return {"success": False, "message": f"Failed to open app '{app_name}': {error}"}

    def _handle_web_search(self, decision, _state):
        query = (decision.get("entities") or {}).get("query", "").strip()
        if not query:
            return {"success": False, "message": "No search query provided."}

        try:
            url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
            webbrowser.open(url, new=2)
            return {"success": True, "message": f"Searching web for: {query}"}
        except Exception as error:
            return {"success": False, "message": f"Web search failed: {error}"}

    def _handle_remember(self, decision, _state):
        note = (decision.get("entities") or {}).get("note", "").strip()
        if not note:
            return {"success": False, "message": "No note content provided."}
        return {"success": True, "message": f"Noted: {note}", "memory_note": note}

    def _handle_recall(self, _decision, state):
        if not isinstance(state, dict):
            return {"success": True, "message": "No recall data available."}

        history = state.get("history", [])
        notes = state.get("memory_notes", [])
        if notes:
            recent_note = notes[-1].get("note", "")
            return {"success": True, "message": f"Latest note: {recent_note}"}
        if history:
            latest = history[-1]
            return {"success": True, "message": f"Last command: {latest.get('user_input', '')}"}
        return {"success": True, "message": "No history yet."}

    def _handle_calculate(self, decision, _state):
        expr = (decision.get("entities") or {}).get("expression", "").strip()
        if not expr:
            return {"success": False, "message": "No expression provided."}
        try:
            result = self._safe_eval(expr)
            return {"success": True, "message": f"{expr} = {result}", "result": result}
        except Exception as error:
            return {"success": False, "message": f"Calculation failed: {error}"}

    def _handle_clarify(self, decision, _state):
        return {"success": True, "message": decision.get("message", "Please clarify your command.")}

    # ----------------------------------------------------------------
    # Filesystem tools (governed by Security Sentinel via V.A.L)
    # ----------------------------------------------------------------

    def _handle_filesystem_write(self, decision, _state):
        """Create a new text file inside the governed sandbox."""
        entities = decision.get("entities") or {}
        target = (entities.get("target") or "").strip()
        content = (entities.get("content") or "").strip() or "(empty)"

        if not target:
            return {"success": False, "message": "No target file path provided."}

        # Hard contract rules -- reject absolute/drive paths
        if (target.startswith("/") or target.startswith("\\")
                or (len(target) >= 2 and target[1] == ":" and target[0].isalpha())):
            return {"success": False, "message": "Absolute/drive path rejected: only relative logical paths allowed"}
        if ".." in target:
            return {"success": False, "message": "Path traversal rejected by contract"}

        # Content size limit (v1 contract: 50 KB)
        if len(content.encode("utf-8")) > self._MAX_CONTENT_BYTES:
            return {"success": False, "message": f"Content exceeds {self._MAX_CONTENT_BYTES} byte limit (v1 contract)"}

        # Security Sentinel gate (in-process for now)
        trace_id = decision.get("trace_id", "")
        verdict = self._sentinel_gate("filesystem_write", target, trace_id=trace_id)
        if verdict and verdict.get("decision") != "ALLOW":
            return {
                "success": False,
                "message": f"Sentinel {verdict['decision']}: {verdict.get('reason', '')}",
                "sentinel": verdict,
            }

        dest = self._SANDBOX_ROOT / target
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                return {"success": False, "message": f"File already exists: {target} (use overwrite or append)"}
            content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            self._atomic_write(dest, content)
            return {
                "success": True,
                "message": f"Created {target} ({len(content)} chars)",
                "path": str(dest),
                "content_hash": content_hash,
            }
        except Exception as exc:
            return {"success": False, "message": f"Write failed: {exc}"}

    def _handle_filesystem_append(self, decision, _state):
        """Append text to an existing governed file."""
        entities = decision.get("entities") or {}
        target = (entities.get("target") or "").strip()
        content = (entities.get("content") or "").strip()

        if not target:
            return {"success": False, "message": "No target file path provided."}
        if not content:
            return {"success": False, "message": "No content to append."}

        # Hard contract rules -- reject absolute/drive paths
        if (target.startswith("/") or target.startswith("\\")
                or (len(target) >= 2 and target[1] == ":" and target[0].isalpha())):
            return {"success": False, "message": "Absolute/drive path rejected: only relative logical paths allowed"}
        if ".." in target:
            return {"success": False, "message": "Path traversal rejected by contract"}

        # Content size limit (v1 contract: 50 KB)
        if len(content.encode("utf-8")) > self._MAX_CONTENT_BYTES:
            return {"success": False, "message": f"Content exceeds {self._MAX_CONTENT_BYTES} byte limit (v1 contract)"}

        trace_id = decision.get("trace_id", "")
        verdict = self._sentinel_gate("filesystem_append", target, trace_id=trace_id)
        if verdict and verdict.get("decision") != "ALLOW":
            return {
                "success": False,
                "message": f"Sentinel {verdict['decision']}: {verdict.get('reason', '')}",
                "sentinel": verdict,
            }

        dest = self._SANDBOX_ROOT / target
        if not dest.exists():
            return {"success": False, "message": f"File not found: {target} (use create first)"}
        try:
            content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            self._atomic_write(dest, content, mode="a")
            return {
                "success": True,
                "message": f"Appended {len(content)} chars to {target}",
                "path": str(dest),
                "content_hash": content_hash,
            }
        except Exception as exc:
            return {"success": False, "message": f"Append failed: {exc}"}

    @staticmethod
    def _sentinel_gate(action: str, target: str, trace_id: str = "") -> dict | None:
        """In-process Sentinel check.  Returns decision dict or None on import failure."""
        try:
            import sys
            sentinel_dir = os.environ.get(
                "SENTINEL_PATH",
                str(Path(__file__).resolve().parent.parent / "security_sentinel"),
            )
            if sentinel_dir not in sys.path:
                sys.path.insert(0, sentinel_dir)
            from sentinel_core import SecuritySentinel  # type: ignore
            s = SecuritySentinel()
            d = s.validate_request({
                "origin": "ANDIE",
                "agent": "task_agent",
                "action": action,
                "domain": "filesystem",
                "metadata": {"target": target},
                "trace_id": trace_id,
            })
            return d.to_dict()
        except Exception:
            return None  # Sentinel unavailable — fail open for dev; harden later

    @staticmethod
    def _atomic_write(dest: Path, content: str, mode: str = "w"):
        """Write content atomically via temp file + rename.

        mode: 'w' for create/overwrite, 'a' for append.
        """
        if mode == "a" and dest.exists():
            existing = dest.read_text(encoding="utf-8")
            content = existing + content
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(dest.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(content)
            os.replace(tmp, str(dest))
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def _handle_filesystem_overwrite(self, decision, _state):
        """Overwrite an existing file.  Semi-irreversible — Sentinel should PAUSE."""
        entities = decision.get("entities") or {}
        target = (entities.get("target") or "").strip()
        content = (entities.get("content") or "").strip() or "(empty)"

        if not target:
            return {"success": False, "message": "No target file path provided."}

        # Hard contract rules -- reject absolute/drive paths
        if (target.startswith("/") or target.startswith("\\")
                or (len(target) >= 2 and target[1] == ":" and target[0].isalpha())):
            return {"success": False, "message": "Absolute/drive path rejected: only relative logical paths allowed"}
        if ".." in target:
            return {"success": False, "message": "Path traversal rejected by contract"}

        # Content size limit (v1 contract: 50 KB)
        if len(content.encode("utf-8")) > self._MAX_CONTENT_BYTES:
            return {"success": False, "message": f"Content exceeds {self._MAX_CONTENT_BYTES} byte limit (v1 contract)"}

        trace_id = decision.get("trace_id", "")
        verdict = self._sentinel_gate("filesystem_overwrite", target, trace_id=trace_id)
        if verdict and verdict.get("decision") != "ALLOW":
            return {
                "success": False,
                "message": f"Sentinel {verdict['decision']}: {verdict.get('reason', '')}",
                "sentinel": verdict,
            }

        dest = self._SANDBOX_ROOT / target
        if not dest.exists():
            return {"success": False, "message": f"File not found: {target} (use create first)"}
        try:
            content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            self._atomic_write(dest, content)
            return {
                "success": True,
                "message": f"Overwritten {target} ({len(content)} chars)",
                "path": str(dest),
                "content_hash": content_hash,
                "mode": "overwrite",
            }
        except Exception as exc:
            return {"success": False, "message": f"Overwrite failed: {exc}"}

    def _handle_filesystem_read(self, decision, _state):
        """Read the contents of a governed file."""
        entities = decision.get("entities") or {}
        target = (entities.get("target") or "").strip()

        if not target:
            return {"success": False, "message": "No target file path provided."}

        # Hard contract rules -- reject absolute/drive paths
        if (target.startswith("/") or target.startswith("\\")
                or (len(target) >= 2 and target[1] == ":" and target[0].isalpha())):
            return {"success": False, "message": "Absolute/drive path rejected: only relative logical paths allowed"}
        if ".." in target:
            return {"success": False, "message": "Path traversal rejected by contract"}

        trace_id = decision.get("trace_id", "")
        verdict = self._sentinel_gate("filesystem_read", target, trace_id=trace_id)
        if verdict and verdict.get("decision") != "ALLOW":
            return {
                "success": False,
                "message": f"Sentinel {verdict['decision']}: {verdict.get('reason', '')}",
                "sentinel": verdict,
            }

        dest = self._SANDBOX_ROOT / target
        if not dest.exists():
            return {"success": False, "message": f"File not found: {target}"}
        try:
            text = dest.read_text(encoding="utf-8")
            content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            return {
                "success": True,
                "message": f"Contents of {target} ({len(text)} chars):\n{text}",
                "path": str(dest),
                "content": text,
                "content_hash": content_hash,
            }
        except Exception as exc:
            return {"success": False, "message": f"Read failed: {exc}"}

    def _handle_quit(self, _decision, _state):
        return {"success": True, "message": "Shutting down."}

    def _handle_idle(self, _decision, _state):
        return {"success": True, "message": "No action taken."}

    def _safe_eval(self, expression):
        """Safely evaluate basic arithmetic expressions only."""
        allowed_ops = {
            ast.Add: op.add,
            ast.Sub: op.sub,
            ast.Mult: op.mul,
            ast.Div: op.truediv,
            ast.USub: op.neg,
            ast.UAdd: op.pos,
        }

        def eval_node(node):
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return node.value
            if isinstance(node, ast.UnaryOp) and type(node.op) in allowed_ops:
                return allowed_ops[type(node.op)](eval_node(node.operand))
            if isinstance(node, ast.BinOp) and type(node.op) in allowed_ops:
                return allowed_ops[type(node.op)](eval_node(node.left), eval_node(node.right))
            raise ValueError("Unsupported expression")

        parsed = ast.parse(expression, mode="eval")
        return eval_node(parsed.body)
