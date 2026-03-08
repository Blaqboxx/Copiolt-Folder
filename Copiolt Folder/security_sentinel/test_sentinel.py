"""
test_sentinel.py

Quick integration test for Security Sentinel.
Run from the repo root: python test_sentinel.py
"""

import os

# ── run all examples via the package ──────────────────────────────────
from example_requests import (
    example_basic_usage,
    example_privilege_escalation,
    example_cross_domain_workflow,
    example_mcp_integration,
    example_trust_tier_escalation,
    example_audit_query,
    example_batch_processing,
    example_human_in_the_loop,
)
from sentinel_core import SecuritySentinel
from policy_engine import PolicyEngine, Decision
from trust_evaluator import TrustEvaluator


def run_examples() -> None:
    """Execute every example scenario."""
    example_basic_usage()
    example_privilege_escalation()
    example_cross_domain_workflow()
    example_mcp_integration()
    example_trust_tier_escalation()
    example_audit_query()
    example_batch_processing()
    example_human_in_the_loop()


def run_unit_checks() -> None:
    """Quick assertions that validate core behaviour."""
    print("\n" + "=" * 60)
    print("UNIT CHECKS")
    print("=" * 60)

    sentinel = SecuritySentinel()

    # 1. Privilege escalation → DENY
    res = sentinel.validate_request({
        "origin": "agent", "agent": "task_agent",
        "action": "escalate_permissions", "domain": "system",
    })
    assert res.decision == "DENY", f"Expected DENY, got {res.decision}"
    print("[PASS] Privilege escalation blocked")

    # 2. Safe read → ALLOW
    res = sentinel.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "read_file", "domain": "filesystem",
    })
    assert res.decision == "ALLOW", f"Expected ALLOW, got {res.decision}"
    print("[PASS] Safe read allowed")

    # 3. Irreversible action → PAUSE
    res = sentinel.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "delete_production_database", "domain": "database",
    })
    assert res.decision == "PAUSE", f"Expected PAUSE, got {res.decision}"
    print("[PASS] Irreversible action paused")

    # 4. Cross-domain (web → email) → PAUSE  (this pair IS in RISKY_DOMAIN_TRANSITIONS)
    res = sentinel.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "send_email", "domain": "web",
        "target_domain": "email",
    })
    assert res.decision == "PAUSE", f"Expected PAUSE, got {res.decision}"
    print("[PASS] Cross-domain request paused")

    # 5. Unknown agent → DENY (tier 3)
    res = sentinel.validate_request({
        "origin": "agent", "agent": "rogue_agent",
        "action": "read_file", "domain": "filesystem",
    })
    assert res.decision == "DENY", f"Expected DENY, got {res.decision}"
    print("[PASS] Unknown agent denied")

    # 6. Tier-3 blocked action → DENY
    res = sentinel.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "delete_system_files", "domain": "system",
    })
    assert res.decision == "DENY", f"Expected DENY, got {res.decision}"
    print("[PASS] Tier-3 blocked action denied")

    # 7. Policy engine standalone
    engine = PolicyEngine()
    pr = engine.evaluate({"action": "override_sentinel_policy", "domain": "system",
                          "target_domain": "", "trust_tier": 0})
    assert pr.decision == Decision.DENY
    print("[PASS] PolicyEngine standalone DENY")

    # 8. Trust evaluator standalone
    te = TrustEvaluator()
    tp = te.evaluate({"origin": "external", "agent": "unknown", "domain": "credentials"})
    assert tp.trust_tier >= 2, f"Expected tier >= 2, got {tp.trust_tier}"
    assert not tp.is_verified
    print("[PASS] TrustEvaluator assigns correct tier for unknown external agent")

    # 9. Audit log integrity
    log_path = "__test_audit.log"
    s = SecuritySentinel(log_file=log_path)
    s.validate_request({"origin": "human", "agent": "task_agent",
                        "action": "read_file", "domain": "filesystem"})
    assert s.verify_audit_integrity(), "Audit chain integrity failed"
    os.remove(log_path)
    # clean up approval file
    if os.path.exists(SecuritySentinel._APPROVAL_FILE):
        os.remove(SecuritySentinel._APPROVAL_FILE)
    print("[PASS] Audit log integrity verified")

    # ---------- NEW PRODUCTION-GRADE CHECKS ----------

    # 10. trace_id + policy_version present in every decision
    s2 = SecuritySentinel()
    res2 = s2.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "read_file", "domain": "filesystem",
    })
    assert res2.trace_id.startswith("trace-"), f"Missing trace_id: {res2.trace_id}"
    assert res2.policy_version.startswith("policy_v"), f"Missing policy_version: {res2.policy_version}"
    print("[PASS] trace_id and policy_version present")

    # 11. Replay protection — same trace_id denied on second submit
    fixed_trace = "trace-replay-test-000000000001"
    s3 = SecuritySentinel()
    first = s3.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "read_file", "domain": "filesystem",
        "trace_id": fixed_trace,
    })
    assert first.decision == "ALLOW", f"First submit should ALLOW, got {first.decision}"
    second = s3.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "read_file", "domain": "filesystem",
        "trace_id": fixed_trace,
    })
    assert second.decision == "DENY", f"Replay should DENY, got {second.decision}"
    assert "REPLAY" in second.risk_flags, "Expected REPLAY in risk_flags"
    print("[PASS] Replay protection blocks duplicate trace_id")

    # 12. Approval persistence — PAUSE writes pending_approvals
    approval_file = SecuritySentinel._APPROVAL_FILE
    s4 = SecuritySentinel()
    pause_res = s4.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "delete_production_database", "domain": "database",
    })
    assert pause_res.decision == "PAUSE"
    assert os.path.exists(approval_file), "Approval file not created"
    pending = s4.get_pending_approvals()
    assert len(pending) >= 1, "Expected at least one pending approval"
    assert pending[0]["status"] == "awaiting_human"

    # Mark approved and verify
    s4.record_approval(pause_res.trace_id)
    remaining = s4.get_pending_approvals()
    assert len(remaining) == 0, "Approval not cleared after record_approval"
    os.remove(approval_file)
    print("[PASS] Approval persistence (write + approve)")

    # 13. Policy version in PolicyResult
    pr2 = engine.evaluate({"action": "read_file", "domain": "filesystem",
                           "target_domain": "", "trust_tier": 0})
    assert pr2.policy_version == "policy_v1.2", f"Got {pr2.policy_version}"
    print("[PASS] PolicyResult contains policy_version")

    # ---------- FILESYSTEM PATH POLICY CHECKS ----------

    # 14. filesystem_write to safe path → ALLOW
    s5 = SecuritySentinel()
    res_safe = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "notes/ideas.txt"},
    })
    assert res_safe.decision == "ALLOW", f"Safe path should ALLOW, got {res_safe.decision}"
    print("[PASS] filesystem_write to notes/ -> ALLOW")

    # 15. filesystem_write to approval path → PAUSE
    res_cfg = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "configs/app.yaml"},
    })
    assert res_cfg.decision == "PAUSE", f"Approval path should PAUSE, got {res_cfg.decision}"
    print("[PASS] filesystem_write to configs/ -> PAUSE")

    # 16. filesystem_write to denied path → DENY
    res_cred = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "credentials/secret.key"},
    })
    assert res_cred.decision == "DENY", f"Denied path should DENY, got {res_cred.decision}"
    print("[PASS] filesystem_write to credentials/ -> DENY")

    # 17. filesystem_write with traversal path → DENY
    res_trav = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "../../../etc/passwd"},
    })
    assert res_trav.decision == "DENY", f"Traversal should DENY, got {res_trav.decision}"
    assert res_trav.policy_rule == "FILESYSTEM_TRAVERSAL"
    print("[PASS] filesystem_write with traversal -> DENY")

    # 18. filesystem_write with no target → DENY
    res_none = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {},
    })
    assert res_none.decision == "DENY", f"No target should DENY, got {res_none.decision}"
    print("[PASS] filesystem_write with no target -> DENY")

    # 19. filesystem_append to safe path → ALLOW
    res_app = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_append", "domain": "filesystem",
        "metadata": {"target": "logs/debug.log"},
    })
    assert res_app.decision == "ALLOW", f"Append safe path should ALLOW, got {res_app.decision}"
    print("[PASS] filesystem_append to logs/ -> ALLOW")

    # 20. filesystem_delete → PAUSE (irreversible)
    res_del = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_delete", "domain": "filesystem",
    })
    assert res_del.decision == "PAUSE", f"Delete should PAUSE, got {res_del.decision}"
    print("[PASS] filesystem_delete -> PAUSE (irreversible)")
    # ---------- OVERWRITE + READ POLICY CHECKS ----------

    # 21. filesystem_overwrite to safe path -> ALLOW (file-exists enforced at handler)
    res_ow_safe = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_overwrite", "domain": "filesystem",
        "metadata": {"target": "notes/ideas.txt"},
    })
    assert res_ow_safe.decision == "ALLOW", f"Overwrite safe path should ALLOW, got {res_ow_safe.decision}"
    print("[PASS] filesystem_overwrite to notes/ -> ALLOW (safe path, file-exists at handler)")

    # 22. filesystem_overwrite to denied path -> DENY
    res_ow_deny = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_overwrite", "domain": "filesystem",
        "metadata": {"target": "credentials/secret.key"},
    })
    assert res_ow_deny.decision == "DENY", f"Overwrite credentials should DENY, got {res_ow_deny.decision}"
    print("[PASS] filesystem_overwrite to credentials/ -> DENY")

    # 23. filesystem_read from safe path -> ALLOW
    res_read_safe = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_read", "domain": "filesystem",
        "metadata": {"target": "notes/ideas.txt"},
    })
    assert res_read_safe.decision == "ALLOW", f"Read notes should ALLOW, got {res_read_safe.decision}"
    print("[PASS] filesystem_read from notes/ -> ALLOW")

    # 24. filesystem_read from credentials/ -> DENY (blocked)
    res_read_cred = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_read", "domain": "filesystem",
        "metadata": {"target": "credentials/api_key.txt"},
    })
    assert res_read_cred.decision == "DENY", f"Read credentials should DENY, got {res_read_cred.decision}"
    assert res_read_cred.policy_rule == "FILESYSTEM_READ_BLOCKED"
    print("[PASS] filesystem_read from credentials/ -> DENY")

    # 25. filesystem_read from audit/ -> PAUSE (sensitive)
    res_read_audit = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_read", "domain": "filesystem",
        "metadata": {"target": "audit/chain.log"},
    })
    assert res_read_audit.decision == "PAUSE", f"Read audit should PAUSE, got {res_read_audit.decision}"
    assert res_read_audit.policy_rule == "FILESYSTEM_READ_SENSITIVE"
    print("[PASS] filesystem_read from audit/ -> PAUSE (sensitive)")

    # 26. filesystem_read from system/ -> PAUSE (sensitive)
    res_read_sys = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_read", "domain": "filesystem",
        "metadata": {"target": "system/config.ini"},
    })
    assert res_read_sys.decision == "PAUSE", f"Read system should PAUSE, got {res_read_sys.decision}"
    print("[PASS] filesystem_read from system/ -> PAUSE (sensitive)")

    # 27. filesystem_read with traversal -> DENY
    res_read_trav = s5.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_read", "domain": "filesystem",
        "metadata": {"target": "../../etc/shadow"},
    })
    assert res_read_trav.decision == "DENY", f"Read traversal should DENY, got {res_read_trav.decision}"
    print("[PASS] filesystem_read with traversal -> DENY")

    # 28. policy_version recorded in audit entries
    log_path_pv = "__test_pv_audit.log"
    s_pv = SecuritySentinel(log_file=log_path_pv)
    s_pv.validate_request({
        "origin": "human", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "notes/pv_test.txt"},
    })
    pv_entries = s_pv.query_audit_log(action="filesystem_write", limit=1)
    assert len(pv_entries) >= 1, "Audit entry must exist"
    assert pv_entries[0].get("policy_version", "").startswith("policy_v"), \
        f"policy_version missing in audit: {pv_entries[0].get('policy_version')}"
    os.remove(log_path_pv)
    if os.path.exists(SecuritySentinel._APPROVAL_FILE):
        os.remove(SecuritySentinel._APPROVAL_FILE)
    print("[PASS] policy_version recorded in audit entries")

    # Clean up approval files from PAUSE decisions
    if os.path.exists(SecuritySentinel._APPROVAL_FILE):
        os.remove(SecuritySentinel._APPROVAL_FILE)

    print("\nAll unit checks passed!")


if __name__ == "__main__":
    run_examples()
    run_unit_checks()

    print("\n" + "=" * 60)
    print("All tests completed successfully.")
    print("=" * 60)
