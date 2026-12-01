import asyncio

import pytest
from textual.widgets import RichLog, Static

from syspulse.cli import main
from syspulse.logs import LogEntry
from syspulse.snapshot import SystemSnapshot
from syspulse.tui import SyspulseApp

SNAP = SystemSnapshot(
    load_1m=0.5, load_5m=0.4, load_15m=0.3, mem_total_mb=32000, mem_available_mb=20000
)
HOT_SNAP = SystemSnapshot(
    load_1m=9.9, load_5m=0.4, load_15m=0.3, mem_total_mb=32000, mem_available_mb=20000
)


def _static_text(widget: Static) -> str:
    return str(widget.content)


def _log_text(log_view: RichLog) -> str:
    return "\n".join(strip.text for strip in log_view.lines)


def test_app_composition_and_refresh(monkeypatch) -> None:
    calls = {"snap": 0, "logs": 0}

    def fake_collect() -> SystemSnapshot:
        calls["snap"] += 1
        return SNAP

    def fake_logs(lines: int = 20, unit: str | None = None, priority: str | None = None, since: str | None = None) -> list[LogEntry]:
        calls["logs"] += 1
        return [LogEntry(raw="2026-12-01T10:00:00+0100 archbox systemd[1]: Started Session.")]

    monkeypatch.setattr("syspulse.tui.collect_snapshot", fake_collect)
    monkeypatch.setattr("syspulse.tui.read_journal_logs", fake_logs)

    async def scenario() -> None:
        app = SyspulseApp(interval=1.5, lines=40)
        async with app.run_test() as pilot:
            await app.wait_for_refresh()

            # Composition: expected widgets exist after mount.
            status_box = app.query_one("#status-box", Static)
            metrics_box = app.query_one("#metrics-box", Static)
            log_view = app.query_one("#log-view", RichLog)
            assert app.query_one("#unit-input") is not None
            assert app.query_one("#priority-select") is not None
            assert app.query_one("#refresh-logs-btn") is not None

            # Initial refresh happened on mount.
            assert calls["snap"] == 1
            assert calls["logs"] == 1
            assert _static_text(status_box) == "Status: HEALTHY"
            assert "Load (1m/5m/15m): 0.50 / 0.40 / 0.30" in _static_text(metrics_box)
            assert "Memory Available: 20000 / 32000 MiB" in _static_text(metrics_box)
            assert "Started Session." in _log_text(log_view)

            # Manual refresh via the "r" binding re-calls both collectors.
            app.query_one("#unit-input").blur()
            await pilot.press("r")
            await app.wait_for_refresh()
            assert calls["snap"] == 2
            assert calls["logs"] == 2
            assert "Started Session." in _log_text(log_view)

    asyncio.run(scenario())


def test_app_shows_warnings_for_hot_snapshot(monkeypatch) -> None:
    monkeypatch.setattr("syspulse.tui.collect_snapshot", lambda: HOT_SNAP)
    monkeypatch.setattr(
        "syspulse.tui.read_journal_logs",
        lambda **kwargs: [],
    )

    async def scenario() -> None:
        app = SyspulseApp(interval=1.5, lines=40)
        async with app.run_test() as pilot:
            await app.wait_for_refresh()
            status_box = app.query_one("#status-box", Static)
            text = _static_text(status_box)
            assert text.startswith("Status: WARNINGS")
            assert "load 1m 9.90" in text
            log_view = app.query_one("#log-view", RichLog)
            assert "No log entries found." in _log_text(log_view)

    asyncio.run(scenario())


@pytest.mark.parametrize("interval", ["0", "-1", "-0.5", "nan", "inf"])
def test_cli_ui_rejects_non_positive_interval(interval: str, monkeypatch, capsys) -> None:
    def fail_run_tui(**kwargs):
        raise AssertionError("run_tui should not be called for invalid interval")

    monkeypatch.setattr("syspulse.cli.run_tui", fail_run_tui)
    code = main(["ui", "--interval", interval])
    captured = capsys.readouterr()

    assert code == 2
    assert "--interval" in captured.err
    assert "positive" in captured.err
    assert captured.out == ""


def test_cli_ui_passes_interval_and_lines(monkeypatch, capsys) -> None:
    captured_args: dict = {}

    def fake_run_tui(*, interval: float, lines: int) -> int:
        captured_args["interval"] = interval
        captured_args["lines"] = lines
        return 0

    monkeypatch.setattr("syspulse.cli.run_tui", fake_run_tui)
    code = main(["ui", "--interval", "0.5", "--lines", "10"])
    captured = capsys.readouterr()

    assert code == 0
    assert captured_args == {"interval": 0.5, "lines": 10}
    assert captured.err == ""


def test_cli_ui_defaults(monkeypatch) -> None:
    captured_args: dict = {}

    def fake_run_tui(*, interval: float, lines: int) -> int:
        captured_args["interval"] = interval
        captured_args["lines"] = lines
        return 0

    monkeypatch.setattr("syspulse.cli.run_tui", fake_run_tui)
    code = main(["ui"])

    assert code == 0
    assert captured_args == {"interval": 1.5, "lines": 40}
