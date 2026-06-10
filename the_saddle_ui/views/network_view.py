"""Relationship improvement view — maps to the NETWORK anchor.

Move a target to a specific action. Resolves in ~days-weeks.
Judge type: observer (webhook/scraper). Gameability: medium.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from the_saddle.types import AnchorType
from ..core import SaddleUI, DashboardState, Phase


@dataclass
class NetworkViewState:
    """State for the relationship improvement dashboard view."""
    dashboard: DashboardState
    targets: list[dict] = field(default_factory=list)
    active_target: dict | None = None

    @property
    def title(self) -> str:
        return "Relationship Improvement"

    @property
    def subtitle(self) -> str:
        return "Moving others to specific actions"

    @property
    def key_metric(self) -> str:
        if self.dashboard.stats and self.dashboard.stats.resolved_count > 0:
            return f"Network impact: {self.dashboard.stats.resolved_count} resolved"
        return "No network data"

    @property
    def insight(self) -> str:
        if not self.dashboard.stats or self.dashboard.stats.resolved_count == 0:
            return "No network actions tracked yet. Define a target and publish."
        pending = self.dashboard.pending_count
        resolved = self.dashboard.stats.resolved_count
        if pending > resolved:
            return f"{pending} actions pending, {resolved} resolved. Network slower than self — expected."
        return f"{resolved} network actions resolved. External minds are the real test."


def get_network_view(ui: SaddleUI, entity_id: str, phase: Phase) -> NetworkViewState:
    dashboard = ui.get_dashboard(entity_id, AnchorType.NETWORK, phase)
    return NetworkViewState(dashboard=dashboard)
