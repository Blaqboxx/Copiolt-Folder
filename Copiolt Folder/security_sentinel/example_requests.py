"""
example_requests.py

Security Sentinel - Example Usage Patterns

This file demonstrates common integration patterns and example requests
for different scenarios in the ANDIE ecosystem.
"""

from sentinel_core import MCPSentinelAdapter, SecuritySentinel


def example_basic_usage():
    """
    Basic usage: Create sentinel and validate a request.
    """
    print("=== EXAMPLE: Basic Usage ===\n")

    # Initialize the security authority
    sentinel = SecuritySentinel()

    # Create a request
    request = {
        "origin": "human",  # Who initiated: human, system, agent, external
        "agent": "task_agent",  # Which agent is performing the action
        "action": "write_file",  # What action is being attempted
        "domain": "filesystem",  # Current security domain
        "metadata": {  # Optional context
            "file_path": "/tmp/output.txt",
            "size": "1024b",
        },
    }

    # Validate
    decision = sentinel.validate_request(request)

    # Use the decision
    print(f"Decision: {decision.decision}")
    print(f"Reason: {decision.reason}")
    print(f"Trust Level: {decision.trust_level}")

    if decision.decision == "ALLOW":
        print("-> Proceed with action execution")
    elif decision.decision == "PAUSE":
        print("-> Queue for human approval")
    elif decision.decision == "DENY":
        print("-> Block action and alert")
    elif decision.decision == "LOG":
        print("-> Execute but log for review")


def example_privilege_escalation():
    """
    Handling privilege escalation attempts.
    """
    print("\n=== EXAMPLE: Privilege Escalation Blocked ===\n")

    sentinel = SecuritySentinel()

    # Malicious or compromised agent attempting escalation
    attack_request = {
        "origin": "agent",
        "agent": "task_agent",  # Regular agent trying to escalate
        "action": "escalate_permissions",
        "domain": "system",
    }

    decision = sentinel.validate_request(attack_request)

    print("Attack detected!")
    print(f"Decision: {decision.decision}")
    print(f"Rule triggered: {decision.policy_rule}")
    print(f"Session ID: {decision.session_id}")
    print("-> Action blocked, security team alerted")


def example_cross_domain_workflow():
    """
    Workflow requiring cross-domain access.
    """
    print("\n=== EXAMPLE: Cross-Domain Workflow ===\n")

    sentinel = SecuritySentinel()

    # Step 1: Read from filesystem (allowed)
    step1 = {
        "origin": "human",
        "agent": "task_agent",
        "action": "read_file",
        "domain": "filesystem",
    }
    result1 = sentinel.validate_request(step1)
    print(f"Step 1 (read file): {result1.decision}")

    # Step 2: Send via email (cross-domain, requires approval)
    step2 = {
        "origin": "human",
        "agent": "task_agent",
        "action": "send_email",
        "domain": "filesystem",  # Currently in filesystem
        "target_domain": "email",  # Trying to reach email domain
    }
    result2 = sentinel.validate_request(step2)
    print(f"Step 2 (filesystem -> email): {result2.decision}")
    print(f"Reason: {result2.reason}")

    if result2.decision == "PAUSE":
        print("-> Human approval required before sending email")


def example_mcp_integration():
    """
    Full MCP message flow.
    """
    print("\n=== EXAMPLE: MCP Integration ===\n")

    # Incoming MCP message from ANDIE ecosystem
    mcp_message = {
        "header": {
            "message_id": "550e8400-e29b-41d4-a716-446655440000",
            "source": "code_agent",
            "timestamp": "2024-01-15T14:30:00Z",
            "version": "mcp/1.0",
        },
        "payload": {
            "intent": "modify_repo_visibility",
            "context": {
                "domain": "web",
                "origin": "human",
                "target_domain": None,
            },
            "parameters": {
                "repository": "andie-core",
                "visibility": "public",
                "justification": "Open source release",
            },
        },
    }

    print("Incoming MCP Message:")
    print(f"  Agent: {mcp_message['header']['source']}")
    print(f"  Intent: {mcp_message['payload']['intent']}")
    print(f"  Origin: {mcp_message['payload']['context']['origin']}")

    # Adapt to sentinel format
    adapter = MCPSentinelAdapter()
    sentinel_request = adapter.parse_mcp_message(mcp_message)

    # Validate
    sentinel = SecuritySentinel()
    decision = sentinel.validate_request(sentinel_request)

    # Adapt back to MCP response
    mcp_response = adapter.create_mcp_response(decision)

    print(f"\nSentinel Decision: {decision.decision}")
    print(f"Reason: {decision.reason}")
    print(f"\nMCP Response authorized: {mcp_response['payload']['authorized']}")

    if not mcp_response["payload"]["authorized"]:
        print("-> Workflow paused pending human approval")


