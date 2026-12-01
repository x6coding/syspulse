import argparse
from collections.abc import Callable
import json
import math
import sys
import time

from syspulse.gui import run_gui
from syspulse.logs import entries_to_dicts, read_journal_logs
from syspulse.snapshot import SystemSnapshot, collect_snapshot
from syspulse.status import StatusReport, StatusThresholds, evaluate_status
from syspulse.tui import run_tui


def format_snapshot(snap: SystemSnapshot) -> str:
    lines = [
        f"Load (1m/5m/15m): {snap.load_1m:.2f} / {snap.load_5m:.2f} / {snap.load_15m:.2f}",
        f"Memory Available: {snap.mem_available_mb} / {snap.mem_total_mb} MiB",
    ]
    if snap.gpu is not None:
        lines.append(
            f"GPU ({snap.gpu.name}): {snap.gpu.memory_used_mb} / {snap.gpu.memory_total_mb} MiB "
            f"({snap.gpu.utilization_pct}% util)"
        )
    else:
        lines.append("GPU: none detected")
    return "\n".join(lines)


def render_snapshot(snap: SystemSnapshot, *, as_json: bool) -> str:
    if as_json:
        return json.dumps(snap.to_dict(), indent=2)
    return format_snapshot(snap)


def run_watch(
    interval: float,
    *,
    sleep_fn: Callable[[float], object] | None = None,
    collector: Callable[[], SystemSnapshot] | None = None,
    emit: Callable[[str], object] | None = None,
) -> int:
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError(f"watch interval must be a positive number (got {interval})")

    resolved_sleep = time.sleep if sleep_fn is None else sleep_fn
    resolved_collector = collect_snapshot if collector is None else collector
    resolved_emit = (lambda text: print(text, flush=True)) if emit is None else emit

    while True:
        try:
            resolved_emit(format_snapshot(resolved_collector()))
            resolved_sleep(interval)
        except KeyboardInterrupt:
            return 0


def format_status(report: StatusReport) -> str:
    lines = [
        f"Status: {'healthy' if report.healthy else 'warnings'}",
        *report.warnings,
    ]
    lines.append(format_snapshot(report.snapshot))
    return "\n".join(lines)


