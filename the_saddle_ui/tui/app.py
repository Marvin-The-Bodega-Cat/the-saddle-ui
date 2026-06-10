"""TUI app for The Saddle — terminal-native interface.

Uses Textual for a rich terminal UI with:
  - Three tabs: self, network, reality
  - Explore mode: game design wizard
  - Exploit mode: season dashboard with live stats
  - Gate status bar
  - Keyboard shortcuts
"""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import (
    Header, Footer, Static, Button, Input, TextArea,
    TabbedContent, TabPane, Label, ProgressBar, DataTable,
    Select, Switch, RichLog,
)
from textual.binding import Binding
from textual.reactive import reactive
from textual import work
from pathlib import Path
import json

from the_saddle.types import AnchorType, CalibrationState
from ..core import SaddleUI, Phase, UIMode
from ..views.self_view import get_self_view
from ..views.network_view import get_network_view
from ..views.reality_view import get_reality_view
from ..explore import (
    WizardState, WIZARD_STEPS, ANCHOR_DESCRIPTIONS,
    DEFAULT_THRESHOLDS, create_season_from_wizard, quick_start,
    generate_suite_hash,
)
from ..exploit import get_season_dashboard


# ------------------------------------------------------------------
# Main TUI App
# ------------------------------------------------------------------

