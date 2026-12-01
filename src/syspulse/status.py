from dataclasses import dataclass

from syspulse.snapshot import SystemSnapshot


@dataclass(frozen=True)
class StatusThresholds:
    max_load_1m: float = 4.0
    min_avail_mem_pct: float = 15.0
    max_gpu_mem_pct: float = 90.0


@dataclass(frozen=True)
class StatusReport:
    healthy: bool
    warnings: list[str]
    snapshot: SystemSnapshot

    def to_dict(self) -> dict:
        return {
            "healthy": self.healthy,
            "warnings": list(self.warnings),
            "snapshot": self.snapshot.to_dict(),
        }


def evaluate_status(
    snap: SystemSnapshot,
    thresholds: StatusThresholds = StatusThresholds(),
) -> StatusReport:
    warnings: list[str] = []

    if snap.load_1m > thresholds.max_load_1m:
        warnings.append(
            f"load 1m {snap.load_1m:.2f} exceeds max {thresholds.max_load_1m:.2f}"
        )

    if snap.mem_total_mb > 0:
        avail_pct = snap.mem_available_mb / snap.mem_total_mb * 100.0
        if avail_pct < thresholds.min_avail_mem_pct:
            warnings.append(
                f"available memory {avail_pct:.1f}% is below minimum {thresholds.min_avail_mem_pct:.1f}%"
            )

    if snap.gpu is not None and snap.gpu.memory_total_mb > 0:
        gpu_pct = snap.gpu.memory_used_mb / snap.gpu.memory_total_mb * 100.0
        if gpu_pct > thresholds.max_gpu_mem_pct:
            warnings.append(
                f"GPU memory {gpu_pct:.1f}% exceeds max {thresholds.max_gpu_mem_pct:.1f}%"
            )

    return StatusReport(healthy=not warnings, warnings=warnings, snapshot=snap)
