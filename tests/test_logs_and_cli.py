import json
import subprocess

from syspulse.cli import main
from syspulse.logs import LogEntry, build_journal_args, parse_journal_output
from syspulse.snapshot import SystemSnapshot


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


def test_parse_journal_output_skips_header_and_blanks() -> None:
    raw = (
        "-- Journal begins at Tue 2026-12-01 08:00:00 CET --\n"
        "\n"
        "2026-12-01T19:30:01+0100 archbox systemd[1]: Started Session.\n"
    )
    assert parse_journal_output(raw) == [
        LogEntry(raw="2026-12-01T19:30:01+0100 archbox systemd[1]: Started Session.")
    ]


def test_cli_logs_json(monkeypatch, capsys) -> None:
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/journalctl")

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout="2026-12-01T19:30:01+0100 archbox kernel: ok\n",
            stderr="",
        )

    monkeypatch.setattr("subprocess.run", fake_run)
    code = main(["logs", "-n", "1", "--json"])
    captured = capsys.readouterr()

    assert code == 0
    assert json.loads(captured.out) == [
        {"raw": "2026-12-01T19:30:01+0100 archbox kernel: ok"}
    ]


def test_cli_snap_json(monkeypatch, capsys) -> None:
    snap = SystemSnapshot(
        load_1m=0.25, load_5m=0.5, load_15m=0.75, mem_total_mb=16000, mem_available_mb=12000
    )
    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: snap)

    code = main(["snap", "--json"])
    captured = capsys.readouterr()

    assert code == 0
    assert json.loads(captured.out) == snap.to_dict()
