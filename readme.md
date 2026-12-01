# syspulse

`syspulse` is a lightweight, deterministic Python 3.12+ CLI for inspecting system hardware snapshots, systemd journal logs, and health thresholds on Linux.

## Features

- **`syspulse snap`**: Captures CPU load averages (`1m`/`5m`/`15m`), available/total RAM (MiB), and NVIDIA GPU telemetry (`nvidia-smi` fallback-safe). Supports `--json` and continuous `--watch <SECONDS>` refresh mode.
- **`syspulse logs`**: Queries recent `journalctl` entries in `short-iso` format, parsing structured fields (`timestamp`, `host`, `message`) with raw-line fallback. Supports filtering by line count (`-n`), systemd unit (`-u`), priority (`-p`/`--priority`), time window (`--since`), and `--json`.
- **`syspulse status`**: Evaluates system load, available RAM %, and GPU VRAM % against configurable thresholds (`--max-load`, `--min-mem-pct`, `--max-gpu-mem-pct`), returning UNIX exit code `0` when healthy and `1` when warnings trigger. Also supports `--json` and `--watch <SECONDS>`.

## Setup & Installation

Activate your virtual environment (Fish shell example) and install in editable mode:

```fish
source .venv/bin/activate.fish
pip install -e .
```

## Usage Examples

```fish
# Hardware snapshot (human-readable or JSON)
syspulse snap
syspulse snap --json
syspulse snap --watch 2

# Recent journalctl logs with filters
syspulse logs -n 10
syspulse logs -u ollama.service -p warning --since "15 min ago"
syspulse logs -n 5 --json

# Health check with custom thresholds (exits 0 if healthy, 1 on breach)
syspulse status
syspulse status --max-load 4.0 --min-mem-pct 15.0 --max-gpu-mem-pct 90.0
syspulse status --watch 2
syspulse status --json
```

## Running Tests

All external binaries and `/proc` file paths are injectable or safely mocked for deterministic testing:

```fish
pytest
```

## Project Layout

```text
syspulse/
├── AGENTS.md              # Delegation boundaries & coding rules
├── pyproject.toml         # Package metadata & CLI entry point
├── src/syspulse/
│   ├── cli.py             # Argument parsing, watch loops, & output formatting
│   ├── logs.py            # journalctl query builder & log parser
│   ├── snapshot.py        # /proc load/RAM & nvidia-smi snapshot collector
│   └── status.py          # Threshold definitions & health evaluation
└── tests/
    ├── test_logs_and_cli.py
    ├── test_snapshot.py
    ├── test_status.py
    └── test_watch.py
```