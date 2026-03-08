"""
sentinel_core.py

Security Sentinel - Core Validator Module

Central coordinator that orchestrates the security validation flow.

FLOW:
request arrives
 |
trust evaluator (identity verification)
 |
policy engine (rule evaluation)
 |
decision returned
 |
audit logger writes event

MCP Integration Note:
This is the entry point for MCP messages. The validate_request() method
accepts raw MCP action descriptors and returns structured decisions.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from audit_logger import create_logger
from policy_engine import PolicyEngine, create_action_descriptor
from trace import inherit_or_create
from trust_evaluator import TrustEvaluator


@dataclass
class SentinelDecision:
    """
    Standardized output format for all security decisions.

    This is the contract that MCP and agents consume.
    """

    decision: str  # "ALLOW", "PAUSE", "DENY", "LOG"
    reason: str
    trust_level: int
    session_id: str
    request_hash: str
    timestamp: str
    policy_rule: str
    risk_flags: list
    trace_id: str = ""
    policy_version: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "decision": self.decision,
            "reason": self.reason,
            "trust_level": self.trust_level,
            "session_id": self.session_id,
            "request_hash": self.request_hash,
            "timestamp": self.timestamp,
            "policy_rule": self.policy_rule,
            "risk_flags": self.risk_flags,
            "trace_id": self.trace_id,
            "policy_version": self.policy_version,
        }

    def to_json(self) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


class SecuritySentinel:
    """
    Central security authority for ANDIE ecosystem.

    RESPONSIBILITIES:
    - Coordinate trust evaluation
    - Execute policy rules
    - Maintain audit trail
    - Replay protection (duplicate trace_id detection)
    - Approval state persistence (PAUSE decisions survive restart)
    - Return standardized decisions

    CONSTRAINTS:
    - Deterministic only
    - No autonomous decisions
    - No self-modification
    - Fixed rule sets
    """

    _APPROVAL_FILE = "pending_approvals.json"

    def __init__(self, log_file: Optional[str] = None) -> None:
        self.trust_evaluator = TrustEvaluator()
        self.policy_engine = PolicyEngine()
        self.audit_logger = create_logger(log_file) if log_file else create_logger()

        # Version info for MCP compatibility
        self.version = "1.0.0"
        self.schema_version = "sentinel-v1"

        # Replay protection — in-memory set of seen trace IDs
        self._seen_traces: set[str] = set()

        # Approval state persistence
        self._approval_path = Path(self._APPROVAL_FILE)
        self._pending_approvals: dict[str, dict] = self._load_approvals()

    # ------------------------------------------------------------------
    # Approval persistence helpers
    # ------------------------------------------------------------------

    def _load_approvals(self) -> dict[str, dict]:
        if self._approval_path.exists():
            try:
                return json.loads(self._approval_path.read_text())
            except (json.JSONDecodeError, IOError):
                return {}
        return {}

    def _save_approvals(self) -> None:
        self._approval_path.parent.mkdir(parents=True, exist_ok=True)
        self._approval_path.write_text(json.dumps(self._pending_approvals, indent=2))

    def record_approval(self, trace_id: str) -> None:
        """Mark a pending PAUSE as human-approved."""
        if trace_id in self._pending_approvals:
            self._pending_approvals[trace_id]["status"] = "approved"
            self._save_approvals()

    def get_pending_approvals(self) -> list[dict]:
        """Return all requests still awaiting human approval."""
        return [
            v for v in self._pending_approvals.values()
            if v.get("status") == "awaiting_human"
        ]

    # ------------------------------------------------------------------
    # Core validation
    # ------------------------------------------------------------------

    def validate_request(self, request: Dict[str, Any]) -> SentinelDecision:
        timestamp = datetime.now(timezone.utc).isoformat()

        # Inherit or create trace_id
        trace_id = inherit_or_create(request.get("trace_id"))

        # === REPLAY PROTECTION ===
        if trace_id in self._seen_traces:
            return SentinelDecision(
                decision="DENY",
                reason=f"Replay detected: duplicate trace_id {trace_id}",
                trust_level=0,
                session_id="",
                request_hash="",
                timestamp=timestamp,
                policy_rule="REPLAY_PROTECTION",
                risk_flags=["REPLAY"],
                trace_id=trace_id,
                policy_version=self.policy_engine.POLICY_VERSION,
            )
        self._seen_traces.add(trace_id)

        # === STEP 1: TRUST EVALUATION ===
        trust_profile = self.trust_evaluator.evaluate(request)

        # === STEP 2: POLICY EVALUATION ===
        action_descriptor = create_action_descriptor(
            action=request.get("action", ""),
            agent=request.get("agent", "unknown"),
            domain=request.get("domain", "system"),
            trust_tier=trust_profile.trust_tier,
            target_domain=request.get("target_domain"),
            origin=request.get("origin", "agent"),
            metadata=request.get("metadata", {}),
        )
        policy_result = self.policy_engine.evaluate(action_descriptor)

        # === STEP 3: AUDIT LOGGING ===
        target_path = (request.get("metadata") or {}).get("target")
        self.audit_logger.log(
            session_id=trust_profile.session_context["session_id"],
            requesting_agent=trust_profile.agent_id,
            origin=trust_profile.origin,
            requested_action=request.get("action", "unknown"),
            domain=request.get("domain", "system"),
            target_domain=request.get("target_domain"),
            policy_result=policy_result.decision.value,
            reason=policy_result.reason,
            trust_level=trust_profile.trust_tier,
            trust_verified=trust_profile.is_verified,
            risk_flags=trust_profile.risk_flags,
            triggered_rule=policy_result.triggered_rule,
            target_path=target_path,
            policy_version=policy_result.policy_version,
            trace_id=trace_id,
        )

        decision = SentinelDecision(
            decision=policy_result.decision.value,
            reason=policy_result.reason,
            trust_level=trust_profile.trust_tier,
            session_id=trust_profile.session_context["session_id"],
            request_hash=trust_profile.session_context["request_hash"],
            timestamp=timestamp,
            policy_rule=policy_result.triggered_rule,
            risk_flags=trust_profile.risk_flags,
            trace_id=trace_id,
            policy_version=policy_result.policy_version,
        )

        # === STEP 4: APPROVAL PERSISTENCE (PAUSE) ===
        if decision.decision == "PAUSE":
            self._pending_approvals[trace_id] = {
                "trace_id": trace_id,
                "action": request.get("action", ""),
                "agent": request.get("agent", "unknown"),
                "status": "awaiting_human",
                "timestamp": timestamp,
            }
            self._save_approvals()

        return decision

    def batch_validate(self, requests: list) -> list:
        """
        Validate multiple requests in sequence.

        Args:
            requests: List of request dictionaries

        Returns:
            List of SentinelDecision objects
        """
        return [self.validate_request(req) for req in requests]

    def get_audit_stats(self) -> Dict[str, Any]:
        """Retrieve audit statistics."""
        return self.audit_logger.get_stats()

    def query_audit_log(self, **filters) -> list:
        """Query audit log with filters."""
        return self.audit_logger.query(**filters)

    def verify_audit_integrity(self) -> bool:
        """Verify audit log chain integrity."""
        is_valid, _ = self.audit_logger.verify_chain()
        return is_valid


# === MCP INTEGRATION INTERFACE ===


class MCPSentinelAdapter:
    """
    Adapter for MCP protocol integration.

    Translates MCP messages to Sentinel format and back.
    """

    @staticmethod
    def parse_mcp_message(mcp_message: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert MCP message to Sentinel request format.

        Expected MCP format:
        {
            "header": {
                "message_id": "uuid",
                "source": "agent_id",
                "timestamp": "iso8601"
            },
            "payload": {
                "intent": "action_name",
                "context": {
                    "domain": "filesystem",
                    "origin": "human"
                },
                "parameters": {...}
            }
        }
        """
        header = mcp_message.get("header", {})
        payload = mcp_message.get("payload", {})
        context = payload.get("context", {})

        return {
            "origin": context.get("origin", "agent"),
            "agent": header.get("source", "unknown"),
            "action": payload.get("intent", "unknown"),
            "domain": context.get("domain", "system"),
            "target_domain": context.get("target_domain"),
            "session_id": header.get("message_id"),
            "metadata": payload.get("parameters", {}),
        }

    @staticmethod
    def create_mcp_response(sentinel_decision: SentinelDecision) -> Dict[str, Any]:
        """
        Convert Sentinel decision to MCP response format.

        MCP Response format:
        {
            "header": {
                "correlation_id": "...",
                "decision": "ALLOW|PAUSE|DENY|LOG"
            },
            "payload": {
                "authorized": bool,
                "reason": "...",
                "trust_level": int,
                "session_id": "...",
                "policy_reference": "..."
            }
        }
        """
        return {
            "header": {
                "correlation_id": sentinel_decision.session_id,
                "decision": sentinel_decision.decision,
                "timestamp": sentinel_decision.timestamp,
            },
            "payload": {
                "authorized": sentinel_decision.decision == "ALLOW",
                "reason": sentinel_decision.reason,
                "trust_level": sentinel_decision.trust_level,
                "session_id": sentinel_decision.session_id,
                "policy_reference": sentinel_decision.policy_rule,
                "risk_flags": sentinel_decision.risk_flags,
            },
        }


# === CONVENIENCE FUNCTIONS ===


def create_sentinel(log_file: Optional[str] = None) -> SecuritySentinel:
    """Factory function to create configured sentinel instance."""
    return SecuritySentinel(log_file)


def quick_validate(
    action: str, agent: str = "task_agent", origin: str = "agent"
) -> SentinelDecision:
    """
    Quick validation for testing/single actions.

    Usage:
        result = quick_validate("write_file", "task_agent", "human")
        print(result.decision)  # "ALLOW"
    """
    sentinel = SecuritySentinel()
    request = {
        "origin": origin,
        "agent": agent,
        "action": action,
        "domain": "filesystem",
    }
    return sentinel.validate_request(request)
