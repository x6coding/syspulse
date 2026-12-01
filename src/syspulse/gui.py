from collections.abc import Callable
from dataclasses import dataclass
import sys
import threading

from syspulse.logs import LogEntry, read_journal_logs
from syspulse.snapshot import SystemSnapshot, collect_snapshot
from syspulse.status import StatusThresholds, evaluate_status

APP_ID = "io.github.syspulse.Syspulse"

Collector = Callable[[], SystemSnapshot]
LogReader = Callable[..., list[LogEntry]]

PRIORITIES: tuple[tuple[str, str], ...] = (
    ("All priorities", "all"),
    ("Error (err)", "err"),
    ("Warning (warning)", "warning"),
    ("Notice (notice)", "notice"),
    ("Info (info)", "info"),
)


@dataclass(frozen=True)
class MetricCardData:
    title: str
    primary_value: str
    secondary_text: str
    fraction: float | None
    warning: bool


@dataclass(frozen=True)
class GuiViewState:
    healthy: bool
    status_title: str
    status_detail: str
    cpu: MetricCardData
    memory: MetricCardData
    gpu: MetricCardData


def _clamp_fraction(value: float) -> float:
    return max(0.0, min(1.0, value))


def build_view_state(snap: SystemSnapshot, thresholds: StatusThresholds) -> GuiViewState:
    report = evaluate_status(snap, thresholds)

    cpu_warn = snap.load_1m > thresholds.max_load_1m
    load_cap = max(thresholds.max_load_1m, 0.01)
    cpu_card = MetricCardData(
        title="CPU Load",
        primary_value=f"{snap.load_1m:.2f}",
        secondary_text=f"5m: {snap.load_5m:.2f}  •  15m: {snap.load_15m:.2f}  •  max {thresholds.max_load_1m:.1f}",
        fraction=_clamp_fraction(snap.load_1m / load_cap),
        warning=cpu_warn,
    )

    mem_used_mb = max(0, snap.mem_total_mb - snap.mem_available_mb)
    if snap.mem_total_mb > 0:
        avail_pct = (snap.mem_available_mb / snap.mem_total_mb) * 100.0
        used_fraction = _clamp_fraction(mem_used_mb / snap.mem_total_mb)
        mem_warn = avail_pct < thresholds.min_avail_mem_pct
        mem_secondary = (
            f"{snap.mem_available_mb:,} / {snap.mem_total_mb:,} MiB free ({avail_pct:.1f}%)"
        )
        mem_primary = f"{100.0 - avail_pct:.1f}%"
    else:
        used_fraction = 0.0
        mem_warn = False
        mem_primary = "0.0%"
        mem_secondary = "0 / 0 MiB"

    mem_card = MetricCardData(
        title="Memory",
        primary_value=mem_primary,
        secondary_text=mem_secondary,
        fraction=used_fraction,
        warning=mem_warn,
    )

    if snap.gpu is not None:
        gpu = snap.gpu
        if gpu.memory_total_mb > 0:
            vram_pct = (gpu.memory_used_mb / gpu.memory_total_mb) * 100.0
            vram_fraction = _clamp_fraction(gpu.memory_used_mb / gpu.memory_total_mb)
            gpu_warn = vram_pct > thresholds.max_gpu_mem_pct
        else:
            vram_pct = 0.0
            vram_fraction = 0.0
            gpu_warn = False
        gpu_card = MetricCardData(
            title=gpu.name,
            primary_value=f"{gpu.memory_used_mb:,} / {gpu.memory_total_mb:,} MiB",
            secondary_text=f"VRAM {vram_pct:.1f}%  •  Compute {gpu.utilization_pct}%",
            fraction=vram_fraction,
            warning=gpu_warn,
        )
    else:
        gpu_card = MetricCardData(
            title="GPU",
            primary_value="None detected",
            secondary_text="No NVIDIA GPU telemetry available",
            fraction=None,
            warning=False,
        )

    if report.healthy:
        status_title = "Healthy"
        status_detail = "All monitored metrics are within configured thresholds."
    else:
        status_title = f"{len(report.warnings)} Warning{'s' if len(report.warnings) != 1 else ''}"
        status_detail = "  •  ".join(report.warnings)

    return GuiViewState(
        healthy=report.healthy,
        status_title=status_title,
        status_detail=status_detail,
        cpu=cpu_card,
        memory=mem_card,
        gpu=gpu_card,
    )


def format_log_entries(entries: list[LogEntry]) -> str:
    if not entries:
        return "No log entries found."
    return "\n".join(entry.raw for entry in entries)


