# CHANGELOG

All notable changes to ANDIE should be documented in this file.

## [0.3.0] - 2026-03-07
### Added
- Multi-mode decision routing: `clone`, `swarm`, `neural`, `coach`, `pleaser_guard`.
- Mode commands: `mode <name>`, `list modes`, `mode status`.
- Runtime version command support: `version` / `about`.
- Persistent mode fields: `active_mode`, `mode_stats`, `mode_history`.
- Mode analytics updates in runtime loop.

### Changed
- Decision engine upgraded from simple rules to scored, structured output.
- Event handling upgraded to intent registry with structured outcomes.
- Main loop now persists interaction history, intent success, and mode success.

## [0.2.0] - 2026-03-06
### Added
- Context-aware decision scoring with candidate ranking.
- Clarification path for low-confidence intent decisions.
- New intents: `help`, `status`, `open_app`, `web_search`, `remember`, `recall`, `calculate`.
- Persistent learning state: `history`, `intent_stats`, `memory_notes`.

### Changed
- Security policy set to allow all actions (user request).
- Quit flow switched to intent-based shutdown.

## [0.1.0] - 2026-03-06
### Added
- Initial ANDIE orchestrator, GUI, audio, vision, storage, and API module skeleton.
- Basic command loop with voice + typed fallback.
