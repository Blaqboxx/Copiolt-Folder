"""Standalone desktop GUI for the Crypto Bot dashboard.

This wraps the existing Flask dashboard (web_interface.py) inside a native
window using pywebview.

Usage:
  py gui_app.py

Notes:
- By default this only starts the dashboard UI (not the trading loop in main.py).
- You can keep running the bot separately (py main.py) and use the dashboard for
  viewing if/when you wire bot_state updates into it.
"""

from __future__ import annotations

import argparse
import socket
import sys
import threading
import time
from pathlib import Path
import os
import ctypes

from loguru import logger


def _runtime_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", _runtime_dir()))
    return base / relative


def _message_box(title: str, text: str) -> None:
    """Show a native Windows message box (best-effort)."""
    try:
        ctypes.windll.user32.MessageBoxW(None, str(text), str(title), 0x00000010)  # MB_ICONERROR
    except Exception:
        pass


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_http_ready(url: str, timeout_s: float = 8.0) -> bool:
    import urllib.request

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as resp:
                return 200 <= int(getattr(resp, "status", 200)) < 500
        except Exception:
            time.sleep(0.15)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Crypto Bot Standalone GUI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0, help="0 = auto")
    parser.add_argument("--width", type=int, default=1200)
    parser.add_argument("--height", type=int, default=800)
    args = parser.parse_args()

    # Log to file so --noconsole builds still have diagnostics.
    try:
        logs_dir = _runtime_dir() / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        logger.remove()
        logger.add(
            str(logs_dir / "gui_{time:YYYYMMDD_HHmmss}.log"),
            rotation="1 day",
            retention="14 days",
            compression="zip",
        )
    except Exception:
        pass

    try:
        import webview  # pywebview
    except Exception as e:
        msg = f"Missing dependency: pywebview\n\nInstall it with: py -m pip install pywebview\n\nDetails: {e}"
        _message_box("Crypto Bot GUI", msg)
        return 1

    # Import the Flask app after pywebview import so failures are clearer.
    from web_interface import app, socketio

    port = int(args.port) if int(args.port) > 0 else _pick_free_port()
    url = f"http://{args.host}:{port}/"

    def run_server() -> None:
        # Run without the reloader; keep output quiet.
        socketio.run(
            app,
            host=args.host,
            port=port,
            allow_unsafe_werkzeug=True,
            use_reloader=False,
            log_output=False,
        )

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    if not _wait_http_ready(url):
        msg = f"Failed to start local dashboard server.\n\nTried URL: {url}"
        _message_box("Crypto Bot GUI", msg)
        return 1

    logger.info(f"Opening GUI window at {url}")

    # Helps Windows show a stable taskbar entry for the app.
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CryptoBot.GUI")
    except Exception:
        pass

    icon_path = _resource_path("assets/app.ico")
    icon_arg = str(icon_path) if icon_path.exists() else None

    try:
        webview.create_window(
            "Crypto Bot Dashboard",
            url,
            width=args.width,
            height=args.height,
            focus=True,
            hidden=False,
            resizable=True,
            icon=icon_arg,
        )

        # Prefer the modern WebView2 backend on Windows.
        webview.start(gui="edgechromium")
    except Exception as e:
        msg = (
            "Failed to open embedded webview window.\n\n"
            "If you see a WebView2 error, install Microsoft Edge WebView2 Runtime.\n\n"
            f"Details: {e}"
        )
        logger.exception(msg)
        _message_box("Crypto Bot GUI", msg)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
