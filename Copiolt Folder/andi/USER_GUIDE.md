# ANDIE User Guide

This guide documents how to run ANDIE, use the latest features, and track upgrades across versions.

## 1. What ANDIE Is

ANDIE is a desktop assistant with:
- Voice input (`speech_recognition`) and text fallback
- Live GUI camera feed
- Intent-based decision engine with confidence scoring
- Multi-mode behavior router
- Persistent memory/history in `andi_data.json`

## 2. Current Version

- Package version: see `andi.__version__`
- Release log: `andi/CHANGELOG.md`
- Version marker file: `andi/VERSION`

## 3. Setup

Install dependencies used by current modules:

```powershell
py -m pip install opencv-python pillow SpeechRecognition pyaudio requests
```

Notes:
- `pyaudio` may require wheel installation on some Windows systems.
- Camera must be available for GUI video.

## 4. Run ANDIE

From workspace root:

```powershell
py andi/main.py
```

ANDIE runs:
- GUI on main thread
- Command loop in background thread
- Voice listening first, then terminal fallback input

## 5. Core Commands

### General
- `hello`
- `time`
- `date`
- `help`
- `status`
- `version` or `about`
- `quit`

### Actions
- `open <app>`
- `search <query>`
- `remember <note>`
- `recall`
- `calculate <expression>`

Examples:
- `open notepad`
- `search btc price today`
- `remember check portfolio at 9pm`
- `calculate 12 * (7 + 3)`

## 6. Decision Modes (Major Upgrade)

ANDIE supports 5 decision styles:

1. `clone`
- Mirrors recent successful user patterns.

2. `swarm`
- Ranks multiple candidate intents and selects best.

3. `neural`
- Prioritizes continuity from history and memory.

4. `coach`
- Goal-first behavior, nudges help/status/plan style outcomes.

5. `pleaser_guard`
- Reduces over-compliance and favors safer clarification when input appears risky.

### Mode Commands
- `mode <name>`
- `list modes`
- `mode status`
- `version`

Examples:
- `mode swarm`
- `mode coach`
- `mode status`

## 7. Data and Memory Files

Default persistent file:
- `andi_data.json`

Stored state includes:
- `active_mode`
- `history`
- `intent_stats`
- `mode_stats`
- `memory_notes`
- `mode_history`
- `last_action`

## 8. Upgrade Tracking Workflow

For every change set:

1. Increase version:
- Update `andi/VERSION`
- Update `andi/__init__.py` (`__version__`)

2. Record release details:
- Add entry to top of `andi/CHANGELOG.md`

3. Validate:
- Run problems check in VS Code
- Run a quick command smoke test:
  - `help`
  - `mode status`
  - `remember ...`
  - `recall`

## 9. Monitoring Versions Quickly

### In code

```python
import andi
print(andi.__version__)
```

### In files
- `andi/VERSION`
- Latest section in `andi/CHANGELOG.md`

## 10. Troubleshooting

1. Voice input not working
- Verify microphone permissions and `pyaudio` installation.

2. Camera not showing
- Check camera availability and index usage.

3. App open command fails
- Try exact app executable name in `open <app>`.

4. Wrong intent selected
- Switch mode (`mode swarm` or `mode neural`) and retry.

5. Need reset memory
- Backup then delete `andi_data.json` to reset learning state.
