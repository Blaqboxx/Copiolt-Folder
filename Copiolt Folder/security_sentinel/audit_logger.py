"""
audit_logger.py

Security Sentinel - Audit Logger Module

This module maintains an append-only audit trail of all security decisions.

Log fields:
- timestamp
- requesting agent
- requested action
- policy result
- reason
- trust level

MCP Integration Note:
Called by sentinel_core after every decision. Logs are immutable and
timestamped. In production, forward to SIEM or centralized logging.
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional


class LogLevel(Enum):
    """Severity levels for audit entries."""

    INFO = "INFO"
    WARNING = "WARNING"
    ALERT = "ALERT"
    CRITICAL = "CRITICAL"


@dataclass
class AuditEntry:
    """
    Single audit log entry.

    Immutable after creation. All fields required.
    """

    timestamp: str
    sequence_number: int
    session_id: str
    requesting_agent: str
    origin: str
    requested_action: str
    domain: str
    target_domain: Optional[str]
    policy_result: str
    reason: str
    trust_level: int
    trust_verified: bool
    risk_flags: list
    triggered_rule: str
    target_path: Optional[str] = None
    policy_version: str = ""
    trace_id: str = ""
    entry_hash: str = ""  # Integrity verification
    previous_hash: str = ""  # Chain linking

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    def verify_integrity(self) -> bool:
        """Verify this entry's hash matches content."""
        computed = self._compute_hash()
        return computed == self.entry_hash

    def _compute_hash(self) -> str:
        """Compute hash of entry content (excluding hash fields)."""
        content = {
            "timestamp": self.timestamp,
            "sequence_number": self.sequence_number,
            "session_id": self.session_id,
            "requesting_agent": self.requesting_agent,
            "origin": self.origin,
            "requested_action": self.requested_action,
            "domain": self.domain,
            "target_domain": self.target_domain,
            "policy_result": self.policy_result,
            "reason": self.reason,
            "trust_level": self.trust_level,
            "trust_verified": self.trust_verified,
            "risk_flags": self.risk_flags,
            "triggered_rule": self.triggered_rule,
            "target_path": self.target_path,
            "policy_version": self.policy_version,
            "trace_id": self.trace_id,
            "previous_hash": self.previous_hash,
        }
        content_str = json.dumps(content, sort_keys=True)
        return hashlib.sha256(content_str.encode()).hexdigest()[:32]