GUI_CSS = """
.status-banner {
    border-radius: 12px;
    padding: 12px 16px;
    border: 1px solid alpha(@borders, 0.7);
}
.status-banner.healthy {
    background-color: alpha(@success_color, 0.14);
    border-color: alpha(@success_color, 0.45);
}
.status-banner.warning {
    background-color: alpha(@error_color, 0.16);
    border-color: alpha(@error_color, 0.55);
}
.status-pill {
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 0.85em;
    font-weight: 700;
}
.status-pill.healthy {
    background-color: alpha(@success_color, 0.22);
    color: @success_color;
}
.status-pill.warning {
    background-color: alpha(@error_color, 0.24);
    color: @error_color;
}
.metric-card {
    background-color: @card_bg_color;
    border-radius: 14px;
    padding: 16px;
    border: 1px solid alpha(@borders, 0.6);
}
.metric-card.warning {
    border-color: alpha(@error_color, 0.65);
}
.metric-title {
    font-size: 0.9em;
    font-weight: 600;
    opacity: 0.75;
}
.metric-value {
    font-size: 1.75em;
    font-weight: 800;
    font-feature-settings: "tnum" 1;
}
.metric-sub {
    font-size: 0.85em;
    opacity: 0.72;
    font-feature-settings: "tnum" 1;
}
progressbar.metric-bar trough {
    min-height: 8px;
    border-radius: 999px;
}
progressbar.metric-bar progress {
    min-height: 8px;
    border-radius: 999px;
}
progressbar.metric-bar.warning progress {
    background-color: @error_color;
}
.logs-card {
    background-color: @card_bg_color;
    border-radius: 14px;
    padding: 14px;
    border: 1px solid alpha(@borders, 0.6);
}
textview.log-view {
    font-family: monospace;
    font-size: 0.9em;
    padding: 8px;
    background-color: @view_bg_color;
}
scrolledwindow.log-scroll {
    border-radius: 10px;
    border: 1px solid alpha(@borders, 0.5);
}
"""


