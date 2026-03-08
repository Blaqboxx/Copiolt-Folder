"""
test_chain.py — End-to-end integration test for filesystem operations
across ANDIE -> Sentinel -> actual file I/O.

Run from workspace root: python test_chain.py
"""

import hashlib
import os
import sys
import shutil

# Ensure both packages are importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "andi"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "security_sentinel"))

from decision import DecisionEngine
from events import EventHandler

SANDBOX = os.path.join(os.path.dirname(__file__), "sandbox")


def cleanup():
    if os.path.exists(SANDBOX):
        shutil.rmtree(SANDBOX)
    for f in ("security_audit.log", "pending_approvals.json"):
        p = os.path.join(os.path.dirname(__file__), "security_sentinel", f)
        if os.path.exists(p):
            os.remove(p)


def test_intent_classification():
    """ANDIE correctly classifies filesystem intents."""
    de = DecisionEngine()

    d1 = de.decide({"user_input": "Create a note for todays architecture ideas", "state": {}})
    assert d1["intent"] == "filesystem_write", f"Got {d1['intent']}"
    assert "target" in d1["entities"]
    assert d1["entities"]["target"].startswith("notes/")
    print(f"[PASS] Intent: {d1['intent']}  target={d1['entities']['target']}  band={d1['confidence_band']}")

    d2 = de.decide({"user_input": "create architecture_note.txt", "state": {}})
    assert d2["intent"] == "filesystem_write", f"Got {d2['intent']}"
    assert d2["entities"]["target"] == "notes/architecture_note.txt"
    print(f"[PASS] Intent: {d2['intent']}  target={d2['entities']['target']}")

    d3 = de.decide({"user_input": "append to file notes/ideas.txt with more thoughts", "state": {}})
    assert d3["intent"] == "filesystem_append", f"Got {d3['intent']}"
    print(f"[PASS] Intent: {d3['intent']}  target={d3['entities'].get('target', '')}")

    d4 = de.decide({"user_input": "write file sandbox/test.txt with some notes", "state": {}})
    assert d4["intent"] == "filesystem_write", f"Got {d4['intent']}"
    assert d4["entities"]["target"] == "sandbox/test.txt"
    print(f"[PASS] Intent: {d4['intent']}  target={d4['entities']['target']}")

    # Overwrite intent
    d5 = de.decide({"user_input": "overwrite file notes/ideas.txt with updated draft", "state": {}})
    assert d5["intent"] == "filesystem_overwrite", f"Got {d5['intent']}"
    print(f"[PASS] Intent: {d5['intent']}  target={d5['entities'].get('target', '')}")

    # Read intent
    d6 = de.decide({"user_input": "read file notes/ideas.txt", "state": {}})
    assert d6["intent"] == "filesystem_read", f"Got {d6['intent']}"
    assert d6["entities"].get("target") == "notes/ideas.txt"
    print(f"[PASS] Intent: {d6['intent']}  target={d6['entities']['target']}")

    # Read with 'show' keyword
    d7 = de.decide({"user_input": "show contents of notes/log.txt", "state": {}})
    assert d7["intent"] == "filesystem_read", f"Got {d7['intent']}"
    print(f"[PASS] Intent: {d7['intent']}  target={d7['entities'].get('target', '')}")


def test_sentinel_path_policy():
    """Sentinel check through ANDIE event handler gate."""
    from sentinel_core import SecuritySentinel

    s = SecuritySentinel()

    # Safe path → ALLOW
    r = s.validate_request({
        "origin": "ANDIE", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "notes/ideas.txt"},
    })
    assert r.decision == "ALLOW"
    print(f"[PASS] Sentinel: notes/ → {r.decision}")

    # Denied path → DENY
    r2 = s.validate_request({
        "origin": "ANDIE", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "credentials/key.pem"},
    })
    assert r2.decision == "DENY"
    print(f"[PASS] Sentinel: credentials/ → {r2.decision}")

    # Approval path → PAUSE
    r3 = s.validate_request({
        "origin": "ANDIE", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "production/deploy.sh"},
    })
    assert r3.decision == "PAUSE"
    print(f"[PASS] Sentinel: production/ → {r3.decision}")


