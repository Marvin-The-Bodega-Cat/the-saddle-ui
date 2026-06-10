"""World understanding view — maps to the REALITY anchor.

Run a system unattended. Resolves in ~months.
Judge type: instrument (telemetry/uptime). Gameability: low.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from the_saddle.types import AnchorType
from ..core import SaddleUI, DashboardState, Phase


@dataclass
class RealityViewState:
    """State for the world understanding dashboard view."""
    dashboard: DashboardState
    systems: list[dict] = field(default_factory=list)
    active_system: dict | None = None

    @property
    def title(self) -> str:
        return "World Understanding"

    @property
    def subtitle(self) -> str:
        return "Running systems unattended — the world doesn't care"

    @property
    def key_metric(self) -> str:
        if self.dashboard.stats and self.dashboard.stats.resolved_count > 0:
            return f"Uptime: {self.dashboard.stats.resolved_count} data points"
        return "No reality data"

    @property
    def insight(self) -> str:
        if not self.dashboard.stats or self.dashboard.stats.resolved_count == 0:
            return "Reality anchor is the slowest. Data accrues over months. Start early."
        err = self.dashboard.stats.calibration_error
        n = self.dashboard.stats.resolved_count
        return f"{n} reality readings. σ_w={self.dashboard.stats.sigma_w_mean:.3f}. The world doesn't care — but it also doesn't lie."


def get_reality_view(ui: SaddleUI, entity_id: str, phase: Phase) -> RealityViewState:
    dashboard = ui.get_dashboard(entity_id, AnchorType.REALITY, phase)
    return RealityViewState(dashboard=dashboard)