def run_gui(
    *,
    interval: float = 1.5,
    lines: int = 40,
    thresholds: StatusThresholds | None = None,
    collector: Collector | None = None,
    log_reader: LogReader | None = None,
) -> int:
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
    except (ImportError, ValueError) as exc:
        print(
            "error: GTK4 / Libadwaita (PyGObject) is required for 'syspulse gui'. "
            f"Install gtk4, libadwaita, and python-gobject ({exc}).",
            file=sys.stderr,
        )
        return 1

    resolved_thresholds = thresholds or StatusThresholds()
    resolved_collector = collector or collect_snapshot
    resolved_log_reader = log_reader or read_journal_logs

    class MetricCard(Gtk.Box):
        def __init__(self, initial_title: str) -> None:
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            self.add_css_class("metric-card")
            self.set_hexpand(True)

            self._title = Gtk.Label(label=initial_title, xalign=0.0)
            self._title.add_css_class("metric-title")
            self._title.set_ellipsize(Pango.EllipsizeMode.END)

            self._value = Gtk.Label(label="Loading...", xalign=0.0)
            self._value.add_css_class("metric-value")
            self._value.set_ellipsize(Pango.EllipsizeMode.END)

            self._bar = Gtk.ProgressBar()
            self._bar.add_css_class("metric-bar")
            self._bar.set_fraction(0.0)

            self._sub = Gtk.Label(label="", xalign=0.0)
            self._sub.add_css_class("metric-sub")
            self._sub.set_ellipsize(Pango.EllipsizeMode.END)

            self.append(self._title)
            self.append(self._value)
            self.append(self._bar)
            self.append(self._sub)

        def update_data(self, data: MetricCardData) -> None:
            self._title.set_label(data.title)
            self._value.set_label(data.primary_value)
            self._sub.set_label(data.secondary_text)

            if data.fraction is None:
                self._bar.set_visible(False)
            else:
                self._bar.set_visible(True)
                self._bar.set_fraction(data.fraction)

            if data.warning:
                self.add_css_class("warning")
                self._bar.add_css_class("warning")
            else:
                self.remove_css_class("warning")
                self._bar.remove_css_class("warning")

    class SyspulseWindow(Adw.ApplicationWindow):
        def __init__(self, app: Adw.Application) -> None:
            super().__init__(application=app, title="Syspulse")
            self.set_default_size(1040, 720)
            self._paused = False
            self._metrics_busy = False
            self._logs_busy = False
            self._timer_id: int | None = None

            toolbar_view = Adw.ToolbarView()
            self.set_content(toolbar_view)

            header = Adw.HeaderBar()
            header.set_title_widget(
                Adw.WindowTitle(title="Syspulse", subtitle="System Health & Journal Monitor")
            )

            self._status_pill = Gtk.Label(label="Loading")
            self._status_pill.add_css_class("status-pill")
            header.pack_start(self._status_pill)

            self._pause_btn = Gtk.ToggleButton(label="Pause")
            self._pause_btn.set_tooltip_text("Pause or resume live metric polling")
            self._pause_btn.connect("toggled", self._on_pause_toggled)
            header.pack_end(self._pause_btn)

            refresh_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
            refresh_btn.set_tooltip_text("Refresh metrics and logs (Ctrl+R)")
            refresh_btn.connect("clicked", lambda _btn: self.refresh_all())
            header.pack_end(refresh_btn)

            toolbar_view.add_top_bar(header)

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            root.set_margin_top(14)
            root.set_margin_bottom(14)
            root.set_margin_start(16)
            root.set_margin_end(16)
            toolbar_view.set_content(root)

            # Status banner
            self._banner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            self._banner.add_css_class("status-banner")
            self._banner_title = Gtk.Label(label="Status: Loading...", xalign=0.0)
            self._banner_title.add_css_class("heading")
            self._banner_detail = Gtk.Label(label="Collecting initial hardware snapshot...", xalign=0.0)
            self._banner_detail.add_css_class("metric-sub")
            self._banner_detail.set_wrap(True)
            self._banner.append(self._banner_title)
            self._banner.append(self._banner_detail)
            root.append(self._banner)

            # Metric cards row
            cards_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            cards_row.set_homogeneous(True)
            self._cpu_card = MetricCard("CPU Load")
            self._mem_card = MetricCard("Memory")
            self._gpu_card = MetricCard("GPU")
            cards_row.append(self._cpu_card)
            cards_row.append(self._mem_card)
            cards_row.append(self._gpu_card)
            root.append(cards_row)

            # Journal logs card
            logs_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            logs_card.add_css_class("logs-card")
            logs_card.set_vexpand(True)

            logs_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            logs_title = Gtk.Label(label="Journal Logs", xalign=0.0)
            logs_title.add_css_class("heading")
            logs_title.set_hexpand(True)
            self._log_count_label = Gtk.Label(label="", xalign=1.0)
            self._log_count_label.add_css_class("metric-sub")
            logs_header.append(logs_title)
            logs_header.append(self._log_count_label)
            logs_card.append(logs_header)

            controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self._unit_entry = Gtk.SearchEntry()
            self._unit_entry.set_placeholder_text("Filter systemd unit (e.g. ollama.service)")
            self._unit_entry.set_hexpand(True)
            self._unit_entry.connect("activate", lambda _e: self.refresh_logs())
            controls.append(self._unit_entry)

            priority_labels = [label for label, _value in PRIORITIES]
            self._priority_dropdown = Gtk.DropDown.new_from_strings(priority_labels)
            self._priority_dropdown.set_selected(0)
            self._priority_dropdown.connect(
                "notify::selected", lambda _dd, _pspec: self.refresh_logs()
            )
            controls.append(self._priority_dropdown)

            refresh_logs_btn = Gtk.Button(label="Refresh Logs")
            refresh_logs_btn.add_css_class("suggested-action")
            refresh_logs_btn.connect("clicked", lambda _btn: self.refresh_logs())
            controls.append(refresh_logs_btn)
            logs_card.append(controls)

            scrolled = Gtk.ScrolledWindow()
            scrolled.add_css_class("log-scroll")
            scrolled.set_vexpand(True)
            scrolled.set_hexpand(True)
            self._log_buffer = Gtk.TextBuffer()
            self._log_view = Gtk.TextView(buffer=self._log_buffer)
            self._log_view.add_css_class("log-view")
            self._log_view.set_editable(False)
            self._log_view.set_cursor_visible(False)
            self._log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            scrolled.set_child(self._log_view)
            logs_card.append(scrolled)
            root.append(logs_card)

            self._install_shortcuts(app)
            self.connect("close-request", self._on_close)

            self.refresh_all()
            self._timer_id = GLib.timeout_add(int(interval * 1000), self._on_timer_tick)

        def _install_shortcuts(self, app: Adw.Application) -> None:
            refresh_action = Gio.SimpleAction.new("refresh", None)
            refresh_action.connect("activate", lambda _a, _p: self.refresh_all())
            app.add_action(refresh_action)
            app.set_accels_for_action("app.refresh", ["<Primary>r"])

            focus_action = Gio.SimpleAction.new("focus-filter", None)
            focus_action.connect("activate", lambda _a, _p: self._unit_entry.grab_focus())
            app.add_action(focus_action)
            app.set_accels_for_action("app.focus-filter", ["<Primary>f"])

            quit_action = Gio.SimpleAction.new("quit", None)
            quit_action.connect("activate", lambda _a, _p: app.quit())
            app.add_action(quit_action)
            app.set_accels_for_action("app.quit", ["<Primary>q"])

        def _on_close(self, _window: Adw.ApplicationWindow) -> bool:
            if self._timer_id is not None:
                GLib.source_remove(self._timer_id)
                self._timer_id = None
            return False

        def _on_pause_toggled(self, button: Gtk.ToggleButton) -> None:
            self._paused = button.get_active()
            button.set_label("Resume" if self._paused else "Pause")

        def _on_timer_tick(self) -> bool:
            if not self._paused:
                self.refresh_metrics()
            return True

        def refresh_all(self) -> None:
            self.refresh_metrics()
            self.refresh_logs()

        def refresh_metrics(self) -> None:
            if self._metrics_busy:
                return
            self._metrics_busy = True

            def worker() -> None:
                try:
                    snap = resolved_collector()
                    state = build_view_state(snap, resolved_thresholds)
                    GLib.idle_add(self._apply_metrics_state, state, None)
                except Exception as exc:
                    GLib.idle_add(self._apply_metrics_state, None, str(exc))

            threading.Thread(target=worker, daemon=True).start()

        def _apply_metrics_state(self, state: GuiViewState | None, error: str | None) -> bool:
            self._metrics_busy = False
            if error is not None or state is None:
                self._set_status_style(healthy=False)
                self._status_pill.set_label("Error")
                self._banner_title.set_label("Status: Collection Error")
                self._banner_detail.set_label(error or "Unknown snapshot error")
                return False

            self._set_status_style(healthy=state.healthy)
            self._status_pill.set_label(state.status_title)
            self._banner_title.set_label(f"Status: {state.status_title}")
            self._banner_detail.set_label(state.status_detail)
            self._cpu_card.update_data(state.cpu)
            self._mem_card.update_data(state.memory)
            self._gpu_card.update_data(state.gpu)
            return False

        def _set_status_style(self, *, healthy: bool) -> None:
            for widget in (self._banner, self._status_pill):
                widget.remove_css_class("healthy" if not healthy else "warning")
                widget.add_css_class("healthy" if healthy else "warning")

        def refresh_logs(self) -> None:
            if self._logs_busy:
                return
            self._logs_busy = True

            unit = self._unit_entry.get_text().strip() or None
            idx = self._priority_dropdown.get_selected()
            raw_priority = PRIORITIES[idx][1] if 0 <= idx < len(PRIORITIES) else "all"
            priority = None if raw_priority == "all" else raw_priority

            def worker() -> None:
                try:
                    entries = resolved_log_reader(lines=lines, unit=unit, priority=priority)
                    GLib.idle_add(self._apply_logs, entries, None)
                except Exception as exc:
                    GLib.idle_add(self._apply_logs, None, str(exc))

            threading.Thread(target=worker, daemon=True).start()

        def _apply_logs(self, entries: list[LogEntry] | None, error: str | None) -> bool:
            self._logs_busy = False
            if error is not None or entries is None:
                self._log_count_label.set_label("Error")
                self._log_buffer.set_text(f"Error loading logs: {error}")
                return False

            self._log_count_label.set_label(
                f"{len(entries)} line{'s' if len(entries) != 1 else ''}"
            )
            self._log_buffer.set_text(format_log_entries(entries))
            return False

    class SyspulseGuiApp(Adw.Application):
        def __init__(self) -> None:
            super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

        def do_startup(self) -> None:
            Adw.Application.do_startup(self)
            provider = Gtk.CssProvider()
            provider.load_from_string(GUI_CSS)
            display = Gdk.Display.get_default()
            if display is not None:
                Gtk.StyleContext.add_provider_for_display(
                    display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
                )

        def do_activate(self) -> None:
            win = self.props.active_window
            if win is None:
                win = SyspulseWindow(self)
            win.present()

    app = SyspulseGuiApp()
    return int(app.run([]))
