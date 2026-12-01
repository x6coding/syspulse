import asyncio

import pytest
from textual.widgets import Input, RichLog, Select, Static

from syspulse.cli import main
from syspulse.logs import LogEntry
from syspulse.snapshot import GpuSnapshot, SystemSnapshot
from syspulse.tui import SyspulseApp

HEALTHY_SNAP = SystemSnapshot(
    load_1m=0.5,
    load_5m=0.4,
    load_15m=0.3,
    mem_total_mb=32000,
    mem_available_mb=20000,
)
HOT_SNAP = SystemSnapshot(
    load_1m=9.9,
    load_5m=0.4,
    load_15m=0.3,
    mem_total_mb=32000,
    mem_available_mb=20000,
)
GPU_SNAP = SystemSnapshot(
    load_1m=0.5,
    load_5m=0.4,
    load_15m=0.3,
    mem_total_mb=32000,
    mem_available_mb=20000,
    gpu=GpuSnapshot(name="NVIDIA RTX 4090", memory_used_mb=8000, memory_total_mb=24000, utilization_pct=42),
)


def _static_text(widget: Static) -> str:
    return str(widget.content)


def _log_text(log_view: RichLog) -> str:
    return "\n".join(strip.text for strip in log_view.lines)


def test_app_mounts_healthy_state_and_refreshes(monkeypatch) -> None:
    calls: dict[str, int] = {"snap": 0}

    def fake_collect() -> SystemSnapshot:
        calls["snap"] += 1
        return HEALTHY_SNAP

    def fake_logs(
        lines: int = 20,
        unit: str | None = None,
        priority: str | None = None,
        since: str | None = None,
    ) -> list[LogEntry]:
        return [LogEntry(raw="2026-12-01T10:00:00+0100 archbox systemd[1]: Started Session.")]

    monkeypatch.setattr("syspulse.tui.collect_snapshot", fake_collect)
    monkeypatch.setattr("syspulse.tui.read_journal_logs", fake_logs)

    async def scenario() -> None:
        app = SyspulseApp(interval=1.5, lines=40)
        async with app.run_test() as pilot:
            await app.wait_for_refresh()

            # Composition: all expected widgets exist after mount.
            assert app.query_one("#status-banner", Static) is not None
            assert app.query_one("#cpu-card", Static) is not None
            assert app.query_one("#mem-card", Static) is not None
            assert app.query_one("#gpu-card", Static) is not None
            assert app.query_one("#unit-input") is not None
            assert app.query_one("#priority-select") is not None
            assert app.query_one("#refresh-btn") is not None
            assert app.query_one("#log-view", RichLog) is not None

            # Initial population happened on mount.
            assert calls["snap"] == 1

            # Healthy rendering.
            assert _static_text(app.query_one("#status-banner", Static)) == "Status: HEALTHY"
            assert "Load (1m/5m/15m):" in _static_text(app.query_one("#cpu-card", Static))
            assert "0.50 / 0.40 / 0.30" in _static_text(app.query_one("#cpu-card", Static))
            assert "20000 / 32000 MiB" in _static_text(app.query_one("#mem-card", Static))
            assert "none detected" in _static_text(app.query_one("#gpu-card", Static))
            assert "Started Session." in _log_text(app.query_one("#log-view", RichLog))

            # Manual refresh via the "r" binding re-calls the collector.
            app.query_one("#unit-input").blur()
            await pilot.press("r")
            await app.wait_for_refresh()
            assert calls["snap"] == 2

    asyncio.run(scenario())


def test_app_renders_warning_state_and_gpu(monkeypatch) -> None:
    def fake_collect() -> SystemSnapshot:
        return HOT_SNAP

    def fake_logs(
        lines: int = 20,
        unit: str | None = None,
        priority: str | None = None,
        since: str | None = None,
    ) -> list[LogEntry]:
        return []

    monkeypatch.setattr("syspulse.tui.collect_snapshot", fake_collect)
    monkeypatch.setattr("syspulse.tui.read_journal_logs", fake_logs)

    async def scenario() -> None:
        app = SyspulseApp(interval=1.5, lines=40)
        async with app.run_test() as pilot:
            await app.wait_for_refresh()

            banner = _static_text(app.query_one("#status-banner", Static))
            assert banner.startswith("Status: WARNINGS")
            assert "load 1m 9.90" in banner

            # Empty log reader renders a placeholder.
            assert "No log entries found." in _log_text(app.query_one("#log-view", RichLog))

    asyncio.run(scenario())


