import json

from syspulse.cli import main
from syspulse.snapshot import GpuSnapshot, SystemSnapshot
from syspulse.status import StatusReport, StatusThresholds, evaluate_status


def make_snap(
    *,
    load_1m: float = 0.5,
    mem_total_mb: int = 16000,
    mem_available_mb: int = 8000,
    gpu: GpuSnapshot | None = GpuSnapshot(
        name="Test GPU",
        memory_used_mb=4000,
        memory_total_mb=16000,
        utilization_pct=10,
    ),
) -> SystemSnapshot:
    return SystemSnapshot(
        load_1m=load_1m,
        load_5m=0.5,
        load_15m=0.5,
        mem_total_mb=mem_total_mb,
        mem_available_mb=mem_available_mb,
        gpu=gpu,
    )


def test_evaluate_status_healthy() -> None:
    snap = make_snap()
    report = evaluate_status(snap)

    assert report.healthy
    assert report.warnings == []
    assert report.snapshot is snap


def test_evaluate_status_load_breach() -> None:
    snap = make_snap(load_1m=5.0)
    report = evaluate_status(snap)

    assert not report.healthy
    assert len(report.warnings) == 1
    assert "load 1m" in report.warnings[0]


def test_evaluate_status_mem_breach() -> None:
    snap = make_snap(mem_total_mb=16000, mem_available_mb=1000)  # 6.25% available
    report = evaluate_status(snap)

    assert not report.healthy
    assert len(report.warnings) == 1
    assert "available memory" in report.warnings[0]


def test_evaluate_status_gpu_mem_breach() -> None:
    snap = make_snap(gpu=GpuSnapshot(name="Test GPU", memory_used_mb=15000, memory_total_mb=16000, utilization_pct=95))
    report = evaluate_status(snap)

    assert not report.healthy
    assert len(report.warnings) == 1
    assert "GPU memory" in report.warnings[0]


def test_evaluate_status_multiple_breaches() -> None:
    snap = make_snap(
        load_1m=9.0,
        mem_total_mb=16000,
        mem_available_mb=1000,
        gpu=GpuSnapshot(name="Test GPU", memory_used_mb=15000, memory_total_mb=16000, utilization_pct=95),
    )
    report = evaluate_status(snap)

    assert not report.healthy
    assert len(report.warnings) == 3


def test_evaluate_status_no_gpu_skips_gpu_check() -> None:
    snap = make_snap(gpu=None)
    report = evaluate_status(snap)

    assert report.healthy
    assert report.warnings == []


def test_evaluate_status_custom_thresholds() -> None:
    snap = make_snap(load_1m=1.0)
    strict = StatusThresholds(max_load_1m=0.5)
    report = evaluate_status(snap, strict)

    assert not report.healthy
    assert len(report.warnings) == 1


def test_status_report_to_dict() -> None:
    snap = make_snap()
    report = StatusReport(healthy=False, warnings=["boom"], snapshot=snap)

    data = report.to_dict()
    assert data["healthy"] is False
    assert data["warnings"] == ["boom"]
    assert data["snapshot"]["load_1m"] == 0.5
    assert data["snapshot"]["gpu"]["name"] == "Test GPU"


def test_cli_status_healthy_exit_0(monkeypatch, capsys) -> None:
    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: make_snap())

    code = main(["status"])
    captured = capsys.readouterr()

    assert code == 0
    assert "healthy" in captured.out


def test_cli_status_breach_exit_1(monkeypatch, capsys) -> None:
    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: make_snap(load_1m=9.0))

    code = main(["status"])
    captured = capsys.readouterr()

    assert code == 1
    assert "warnings" in captured.out
    assert "load 1m" in captured.out


def test_cli_status_no_gpu_exit_0(monkeypatch, capsys) -> None:
    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: make_snap(gpu=None))

    code = main(["status"])
    captured = capsys.readouterr()

    assert code == 0
    assert "healthy" in captured.out


def test_cli_status_custom_threshold_flags(monkeypatch, capsys) -> None:
    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: make_snap(load_1m=1.0))

    code = main(["status", "--max-load", "0.5"])
    captured = capsys.readouterr()

    assert code == 1
    assert "load 1m" in captured.out


def test_cli_status_json_healthy(monkeypatch, capsys) -> None:
    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: make_snap())

    code = main(["status", "--json"])
    captured = capsys.readouterr()

    assert code == 0
    data = json.loads(captured.out)
    assert data["healthy"] is True
    assert data["warnings"] == []
    assert data["snapshot"]["load_1m"] == 0.5


def test_cli_status_json_with_warnings(monkeypatch, capsys) -> None:
    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: make_snap(load_1m=9.0))

    code = main(["status", "--json"])
    captured = capsys.readouterr()

    assert code == 1
    data = json.loads(captured.out)
    assert data["healthy"] is False
    assert len(data["warnings"]) == 1
    assert "load 1m" in data["warnings"][0]