def run_status_watch(
    interval: float,
    thresholds: StatusThresholds,
    *,
    sleep_fn: Callable[[float], object] | None = None,
    collector: Callable[[], SystemSnapshot] | None = None,
    emit: Callable[[str], object] | None = None,
) -> int:
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError(f"watch interval must be a positive number (got {interval})")

    resolved_sleep = time.sleep if sleep_fn is None else sleep_fn
    resolved_collector = collect_snapshot if collector is None else collector
    resolved_emit = (lambda text: print(text, flush=True)) if emit is None else emit

    while True:
        try:
            snap = resolved_collector()
            report = evaluate_status(snap, thresholds)
            resolved_emit(format_status(report))
            resolved_sleep(interval)
        except KeyboardInterrupt:
            return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="syspulse",
        description="Inspect system logs and hardware snapshots.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    logs_parser = subparsers.add_parser("logs", help="Query recent journalctl logs")
    logs_parser.add_argument("-n", "--lines", type=int, default=20, help="Number of log lines")
    logs_parser.add_argument("-u", "--unit", type=str, default=None, help="Filter by systemd unit")
    logs_parser.add_argument("-p", "--priority", type=str, default=None, help="Filter by syslog/journal priority (e.g. err, warning)")
    logs_parser.add_argument("--since", type=str, default=None, help="Show entries since time spec (e.g. '10 min ago', today)")
    logs_parser.add_argument("--json", action="store_true", help="Output logs as JSON")

    snap_parser = subparsers.add_parser("snap", help="Capture current CPU, RAM, and GPU state")
    snap_parser.add_argument("--json", action="store_true", help="Output snapshot as JSON")
    snap_parser.add_argument(
        "--watch",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Continuously refresh snapshot every SECONDS (must be > 0)",
    )

    status_parser = subparsers.add_parser("status", help="Check system health against thresholds")
    status_parser.add_argument("--max-load", type=float, default=4.0, help="Max 1m load average (default: 4.0)")
    status_parser.add_argument("--min-mem-pct", type=float, default=15.0, help="Minimum available RAM %% (default: 15.0)")
    status_parser.add_argument("--max-gpu-mem-pct", type=float, default=90.0, help="Max GPU VRAM %% (default: 90.0)")
    status_parser.add_argument("--json", action="store_true", help="Output status report as JSON")
    status_parser.add_argument(
        "--watch",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Continuously refresh status every SECONDS (must be > 0)",
    )
    ui_parser = subparsers.add_parser("ui", help="Launch the interactive terminal UI")
    ui_parser.add_argument(
        "--interval",
        type=float,
        default=1.5,
        metavar="SECONDS",
        help="Refresh metrics every SECONDS (must be > 0, default: 1.5)",
    )
    ui_parser.add_argument(
        "--lines",
        type=int,
        default=40,
        help="Number of journal lines to show (must be > 0, default: 40)",
    )
    ui_parser.add_argument("--max-load", type=float, default=4.0, help="Max 1m load average (default: 4.0)")
    ui_parser.add_argument("--min-mem-pct", type=float, default=15.0, help="Minimum available RAM %% (default: 15.0)")
    ui_parser.add_argument("--max-gpu-mem-pct", type=float, default=90.0, help="Max GPU VRAM %% (default: 90.0)")

    gui_parser = subparsers.add_parser("gui", help="Launch the native GTK4/Libadwaita desktop GUI")
    gui_parser.add_argument(
        "--interval",
        type=float,
        default=1.5,
        metavar="SECONDS",
        help="Refresh metrics every SECONDS (must be > 0, default: 1.5)",
    )
    gui_parser.add_argument(
        "--lines",
        type=int,
        default=40,
        help="Number of journal lines to show (must be > 0, default: 40)",
    )
    gui_parser.add_argument("--max-load", type=float, default=4.0, help="Max 1m load average (default: 4.0)")
    gui_parser.add_argument("--min-mem-pct", type=float, default=15.0, help="Minimum available RAM %% (default: 15.0)")
    gui_parser.add_argument("--max-gpu-mem-pct", type=float, default=90.0, help="Max GPU VRAM %% (default: 90.0)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "snap":
        if args.watch is not None:
            if args.json:
                print(
                    "error: --watch cannot be combined with --json",
                    file=sys.stderr,
                )
                return 2
            if not math.isfinite(args.watch) or args.watch <= 0:
                print(
                    f"error: --watch interval must be a positive number (got {args.watch})",
                    file=sys.stderr,
                )
                return 2
            return run_watch(args.watch)

        snap = collect_snapshot()
        print(render_snapshot(snap, as_json=args.json))
        return 0

    if args.command == "status":
        thresholds = StatusThresholds(
            max_load_1m=args.max_load,
            min_avail_mem_pct=args.min_mem_pct,
            max_gpu_mem_pct=args.max_gpu_mem_pct,
        )
        if args.watch is not None:
            if args.json:
                print(
                    "error: --watch cannot be combined with --json",
                    file=sys.stderr,
                )
                return 2
            if not math.isfinite(args.watch) or args.watch <= 0:
                print(
                    f"error: --watch interval must be a positive number (got {args.watch})",
                    file=sys.stderr,
                )
                return 2
            return run_status_watch(args.watch, thresholds)

        snap = collect_snapshot()
        report = evaluate_status(snap, thresholds)
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            if report.healthy:
                print("Status: healthy")
            else:
                print("Status: warnings")
            for warning in report.warnings:
                print(f"  - {warning}")
        return 0 if report.healthy else 1

    if args.command in ("ui", "gui"):
        if not math.isfinite(args.interval) or args.interval <= 0:
            print(
                f"error: --interval must be a positive finite number (got {args.interval})",
                file=sys.stderr,
            )
            return 2
        if args.lines <= 0:
            print(
                f"error: --lines must be a positive integer (got {args.lines})",
                file=sys.stderr,
            )
            return 2
        thresholds = StatusThresholds(
            max_load_1m=args.max_load,
            min_avail_mem_pct=args.min_mem_pct,
            max_gpu_mem_pct=args.max_gpu_mem_pct,
        )
        if args.command == "gui":
            return run_gui(interval=args.interval, lines=args.lines, thresholds=thresholds)
        return run_tui(interval=args.interval, lines=args.lines, thresholds=thresholds)

    if args.command == "logs":
        entries = read_journal_logs(lines=args.lines, unit=args.unit, priority=args.priority, since=args.since,)
        if args.json:
            print(json.dumps(entries_to_dicts(entries), indent=2))
        elif entries:
            for entry in entries:
                print(entry.raw)
        else:
            print("No log entries found.")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