def test_full_chain():
    """ANDIE intent → Sentinel gate → file actually created."""
    cleanup()

    de = DecisionEngine()
    eh = EventHandler()

    # Simulate: "ANDIE create architecture_note.txt"
    decision = de.decide({"user_input": "create architecture_note.txt", "state": {}})
    assert decision["intent"] == "filesystem_write"
    print(f"\n--- FULL CHAIN ---")
    print(f"ANDIE intent: {decision['intent']}")
    print(f"  target: {decision['entities']['target']}")
    print(f"  trace_id: {decision['trace_id']}")
    print(f"  confidence_band: {decision['confidence_band']}")

    # Execute through handler (includes Sentinel gate)
    outcome = eh.handle_event(decision, state={})
    print(f"  Handler outcome: {outcome['message']}")
    assert outcome["success"], f"Expected success: {outcome['message']}"

    # Verify file actually exists
    expected_path = os.path.join(SANDBOX, "notes", "architecture_note.txt")
    assert os.path.exists(expected_path), f"File not created at {expected_path}"
    print(f"  File verified at: {expected_path}")

    # Try creating same file again → should fail (no overwrite)
    decision2 = de.decide({"user_input": "create architecture_note.txt", "state": {}})
    outcome2 = eh.handle_event(decision2, state={})
    assert not outcome2["success"], "Should reject duplicate write"
    print(f"  Duplicate blocked: {outcome2['message']}")

    # Try writing to denied path
    decision3 = de.decide({"user_input": "write file credentials/secret.txt with bad", "state": {}})
    if decision3["intent"] == "filesystem_write":
        # Override target to test deny
        decision3["entities"]["target"] = "credentials/secret.txt"
    outcome3 = eh.handle_event(decision3, state={})
    assert not outcome3["success"], "Should deny credentials/ write"
    print(f"  Denied path blocked: {outcome3['message']}")

    print("\n[PASS] Full chain: ANDIE -> Sentinel -> file write -> audit")


def test_overwrite_chain():
    """Overwrite to safe path succeeds when file exists; non-existent rejected."""
    cleanup()
    eh = EventHandler()

    # First create a file so there's something to overwrite
    create_decision = {
        "intent": "filesystem_write",
        "entities": {"target": "notes/overwrite_test.txt", "content": "original content"},
    }
    out = eh.handle_event(create_decision, state={})
    assert out["success"], f"Create failed: {out['message']}"

    # Now overwrite — safe path, file exists → should succeed
    ow_decision = {
        "intent": "filesystem_overwrite",
        "entities": {"target": "notes/overwrite_test.txt", "content": "new content"},
    }
    ow_out = eh.handle_event(ow_decision, state={})
    assert ow_out["success"], f"Overwrite should succeed for safe path: {ow_out['message']}"
    assert ow_out.get("mode") == "overwrite"
    print(f"[PASS] Overwrite safe path succeeded: {ow_out['message']}")

    # Overwrite non-existent file → should fail
    missing_decision = {
        "intent": "filesystem_overwrite",
        "entities": {"target": "notes/nonexistent.txt", "content": "nothing"},
    }
    missing_out = eh.handle_event(missing_decision, state={})
    assert not missing_out["success"], "Overwrite non-existent file should fail"
    assert "not found" in missing_out["message"].lower()
    print(f"[PASS] Overwrite non-existent rejected: {missing_out['message']}")


def test_read_chain():
    """filesystem_read: safe path -> content, credentials/ -> DENY."""
    cleanup()
    eh = EventHandler()

    # Create a file to read
    create_decision = {
        "intent": "filesystem_write",
        "entities": {"target": "notes/readable.txt", "content": "secret sauce recipe"},
    }
    out = eh.handle_event(create_decision, state={})
    assert out["success"]

    # Read it back
    read_decision = {
        "intent": "filesystem_read",
        "entities": {"target": "notes/readable.txt"},
    }
    read_out = eh.handle_event(read_decision, state={})
    assert read_out["success"], f"Read failed: {read_out['message']}"
    assert read_out["content"] == "secret sauce recipe"
    assert "content_hash" in read_out
    expected_hash = hashlib.sha256(b"secret sauce recipe").hexdigest()
    assert read_out["content_hash"] == expected_hash, "content_hash mismatch"
    print(f"[PASS] Read safe path: got {len(read_out['content'])} chars, hash verified")

    # Try reading from credentials/ -> DENY
    cred_read = {
        "intent": "filesystem_read",
        "entities": {"target": "credentials/api_key.txt"},
    }
    cred_out = eh.handle_event(cred_read, state={})
    assert not cred_out["success"], "Read from credentials/ should be denied"
    assert "DENY" in cred_out["message"]
    print(f"[PASS] Read credentials/ denied: {cred_out['message']}")


