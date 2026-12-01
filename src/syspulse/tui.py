from collections.abc import Callable

from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Footer, Header, Input, RichLog, Select, Static

from syspulse.logs import LogEntry, read_journal_logs
from syspulse.snapshot import SystemSnapshot, collect_snapshot
from syspulse.status import StatusThresholds, evaluate_status

Collector = Callable[[], SystemSnapshot]
LogReader = Callable[..., list[LogEntry]]

PRIORITIES = [
    ("All priorities", "all"),
    ("Error (err)", "err"),
    ("Warning (warning)", "warning"),
    ("Notice (notice)", "notice"),
    ("Info (info)", "info"),
]


class SyspulseApp(App):
    """Terminal UI for syspulse snapshots, health status, and journal logs."""

    TITLE = "syspulse"

    CSS = """
    Screen {
        layout: vertical;
    }

    #status-banner {
        height: auto;
        padding: 0 1;
        text-style: bold;
    }

    #status-banner.healthy {
        background: $success-darken-2;
        color: $text;
    }

    #status-banner.warning {
        background: $error-darken-1;
        color: $text;
    }

    #metric-cards {
        height: auto;
        margin: 1 0 0 0;
    }

    #metric-cards Static {
        width: 1fr;
        height: auto;
        min-height: 5;
        border: round $primary;
        padding: 0 1;
        margin: 0 1 0 0;
    }

    #gpu-card {
        margin: 0;
    }

    #log-controls {
        height: auto;
        margin: 1 0;
        align-vertical: middle;
    }

    #unit-input {
        width: 1fr;
        margin: 0 1 0 0;
    }

    #priority-select {
        width: 24;
        margin: 0 1 0 0;
    }

    #refresh-btn {
        width: auto;
    }

    #log-view {
        height: 1fr;
        border: round $secondary;
        padding: 0 1;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh_all", "Refresh"),
        ("/", "focus_filter", "Filter Unit"),
    ]

    def __init__(
        self,
        *,
        interval: float = 1.5,
        lines: int = 40,
        thresholds: StatusThresholds | None = None,
        collector: Collector | None = None,
        log_reader: LogReader | None = None,
    ) -> None:
        super().__init__()
        self.interval = interval
        self.lines = lines
        self.thresholds = thresholds or StatusThresholds()
        self._collector = collector or collect_snapshot
        self._log_reader = log_reader or read_journal_logs

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Status: loading...", id="status-banner")
        with Horizontal(id="metric-cards"):
            yield Static("CPU\nloading...", id="cpu-card")
            yield Static("Memory\nloading...", id="mem-card")
            yield Static("GPU\nloading...", id="gpu-card")
        with Horizontal(id="log-controls"):
            yield Input(placeholder="Filter unit (e.g. ollama.service)", id="unit-input")
            yield Select(PRIORITIES, value="all", allow_blank=False, id="priority-select")
            yield Button("Refresh Logs", id="refresh-btn")
        yield RichLog(id="log-view", wrap=True, highlight=False)
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_all()
        self.set_interval(self.interval, self.refresh_metrics)

    def action_focus_filter(self) -> None:
        self.query_one("#unit-input", Input).focus()

    def action_refresh_all(self) -> None:
        self.refresh_all()

    def refresh_all(self) -> None:
        self.refresh_metrics()
        self.refresh_logs()

    def refresh_metrics(self) -> None:
        banner = self.query_one("#status-banner", Static)
        try:
            snap: SystemSnapshot = self._collector()
        except Exception as exc:
            banner.update(f"Status: WARNINGS — Failed to collect snapshot: {exc}")
            banner.remove_class("healthy")
            banner.add_class("warning")
            return

        report = evaluate_status(snap, self.thresholds)

        if report.healthy:
            banner.update("Status: HEALTHY")
            banner.remove_class("warning")
            banner.add_class("healthy")
        else:
            banner.update("Status: WARNINGS — " + " | ".join(report.warnings))
            banner.remove_class("healthy")
            banner.add_class("warning")

        self.query_one("#cpu-card", Static).update(
            f"CPU\nLoad (1m/5m/15m):\n{snap.load_1m:.2f} / {snap.load_5m:.2f} / {snap.load_15m:.2f}"
        )
        self.query_one("#mem-card", Static).update(
            f"Memory\nAvailable: {snap.mem_available_mb} / {snap.mem_total_mb} MiB"
        )
        if snap.gpu is not None:
            self.query_one("#gpu-card", Static).update(
                f"GPU ({snap.gpu.name})\n"
                f"VRAM: {snap.gpu.memory_used_mb} / {snap.gpu.memory_total_mb} MiB\n"
                f"Util: {snap.gpu.utilization_pct}%"
            )
        else:
            self.query_one("#gpu-card", Static).update("GPU\nnone detected")

    def refresh_logs(self) -> None:
        unit = self.query_one("#unit-input", Input).value.strip() or None
        raw_priority = self.query_one("#priority-select", Select).value
        priority = None if not isinstance(raw_priority, str) or raw_priority == "all" else raw_priority

        log_view = self.query_one("#log-view", RichLog)
        log_view.clear()
        try:
            entries: list[LogEntry] = self._log_reader(
                lines=self.lines, unit=unit, priority=priority
            )
        except Exception as exc:
            log_view.write(f"Error loading logs: {exc}")
            return

        if entries:
            for entry in entries:
                log_view.write(entry.raw)
        else:
            log_view.write("No log entries found.")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "refresh-btn":
            self.refresh_logs()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "unit-input":
            self.refresh_logs()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "priority-select":
            self.refresh_logs()


def run_tui(
    *,
    interval: float = 1.5,
    lines: int = 40,
    thresholds: StatusThresholds | None = None,
    collector: Collector | None = None,
    log_reader: LogReader | None = None,
) -> int:
    app = SyspulseApp(
        interval=interval,
        lines=lines,
        thresholds=thresholds,
        collector=collector,
        log_reader=log_reader,
    )
    app.run()
    return 0
