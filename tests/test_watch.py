import pytest

from syspulse.cli import main, run_watch
from syspulse.snapshot import SystemSnapshot

SNAP = SystemSnapshot(
    load_1m=0.5, load_5m=0.4, load_15m=0.3, mem_total_mb=32000, mem_available_mb=20000
)


def test_run_watch_prints_each_iteration_and_returns_zero_on_keyboard_interrupt() -> None:
    sleeps: list[float] = []

    def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        if len(sleeps) >= 2:
            raise KeyboardInterrupt

    emitted: list[str] = []
    code = run_watch(
        1.5,
        sleep_fn=fake_sleep,
        collector=lambda: SNAP,
        emit=emitted.append,
    )

    assert code == 0
    assert sleeps == [1.5, 1.5]
    assert len(emitted) == 2
    assert all("Load (1m/5m/15m): 0.50 / 0.40 / 0.30" in line for line in emitted)


def test_run_watch_catches_keyboard_interrupt_during_emit() -> None:
    def fake_sleep(seconds: float) -> None:
        raise KeyboardInterrupt

    def fake_emit(line: str) -> None:
        raise KeyboardInterrupt

    code = run_watch(1.0, sleep_fn=fake_sleep, collector=lambda: SNAP, emit=fake_emit)
    assert code == 0


@pytest.mark.parametrize("interval", ["0", "-1", "-0.5", "nan", "inf"])
def test_cli_snap_watch_rejects_non_positive_interval(interval: str, monkeypatch, capsys) -> None:
    def fail_collect():
        raise AssertionError("collect_snapshot should not be called for invalid interval")

    monkeypatch.setattr("syspulse.cli.collect_snapshot", fail_collect)
    code = main(["snap", "--watch", interval])
    captured = capsys.readouterr()

    assert code != 0
    assert "--watch" in captured.err
    assert "positive" in captured.err
    assert captured.out == ""


def test_cli_snap_watch_rejects_json_combination(monkeypatch, capsys) -> None:
    def fail_collect():
        raise AssertionError("collect_snapshot should not be called when --watch is rejected")

    monkeypatch.setattr("syspulse.cli.collect_snapshot", fail_collect)
    code = main(["snap", "--watch", "1.5", "--json"])
    captured = capsys.readouterr()

    assert code != 0
    assert "--watch" in captured.err
    assert "--json" in captured.err
    assert captured.out == ""


def test_run_watch_rejects_non_positive_interval() -> None:
    with pytest.raises(ValueError, match="positive"):
        run_watch(0)


def test_cli_snap_watch_happy_path_wiring(monkeypatch, capsys) -> None:
    sleeps: list[float] = []

    def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        if len(sleeps) >= 2:
            raise KeyboardInterrupt

    monkeypatch.setattr("syspulse.cli.collect_snapshot", lambda: SNAP)
    monkeypatch.setattr("syspulse.cli.time.sleep", fake_sleep)

    code = main(["snap", "--watch", "1.5"])
    captured = capsys.readouterr()

    assert code == 0
    assert sleeps == [1.5, 1.5]
    assert captured.out.count("Load (1m/5m/15m): 0.50 / 0.40 / 0.30") == 2
    assert captured.err == ""
