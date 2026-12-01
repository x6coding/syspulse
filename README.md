# syspulse

[![CI](https://github.com/x6coding/syspulse/actions/workflows/ci.yml/badge.svg)](https://github.com/x6coding/syspulse/actions/workflows/ci.yml)

`syspulse` is a lightweight, deterministic Python 3.12+ CLI for inspecting system hardware snapshots, systemd journal logs, and health thresholds on Linux.

## Features

- **`syspulse snap`**: Captures CPU load averages (`1m`/`5m`/`15m`), available/total RAM (MiB), and NVIDIA GPU telemetry (`nvidia-smi` fallback-safe). Supports `--json` and continuous `--watch <SECONDS>` refresh mode.
- **`syspulse logs`**: Queries recent `journalctl` entries in `short-iso` format, parsing structured fields (`timestamp`, `host`, `message`) with raw-line fallback. Supports filtering by line count (`-n`), systemd unit (`-u`), priority (`-p`/`--priority`), time window (`--since`), and `--json`.
- **`syspulse status`**: Evaluates system load, available RAM %, and GPU VRAM % against configurable thresholds (`--max-load`, `--min-mem-pct`, `--max-gpu-mem-pct`), returning UNIX exit code `0` when healthy and `1` when warnings trigger. Also supports `--json` and `--watch <SECONDS>`.
- **`syspulse ui`**: Launches an interactive Textual terminal UI displaying live health status, CPU/RAM/GPU cards, and filterable `journalctl` logs.
- **`syspulse gui`**: Launches the native GTK4 / Libadwaita Linux desktop GUI with live progress-bar metric cards, pause/resume polling, and filterable journal logs.

## Setup & Installation

Install with `pipx` (recommended for CLI tools):

```bash
pipx install git+https://github.com/x6coding/syspulse
```

Or with plain `pip` inside a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
pip install git+https://github.com/x6coding/syspulse
```

### Developing from source

```bash
git clone https://github.com/x6coding/syspulse
cd syspulse
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage Examples

```bash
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

# Interactive terminal UI
syspulse ui
syspulse ui --interval 1.0 --lines 50 --max-load 6.0
```

## Interactive UI (`syspulse ui`)

![syspulse terminal UI](docs/tui.png)

Flags:
- `--interval SECONDS`: Metric refresh interval in seconds (must be `> 0`, default: `1.5`)
- `--lines N`: Number of journal log lines to fetch (must be `> 0`, default: `40`)
- `--max-load`, `--min-mem-pct`, `--max-gpu-mem-pct`: Health warning thresholds (same defaults as `syspulse status`)

Keybindings:
- `q`: Quit
- `r`: Refresh metrics and logs immediately
- `/`: Focus the systemd unit filter input (`Enter` applies the filter)

## Desktop GUI & Linux Packaging (`syspulse gui`)

The GUI is optional: `snap`, `logs`, `status`, and `ui` work without it. The
`gui` subcommand additionally requires system GTK4, Libadwaita, and PyGObject
(`gtk4`, `libadwaita`, `python-gobject` on Arch Linux):

```bash
# Launch the native desktop GUI
syspulse gui
syspulse gui --interval 1.5 --lines 40 --max-load 6.0
```

Shortcuts:
- `Ctrl+R`: Refresh metrics and logs
- `Ctrl+F`: Focus systemd unit filter (`Enter` applies)
- `Ctrl+Q`: Quit

To build and install system-wide on Arch Linux:
```bash
cd packaging/arch
makepkg -si
```

## Running Tests

All external binaries and `/proc` file paths are injectable or safely mocked for deterministic testing:

```bash
pytest
```

## Project Layout

```text
syspulse/
├── .github/workflows/ci.yml   # GitHub Actions: pytest on Python 3.12/3.13
├── AGENTS.md                  # AI agent guidelines
├── docs/tui.png               # Terminal UI screenshot
├── packaging/
│   ├── arch/PKGBUILD          # Arch Linux package definition
│   └── linux/                 # Freedesktop .desktop entry & PNG app icon
├── pyproject.toml             # Package metadata & CLI entry point
├── src/syspulse/
│   ├── cli.py                 # Argument parsing, watch loops, & output formatting
│   ├── gui.py                 # Native GTK4/Libadwaita desktop GUI
│   ├── logs.py                # journalctl query builder & log parser
│   ├── snapshot.py            # /proc load/RAM & nvidia-smi snapshot collector
│   ├── status.py              # Threshold definitions & health evaluation
│   └── tui.py                 # Textual interactive terminal UI
└── tests/
    ├── test_gui.py
    ├── test_logs_and_cli.py
    ├── test_snapshot.py
    ├── test_status.py
    ├── test_tui.py
    └── test_watch.py
```