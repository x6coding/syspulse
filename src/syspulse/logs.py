import shutil
import subprocess
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class LogEntry:
    raw: str


def build_journal_args(lines: int = 20, unit: str | None = None) -> list[str]:
    cmd = [
        "journalctl",
        "--no-pager",
        "--output=short-iso",
        "-n",
        str(lines),
    ]
    if unit:
        cmd.extend(["-u", unit])
    return cmd


def parse_journal_output(stdout: str) -> list[LogEntry]:
    entries: list[LogEntry] = []
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("-- Journal begins at "):
            entries.append(LogEntry(raw=stripped))
    return entries


def read_journal_logs(lines: int = 20, unit: str | None = None) -> list[LogEntry]:
    if shutil.which("journalctl") is None:
        return []
    try:
        proc = subprocess.run(
            build_journal_args(lines=lines, unit=unit),
            capture_output=True,
            text=True,
            timeout=3.0,
            check=False,
        )
    except OSError:
        return []

    if proc.returncode != 0:
        return []

    return parse_journal_output(proc.stdout)


def entries_to_dicts(entries: list[LogEntry]) -> list[dict]:
    return [asdict(entry) for entry in entries]
