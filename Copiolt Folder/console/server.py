"""
ANDIE Operator Console — FastAPI backend

Provides real-time visibility into the ANDIE / V.A.L / Sentinel stack.
Serves the dashboard HTML and exposes JSON APIs for:
  - Live trace + decision feed
  - Audit log explorer with chain verification
  - Tool registry (V.A.L + ANDIE manifests)
  - Sentinel approval queue (view / approve / deny)
  - System health summary

Run:  python console/server.py
"""

import json
import os
import platform
import sys
import threading
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Path setup — add sibling packages to sys.path
# ---------------------------------------------------------------------------
_WORKSPACE = Path(__file__).resolve().parent.parent
_SENTINEL_DIR = str(_WORKSPACE / "security_sentinel")
_ANDI_DIR = str(_WORKSPACE / "andi")
_VAL_DIR = str(_WORKSPACE / "val-mcp-server" / "src")

for d in (_SENTINEL_DIR, _ANDI_DIR, _VAL_DIR):
    if d not in sys.path:
        sys.path.insert(0, d)

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

# --- Stack imports --------------------------------------------------------
from sentinel_core import SecuritySentinel
from policy_engine import PolicyEngine
from decision import DecisionEngine

# V.A.L tool registry (import the dict, not the server factory)
from val_mcp_server.server import TOOL_REGISTRY

# A/V modules
import cv2
import speech_recognition as sr

_CAM_BACKEND = cv2.CAP_DSHOW if platform.system() == "Windows" else 0

# ---------------------------------------------------------------------------
# Singletons — shared across API calls
# ---------------------------------------------------------------------------
_AUDIT_LOG = str(_WORKSPACE / "security_sentinel" / "security_audit.log")
sentinel = SecuritySentinel(log_file=_AUDIT_LOG)
engine = DecisionEngine()
policy = PolicyEngine()

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="ANDIE Operator Console", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Static dashboard
# ---------------------------------------------------------------------------
_STATIC_DIR = Path(__file__).resolve().parent / "static"


@app.get("/")
def serve_dashboard():
    index = _STATIC_DIR / "index.html"
    if not index.exists():
        raise HTTPException(404, "Dashboard not found")
    return FileResponse(str(index), media_type="text/html")


# ---------------------------------------------------------------------------
# API: Health
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    chain_ok, _ = sentinel.audit_logger.verify_chain()
    pending = sentinel.get_pending_approvals()
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "andie": "online",
        "val": "online",
        "sentinel": "online",
        "audit_chain_valid": chain_ok,
        "pending_approvals": len(pending),
        "policy_version": policy.POLICY_VERSION,
    }


# ---------------------------------------------------------------------------
# API: Live decisions (recent audit entries — newest first)
# ---------------------------------------------------------------------------
@app.get("/api/decisions")
def list_decisions(limit: int = 50, result: str | None = None):
    kwargs = {"limit": limit}
    if result:
        kwargs["result"] = result
    entries = sentinel.query_audit_log(**kwargs)
    return {"count": len(entries), "entries": entries}


# ---------------------------------------------------------------------------
# API: Audit explorer
# ---------------------------------------------------------------------------
@app.get("/api/audit")
def audit_explorer(
    limit: int = 100,
    agent: str | None = None,
    action: str | None = None,
    result: str | None = None,
):
    kwargs: dict = {"limit": limit}
    if agent:
        kwargs["agent"] = agent
    if action:
        kwargs["action"] = action
    if result:
        kwargs["result"] = result
    entries = sentinel.query_audit_log(**kwargs)
    return {"count": len(entries), "entries": entries}


@app.get("/api/audit/stats")
def audit_stats():
    return sentinel.get_audit_stats()


@app.get("/api/audit/verify")
def audit_verify():
    is_valid, bad_seq = sentinel.audit_logger.verify_chain()
    return {
        "chain_valid": is_valid,
        "first_invalid_sequence": bad_seq,
        "total_entries": len(sentinel.audit_logger._entries),
    }


# ---------------------------------------------------------------------------
# API: Tool registry
# ---------------------------------------------------------------------------
@app.get("/api/tools")
def list_tools():
    """Combined view: V.A.L tool contracts + ANDIE manifest entries."""
    val_tools = []
    for name, contract in TOOL_REGISTRY.items():
        val_tools.append({
            "name": contract.name,
            "risk_level": contract.risk_level,
            "requires_sentinel": contract.requires_sentinel,
            "description": contract.description,
            "input_schema": contract.input_schema,
            "source": "V.A.L",
        })

    andie_intents = []
    for spec in engine.TOOL_MANIFEST:
        andie_intents.append({
            "name": spec["intent"],
            "risk_level": spec["risk_level"],
            "requires_sentinel": spec["requires_sentinel"],
            "reason": spec["reason"],
            "patterns": spec["patterns"],
            "source": "ANDIE",
        })

    return {"val_tools": val_tools, "andie_intents": andie_intents}