class SaddleTUI(App):
    """The Saddle — terminal calibration dashboard."""

    CSS = """
    Screen {
        background: #0a0a0f;
    }

    #header-bar {
        dock: top;
        height: 3;
        background: #12121f;
        border-bottom: solid #2a2a4a;
        padding: 0 1;
    }

    #header-bar Static {
        color: #c0c0ff;
    }

    #view-container {
        height: 1fr;
    }

    #gate-bar {
        dock: bottom;
        height: 3;
        background: #12121f;
        border-top: solid #2a2a4a;
        padding: 0 1;
    }

    .gate-pass {
        color: #00ff88;
    }

    .gate-fail {
        color: #ff4466;
    }

    .gate-pending {
        color: #ffaa44;
    }

    .metric-value {
        color: #88aaff;
        text-style: bold;
    }

    .metric-label {
        color: #666688;
    }

    .insight-text {
        color: #aaaacc;
        padding: 1;
        background: #18182a;
        border: solid #2a2a4a;
    }

    TabbedContent {
        height: 1fr;
    }

    TabPane {
        padding: 1 2;
    }

    DataTable {
        height: 10;
        margin: 1 0;
    }

    #phase-switch {
        dock: top;
        height: 3;
        background: #18182a;
        padding: 0 1;
        border-bottom: solid #2a2a4a;
    }

    #wizard-container {
        height: 1fr;
        padding: 1 2;
    }

    .wizard-prompt {
        color: #88aaff;
        text-style: bold;
        padding: 1 0;
    }

    .wizard-help {
        color: #666688;
        padding: 0 0 1 0;
    }

    Button {
        margin: 0 1 0 0;
    }

    .quick-start-btn {
        dock: right;
        margin-left: 2;
    }

    ProgressBar {
        width: 30;
        height: 1;
    }

    .status-line {
        height: 1;
        padding: 0 1;
    }

    .scaled-badge {
        background: #00ff44;
        color: #000;
        padding: 0 2;
    }

    .failed-badge {
        background: #ff4444;
        color: #000;
        padding: 0 2;
    }

    .calibrating-badge {
        background: #ffaa44;
        color: #000;
        padding: 0 2;
    }
    """

    BINDINGS = [
        Binding("1", "switch_tab('self')", "Self"),
        Binding("2", "switch_tab('network')", "Network"),
        Binding("3", "switch_tab('reality')", "Reality"),
        Binding("e", "toggle_phase", "Explore/Exploit"),
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("s", "quick_start_action", "Quick Start"),
    ]

    phase: reactive[str] = reactive("explore")
    current_anchor: reactive[str] = reactive("self")

    def __init__(self, data_dir: str = "~/.saddle", entity_id: str = "default"):
        super().__init__()
        self.ui = SaddleUI(data_dir)
        self.entity_id = entity_id
        self.wizard = WizardState(entity_id=entity_id)

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        # Phase switcher
        with Horizontal(id="phase-switch"):
            yield Static("PHASE: ", classes="metric-label")
            yield Button("EXPLORE (0→1)", id="btn-explore", variant="primary")
            yield Button("EXPLOIT (1→n)", id="btn-exploit", variant="default")
            yield Static("e", classes="metric-label")
            yield Button("QUICK START", id="btn-quick-start", variant="success")

        # Main content with tabs
        with TabbedContent(id="view-container"):
            with TabPane("Self-Improvement", id="tab-self"):
                yield ScrollableContainer(id="pane-self")
            with TabPane("Relationship Improvement", id="tab-network"):
                yield ScrollableContainer(id="pane-network")
            with TabPane("World Understanding", id="tab-reality"):
                yield ScrollableContainer(id="pane-reality")

        # Gate status bar
        with Horizontal(id="gate-bar"):
            yield Static("GATE: ", classes="metric-label")
            yield Static("---", id="gate-sigma", classes="gate-pending")
            yield Static(" | ", classes="metric-label")
            yield Static("---", id="gate-cost", classes="gate-pending")
            yield Static(" | ", classes="metric-label")
            yield Static("---", id="gate-ff", classes="gate-pending")

        yield Footer()

    def on_mount(self):
        self.ui.open()
        self.refresh_all()
        self._update_gate_bar()

    def on_unmount(self):
        self.ui.close()

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def action_switch_tab(self, anchor: str):
        self.current_anchor = anchor
        tab_id = f"tab-{anchor}"
        self.query_one(TabbedContent).active = tab_id
        self.refresh_view()

    def action_toggle_phase(self):
        self.phase = "exploit" if self.phase == "explore" else "explore"
        btn_explore = self.query_one("#btn-explore", Button)
        btn_exploit = self.query_one("#btn-exploit", Button)
        btn_explore.variant = "primary" if self.phase == "explore" else "default"
        btn_exploit.variant = "primary" if self.phase == "exploit" else "default"
        self.refresh_all()

    def action_refresh(self):
        self.refresh_all()

    def action_quick_start_action(self):
        quick_start(self.ui, self.entity_id, self.current_anchor)
        self.phase = "exploit"
        self.action_toggle_phase()
        self.refresh_all()
        self.notify(f"Quick start season created for {self.current_anchor}")

    def on_button_pressed(self, event: Button.Pressed):
        btn_id = event.button.id
        if btn_id == "btn-explore":
            self.phase = "explore"
            self.refresh_all()
            btn_exploit = self.query_one("#btn-exploit", Button)
            btn_exploit.variant = "default"
        elif btn_id == "btn-exploit":
            self.phase = "exploit"
            self.refresh_all()
            btn_explore = self.query_one("#btn-explore", Button)
            btn_explore.variant = "default"
        elif btn_id == "btn-quick-start":
            self.action_quick_start_action()

    # ------------------------------------------------------------------
    # View rendering
    # ------------------------------------------------------------------

    def refresh_all(self):
        self.refresh_view()
        self._update_gate_bar()

    def refresh_view(self):
        anchor = self.current_anchor
        pane_id = f"pane-{anchor}"
        pane = self.query_one(f"#{pane_id}", ScrollableContainer)
        pane.remove_children()

        if self.phase == "explore":
            self._render_explore(pane, anchor)
        else:
            self._render_exploit(pane, anchor)

    def _render_explore(self, pane: ScrollableContainer, anchor: str):
        """Render the game designer wizard."""
        w = self.wizard
        w.anchor = anchor

        pane.mount(Static(
            f"🎯 Game Designer — {ANCHOR_DESCRIPTIONS.get(anchor, '')}",
            classes="wizard-prompt",
        ))

        # Show current state
        if not w.season_name:
            pane.mount(Static(
                "\nStart by naming your season below, then define tasks and thresholds."
                "\nPress 's' to quick-start with defaults.",
                classes="wizard-help",
            ))

        pane.mount(Static(f"\nSeason name: {w.season_name or '(not set)'}", classes="metric-label"))
        pane.mount(Static(f"Entity: {w.entity_id}", classes="metric-label"))
        pane.mount(Static(f"Tasks defined: {len(w.tasks)}", classes="metric-label"))
        pane.mount(Static(f"Anchor: {anchor}", classes="metric-label"))

        if w.tasks:
            pane.mount(Static("\nTasks:", classes="wizard-prompt"))
            for t in w.tasks:
                pane.mount(Static(
                    f"  [{t['id'][:8]}] {t['prompt'][:60]}...",
                    classes="metric-label",
                ))

        if w.saved:
            pane.mount(Static("\n✓ Season saved. Switch to EXPLOIT mode to run.", classes="gate-pass"))

        pane.mount(Static(
            f"\nThresholds: σ_floor={w.thresholds['sigma_floor']}, σ_ceiling={w.thresholds['sigma_ceiling']}, "
            f"window_n={w.thresholds['window_n']}, window_cap={w.thresholds['window_cap']}",
            classes="metric-label",
        ))

    def _render_exploit(self, pane: ScrollableContainer, anchor: str):
        """Render the season dashboard."""
        anchor_type = AnchorType(anchor)
        dashboard = get_season_dashboard(self.ui, self.entity_id, anchor_type)

        # Status line
        state = dashboard.dashboard.calibration_state
        badge_class = {
            CalibrationState.SCALED: "scaled-badge",
            CalibrationState.FAILURE_TO_GRADUATE: "failed-badge",
            CalibrationState.CALIBRATING: "calibrating-badge",
        }.get(state, "calibrating-badge")

        pane.mount(Static(
            f"Season: {dashboard.config.name}  [{state.value}]  "
            f"Builds: {dashboard.dashboard.stats.resolved_count if dashboard.dashboard.stats else 0} resolved, "
            f"{dashboard.dashboard.window_remaining} remaining",
            classes=f"status-line {badge_class}",
        ))

        # Key metrics
        stats = dashboard.dashboard.stats
        if stats:
            pane.mount(Static(""))
            pane.mount(Static(
                f"Calibration Error: {stats.calibration_error:.3f}    "
                f"σ_w: {stats.sigma_w_mean:.3f}    "
                f"σ_s: {stats.sigma_s_mean:.3f}    "
                f"FF: {stats.field_faking_index:.3f}    "
                f"λ: {stats.lambda_rate:.1f}/day    "
                f"Cost: {stats.maintenance_cost_per_cycle:.0f} tokens",
                classes="metric-value",
            ))

        # Progress bar
        pane.mount(Static(""))
        bar = ProgressBar(total=1.0, show_eta=False)
        bar.advance(dashboard.progress_pct)
        pane.mount(bar)
        pane.mount(Static(
            f"  {dashboard.progress_pct:.0%} through calibration window",
            classes="metric-label",
        ))

        # Gate status
        pane.mount(Static("\nGate:", classes="wizard-prompt"))
        for c in dashboard.gate_status.get("conditions", []):
            mark = "✓" if c["passed"] else "✗"
            cls = "gate-pass" if c["passed"] else "gate-fail"
            pane.mount(Static(f"  {mark} {c['name']}", classes=cls))

        if dashboard.gate_status["passed"]:
            pane.mount(Static("\n  >>> GATE PASSED — graduating to SCALED <<<", classes="gate-pass"))

        # Insight
        pane.mount(Static(""))
        pane.mount(Static(f"  {dashboard.summary_line}", classes="insight-text"))

        # Receipt feed
        if dashboard.dashboard.recent_receipts:
            pane.mount(Static("\nRecent Receipts:", classes="wizard-prompt"))
            for r in dashboard.dashboard.recent_receipts:
                status = r["status"]
                mark = "✓" if status == "resolved" else "…"
                if r["sigma_w"] is not None:
                    pane.mount(Static(
                        f"  {mark} [{status}] σ_w={r['sigma_w']:.3f} | {r['claim'][:50]}",
                        classes="metric-label",
                    ))
                else:
                    pane.mount(Static(
                        f"  {mark} [{status}] | {r['claim'][:50]}",
                        classes="metric-label",
                    ))

    def _update_gate_bar(self):
        """Update the gate status bar at the bottom."""
        try:
            anchor_type = AnchorType(self.current_anchor)
            status = self.ui.engine.check_only(self.entity_id, anchor_type)
            gate = status.gate

            sigma = self.query_one("#gate-sigma", Static)
            cost = self.query_one("#gate-cost", Static)
            ff = self.query_one("#gate-ff", Static)

            sigma.update(f"σ_w: {'✓' if gate.sigma_w_bounded_and_stable else '✗'}")
            cost.update(f"Cost: {'✓' if gate.maintenance_cost_below_threshold else '✗'}")
            ff.update(f"FF: {'✓' if gate.field_faking_below_threshold else '✗'}")

            for w, passed in [
                (sigma, gate.sigma_w_bounded_and_stable),
                (cost, gate.maintenance_cost_below_threshold),
                (ff, gate.field_faking_below_threshold),
            ]:
                w.set_class(passed, "gate-pass")
                w.set_class(not passed, "gate-fail")
        except Exception:
            pass


# ------------------------------------------------------------------
# Entry point
# ------------------------------------------------------------------

def run_tui(
    data_dir: str = "~/.saddle",
    entity_id: str = "default",
):
    """Launch the TUI."""
    app = SaddleTUI(data_dir=data_dir, entity_id=entity_id)
    app.run()
