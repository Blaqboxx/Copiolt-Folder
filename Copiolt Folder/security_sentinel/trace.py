"""
trace.py — Unified trace-ID generation for the ANDIE / V.A.L / Sentinel stack.

Architecture law:
  No component may create an action without inheriting an existing trace_id
  or generating one.

Import from any project:
    from trace import generate_trace_id, inherit_or_create
"""

import uuid
from datetime import datetime, timezone


def generate_trace_id() -> str:
    """Create a new globally-unique trace identifier."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    return f"trace-{ts}-{uuid.uuid4().hex[:12]}"


def inherit_or_create(existing: str | None) -> str:
    """Return *existing* trace_id if truthy, otherwise mint a new one."""
    if existing:
        return existing
    return generate_trace_id()
