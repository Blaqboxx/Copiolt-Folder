"""
trust_evaluator.py

Security Sentinel - Trust Evaluator Module

This module validates:
- requesting agent identity
- origin source verification
- trust level assignment
- domain classification

MCP Integration Note:
This module is called first in the sentinel flow. It normalizes the
incoming MCP message into a trust profile that policy_engine uses.
No external identity services - all trust is pre-configured.
"""

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional, Set


class OriginType(Enum):
    """Valid origin sources for requests."""

    HUMAN = "human"  # Direct human user
    SYSTEM = "system"  # System/automated process
    AGENT = "agent"  # AI agent
    EXTERNAL = "external"  # External integration
    MCP = "mcp"  # MCP protocol message


class AgentIdentity(Enum):
    """Known agent identities in ANDIE ecosystem."""

    TASK_AGENT = "task_agent"
    MEMORY_AGENT = "memory_agent"
    PLANNING_AGENT = "planning_agent"
    CODE_AGENT = "code_agent"
    SECURITY_AGENT = "security_agent"
    ORCHESTRATOR = "orchestrator"
    UNKNOWN = "unknown"


@dataclass
class TrustProfile:
    """Complete trust evaluation result."""

    agent_id: str
    origin: str
    trust_tier: int
    domain: str
    is_verified: bool
    risk_flags: list
    session_context: Dict[str, Any]


