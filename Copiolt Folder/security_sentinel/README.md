# Security Sentinel

Deterministic security policy engine for the ANDIE agent ecosystem.
No AI logic — only explicit rule matching, trust-tier enforcement, and an immutable audit trail.

## Features

- **Policy Engine** — privilege-escalation blocks, irreversible-action pausing, cross-domain checks, trust-tier enforcement
- **Trust Evaluator** — identity verification and tier assignment for every agent request
- **Audit Logger** — append-only, hash-chained log with tamper detection
- **Sentinel Core** — single `validate_request()` entry point that orchestrates all of the above
- **MCP Adapter** — translates MCP messages to/from Sentinel format

## Quick Start

```bash
cd security_sentinel
python test_sentinel.py
```

## Project Structure

```text
security_sentinel/
├── __init__.py              # Package initialization
├── policy_engine.py         # Deterministic rule engine
├── trust_evaluator.py       # Identity & tier verification
├── audit_logger.py          # Immutable audit trail
├── sentinel_core.py         # Central coordinator
├── test_sentinel.py         # Comprehensive test suite
├── example_requests.py      # Usage examples
└── README.md                # Documentation
```

## License

MIT