class AuditLogger:
    """
    Append-only audit logger with integrity chaining.

    DESIGN PRINCIPLES:
    - Append only: Never modify existing logs
    - Immutable: Entries are frozen after creation
    - Chained: Each entry references previous (tamper detection)
    - Structured: JSON lines format for easy parsing
    """

    def __init__(self, log_file: str = "security_audit.log") -> None:
        """
        Initialize logger.

        Args:
            log_file: Path to log file. Will be created if not exists.
        """
        self.log_path = Path(log_file)
        self._sequence = 0
        self._last_hash = "0" * 32  # Genesis hash
        self._entries: list = []

        # Initialize from existing log if present
        self._load_existing()

    def _load_existing(self) -> None:
        """Load existing log to determine sequence and last hash."""
        if not self.log_path.exists():
            return

        try:
            with open(self.log_path, "r") as f:
                for line in f:
                    if line.strip():
                        entry_data = json.loads(line)
                        self._sequence = max(
                            self._sequence, entry_data.get("sequence_number", 0)
                        )
                        self._last_hash = entry_data.get("entry_hash", self._last_hash)
                        self._entries.append(entry_data)
        except (json.JSONDecodeError, IOError) as e:
            # Log corruption detected - start new chain
            self._handle_corruption(f"Log load error: {e}")

    def _handle_corruption(self, reason: str) -> None:
        """Handle detected log corruption."""
        # Create new genesis block noting the corruption
        self._sequence += 1
        corruption_entry = AuditEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            sequence_number=self._sequence,
            session_id="SYSTEM",
            requesting_agent="audit_logger",
            origin="system",
            requested_action="log_integrity_check",
            domain="system",
            target_domain=None,
            policy_result="ALERT",
            reason=f"Log corruption detected: {reason}",
            trust_level=0,
            trust_verified=True,
            risk_flags=["LOG_CORRUPTION"],
            triggered_rule="INTEGRITY_CHECK",
            entry_hash="",  # Will be computed
            previous_hash=self._last_hash,
        )
        corruption_entry.entry_hash = corruption_entry._compute_hash()
        self._last_hash = corruption_entry.entry_hash
        self._write_entry(corruption_entry)

    def log(
        self,
        session_id: str,
        requesting_agent: str,
        origin: str,
        requested_action: str,
        domain: str,
        target_domain: Optional[str],
        policy_result: str,
        reason: str,
        trust_level: int,
        trust_verified: bool,
        risk_flags: list,
        triggered_rule: str,
        target_path: Optional[str] = None,
        policy_version: str = "",
        trace_id: str = "",
    ) -> AuditEntry:
        """
        Log a security decision.

        This is the primary interface. Creates immutable entry and appends to log.

        Args:
            All fields required for audit trail completeness

        Returns:
            The created AuditEntry

        THREAD SAFETY: This implementation assumes single-threaded use.
        For multi-threaded, add file locking.
        """
        self._sequence += 1

        entry = AuditEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            sequence_number=self._sequence,
            session_id=session_id,
            requesting_agent=requesting_agent,
            origin=origin,
            requested_action=requested_action,
            domain=domain,
            target_domain=target_domain,
            policy_result=policy_result,
            reason=reason,
            trust_level=trust_level,
            trust_verified=trust_verified,
            risk_flags=risk_flags,
            triggered_rule=triggered_rule,
            target_path=target_path,
            policy_version=policy_version,
            trace_id=trace_id,
            entry_hash="",  # Computed next
            previous_hash=self._last_hash,
        )

        # Compute hash after all fields set
        entry.entry_hash = entry._compute_hash()
        self._last_hash = entry.entry_hash

        # Write to persistent storage
        self._write_entry(entry)
        self._entries.append(entry.to_dict())

        return entry

    def _write_entry(self, entry: AuditEntry) -> None:
        """Write entry to log file."""
        # Ensure directory exists
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        # Append only - open in append mode
        with open(self.log_path, "a") as f:
            f.write(json.dumps(entry.to_dict()) + "\n")
            f.flush()  # Ensure immediate persistence

    def query(
        self,
        agent: Optional[str] = None,
        action: Optional[str] = None,
        result: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100,
    ) -> list:
        """
        Query audit log with filters.

        Read-only operation. Returns matching entries.

        Args:
            agent: Filter by requesting agent
            action: Filter by action type
            result: Filter by policy result (ALLOW, DENY, etc)
            start_time: ISO timestamp for start range
            end_time: ISO timestamp for end range
            limit: Maximum entries to return

        Returns:
            List of matching audit entries (newest first)
        """
        results = []

        # Read from memory for speed, fallback to file
        entries_to_search = self._entries if self._entries else self._read_all()

        for entry_data in reversed(entries_to_search):
            if len(results) >= limit:
                break

            # Apply filters
            if agent and entry_data.get("requesting_agent") != agent:
                continue
            if action and entry_data.get("requested_action") != action:
                continue
            if result and entry_data.get("policy_result") != result:
                continue
            if start_time and entry_data.get("timestamp", "") < start_time:
                continue
            if end_time and entry_data.get("timestamp", "") > end_time:
                continue

            results.append(entry_data)

        return results

    def _read_all(self) -> list:
        """Read all entries from log file."""
        entries = []
        if self.log_path.exists():
            with open(self.log_path, "r") as f:
                for line in f:
                    if line.strip():
                        entries.append(json.loads(line))
        return entries

    def verify_chain(self) -> tuple:
        """
        Verify integrity of entire log chain.

        Returns:
            (is_valid: bool, first_invalid_seq: Optional[int])
        """
        entries = self._read_all()

        for i, entry_data in enumerate(entries):
            entry = AuditEntry(**entry_data)

            # Verify entry hash
            if not entry.verify_integrity():
                return False, entry.sequence_number

            # Verify chain linking (skip first entry)
            if i > 0:
                expected_previous = entries[i - 1].get("entry_hash")
                if entry.previous_hash != expected_previous:
                    return False, entry.sequence_number

        return True, None

    def get_stats(self) -> Dict[str, Any]:
        """Get summary statistics of logged decisions."""
        entries = self._read_all()

        stats: Dict[str, Any] = {
            "total_entries": len(entries),
            "results": {},
            "agents": {},
            "actions": {},
            "time_range": {
                "first": entries[0].get("timestamp") if entries else None,
                "last": entries[-1].get("timestamp") if entries else None,
            },
        }

        for entry in entries:
            result = entry.get("policy_result", "UNKNOWN")
            agent = entry.get("requesting_agent", "unknown")
            action = entry.get("requested_action", "unknown")

            stats["results"][result] = stats["results"].get(result, 0) + 1
            stats["agents"][agent] = stats["agents"].get(agent, 0) + 1
            stats["actions"][action] = stats["actions"].get(action, 0) + 1

        return stats

    def export_to_json(self, output_file: str, pretty: bool = False) -> None:
        """Export entire log to JSON file."""
        entries = self._read_all()
        with open(output_file, "w") as f:
            if pretty:
                json.dump(entries, f, indent=2)
            else:
                json.dump(entries, f)


# === UTILITY FUNCTIONS ===


def create_logger(log_file: Optional[str] = None) -> AuditLogger:
    """Factory function to create configured logger."""
    if log_file:
        return AuditLogger(log_file)
    return AuditLogger()
