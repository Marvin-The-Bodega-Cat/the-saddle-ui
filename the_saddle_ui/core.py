"""Core shared models and state management for The Saddle UI.

Thin layer over the_saddle's types — adds UI-specific state tracking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional
import json
import os

from the_saddle.types import (
    AnchorType,
    CalibrationState,
    CalibrationStats,
    GraduationGate,
)
from the_saddle.ledger import ReceiptLedger
from the_saddle.store import ArtifactStore
from the_saddle.calibration import CalibrationEngine


class UIMode(str, Enum):
    TUI = "tui"
    WEB = "web"


class Phase(str, Enum):
    EXPLORE = "explore"   # 0→1: design the game
    EXPLOIT = "exploit"   # 1→n: run the seasons


class SeasonStatus(str, Enum):
    DRAFT = "draft"           # Game designed, not yet started
    CALIBRATING = "calibrating"
    SCALED = "scaled"
    COMPLETED = "completed"   # Season finished
    FAILED = "failed"


@dataclass
class TaskDefinition:
    """A single task in a game suite."""
    id: str
    prompt: str
    rubric: str
    anchor_type: AnchorType = AnchorType.SELF
    difficulty_estimate: float = 0.5
    expected_resolution_hours: int = 24


@dataclass
class SeasonConfig:
    """Configuration for a calibration season."""
    name: str
    entity_id: str
    anchor_type: AnchorType
    tasks: list[TaskDefinition] = field(default_factory=list)
    thresholds: dict = field(default_factory=lambda: {
        "sigma_floor": 0.05,
        "sigma_ceiling": 0.40,
        "threshold_cost": 1.0,
        "threshold_ff": 0.30,
        "window_cap": 50,
        "window_n": 10,
    })
    season_number: int = 1
    status: SeasonStatus = SeasonStatus.DRAFT


@dataclass
class DashboardState:
    """Complete UI state — reads from the ledger."""
    entity_id: str
    anchor_type: AnchorType
    phase: Phase
    season: SeasonConfig | None = None
    calibration_state: CalibrationState = CalibrationState.CALIBRATING
    stats: CalibrationStats | None = None
    gate: GraduationGate | None = None
    recent_receipts: list = field(default_factory=list)
    pending_count: int = 0
    window_remaining: int = 50

    def to_dict(self) -> dict:
        return {
            "entity_id": self.entity_id,
            "anchor_type": self.anchor_type.value,
            "phase": self.phase.value,
            "calibration_state": self.calibration_state.value,
            "window_remaining": self.window_remaining,
            "pending_count": self.pending_count,
            "stats": self.stats.to_dict() if self.stats else None,
            "gate": self.gate.to_dict() if self.gate else None,
            "season": {
                "name": self.season.name,
                "season_number": self.season.season_number,
                "status": self.season.status.value,
                "task_count": len(self.season.tasks),
            } if self.season else None,
            "recent_receipts": [
                {
                    "id": r.receipt_id[:16],
                    "claim": r.claim.text[:80],
                    "predicted": r.claim.predicted_score,
                    "observed": r.resolution.resolved_value,
                    "sigma_w": r.resolution.sigma_w,
                    "status": r.resolution.status.value,
                }
                for r in self.recent_receipts[:5]
            ],
        }


class SaddleUI:
    """Shared state manager — used by both TUI and web UI backends."""

    def __init__(self, data_dir: str = "~/.saddle"):
        self.data_dir = Path(data_dir).expanduser()
        self.store = ArtifactStore(self.data_dir / "artifacts")
        self.ledger = ReceiptLedger(self.data_dir / "ledger.sqlite3")
        self.engine = CalibrationEngine(self.ledger)
        self.season: SeasonConfig | None = None

    def open(self):
        self.ledger.open()

    def close(self):
        self.ledger.close()

    # ------------------------------------------------------------------
    # Dashboard state
    # ------------------------------------------------------------------

    def get_dashboard(
        self,
        entity_id: str,
        anchor_type: AnchorType,
        phase: Phase,
    ) -> DashboardState:
        from the_saddle.types import CalibrationStats
        status = self.engine.check_only(entity_id, anchor_type)
        stats = self.ledger.get_calibration_stats(entity_id, anchor_type)
        recent = self.ledger.list_all(entity_id, anchor_type, limit=5)
        pending = self.ledger.list_pending(entity_id)

        window_count = self.ledger.get_window_count(entity_id, anchor_type)
        thresholds = self.ledger.get_thresholds(entity_id, anchor_type)
        window_cap = thresholds.get("window_cap", 50)

        return DashboardState(
            entity_id=entity_id,
            anchor_type=anchor_type,
            phase=phase,
            season=self.season,
            calibration_state=status.state,
            stats=stats,
            gate=status.gate,
            recent_receipts=recent,
            pending_count=len(pending),
            window_remaining=max(0, window_cap - window_count),
        )

    # ------------------------------------------------------------------
    # Season management
    # ------------------------------------------------------------------

    def create_season(
        self,
        name: str,
        entity_id: str,
        anchor_type: AnchorType,
        tasks: list[TaskDefinition],
        thresholds: dict | None = None,
    ) -> SeasonConfig:
        self.season = SeasonConfig(
            name=name,
            entity_id=entity_id,
            anchor_type=anchor_type,
            tasks=tasks,
            thresholds=thresholds or self.season.thresholds if self.season else {},
            status=SeasonStatus.DRAFT,
        )
        # Apply thresholds to the engine
        th = self.season.thresholds
        self.engine.configure_thresholds(
            entity_id=entity_id,
            anchor_type=anchor_type,
            sigma_floor=th.get("sigma_floor"),
            sigma_ceiling=th.get("sigma_ceiling"),
            threshold_cost=th.get("threshold_cost"),
            threshold_ff=th.get("threshold_ff"),
            window_cap=th.get("window_cap"),
            window_n=th.get("window_n"),
        )
        return self.season

    def start_season(self) -> SeasonConfig | None:
        if not self.season:
            return None
        self.season.status = SeasonStatus.CALIBRATING
        self.engine.reset_to_calibrating(
            self.season.entity_id, self.season.anchor_type
        )
        return self.season

    def save_season(self, path: str | None = None):
        if not self.season:
            return
        p = Path(path) if path else self.data_dir / "seasons" / f"{self.season.name}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "name": self.season.name,
            "entity_id": self.season.entity_id,
            "anchor_type": self.season.anchor_type.value,
            "season_number": self.season.season_number,
            "status": self.season.status.value,
            "thresholds": self.season.thresholds,
            "tasks": [
                {
                    "id": t.id,
                    "prompt": t.prompt,
                    "rubric": t.rubric,
                    "anchor_type": t.anchor_type.value,
                    "difficulty_estimate": t.difficulty_estimate,
                    "expected_resolution_hours": t.expected_resolution_hours,
                }
                for t in self.season.tasks
            ],
        }
        p.write_text(json.dumps(data, indent=2))

    def load_season(self, path: str) -> SeasonConfig | None:
        data = json.loads(Path(path).read_text())
        tasks = [
            TaskDefinition(
                id=t["id"],
                prompt=t["prompt"],
                rubric=t["rubric"],
                anchor_type=AnchorType(t.get("anchor_type", "self")),
                difficulty_estimate=t.get("difficulty_estimate", 0.5),
                expected_resolution_hours=t.get("expected_resolution_hours", 24),
            )
            for t in data["tasks"]
        ]
        return self.create_season(
            name=data["name"],
            entity_id=data["entity_id"],
            anchor_type=AnchorType(data["anchor_type"]),
            tasks=tasks,
            thresholds=data.get("thresholds"),
        )