def test_app_handles_gpu_snapshot(monkeypatch) -> None:
    monkeypatch.setattr("syspulse.tui.collect_snapshot", lambda: GPU_SNAP)
    monkeypatch.setattr("syspulse.tui.read_journal_logs", lambda **kwargs: [])

    async def scenario() -> None:
        app = SyspulseApp(interval=1.5, lines=40)
        async with app.run_test() as pilot:
            await app.wait_for_refresh()
            gpu_text = _static_text(app.query_one("#gpu-card", Static))
            assert "NVIDIA RTX 4090" in gpu_text
            assert "8000 / 24000 MiB" in gpu_text
            assert "42%" in gpu_text

    asyncio.run(scenario())


def test_app_uses_injected_collector_and_log_reader(monkeypatch) -> None:
    calls: dict[str, int] = {"snap": 0}

    def injected_collect() -> SystemSnapshot:
        calls["snap"] += 1
        return HEALTHY_SNAP

    def injected_logs(
        lines: int = 20,
        unit: str | None = None,
        priority: str | None = None,
        since: str | None = None,
    ) -> list[LogEntry]:
        return [LogEntry(raw="injected log line")]

    async def scenario() -> None:
        app = SyspulseApp(
            interval=1.5,
            lines=40,
            collector=injected_collect,
            log_reader=injected_logs,
        )
        async with app.run_test() as pilot:
            await app.wait_for_refresh()
            assert calls["snap"] == 1
            assert "injected log line" in _log_text(app.query_one("#log-view", RichLog))

    asyncio.run(scenario())


@pytest.mark.parametrize("interval", ["0", "-1", "-0.5", "nan", "inf"])
def test_cli_ui_rejects_invalid_interval(interval: str, monkeypatch, capsys) -> None:
    def fail_run_tui(**kwargs):
        raise AssertionError("run_tui should not be called for invalid interval")

    monkeypatch.setattr("syspulse.cli.run_tui", fail_run_tui)
    code = main(["ui", "--interval", interval])
    captured = capsys.readouterr()

    assert code == 2
    assert "--interval" in captured.err
    assert "positive" in captured.err
    assert captured.out == ""


@pytest.mark.parametrize("lines", ["0", "-5"])
def test_cli_ui_rejects_invalid_lines(lines: str, monkeypatch, capsys) -> None:
    def fail_run_tui(**kwargs):
        raise AssertionError("run_tui should not be called for invalid lines")

    monkeypatch.setattr("syspulse.cli.run_tui", fail_run_tui)
    code = main(["ui", "--lines", lines])
    captured = capsys.readouterr()

    assert code == 2
    assert "--lines" in captured.err
    assert "positive" in captured.err
    assert captured.out == ""


def test_cli_ui_passes_interval_lines_and_thresholds(monkeypatch, capsys) -> None:
    captured_args: dict = {}

    def fake_run_tui(
        *,
        interval: float,
        lines: int,
        thresholds=None,
        collector=None,
        log_reader=None,
    ) -> int:
        captured_args["interval"] = interval
        captured_args["lines"] = lines
        captured_args["thresholds"] = thresholds
        return 0

    monkeypatch.setattr("syspulse.cli.run_tui", fake_run_tui)
    code = main(
        [
            "ui",
            "--interval",
            "0.5",
            "--lines",
            "10",
            "--max-load",
            "8.0",
            "--min-mem-pct",
            "5.0",
            "--max-gpu-mem-pct",
            "75.0",
        ]
    )
    captured = capsys.readouterr()

    assert code == 0
    assert captured_args["interval"] == 0.5
    assert captured_args["lines"] == 10
    assert captured_args["thresholds"].max_load_1m == 8.0
    assert captured_args["thresholds"].min_avail_mem_pct == 5.0
    assert captured_args["thresholds"].max_gpu_mem_pct == 75.0
    assert captured.err == ""


