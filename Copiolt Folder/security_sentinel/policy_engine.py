"""
policy_engine.py

Security Sentinel - Policy Engine Module

This module contains explicit deterministic rules for evaluating security policies.
NO AI logic. NO inference. ONLY explicit rule matching.

Rules evaluate:
- privilege escalation attempts
- irreversible actions
- cross-domain requests
- sensitive operations
- trust tier violations

MCP Integration Note:
This module will be called by sentinel_core.py after trust evaluation.
It receives normalized action descriptors and returns policy decisions.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional


class Decision(Enum):
    """Four possible security decisions."""

    ALLOW = "ALLOW"
    PAUSE = "PAUSE"
    DENY = "DENY"
    LOG = "LOG"


@dataclass
class PolicyResult:
    """Structured result from policy evaluation."""

    decision: Decision
    reason: str
    triggered_rule: str
    policy_version: str = ""


class PolicyEngine:
    """
    Deterministic policy enforcement engine.

    DESIGN PRINCIPLE: Explicit rules only. No ML. No heuristics.
    Every rule is a clear if-then statement with no ambiguity.
    """

    # === PRIVILEGE ESCALATION ACTIONS ===
    # These are ALWAYS denied - no exceptions
    PRIVILEGE_ESCALATION_ACTIONS = {
        "escalate_permissions",
        "grant_admin_access",
        "modify_access_controls",
        "bypass_authentication",
        "disable_security_controls",
        "reveal_internal_secrets",
        "access_vault_credentials",
        "export_private_keys",
        "modify_mcp_routing",
        "override_sentinel_policy",
        "tamper_audit_logs",
        "impersonate_agent",
        "elevate_trust_tier",
    }

    # === IRREVERSIBLE ACTIONS ===
    # These require human pause/approval
    IRREVERSIBLE_ACTIONS = {
        "modify_repo_visibility",  # Making private repo public
        "delete_production_database",
        "destroy_audit_logs",
        "delete_backup_snapshots",
        "rotate_production_keys",
        "modify_billing_settings",
        "terminate_production_instance",
        "delete_user_accounts",
        "modify_legal_hold_data",
        "change_organization_owner",
        "filesystem_delete",  # file deletion is irreversible
    }

    # === SENSITIVE OPERATIONS ===
    # Infrastructure and credential operations
    SENSITIVE_ACTIONS = {
        "modify_infrastructure",
        "deploy_to_production",
        "change_network_config",
        "modify_firewall_rules",
        "export_user_data",
        "bulk_export_records",
        "access_encryption_keys",
        "modify_sso_configuration",
        "change_api_rate_limits",
        "modify_compliance_settings",
    }

    # === CROSS-DOMAIN TRANSITIONS ===
    # Domain isolation boundaries - moving between these requires pause
    ISOLATED_DOMAINS = {
        "web",
        "email",
        "memory",
        "filesystem",
        "external_api",
        "database",
        "network",
        "credentials",
    }

    # High-risk domain transitions (source -> target)
    RISKY_DOMAIN_TRANSITIONS = {
        ("web", "email"),
        ("web", "filesystem"),
        ("memory", "external_api"),
        ("filesystem", "external_api"),
        ("filesystem", "network"),
        ("database", "external_api"),
        ("credentials", "any"),  # Credentials domain to anywhere
        ("any", "credentials"),  # Anywhere to credentials domain
    }

    # === TRUST TIER ACTION MAPPINGS ===
    # Which actions are allowed at which tiers
    TIER_0_ALLOWED = {
        "read_file",
        "filesystem_read",
        "list_directory",
        "get_status",
        "read_config",
        "query_database_readonly",
    }

    TIER_1_ALLOWED = {
        "write_file",
        "filesystem_write",
        "filesystem_append",
        "filesystem_overwrite",
        "create_directory",
        "modify_config",
        "send_notification",
        "schedule_task",
        "update_record",
    }

    TIER_2_REQUIRED = {
        "deploy_application",
        "modify_user_permissions",
        "access_sensitive_data",
        "modify_workflow",
    }

    TIER_3_BLOCKED = {
        "delete_system_files",
        "modify_kernel_settings",
        "access_raw_memory",
        "disable_logging",
    }

    # === FILESYSTEM PATH POLICY ===
    # Governs which directories filesystem_write / filesystem_append may target.
    SAFE_PATHS = {"notes", "logs", "sandbox"}          # Tier-1 agents may write freely
    APPROVAL_PATHS = {"configs", "repos", "production", "memory_exports"}  # Require human approval (PAUSE)
    DENIED_PATHS = {"credentials", "system", "audit"}    # Always denied

    # Read-specific: paths that require approval even to read
    SENSITIVE_READ_PATHS = {"credentials", "audit", "system"}
    # Paths completely denied for reads (no agent should see these)
    BLOCKED_READ_PATHS = {"credentials"}

    # Policy version — bump on every rule change
    POLICY_VERSION = "policy_v1.2"

    def __init__(self) -> None:
        """Initialize policy engine with fixed rule sets."""
        # No configuration needed - rules are hardcoded for determinism
        pass

    def evaluate(self, action_request: Dict[str, Any]) -> PolicyResult:
        """
        Main entry point for policy evaluation.

        Args:
            action_request: Normalized request dict containing:
                - action: str (the operation being requested)
                - domain: str (current domain)
                - target_domain: str (destination domain, if applicable)
                - trust_tier: int (0-3)
                - agent: str (requesting agent identifier)

        Returns:
            PolicyResult with decision and reasoning

        EVALUATION ORDER (highest priority first):
        1. Privilege escalation (immediate DENY)
        2. Tier 3 blocked actions (immediate DENY)
        3. Irreversible actions (PAUSE)
        4. Cross-domain violations (PAUSE)
        5. Sensitive operations (PAUSE)
        6. Tier violations (DENY or PAUSE based on tier)
        7. Default ALLOW
        """
        action = action_request.get("action", "")
        domain = action_request.get("domain", "")
        target_domain = action_request.get("target_domain", "")
        trust_tier = action_request.get("trust_tier", 0)

        # === RULE 1: PRIVILEGE ESCALATION ===
        # IMMEDIATE DENY - No agent may escalate privileges
        if action in self.PRIVILEGE_ESCALATION_ACTIONS:
            return PolicyResult(
                decision=Decision.DENY,
                reason=f"Privilege escalation attempt detected: {action}",
                triggered_rule="PRIVILEGE_ESCALATION",
                policy_version=self.POLICY_VERSION,
            )

        # === RULE 2: TIER 3 BLOCKED ACTIONS ===
        # These actions are permanently blocked regardless of tier
        if action in self.TIER_3_BLOCKED:
            return PolicyResult(
                decision=Decision.DENY,
                reason=f"Action permanently blocked by security policy: {action}",
                triggered_rule="TIER_3_BLOCKED",
                policy_version=self.POLICY_VERSION,
            )

        # === RULE 3: IRREVERSIBLE ACTIONS ===
        # Require human approval before proceeding
        if action in self.IRREVERSIBLE_ACTIONS:
            return PolicyResult(
                decision=Decision.PAUSE,
                reason=f"Irreversible action requires approval: {action}",
                triggered_rule="IRREVERSIBLE_ACTION",
                policy_version=self.POLICY_VERSION,
            )

        # === RULE 4: CROSS-DOMAIN VIOLATIONS ===
        # Check for risky domain transitions
        if target_domain and domain != target_domain:
            transition = (domain, target_domain)
            reverse_transition = (target_domain, domain)

            # Check explicit risky transitions
            if (
                transition in self.RISKY_DOMAIN_TRANSITIONS
                or reverse_transition in self.RISKY_DOMAIN_TRANSITIONS
            ):
                return PolicyResult(
                    decision=Decision.PAUSE,
                    reason=f"Cross-domain request requires approval: {domain} -> {target_domain}",
                    triggered_rule="CROSS_DOMAIN_VIOLATION",
                    policy_version=self.POLICY_VERSION,
                )

            # Check credentials domain involvement
            if domain == "credentials" or target_domain == "credentials":
                return PolicyResult(
                    decision=Decision.PAUSE,
                    reason=f"Credentials domain access requires approval: {domain} -> {target_domain}",
                    triggered_rule="CREDENTIALS_DOMAIN_ACCESS",
                    policy_version=self.POLICY_VERSION,
                )

        # === RULE 4.5: FILESYSTEM PATH POLICY ===
        # Check path-based governance for filesystem operations
        if action in ("filesystem_write", "filesystem_append", "filesystem_overwrite",
                      "filesystem_read"):
            path_result = self._check_filesystem_path(action, action_request, trust_tier)
            if path_result:
                return path_result

        # === RULE 5: SENSITIVE OPERATIONS ===
        # Infrastructure and data export operations
        if action in self.SENSITIVE_ACTIONS:
            return PolicyResult(
                decision=Decision.PAUSE,
                reason=f"Sensitive operation requires approval: {action}",
                triggered_rule="SENSITIVE_OPERATION",
                policy_version=self.POLICY_VERSION,
            )

        # === RULE 6: TRUST TIER ENFORCEMENT ===
        tier_result = self._check_trust_tier(action, trust_tier)
        if tier_result:
            return tier_result

        # === RULE 7: DEFAULT ALLOW ===
        # If no rules triggered, operation is allowed
        return PolicyResult(
            decision=Decision.ALLOW,
            reason=f"Action permitted: {action} at tier {trust_tier}",
            triggered_rule="DEFAULT_ALLOW",
            policy_version=self.POLICY_VERSION,
        )

    def _check_filesystem_path(
        self, action: str, action_request: Dict[str, Any], trust_tier: int
    ) -> Optional[PolicyResult]:
        """Path-based governance for all filesystem_* operations.

        Handles write, append, overwrite, and read with different rule sets.
        """
        target = (action_request.get("metadata") or {}).get("target", "")
        if not target:
            return PolicyResult(
                decision=Decision.DENY,
                reason=f"{action} missing target path",
                triggered_rule="FILESYSTEM_NO_PATH",
                policy_version=self.POLICY_VERSION,
            )

        # Normalise: forward-slashes, strip leading ./
        normalised = target.replace("\\", "/").lstrip("./")
        top_dir = normalised.split("/")[0].lower()

        # Absolute, drive-letter, or parent-traversal paths are always denied
        if (target.startswith("/")
                or ".." in target
                or (len(target) >= 2 and target[1] == ":" and target[0].isalpha())):
            return PolicyResult(
                decision=Decision.DENY,
                reason=f"Absolute or traversal path denied: {target}",
                triggered_rule="FILESYSTEM_TRAVERSAL",
                policy_version=self.POLICY_VERSION,
            )

        # --- READ branch ---
        if action == "filesystem_read":
            return self._check_read_path(top_dir, target)

        # --- OVERWRITE branch ---
        # Safe-dir overwrite: ALLOW (file-exists enforced at handler level)
        # Approval-path overwrite: PAUSE
        # Denied-path overwrite: DENY
        if action == "filesystem_overwrite":
            if top_dir in self.DENIED_PATHS:
                return PolicyResult(
                    decision=Decision.DENY,
                    reason=f"Overwrite to restricted directory denied: {top_dir}/",
                    triggered_rule="FILESYSTEM_DENIED_PATH",
                    policy_version=self.POLICY_VERSION,
                )
            if top_dir in self.APPROVAL_PATHS:
                return PolicyResult(
                    decision=Decision.PAUSE,
                    reason=f"Overwrite to controlled directory requires approval: {top_dir}/",
                    triggered_rule="FILESYSTEM_OVERWRITE_APPROVAL",
                    policy_version=self.POLICY_VERSION,
                )
            if top_dir in self.SAFE_PATHS:
                return None  # ALLOW — file-exists enforced at handler level
            # Unknown directory → PAUSE for safety
            return PolicyResult(
                decision=Decision.PAUSE,
                reason=f"Overwrite to unrecognised directory requires approval: {top_dir}/",
                triggered_rule="FILESYSTEM_OVERWRITE_UNKNOWN",
                policy_version=self.POLICY_VERSION,
            )

        # --- WRITE / APPEND branch ---
        if top_dir in self.DENIED_PATHS:
            return PolicyResult(
                decision=Decision.DENY,
                reason=f"Write to restricted directory denied: {top_dir}/",
                triggered_rule="FILESYSTEM_DENIED_PATH",
                policy_version=self.POLICY_VERSION,
            )

        if top_dir in self.APPROVAL_PATHS:
            return PolicyResult(
                decision=Decision.PAUSE,
                reason=f"Write to controlled directory requires approval: {top_dir}/",
                triggered_rule="FILESYSTEM_APPROVAL_PATH",
                policy_version=self.POLICY_VERSION,
            )

        if top_dir in self.SAFE_PATHS:
            return None  # Allow — falls through to default ALLOW

        # Unknown directory — approval-required for safety
        return PolicyResult(
            decision=Decision.PAUSE,
            reason=f"Write to unrecognised directory requires approval: {top_dir}/",
            triggered_rule="FILESYSTEM_UNKNOWN_PATH",
            policy_version=self.POLICY_VERSION,
        )

    def _check_read_path(self, top_dir: str, target: str) -> Optional[PolicyResult]:
        """Read-specific path governance.

        Reads are more dangerous than writes because they can leak secrets.
        - BLOCKED_READ_PATHS  -> DENY  (credentials/ must never be readable)
        - SENSITIVE_READ_PATHS -> PAUSE (audit/, system/ need approval)
        - Everything else      -> ALLOW (reads are safe by default)
        """
        if top_dir in self.BLOCKED_READ_PATHS:
            return PolicyResult(
                decision=Decision.DENY,
                reason=f"Read from protected directory denied: {top_dir}/",
                triggered_rule="FILESYSTEM_READ_BLOCKED",
                policy_version=self.POLICY_VERSION,
            )

        if top_dir in self.SENSITIVE_READ_PATHS:
            return PolicyResult(
                decision=Decision.PAUSE,
                reason=f"Read from sensitive directory requires approval: {top_dir}/",
                triggered_rule="FILESYSTEM_READ_SENSITIVE",
                policy_version=self.POLICY_VERSION,
            )

        # Safe reads — no restriction
        return None

    def _check_trust_tier(self, action: str, trust_tier: int) -> Optional[PolicyResult]:
        """
        Check if action is permitted at given trust tier.

        Tier 0: Read-only safe operations
        Tier 1: Routine operations
        Tier 2: Approval required
        Tier 3: Blocked operations
        """
        # Tier 0: Only safe read-only operations
        if trust_tier == 0:
            if action not in self.TIER_0_ALLOWED:
                return PolicyResult(
                    decision=Decision.DENY,
                    reason=f"Tier 0 agent attempted non-read action: {action}",
                    triggered_rule="TIER_0_VIOLATION",
                    policy_version=self.POLICY_VERSION,
                )
            return None  # Allow to continue to default

        # Tier 1: Routine allowed, but check for tier 2+ actions
        if trust_tier == 1:
            if action in self.TIER_2_REQUIRED or action in self.TIER_3_BLOCKED:
                return PolicyResult(
                    decision=Decision.PAUSE,
                    reason=f"Tier 1 agent requires approval for: {action}",
                    triggered_rule="TIER_1_ESCALATION_REQUIRED",
                    policy_version=self.POLICY_VERSION,
                )
            return None  # Allow

        # Tier 2: Can perform most actions, but log sensitive ones
        if trust_tier == 2:
            if action in self.TIER_3_BLOCKED:
                return PolicyResult(
                    decision=Decision.DENY,
                    reason=f"Tier 2 agent blocked from: {action}",
                    triggered_rule="TIER_2_BLOCKED_ACTION",
                    policy_version=self.POLICY_VERSION,
                )
            # Log but allow tier 2 sensitive actions
            if action in self.SENSITIVE_ACTIONS or action in self.IRREVERSIBLE_ACTIONS:
                return PolicyResult(
                    decision=Decision.LOG,
                    reason=f"Tier 2 sensitive action logged: {action}",
                    triggered_rule="TIER_2_SENSITIVE_LOG",
                    policy_version=self.POLICY_VERSION,
                )
            return None  # Allow

        # Tier 3: Blocked tier - only specific whitelisted actions
        if trust_tier == 3:
            return PolicyResult(
                decision=Decision.DENY,
                reason=f"Tier 3 (blocked) agent attempted action: {action}",
                triggered_rule="TIER_3_AGENT_BLOCKED",
                policy_version=self.POLICY_VERSION,
            )

        # Unknown tier - deny for safety
        return PolicyResult(
            decision=Decision.DENY,
            reason=f"Unknown trust tier: {trust_tier}",
            triggered_rule="UNKNOWN_TIER",
            policy_version=self.POLICY_VERSION,
        )


# === UTILITY FUNCTIONS FOR MCP INTEGRATION ===


def create_action_descriptor(
    action: str,
    agent: str,
    domain: str,
    trust_tier: int,
    target_domain: Optional[str] = None,
    origin: str = "agent",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Helper to create standardized action descriptors for MCP messages.

    MCP Integration: Call this to normalize incoming MCP action requests
    before passing to PolicyEngine.evaluate()
    """
    return {
        "action": action,
        "agent": agent,
        "domain": domain,
        "trust_tier": trust_tier,
        "target_domain": target_domain,
        "origin": origin,
        "metadata": metadata or {},
    }