def example_trust_tier_escalation():
    """
    Agent requesting higher-privilege action.
    """
    print("\n=== EXAMPLE: Trust Tier Escalation ===\n")

    sentinel = SecuritySentinel()

    # Tier 1 agent trying to perform Tier 2 action
    request = {
        "origin": "agent",
        "agent": "task_agent",  # Tier 1 by default
        "action": "deploy_application",  # Requires Tier 2
        "domain": "system",
    }

    decision = sentinel.validate_request(request)

    print("Agent: task_agent (Tier 1)")
    print("Action: deploy_application (Tier 2 required)")
    print(f"Decision: {decision.decision}")
    print(f"Rule: {decision.policy_rule}")

    if decision.decision == "PAUSE":
        print("-> Escalation request queued for admin approval")


def example_audit_query():
    """
    Querying audit logs for security review.
    """
    print("\n=== EXAMPLE: Audit Log Query ===\n")

    # Use existing sentinel with log file
    sentinel = SecuritySentinel(log_file="example_audit.log")

    # Generate some activity
    actions = [
        ("read_file", "task_agent"),
        ("write_file", "task_agent"),
        ("escalate_permissions", "malicious_agent"),
        ("modify_repo_visibility", "orchestrator"),
    ]

    for action, agent in actions:
        req = {
            "origin": "agent",
            "agent": agent,
            "action": action,
            "domain": "filesystem" if "file" in action else "system",
        }
        sentinel.validate_request(req)

    # Query for security analysis
    print("Recent DENY decisions:")
    denies = sentinel.query_audit_log(result="DENY", limit=5)
    for entry in denies:
        print(
            f"  [{entry['timestamp']}] {entry['requesting_agent']}: "
            f"{entry['requested_action']}"
        )
        print(f"    Reason: {entry['reason']}")

    print("\nActivity by agent 'task_agent':")
    task_activity = sentinel.query_audit_log(agent="task_agent", limit=5)
    for entry in task_activity:
        print(f"  {entry['requested_action']} -> {entry['policy_result']}")

    # Cleanup
    import os

    if os.path.exists("example_audit.log"):
        os.remove("example_audit.log")


def example_batch_processing():
    """
    Validating multiple requests efficiently.
    """
    print("\n=== EXAMPLE: Batch Processing ===\n")

    sentinel = SecuritySentinel()

    # Batch of requests from workflow
    requests = [
        {
            "origin": "human",
            "agent": "task_agent",
            "action": "read_file",
            "domain": "filesystem",
        },
        {
            "origin": "human",
            "agent": "task_agent",
            "action": "parse_data",
            "domain": "memory",
        },
        {
            "origin": "agent",
            "agent": "task_agent",
            "action": "write_file",
            "domain": "filesystem",
        },
        {
            "origin": "agent",
            "agent": "task_agent",
            "action": "send_email",
            "domain": "filesystem",
            "target_domain": "email",
        },
    ]

    print(f"Processing {len(requests)} requests...\n")

    decisions = sentinel.batch_validate(requests)

    for i, (req, decision) in enumerate(zip(requests, decisions)):
        action = req["action"]
        result = decision.decision
        print(f"{i+1}. {action:20} -> {result:5} (Tier {decision.trust_level})")


def example_human_in_the_loop():
    """
    Workflow requiring human approval.
    """
    print("\n=== EXAMPLE: Human-in-the-Loop ===\n")

    sentinel = SecuritySentinel()

    # Sensitive operation requiring approval
    request = {
        "origin": "agent",  # Agent-initiated, not human
        "agent": "orchestrator",
        "action": "modify_repo_visibility",
        "domain": "web",
        "metadata": {"repo": "private-repo", "new_visibility": "public"},
    }

    decision = sentinel.validate_request(request)

    print("Request: Make repository public")
    print(f"Decision: {decision.decision}")
    print(f"Session: {decision.session_id}")

    if decision.decision == "PAUSE":
        print("\nWorkflow:")
        print("  1. Action queued with session ID")
        print("  2. Human admin notified via dashboard")
        print("  3. Admin reviews: make_private_repo_public()")
        print("  4. If approved: execute with elevated context")
        print("  5. If denied: reject and log")


if __name__ == "__main__":
    """Run all examples."""
    example_basic_usage()
    example_privilege_escalation()
    example_cross_domain_workflow()
    example_mcp_integration()
    example_trust_tier_escalation()
    example_audit_query()
    example_batch_processing()
    example_human_in_the_loop()

    print("\n" + "=" * 60)
    print("All examples completed successfully.")
    print("=" * 60)
