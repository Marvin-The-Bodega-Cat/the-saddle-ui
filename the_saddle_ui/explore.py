"""Explore mode — game designer wizard.

0→1: design the calibration game. Define tasks, rubrics, thresholds.
This is where you set up the experiment before running it.

The wizard walks through:
  1. Pick anchor type (self/network/reality)
  2. Name the season
  3. Define tasks (prompt + rubric)
  4. Set thresholds (or use defaults)
  5. Generate frozen suite hash
  6. Save season config
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from the_saddle.types import AnchorType
from .core import SaddleUI, SeasonConfig, TaskDefinition, SeasonStatus


# ------------------------------------------------------------------
# Wizard steps
# ------------------------------------------------------------------

WIZARD_STEPS = [
    "anchor",      # Pick anchor type
    "name",        # Name the season
    "tasks",       # Define tasks
    "thresholds",  # Set thresholds
    "review",      # Review and save
]

ANCHOR_DESCRIPTIONS = {
    "self": "Self-improvement — coach yourself to stated goals. Fast loop, high volume.",
    "network": "Relationship improvement — move others to specific actions. Medium loop.",
    "reality": "World understanding — run systems unattended. Slow loop, low gameability.",
}

DEFAULT_THRESHOLDS = {
    "sigma_floor": 0.05,
    "sigma_ceiling": 0.40,
    "threshold_cost": 1.0,
    "threshold_ff": 0.30,
    "window_cap": 50,
    "window_n": 10,
}


@dataclass
class WizardState:
    """State for the explore wizard."""
    current_step: str = "anchor"
    anchor: str = "self"
    season_name: str = ""
    entity_id: str = ""
    tasks: list[dict] = field(default_factory=list)
    thresholds: dict = field(default_factory=lambda: dict(DEFAULT_THRESHOLDS))
    saved: bool = False
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "current_step": self.current_step,
            "anchor": self.anchor,
            "season_name": self.season_name,
            "entity_id": self.entity_id,
            "tasks": self.tasks,
            "thresholds": self.thresholds,
            "saved": self.saved,
            "error": self.error,
            "anchor_description": ANCHOR_DESCRIPTIONS.get(self.anchor, ""),
        }

    def add_task(self, prompt: str, rubric: str, difficulty: float = 0.5, resolution_hours: int = 24):
        self.tasks.append({
            "id": hashlib.sha256(f"{prompt}{rubric}".encode()).hexdigest()[:12],
            "prompt": prompt,
            "rubric": rubric,
            "difficulty_estimate": difficulty,
            "expected_resolution_hours": resolution_hours,
        })


def create_season_from_wizard(
    ui: SaddleUI,
    wizard: WizardState,
) -> SeasonConfig:
    """Convert wizard state to a SeasonConfig and register it."""
    tasks = [
        TaskDefinition(
            id=t["id"],
            prompt=t["prompt"],
            rubric=t["rubric"],
            anchor_type=AnchorType(wizard.anchor),
            difficulty_estimate=t.get("difficulty_estimate", 0.5),
            expected_resolution_hours=t.get("expected_resolution_hours", 24),
        )
        for t in wizard.tasks
    ]
    return ui.create_season(
        name=wizard.season_name,
        entity_id=wizard.entity_id,
        anchor_type=AnchorType(wizard.anchor),
        tasks=tasks,
        thresholds=wizard.thresholds,
    )


def generate_suite_hash(tasks: list[dict], thresholds: dict) -> str:
    """Generate a content-addressed hash for the frozen suite."""
    payload = json.dumps({
        "tasks": tasks,
        "thresholds": thresholds,
    }, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def quick_start(
    ui: SaddleUI,
    entity_id: str = "default",
    anchor: str = "self",
    task_count: int = 3,
) -> SeasonConfig:
    """Quick-start a season with sensible defaults — no wizard needed."""
    tasks = []
    if anchor == "self":
        defaults = [
            ("Write a function that solves a simple problem.", "- function works correctly\n- includes type hints\n- handles edge cases"),
            ("Explain a concept clearly in under 100 words.", "- accurate\n- concise\n- no jargon without explanation"),
            ("Complete a small creative task (e.g., write a haiku).", "- follows the form\n- original\n- evokes a response"),
        ]
    elif anchor == "network":
        defaults = [
            ("Post content that gets engagement.", "- posted publicly\n- receives replies within 48h\n- at least one meaningful interaction"),
            ("Reach out to someone with a specific ask.", "- message sent\n- response received within 72h\n- ask is clear and specific"),
            ("Share a prediction publicly.", "- prediction is dated and falsifiable\n- posted where others can see\n- resolution criteria are clear"),
        ]
    else:
        defaults = [
            ("Deploy a system that stays up.", "- deployed and running\n- uptime > 95% over 7 days\n- logs show normal operation"),
            ("Monitor a metric for a week.", "- data collected daily\n- no gaps > 4h\n- baseline established"),
            ("Make a prediction about a real-world outcome.", "- prediction is specific and measurable\n- resolution date set\n- outcome independently verifiable"),
        ]

    for i, (prompt, rubric) in enumerate(defaults[:task_count]):
        tasks.append(TaskDefinition(
            id=f"task-{i+1:03d}",
            prompt=prompt,
            rubric=rubric,
            anchor_type=AnchorType(anchor),
        ))

    return ui.create_season(
        name=f"Quick Start — {anchor}",
        entity_id=entity_id,
        anchor_type=AnchorType(anchor),
        tasks=tasks,
    )
