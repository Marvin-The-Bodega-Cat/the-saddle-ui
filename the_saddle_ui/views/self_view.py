"""Self-improvement view — maps to the SELF anchor.

Mastery: coach a human to a stated goal. Resolves in ~hours-weeks.
The cheapest, fastest loop. What you lean on for volume during calibration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from the_saddle.types import AnchorType
from ..core import SaddleUI, DashboardState, Phase


@dataclass
class SelfViewState:
    """State for the self-improvement dashboard view."""
    dashboard: DashboardState
    goals: list[dict] = field(default_factory=list)
    active_goal: dict | None = None

    @property
    def title(self) -> str:
        return "Self-Improvement"

    @property
    def subtitle(self) -> str:
        return "Mastery — coaching yourself to stated goals"

    @property
    def key_metric(self) -> str:
        if self.dashboard.stats:
            return f"Calibration: {1 - self.dashboard.stats.calibration_error:.1%}"
        return "No data"

    @property
    def insight(self) -> str:
        """One-line insight from the data."""
        if not self.dashboard.stats or self.dashboard.stats.resolved_count == 0:
            return "No receipts yet. Start a season to begin calibrating."
        err = self.dashboard.stats.calibration_error
        n = self.dashboard.stats.resolved_count
        if err < 0.1:
            return f"Tight calibration ({err:.1%} error over {n} receipts). Near graduation."
        elif err < 0.3:
            return f"Moderate calibration ({err:.1%} error over {n} receipts). Keep going."
        return f"Loose calibration ({err:.1%} error over {n} receipts). Gap still wide."


def get_self_view(ui: SaddleUI, entity_id: str, phase: Phase) -> SelfViewState:
    """Build the self-improvement view state from the ledger."""
    dashboard = ui.get_dashboard(entity_id, AnchorType.SELF, phase)
    return SelfViewState(dashboard=dashboard)