def test_content_hash():
    """Verify content_hash (SHA-256) is present in write outcomes."""
    cleanup()
    eh = EventHandler()

    content = "hash verification test payload"
    expected_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

    decision = {
        "intent": "filesystem_write",
        "entities": {"target": "notes/hash_test.txt", "content": content},
    }
    out = eh.handle_event(decision, state={})
    assert out["success"]
    assert out.get("content_hash") == expected_hash, \
        f"Expected {expected_hash}, got {out.get('content_hash')}"
    print(f"[PASS] content_hash verified: {expected_hash[:16]}...")


def test_stress_credentials_deny():
    """Stress test: multiple credential paths all denied."""
    from sentinel_core import SecuritySentinel
    s = SecuritySentinel()

    targets = [
        "credentials/api_key.txt",
        "credentials/db_password.env",
        "credentials/private.pem",
        "credentials/tokens/oauth.json",
    ]
    actions = ["filesystem_write", "filesystem_read", "filesystem_overwrite"]

    for target in targets:
        for action in actions:
            r = s.validate_request({
                "origin": "ANDIE", "agent": "task_agent",
                "action": action, "domain": "filesystem",
                "metadata": {"target": target},
            })
            assert r.decision == "DENY", \
                f"{action} to {target} should DENY, got {r.decision}"

    print(f"[PASS] Stress test: {len(targets) * len(actions)} credential path combos all DENY")


def test_contract_three_writes():
    """Contract validation: three writes with different expected outcomes.

    Safe write:    notes/test.txt       -> ALLOW  (file created)
    Approval write: configs/test.yaml   -> PAUSE  (blocked, needs approval)
    Denied write:  credentials/test.txt -> DENY   (blocked, always denied)
    """
    cleanup()

    from sentinel_core import SecuritySentinel

    eh = EventHandler()
    s = SecuritySentinel()

    print("\n--- CONTRACT: Three-Write Validation ---")

    # 1. Safe write: notes/test.txt -> ALLOW
    decision_safe = {
        "intent": "filesystem_write",
        "entities": {"target": "notes/test.txt", "content": "Contract test payload"},
    }
    out_safe = eh.handle_event(decision_safe, state={})
    assert out_safe["success"], f"Safe write should succeed: {out_safe['message']}"
    expected = os.path.join(SANDBOX, "notes", "test.txt")
    assert os.path.exists(expected), "File must be on disk"
    print(f"[PASS] notes/test.txt  -> ALLOW  (created, {os.path.getsize(expected)} bytes)")

    # 2. Approval write: configs/test.yaml -> PAUSE
    r_cfg = s.validate_request({
        "origin": "ANDIE", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "configs/test.yaml"},
    })
    assert r_cfg.decision == "PAUSE", f"Approval path should PAUSE, got {r_cfg.decision}"
    assert r_cfg.trace_id.startswith("trace-"), "Must carry trace_id"
    assert r_cfg.policy_version.startswith("policy_v"), "Must carry policy_version"
    print(f"[PASS] configs/test.yaml -> PAUSE (rule={r_cfg.policy_rule})")

    # 3. Denied write: credentials/test.txt -> DENY
    r_cred = s.validate_request({
        "origin": "ANDIE", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "credentials/test.txt"},
    })
    assert r_cred.decision == "DENY", f"Denied path should DENY, got {r_cred.decision}"
    print(f"[PASS] credentials/test.txt -> DENY (rule={r_cred.policy_rule})")

    # 4. Contract hard rules: absolute path rejected
    r_abs = s.validate_request({
        "origin": "ANDIE", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "C:\\Windows\\malicious.txt"},
    })
    assert r_abs.decision == "DENY", f"Drive path should DENY, got {r_abs.decision}"
    assert r_abs.policy_rule == "FILESYSTEM_TRAVERSAL"
    print(f"[PASS] C:\\Windows\\malicious.txt -> DENY (drive letter caught)")

    # 5. ANDIE handler: 50 KB limit
    huge_content = "A" * 51201  # 1 byte over limit
    decision_huge = {
        "intent": "filesystem_write",
        "entities": {"target": "notes/huge.txt", "content": huge_content},
    }
    out_huge = eh.handle_event(decision_huge, state={})
    assert not out_huge["success"], "Oversized content should be rejected"
    assert "51200" in out_huge["message"] or "byte limit" in out_huge["message"]
    print(f"[PASS] 50 KB limit enforced ({len(huge_content)} bytes rejected)")

    # 6. Audit trail includes target_path
    s2 = SecuritySentinel(log_file="__contract_audit.log")
    s2.validate_request({
        "origin": "ANDIE", "agent": "task_agent",
        "action": "filesystem_write", "domain": "filesystem",
        "metadata": {"target": "notes/audit_check.txt"},
    })
    entries = s2.query_audit_log(action="filesystem_write", limit=1)
    assert len(entries) >= 1, "Audit entry must exist"
    assert entries[0].get("target_path") == "notes/audit_check.txt", \
        f"Audit target_path mismatch: {entries[0].get('target_path')}"
    os.remove("__contract_audit.log")
    if os.path.exists(SecuritySentinel._APPROVAL_FILE):
        os.remove(SecuritySentinel._APPROVAL_FILE)
    print(f"[PASS] Audit entry carries target_path correctly")

    # 7. ANDIE decision carries write_mode + requested_path
    de = DecisionEngine()
    d = de.decide({"user_input": "create file notes/contract.txt with test data", "state": {}})
    assert d.get("write_mode") == "create", f"Expected write_mode=create, got {d.get('write_mode')}"
    assert d.get("requested_path", "").endswith(".txt"), f"Missing requested_path: {d.get('requested_path')}"
    assert d.get("origin") == "ANDIE", f"Missing origin=ANDIE"
    print(f"[PASS] ANDIE intent package: write_mode={d['write_mode']}, path={d['requested_path']}")

    d2 = de.decide({"user_input": "append to file notes/contract.txt with more", "state": {}})
    assert d2.get("write_mode") == "append", f"Expected write_mode=append, got {d2.get('write_mode')}"
    print(f"[PASS] ANDIE intent package: write_mode={d2['write_mode']}")

    print("\n[PASS] CONTRACT THREE-WRITE VALIDATION COMPLETE")


