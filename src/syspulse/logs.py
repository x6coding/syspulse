import re
import shutil
import subprocess
from dataclasses import asdict, dataclass

_SHORT_ISO_RE = re.compile(r"^(\S+)\s+(\S+)\s+(.*)$")


@dataclass(frozen=True)
class LogEntry:
    raw: str
    timestamp: str | None = None
    host: str | None = None
    message: str | None = None


def parse_journal_line(line: str) -> LogEntry:
    stripped = line.strip()
    match = _SHORT_ISO_RE.match(stripped)
    if not match:
        return LogEntry(raw=stripped)
    timestamp, host, message = match.groups()
    return LogEntry(
        raw=stripped,
        timestamp=timestamp,
        host=host,
        message=message,
    )


def build_journal_args(
    lines: int = 20,
    unit: str | None = None,
    priority: str | None = None,
    since: str | None = None,
) -> list[str]:
    cmd = [
        "journalctl",
        "--no-pager",
        "--output=short-iso",
        "-n",
        str(lines),
    ]
    if unit:
        cmd.extend(["-u", unit])
    if priority:
        cmd.extend(["-p", priority])
    if since:
        cmd.extend(["--since", since])
    return cmd


def parse_journal_output(stdout: str) -> list[LogEntry]:
    entries: list[LogEntry] = []
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("-- Journal begins at "):
            continue
        entries.append(parse_journal_line(stripped))
    return entries


def read_journal_logs(
    lines: int = 20,
    unit: str | None = None,
    priority: str | None = None,
    since: str | None = None,
) -> list[LogEntry]:
    if shutil.which("journalctl") is None:
        return []
    try:
        proc = subprocess.run(
            build_journal_args(lines=lines, unit=unit, priority=priority, since=since),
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