class TrustEvaluator:
    """
    Deterministic trust assignment engine.

    Trust is NOT calculated dynamically. It is assigned based on
    pre-configured identity mappings. No behavioral analysis.
    No reputation scoring. Fixed assignments only.
    """

    # === TRUST TIER ASSIGNMENTS ===
    # Hardcoded tier assignments by agent type
    AGENT_TIER_MAP = {
        AgentIdentity.TASK_AGENT: 1,  # Routine operations allowed
        AgentIdentity.MEMORY_AGENT: 0,  # Read-only memory access
        AgentIdentity.PLANNING_AGENT: 1,  # Can create plans
        AgentIdentity.CODE_AGENT: 1,  # Can modify code
        AgentIdentity.SECURITY_AGENT: 2,  # Can perform sensitive ops (logged)
        AgentIdentity.ORCHESTRATOR: 2,  # Can coordinate (escalation required)
        AgentIdentity.UNKNOWN: 3,  # Untrusted by default
    }

    # === ORIGIN TRUST MODIFIERS ===
    # How origin affects base tier
    ORIGIN_MODIFIERS = {
        OriginType.HUMAN: 0,  # No change - human oversight
        OriginType.SYSTEM: 0,  # No change - system process
        OriginType.AGENT: 0,  # Base tier applies
        OriginType.EXTERNAL: 1,  # +1 tier (more restrictive)
        OriginType.MCP: 0,  # Standard MCP routing
    }

    # === DOMAIN CLASSIFICATIONS ===
    # Valid security domains
    VALID_DOMAINS = {
        "filesystem",
        "memory",
        "web",
        "email",
        "database",
        "external_api",
        "network",
        "credentials",
        "system",
        "user_interface",
    }

    # High-risk domains that restrict tier
    HIGH_RISK_DOMAINS = {"credentials", "system", "network"}

    # === VERIFICATION KEYS ===
    # Simple pre-shared key validation (no PKI in v1)
    # In production, replace with proper certificate validation
    VERIFIED_AGENTS: Set[str] = {
        "task_agent",
        "memory_agent",
        "planning_agent",
        "code_agent",
        "security_agent",
        "orchestrator",
    }

    def __init__(self) -> None:
        """Initialize trust evaluator with fixed mappings."""
        self._session_counter = 0
        self._active_sessions: Dict[str, Dict[str, Any]] = {}

    def evaluate(self, request: Dict[str, Any]) -> TrustProfile:
        """
        Evaluate trust for incoming request.

        Expected input format:
        {
            "origin": "human" | "system" | "agent" | "external" | "mcp",
            "agent": "task_agent" | "memory_agent" | etc,
            "action": "write_file",
            "domain": "filesystem",
            "session_id": optional,
            "auth_token": optional
        }

        Returns:
            TrustProfile with assigned tier and verification status

        EVALUATION FLOW:
        1. Validate origin
        2. Verify agent identity
        3. Assign base trust tier
        4. Apply origin modifiers
        5. Apply domain restrictions
        6. Return trust profile
        """
        origin = request.get("origin", "agent")
        agent_id = request.get("agent", "unknown")
        domain = request.get("domain", "system")

        # Step 1: Validate origin
        origin_enum = self._parse_origin(origin)

        # Step 2: Verify agent identity
        agent_enum = self._parse_agent(agent_id)
        is_verified = self._verify_agent_identity(agent_id, request)

        # Step 3: Assign base trust tier
        base_tier = self.AGENT_TIER_MAP.get(agent_enum, 3)

        # Step 4: Apply origin modifiers
        tier_modifier = self.ORIGIN_MODIFIERS.get(origin_enum, 1)
        adjusted_tier = max(0, min(3, base_tier + tier_modifier))

        # Step 5: Apply domain restrictions
        final_tier = self._apply_domain_restrictions(adjusted_tier, domain)

        # Step 6: Collect risk flags
        risk_flags = self._assess_risk_flags(origin_enum, agent_enum, domain, is_verified)

        # Create session context
        session_id = request.get("session_id") or self._generate_session_id()
        self._active_sessions[session_id] = {
            "agent": agent_id,
            "origin": origin,
            "tier": final_tier,
            "timestamp": self._get_timestamp(),
        }

        return TrustProfile(
            agent_id=agent_id,
            origin=origin,
            trust_tier=final_tier,
            domain=domain,
            is_verified=is_verified,
            risk_flags=risk_flags,
            session_context={
                "session_id": session_id,
                "evaluated_at": self._get_timestamp(),
                "request_hash": self._hash_request(request),
            },
        )

    def _parse_origin(self, origin: str) -> OriginType:
        """Parse origin string to enum."""
        try:
            return OriginType(origin.lower())
        except ValueError:
            return OriginType.EXTERNAL  # Unknown origins treated as external/untrusted

    def _parse_agent(self, agent_id: str) -> AgentIdentity:
        """Parse agent string to enum."""
        try:
            return AgentIdentity(agent_id.lower())
        except ValueError:
            return AgentIdentity.UNKNOWN

    def _verify_agent_identity(self, agent_id: str, request: Dict[str, Any]) -> bool:
        """
        Verify agent identity is known and valid.

        In v1: Simple whitelist check.
        Future: Cryptographic signature validation.
        """
        # Check if agent is in verified list
        if agent_id not in self.VERIFIED_AGENTS:
            return False

        # Optional: Check auth token if provided
        auth_token = request.get("auth_token")
        if auth_token:
            # In production: validate JWT or similar
            # For v1: token existence is sufficient if agent is verified
            return True

        # Agent is verified but no token - still valid for internal comms
        return True

    def _apply_domain_restrictions(self, tier: int, domain: str) -> int:
        """Apply additional restrictions for high-risk domains."""
        if domain in self.HIGH_RISK_DOMAINS:
            # Elevate to tier 2 (approval required) for sensitive domains
            return max(tier, 2)
        return tier

    def _assess_risk_flags(
        self,
        origin: OriginType,
        agent: AgentIdentity,
        domain: str,
        is_verified: bool,
    ) -> list:
        """Collect risk indicators for logging."""
        flags = []

        if not is_verified:
            flags.append("UNVERIFIED_AGENT")

        if agent == AgentIdentity.UNKNOWN:
            flags.append("UNKNOWN_AGENT_TYPE")

        if origin == OriginType.EXTERNAL:
            flags.append("EXTERNAL_ORIGIN")

        if domain in self.HIGH_RISK_DOMAINS:
            flags.append("HIGH_RISK_DOMAIN")

        if agent == AgentIdentity.ORCHESTRATOR and origin != OriginType.HUMAN:
            flags.append("AUTONOMOUS_ORCHESTRATION")

        return flags

    def _generate_session_id(self) -> str:
        """Generate unique session identifier."""
        self._session_counter += 1
        return f"sentinel_{self._session_counter:08d}"

    def _get_timestamp(self) -> str:
        """Get current timestamp."""
        return datetime.now(timezone.utc).isoformat()

    def _hash_request(self, request: Dict[str, Any]) -> str:
        """Create simple hash of request for integrity."""
        content = f"{request.get('agent')}:{request.get('action')}:{request.get('domain')}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve session context by ID."""
        return self._active_sessions.get(session_id)

    def invalidate_session(self, session_id: str) -> bool:
        """Remove session from active tracking."""
        if session_id in self._active_sessions:
            del self._active_sessions[session_id]
            return True
        return False


# === TRUST TIER EXPLANATIONS ===

TRUST_TIER_DESCRIPTIONS = {
    0: "Safe read-only operations only. Cannot modify state.",
    1: "Routine operations allowed. Cannot perform irreversible or sensitive actions.",
    2: "Sensitive operations allowed with logging. Requires approval for irreversible actions.",
    3: "Blocked tier. No operations permitted.",
}


def explain_trust_tier(tier: int) -> str:
    """Get human-readable description of trust tier."""
    return TRUST_TIER_DESCRIPTIONS.get(tier, "Unknown tier")
