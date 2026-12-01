# syspulse

[![CI](https://github.com/x6coding/syspulse/actions/workflows/ci.yml/badge.svg)](https://github.com/x6coding/syspulse/actions/workflows/ci.yml)

`syspulse` is a Python 3.12+ command-line tool for Linux that shows you your system's CPU, RAM, and GPU at a glance, tails systemd journal logs, and tells you when something is wrong.

Five subcommands: `snap` (hardware snapshot), `logs` (journal tail), `status` (health check), `ui` (terminal UI), `gui` (desktop app).

![syspulse terminal UI](docs/tui.png)

## Features

- **`syspulse snap`** — CPU load (1m/5m/15m), RAM, and NVIDIA GPU usage in one snapshot. Works without a GPU or `nvidia-smi` installed.
  Flags: `--json` for machine-readable output, `--watch <seconds>` to refresh continuously.
- **`syspulse logs`** — Tails `journalctl` with filters for systemd unit, priority, and time window.
  Flags: `-n <count>`, `-u <unit>`, `-p <priority>`, `--since <time>`, `--json`.
- **`syspulse status`** — Checks load, RAM, and GPU VRAM against thresholds; exits `0` when healthy, `1` when a threshold is breached — scriptable in cron or monitoring.
  Flags: `--max-load`, `--min-mem-pct`, `--max-gpu-mem-pct`, `--json`, `--watch <seconds>`.
- **`syspulse ui`** — Interactive terminal UI with live metrics and filterable logs.
- **`syspulse gui`** — Native GTK4 desktop app with live metric cards and pause/resume polling.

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

## Quick Start

```bash
syspulse snap        # see CPU, RAM, GPU now
syspulse logs -n 20  # last 20 journal entries
syspulse status      # is the system healthy?
```

## Usage Examples

```bash
# Hardware snapshot (human-readable or JSON)
syspulse snap
syspulse snap --json
syspulse snap --watch 2

# Recent journal entries with filters
syspulse logs -n 10
syspulse logs -u ollama.service -p warning --since "15 min ago"
syspulse logs -n 5 --json

# Health check with custom thresholds (exits 0 when healthy, 1 when breached)
syspulse status
syspulse status --max-load 4.0 --min-mem-pct 15.0 --max-gpu-mem-pct 90.0
syspulse status --watch 2
syspulse status --json

# Interactive terminal UI
syspulse ui
syspulse ui --interval 1.0 --lines 50 --max-load 6.0
```

## Terminal UI (`syspulse ui`)

Flags:
- `--interval SECONDS`: Metric refresh interval (default: `1.5`)
- `--lines N`: Number of journal log lines to fetch (default: `40`)
- `--max-load`, `--min-mem-pct`, `--max-gpu-mem-pct`: Health warning thresholds (same defaults as `syspulse status`)

Keybindings:
- `q`: Quit
- `r`: Refresh metrics and logs immediately
- `/`: Focus the systemd unit filter input (`Enter` applies the filter)

## Desktop GUI (`syspulse gui`)

The GUI is optional — everything else works without GTK installed. The `gui`
subcommand additionally requires system GTK4, Libadwaita, and PyGObject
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

### Packaging (Arch Linux)

To build and install system-wide:

```bash
cd packaging/arch
makepkg -si
```

## Development

Clone and install in editable mode:

```bash
git clone https://github.com/x6coding/syspulse
cd syspulse
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Tests mock all external binaries and `/proc` reads, so they run anywhere:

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
