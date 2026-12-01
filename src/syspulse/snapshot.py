import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class GpuSnapshot:
    name: str
    memory_used_mb: int
    memory_total_mb: int
    utilization_pct: int


@dataclass(frozen=True)
class SystemSnapshot:
    load_1m: float
    load_5m: float
    load_15m: float
    mem_total_mb: int
    mem_available_mb: int
    gpu: GpuSnapshot | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def read_loadavg(proc_path: Path = Path("/proc/loadavg")) -> tuple[float, float, float]:
    parts = proc_path.read_text(encoding="utf-8").split()
    return float(parts[0]), float(parts[1]), float(parts[2])


def read_meminfo_mb(meminfo_path: Path = Path("/proc/meminfo")) -> tuple[int, int]:
    values_kb: dict[str, int] = {}
    for line in meminfo_path.read_text(encoding="utf-8").splitlines():
        if line.startswith(("MemTotal:", "MemAvailable:")):
            key, raw_val, *_ = line.split()
            values_kb[key.rstrip(":")] = int(raw_val)
    return values_kb["MemTotal"] // 1024, values_kb["MemAvailable"] // 1024


def read_nvidia_gpu() -> GpuSnapshot | None:
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
    except OSError:
        return None

    if proc.returncode != 0 or not proc.stdout.strip():
        return None

    first_line = proc.stdout.strip().splitlines()[0]
    parts = [p.strip() for p in first_line.split(",")]
    if len(parts) < 4:
        return None

    return GpuSnapshot(
        name=parts[0],
        memory_used_mb=int(float(parts[1])),
        memory_total_mb=int(float(parts[2])),
        utilization_pct=int(float(parts[3])),
    )


def collect_snapshot() -> SystemSnapshot:
    load_1m, load_5m, load_15m = read_loadavg()
    mem_total_mb, mem_available_mb = read_meminfo_mb()
    gpu = read_nvidia_gpu()
    return SystemSnapshot(
        load_1m=load_1m,
        load_5m=load_5m,
        load_15m=load_15m,
        mem_total_mb=mem_total_mb,
        mem_available_mb=mem_available_mb,
        gpu=gpu,
    )
