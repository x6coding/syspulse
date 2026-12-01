import pytest

from syspulse.cli import main
from syspulse.gui import build_view_state, format_log_entries
from syspulse.logs import LogEntry
from syspulse.snapshot import GpuSnapshot, SystemSnapshot
from syspulse.status import StatusThresholds


def test_build_view_state_healthy_without_gpu() -> None:
    snap = SystemSnapshot(
        load_1m=1.0,
        load_5m=0.8,
        load_15m=0.6,
        mem_total_mb=32000,
        mem_available_mb=24000,
        gpu=None,
    )
    state = build_view_state(snap, StatusThresholds())

    assert state.healthy is True
    assert state.status_title == "Healthy"
    assert state.cpu.primary_value == "1.00"
    assert state.cpu.warning is False
    assert state.cpu.fraction == pytest.approx(0.25)
    assert state.memory.primary_value == "25.0%"
    assert state.memory.warning is False
    assert state.memory.fraction == pytest.approx(0.25)
    assert state.gpu.primary_value == "None detected"
    assert state.gpu.fraction is None
    assert state.gpu.warning is False


def test_build_view_state_warnings_with_gpu() -> None:
    snap = SystemSnapshot(
        load_1m=6.0,
        load_5m=5.0,
        load_15m=4.0,
        mem_total_mb=16000,
        mem_available_mb=1000,
        gpu=GpuSnapshot(
            name="NVIDIA RTX 4080",
            memory_used_mb=15500,
            memory_total_mb=16000,
            utilization_pct=96,
        ),
    )
    state = build_view_state(snap, StatusThresholds())

    assert state.healthy is False
    assert state.status_title == "3 Warnings"
    assert state.cpu.warning is True
    assert state.cpu.fraction == 1.0
    assert state.memory.warning is True
    assert state.gpu.warning is True
    assert state.gpu.title == "NVIDIA RTX 4080"
    assert "96%" in state.gpu.secondary_text
    assert state.gpu.fraction == pytest.approx(15500 / 16000)


def test_format_log_entries() -> None:
    assert format_log_entries([]) == "No log entries found."
    entries = [LogEntry(raw="line one"), LogEntry(raw="line two")]
    assert format_log_entries(entries) == "line one\nline two"


@pytest.mark.parametrize("interval", ["0", "-1", "nan", "inf"])
def test_cli_gui_rejects_invalid_interval(interval: str, monkeypatch, capsys) -> None:
    def fail_run_gui(**kwargs):
        raise AssertionError("run_gui should not be called for invalid interval")

    monkeypatch.setattr("syspulse.cli.run_gui", fail_run_gui)
    code = main(["gui", "--interval", interval])
    captured = capsys.readouterr()

    assert code == 2
    assert "--interval" in captured.err
    assert captured.out == ""


@pytest.mark.parametrize("lines", ["0", "-10"])
def test_cli_gui_rejects_invalid_lines(lines: str, monkeypatch, capsys) -> None:
    def fail_run_gui(**kwargs):
        raise AssertionError("run_gui should not be called for invalid lines")

    monkeypatch.setattr("syspulse.cli.run_gui", fail_run_gui)
    code = main(["gui", "--lines", lines])
    captured = capsys.readouterr()

    assert code == 2
    assert "--lines" in captured.err
    assert captured.out == ""


def test_cli_gui_passes_options_and_thresholds(monkeypatch) -> None:
    captured: dict = {}

    def fake_run_gui(*, interval: float, lines: int, thresholds=None) -> int:
        captured["interval"] = interval
        captured["lines"] = lines
        captured["thresholds"] = thresholds
        return 0

    monkeypatch.setattr("syspulse.cli.run_gui", fake_run_gui)
    code = main(
        [
            "gui",
            "--interval",
            "2.0",
            "--lines",
            "80",
            "--max-load",
            "6.5",
            "--min-mem-pct",
            "10.0",
            "--max-gpu-mem-pct",
            "85.0",
        ]
    )

    assert code == 0
    assert captured["interval"] == 2.0
    assert captured["lines"] == 80
    assert captured["thresholds"].max_load_1m == 6.5
    assert captured["thresholds"].min_avail_mem_pct == 10.0
    assert captured["thresholds"].max_gpu_mem_pct == 85.0