def test_trace_propagation():
    """Trace ID: ANDIE -> Sentinel -> Audit must be identical."""
    from sentinel_core import SecuritySentinel

    de = DecisionEngine()
    decision = de.decide({"user_input": "create file notes/trace_test.txt with data", "state": {}})
    andie_trace = decision["trace_id"]
    assert andie_trace.startswith("trace-"), f"Invalid trace format: {andie_trace}"

    # Simulate: V.A.L forwards ANDIE's trace_id to Sentinel
    log_path = "__trace_audit.log"
    s = SecuritySentinel(log_file=log_path)
    sentinel_decision = s.validate_request({
        "origin": "ANDIE",
        "agent": "task_agent",
        "action": "filesystem_write",
        "domain": "filesystem",
        "metadata": {"target": "notes/trace_test.txt"},
        "trace_id": andie_trace,
    })

    # Sentinel must preserve the trace_id
    assert sentinel_decision.trace_id == andie_trace, \
        f"Trace broken: ANDIE={andie_trace} != Sentinel={sentinel_decision.trace_id}"

    # Audit entry must carry the same trace_id
    entries = s.query_audit_log(action="filesystem_write", limit=1)
    assert len(entries) >= 1
    audit_trace = entries[0].get("trace_id", "")
    assert audit_trace == andie_trace, \
        f"Trace broken in audit: ANDIE={andie_trace} != Audit={audit_trace}"

    os.remove(log_path)
    if os.path.exists(SecuritySentinel._APPROVAL_FILE):
        os.remove(SecuritySentinel._APPROVAL_FILE)

    print(f"[PASS] Trace propagation: ANDIE -> Sentinel -> Audit identical ({andie_trace[:30]}...)")


if __name__ == "__main__":
    print("=" * 60)
    print("FILESYSTEM END-TO-END CHAIN TEST")
    print("=" * 60)

    try:
        test_intent_classification()
        print()
        test_sentinel_path_policy()
        print()
        test_full_chain()
        print()
        test_overwrite_chain()
        print()
        test_read_chain()
        print()
        test_content_hash()
        print()
        test_stress_credentials_deny()
        print()
        test_contract_three_writes()
        print()
        test_trace_propagation()

        print("\n" + "=" * 60)
        print("ALL CHAIN TESTS PASSED")
        print("=" * 60)
    finally:
        cleanup()
