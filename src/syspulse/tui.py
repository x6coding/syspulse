from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Input, Label, RichLog, Select, Static

from syspulse.logs import read_journal_logs
from syspulse.snapshot import collect_snapshot
from syspulse.status import StatusThresholds, evaluate_status

PRIORITIES = [
    ("All priorities", "all"),
    ("Error (err)", "err"),
    ("Warning (warning)", "warning"),
    ("Notice (notice)", "notice"),
    ("Info (info)", "info"),
]


class SyspulseApp(App):
    """Terminal UI for syspulse snapshots, health status, and journal logs."""

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh_all", "Refresh"),
    ]

    def __init__(
        self,
        *,
        interval: float = 1.5,
        lines: int = 40,
        thresholds: StatusThresholds | None = None,
    ) -> None:
        super().__init__()
        self.interval = interval
        self.lines = lines
        self.thresholds = thresholds or StatusThresholds()

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="body"):
            yield Static("Status: loading...", id="status-box")
            yield Static("Metrics: loading...", id="metrics-box")
            with Horizontal(id="log-controls"):
                yield Input(placeholder="Filter unit (e.g. ollama.service)", id="unit-input")
                yield Select(PRIORITIES, value="all", id="priority-select")
                yield Button("Refresh Logs", id="refresh-logs-btn")
            yield RichLog(id="log-view", wrap=True, highlight=False)
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_metrics()
        self.refresh_logs()
        self.set_interval(self.interval, self.refresh_metrics)

    def action_refresh_all(self) -> None:
        self.refresh_metrics()
        self.refresh_logs()

    def refresh_metrics(self) -> None:
        snap = collect_snapshot()
        report = evaluate_status(snap, self.thresholds)

        status_widget = self.query_one("#status-box", Static)
        if report.healthy:
            status_widget.update("Status: HEALTHY")
        else:
            status_widget.update("Status: WARNINGS — " + " | ".join(report.warnings))

        gpu_line = (
            f"GPU ({snap.gpu.name}): {snap.gpu.memory_used_mb} / {snap.gpu.memory_total_mb} MiB "
            f"({snap.gpu.utilization_pct}% util)"
            if snap.gpu is not None
            else "GPU: none detected"
        )
        metrics_text = (
            f"Load (1m/5m/15m): {snap.load_1m:.2f} / {snap.load_5m:.2f} / {snap.load_15m:.2f}\n"
            f"Memory Available: {snap.mem_available_mb} / {snap.mem_total_mb} MiB\n"
            f"{gpu_line}"
        )
        self.query_one("#metrics-box", Static).update(metrics_text)

    def refresh_logs(self) -> None:
        unit_val = self.query_one("#unit-input", Input).value.strip() or None
        prio_val = self.query_one("#priority-select", Select).value
        priority = None if prio_val in (None, "all", Select.BLANK) else str(prio_val)

        entries = read_journal_logs(lines=self.lines, unit=unit_val, priority=priority)
        log_view = self.query_one("#log-view", RichLog)
        log_view.clear()
        if entries:
            for entry in entries:
                log_view.write(entry.raw)
        else:
            log_view.write("No log entries found.")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "refresh-logs-btn":
            self.refresh_logs()


def run_tui(
    *,
    interval: float = 1.5,
    lines: int = 40,
    thresholds: StatusThresholds | None = None,
) -> int:
    app = SyspulseApp(interval=interval, lines=lines, thresholds=thresholds)
    app.run()
    return 0
