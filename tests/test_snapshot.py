from pathlib import Path
import subprocess

from syspulse.snapshot import (
    GpuSnapshot,
    read_loadavg,
    read_meminfo_mb,
    read_nvidia_gpu,
)


def test_read_loadavg(tmp_path: Path) -> None:
    load_file = tmp_path / "loadavg"
    load_file.write_text("0.45 0.62 0.80 2/910 12345\n", encoding="utf-8")

    assert read_loadavg(load_file) == (0.45, 0.62, 0.80)


def test_read_meminfo_mb(tmp_path: Path) -> None:
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(
        "MemTotal:       32768000 kB\n"
        "MemFree:         8192000 kB\n"
        "MemAvailable:   24576000 kB\n",
        encoding="utf-8",
    )

    assert read_meminfo_mb(meminfo) == (32000, 24000)


def test_read_nvidia_gpu_parses_output(monkeypatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/nvidia-smi")

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout="NVIDIA GeForce RTX 4080, 4120, 16376, 14\n",
            stderr="",
        )

    monkeypatch.setattr("subprocess.run", fake_run)
    gpu = read_nvidia_gpu()

    assert gpu == GpuSnapshot(
        name="NVIDIA GeForce RTX 4080",
        memory_used_mb=4120,
        memory_total_mb=16376,
        utilization_pct=14,
    )


def test_read_nvidia_gpu_missing_binary(monkeypatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    assert read_nvidia_gpu() is None
