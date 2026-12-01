import json
import subprocess

from syspulse.cli import main
from syspulse.logs import LogEntry, build_journal_args, parse_journal_line, parse_journal_output


def test_build_journal_args_with_unit() -> None:
    assert build_journal_args(lines=15, unit="ollama.service") == [
        "journalctl",
        "--no-pager",
        "--output=short-iso",
        "-n",
        "15",
        "-u",
        "ollama.service",
    ]


def test_build_journal_args_with_priority_and_since() -> None:
    assert build_journal_args(
        lines=10,
        unit="ollama.service",
        priority="warning",
        since="15 min ago",
    ) == [
        "journalctl",
        "--no-pager",
        "--output=short-iso",
        "-n",
        "10",
        "-u",
        "ollama.service",
        "-p",
        "warning",
        "--since",
        "15 min ago",
    ]


def test_parse_journal_line_extracts_fields() -> None:
    line = "2026-12-01T19:30:01+0100 archbox systemd[1]: Started Session."
    assert parse_journal_line(line) == LogEntry(
        raw="2026-12-01T19:30:01+0100 archbox systemd[1]: Started Session.",
        timestamp="2026-12-01T19:30:01+0100",
        host="archbox",
        message="systemd[1]: Started Session.",
    )


def test_parse_journal_line_falls_back_on_unmatched_line() -> None:
    assert parse_journal_line("malformed_single_token") == LogEntry(
        raw="malformed_single_token",
        timestamp=None,
        host=None,
        message=None,
    )


def test_parse_journal_output_skips_header_and_blanks() -> None:
    raw = (
        "-- Journal begins at Tue 2026-12-01 08:00:00 CET --\n"
        "\n"
        "2026-12-01T19:30:01+0100 archbox systemd[1]: Started Session.\n"
    )
    assert parse_journal_output(raw) == [
        LogEntry(
            raw="2026-12-01T19:30:01+0100 archbox systemd[1]: Started Session.",
            timestamp="2026-12-01T19:30:01+0100",
            host="archbox",
            message="systemd[1]: Started Session.",
        )
    ]


def test_cli_logs_json_with_filters(monkeypatch, capsys) -> None:
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/journalctl")
    recorded_cmd: list[list[str]] = []

    def fake_run(cmd, *args, **kwargs):
        recorded_cmd.append(cmd)
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=0,
            stdout="2026-12-01T19:30:01+0100 archbox kernel: ok\n",
            stderr="",
        )

    monkeypatch.setattr("subprocess.run", fake_run)
    code = main(["logs", "-n", "1", "-p", "err", "--since", "today", "--json"])
    captured = capsys.readouterr()

    assert code == 0
    assert recorded_cmd == [
        [
            "journalctl",
            "--no-pager",
            "--output=short-iso",
            "-n",
            "1",
            "-p",
            "err",
            "--since",
            "today",
        ]
    ]
    assert json.loads(captured.out) == [
        {
            "raw": "2026-12-01T19:30:01+0100 archbox kernel: ok",
            "timestamp": "2026-12-01T19:30:01+0100",
            "host": "archbox",
            "message": "kernel: ok",
        }
    ]
