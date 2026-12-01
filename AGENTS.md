# syspulse Agent Guidelines

## Project Overview
`syspulse` is a Python 3.12+ CLI (`src/` layout) with `snap` and `logs` subcommands and `pytest` tests in `tests/`.

## Environment & Commands
- Always run commands inside `.venv` (`source .venv/bin/activate.fish` in Fish).
- Editable install: `pip install -e .`
- Run tests: `pytest`
- CLI checks: `syspulse snap`, `syspulse snap --json`, `syspulse logs -n 10`

## Model & Delegation Split
- **Neon (`agy`)**: Design data models/contracts, multi-file changes, and audit `git diff` before committing.
- **Local Ollama (`qwen3.8:27B`, 48k context in OpenCode)**: Implement scoped single-file functions, add `pytest` cases, and start a fresh session/clear context between unrelated tasks to stay comfortably inside the 48k window.

## Code Rules
- Use frozen dataclasses and explicit return types in `src/syspulse/`.
- Inject file paths (`Path`) or wrap external binaries (`shutil.which`, `subprocess.run`) with timeouts and safe fallbacks so tests stay deterministic.
- Keep diffs tight and avoid unrequested dependencies.