def test_cli_ui_defaults(monkeypatch) -> None:
    captured_args: dict = {}

    def fake_run_tui(
        *,
        interval: float,
        lines: int,
        thresholds=None,
        collector=None,
        log_reader=None,
    ) -> int:
        captured_args["interval"] = interval
        captured_args["lines"] = lines
        captured_args["thresholds"] = thresholds
        return 0

    monkeypatch.setattr("syspulse.cli.run_tui", fake_run_tui)
    code = main(["ui"])

    assert code == 0
    assert captured_args["interval"] == 1.5
    assert captured_args["lines"] == 40
    assert captured_args["thresholds"].max_load_1m == 4.0


def test_app_banner_classes_and_layout_sizing() -> None:
    async def scenario() -> None:
        app = SyspulseApp(
            interval=1.5,
            lines=40,
            collector=lambda: HEALTHY_SNAP,
            log_reader=lambda **kwargs: [],
        )
        async with app.run_test(size=(120, 40)):
            await app.wait_for_refresh()
            banner = app.query_one("#status-banner", Static)
            assert banner.has_class("healthy")
            assert not banner.has_class("warning")

            log_view = app.query_one("#log-view", RichLog)
            metric_cards = app.query_one("#metric-cards")
            assert log_view.size.height > metric_cards.size.height

        hot_app = SyspulseApp(
            interval=1.5,
            lines=40,
            collector=lambda: HOT_SNAP,
            log_reader=lambda **kwargs: [],
        )
        async with hot_app.run_test(size=(120, 40)):
            await hot_app.wait_for_refresh()
            hot_banner = hot_app.query_one("#status-banner", Static)
            assert hot_banner.has_class("warning")
            assert not hot_banner.has_class("healthy")

    asyncio.run(scenario())


def test_app_handles_log_reader_and_collector_errors() -> None:
    def broken_collector() -> SystemSnapshot:
        raise OSError("proc unavailable")

    def broken_logs(**kwargs) -> list[LogEntry]:
        raise RuntimeError("journalctl failed")

    async def scenario() -> None:
        app = SyspulseApp(
            interval=1.5,
            lines=40,
            collector=broken_collector,
            log_reader=broken_logs,
        )
        async with app.run_test():
            await app.wait_for_refresh()
            banner = app.query_one("#status-banner", Static)
            assert banner.has_class("warning")
            assert "proc unavailable" in _static_text(banner)
            assert "Error loading logs: journalctl failed" in _log_text(
                app.query_one("#log-view", RichLog)
            )

    asyncio.run(scenario())


def test_app_filters_logs_on_input_submit_and_priority_change() -> None:
    recorded_queries: list[dict] = []

    def fake_logs(**kwargs) -> list[LogEntry]:
        recorded_queries.append(kwargs)
        return [LogEntry(raw=f"unit={kwargs['unit']} priority={kwargs['priority']}")]

    async def scenario() -> None:
        app = SyspulseApp(
            interval=1.5,
            lines=25,
            collector=lambda: HEALTHY_SNAP,
            log_reader=fake_logs,
        )
        async with app.run_test() as pilot:
            await app.wait_for_refresh()
            unit_input = app.query_one("#unit-input", Input)
            unit_input.value = "ollama.service"
            unit_input.focus()
            await pilot.press("enter")
            await app.wait_for_refresh()

            assert recorded_queries[-1] == {
                "lines": 25,
                "unit": "ollama.service",
                "priority": None,
            }

            priority_select = app.query_one("#priority-select", Select)
            priority_select.value = "err"
            await app.wait_for_refresh()

            assert recorded_queries[-1] == {
                "lines": 25,
                "unit": "ollama.service",
                "priority": "err",
            }
            assert "unit=ollama.service priority=err" in _log_text(
                app.query_one("#log-view", RichLog)
            )

    asyncio.run(scenario())
