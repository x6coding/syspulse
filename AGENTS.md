# syspulse Agent Guidelines

## Project Overview
`syspulse` is a Python 3.12+ CLI (`src/` layout) for inspecting Linux system
hardware snapshots, systemd journal logs, and health thresholds. It exposes
`snap`, `logs`, and `status` subcommands plus a Textual terminal UI (`ui`) and
an optional GTK4 desktop GUI (`gui`). Tests live in `tests/` and run with
`pytest`.

## Environment & Commands
- Run commands inside a virtual environment (`.venv`).
- Editable install: `pip install -e .`
- Run tests: `pytest`
- CLI checks: `syspulse snap`, `syspulse snap --json`, `syspulse logs -n 10`

## Code Rules
- Use frozen dataclasses and explicit return types in `src/syspulse/`.
- Inject file paths (`Path`) or wrap external binaries (`shutil.which`,
  `subprocess.run`) with timeouts and safe fallbacks so tests stay
  deterministic.
- Keep `snap`/`logs`/`status` free of GUI dependencies; GTK is lazy-imported
  inside `syspulse gui` so the CLI works without PyGObject installed.
- Keep diffs tight and avoid unrequested dependencies.