# ---------------------------------------------------------------------------
# API: Approval queue
# ---------------------------------------------------------------------------
@app.get("/api/approvals")
def list_approvals():
    pending = sentinel.get_pending_approvals()
    return {"count": len(pending), "pending": pending}


class ApprovalAction(BaseModel):
    action: str  # "approve" or "deny"


@app.post("/api/approvals/{trace_id}")
def resolve_approval(trace_id: str, body: ApprovalAction):
    if trace_id not in sentinel._pending_approvals:
        raise HTTPException(404, f"No pending approval for trace_id: {trace_id}")

    if body.action == "approve":
        sentinel.record_approval(trace_id)
        return {"status": "approved", "trace_id": trace_id}
    elif body.action == "deny":
        sentinel._pending_approvals[trace_id]["status"] = "denied"
        sentinel._save_approvals()
        return {"status": "denied", "trace_id": trace_id}
    else:
        raise HTTPException(400, "action must be 'approve' or 'deny'")


# ---------------------------------------------------------------------------
# API: Quick ANDIE intent test (operator can type a phrase and see result)
# ---------------------------------------------------------------------------
@app.get("/api/intent")
def test_intent(q: str = ""):
    if not q.strip():
        raise HTTPException(400, "Provide ?q=<user input>")
    result = engine.decide({"user_input": q, "state": {}})
    return result


# ---------------------------------------------------------------------------
# API: Video Feed (MJPEG stream)
# ---------------------------------------------------------------------------
_cam_lock = threading.Lock()
_cam: cv2.VideoCapture | None = None


def _get_camera() -> cv2.VideoCapture:
    """Lazy-init a shared camera handle (thread-safe)."""
    global _cam
    with _cam_lock:
        if _cam is None or not _cam.isOpened():
            _cam = cv2.VideoCapture(0 + _CAM_BACKEND)
        return _cam


def _generate_mjpeg():
    """Yield JPEG frames as an MJPEG stream."""
    cam = _get_camera()
    while True:
        with _cam_lock:
            ok, frame = cam.read()
        if not ok:
            break
        _, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n"
        )
        time.sleep(0.033)  # ~30 fps cap


@app.get("/api/video_feed")
def video_feed():
    """Live MJPEG stream from the default camera."""
    return StreamingResponse(
        _generate_mjpeg(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/api/video/snapshot")
def video_snapshot():
    """Single JPEG snapshot from the camera."""
    cam = _get_camera()
    with _cam_lock:
        ok, frame = cam.read()
    if not ok:
        raise HTTPException(503, "Camera read failed")
    _, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return StreamingResponse(
        iter([jpeg.tobytes()]),
        media_type="image/jpeg",
    )


# ---------------------------------------------------------------------------
# API: Audio status & one-shot listen
# ---------------------------------------------------------------------------
@app.get("/api/audio/status")
def audio_status():
    """Report available microphones."""
    mics = sr.Microphone.list_microphone_names()
    return {
        "available": len(mics) > 0,
        "default_device": None,  # None = system default
        "devices": mics,
    }


@app.get("/api/audio/listen")
def audio_listen(timeout: float = 3.0, phrase_limit: float = 5.0):
    """One-shot speech recognition (blocking, up to ~8 s)."""
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            audio = recognizer.listen(
                source, timeout=timeout, phrase_time_limit=phrase_limit,
            )
        text = recognizer.recognize_google(audio)
        return {"status": "ok", "text": text}
    except sr.WaitTimeoutError:
        return {"status": "silence", "text": ""}
    except sr.UnknownValueError:
        return {"status": "unrecognised", "text": ""}
    except sr.RequestError as exc:
        raise HTTPException(502, f"STT service error: {exc}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    print("=" * 60)
    print("  ANDIE OPERATOR CONSOLE")
    print(f"  Policy: {policy.POLICY_VERSION}")
    print(f"  Audit:  {_AUDIT_LOG}")
    print("=" * 60)
    uvicorn.run(app, host="127.0.0.1", port=8080, log_level="info")
