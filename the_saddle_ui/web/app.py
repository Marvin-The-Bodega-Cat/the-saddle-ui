"""Web UI for The Saddle — FastAPI + HTMX + dark theme.

Serves a single-page dashboard with:
  - Tab navigation (self, network, reality)
  - Phase toggle (explore/exploit)
  - HTMX-powered live updates
  - Dark aesthetic matching Marvin's identity
"""

from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from the_saddle.types import AnchorType
from ..core import SaddleUI, Phase
from ..views.self_view import get_self_view
from ..views.network_view import get_network_view
from ..views.reality_view import get_reality_view
from ..explore import (
    WizardState, ANCHOR_DESCRIPTIONS, quick_start,
    create_season_from_wizard,
)
from ..exploit import get_season_dashboard


TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_DIR = Path(__file__).parent / "static"

saddle_app = FastAPI(title="The Saddle", version="0.1.0")
saddle_app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Global UI state (per-process — use session middleware in production)
ui = SaddleUI()
wizard = WizardState()


def get_anchor_icon(anchor: str) -> str:
    return {"self": "🎯", "network": "🔗", "reality": "🌐"}.get(anchor, "●")


# ------------------------------------------------------------------
# Page routes
# ------------------------------------------------------------------

@saddle_app.on_event("startup")
async def startup():
    ui.open()


@saddle_app.on_event("shutdown")
async def shutdown():
    ui.close()


@saddle_app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "phase": "explore",
        "anchor": "self",
    })


# ------------------------------------------------------------------
# View fragments (HTMX targets)
# ------------------------------------------------------------------

@saddle_app.get("/view/self", response_class=HTMLResponse)
async def view_self(request: Request, phase: str = "exploit", entity: str = "default"):
    view = get_self_view(ui, entity, Phase(phase))
    dashboard = get_season_dashboard(ui, entity, AnchorType.SELF)
    return templates.TemplateResponse("_self_view.html", {
        "request": request,
        "view": view,
        "dashboard": dashboard,
        "phase": phase,
        "icon": get_anchor_icon("self"),
    })


@saddle_app.get("/view/network", response_class=HTMLResponse)
async def view_network(request: Request, phase: str = "exploit", entity: str = "default"):
    view = get_network_view(ui, entity, Phase(phase))
    dashboard = get_season_dashboard(ui, entity, AnchorType.NETWORK)
    return templates.TemplateResponse("_network_view.html", {
        "request": request,
        "view": view,
        "dashboard": dashboard,
        "phase": phase,
        "icon": get_anchor_icon("network"),
    })


@saddle_app.get("/view/reality", response_class=HTMLResponse)
async def view_reality(request: Request, phase: str = "exploit", entity: str = "default"):
    view = get_reality_view(ui, entity, Phase(phase))
    dashboard = get_season_dashboard(ui, entity, AnchorType.REALITY)
    return templates.TemplateResponse("_reality_view.html", {
        "request": request,
        "view": view,
        "dashboard": dashboard,
        "phase": phase,
        "icon": get_anchor_icon("reality"),
    })


# ------------------------------------------------------------------
# Explore wizard fragments
# ------------------------------------------------------------------

@saddle_app.get("/explore", response_class=HTMLResponse)
async def explore_page(request: Request, anchor: str = "self"):
    wizard.anchor = anchor
    return templates.TemplateResponse("_explore.html", {
        "request": request,
        "wizard": wizard.to_dict(),
        "anchor": anchor,
        "icon": get_anchor_icon(anchor),
        "descriptions": ANCHOR_DESCRIPTIONS,
    })


@saddle_app.post("/explore/name")
async def explore_set_name(name: str = Form(...), entity: str = Form("default")):
    wizard.season_name = name
    wizard.entity_id = entity
    return {"ok": True, "name": name}


@saddle_app.post("/explore/add-task")
async def explore_add_task(
    prompt: str = Form(...),
    rubric: str = Form(...),
    difficulty: float = Form(0.5),
    resolution_hours: int = Form(24),
):
    wizard.add_task(prompt, rubric, difficulty, resolution_hours)
    return {"ok": True, "task_count": len(wizard.tasks)}


@saddle_app.post("/explore/thresholds")
async def explore_set_thresholds(
    sigma_floor: float = Form(0.05),
    sigma_ceiling: float = Form(0.40),
    threshold_cost: float = Form(1.0),
    threshold_ff: float = Form(0.30),
    window_cap: int = Form(50),
    window_n: int = Form(10),
):
    wizard.thresholds = {
        "sigma_floor": sigma_floor,
        "sigma_ceiling": sigma_ceiling,
        "threshold_cost": threshold_cost,
        "threshold_ff": threshold_ff,
        "window_cap": window_cap,
        "window_n": window_n,
    }
    return {"ok": True}


@saddle_app.post("/explore/save")
async def explore_save():
    if not wizard.season_name or not wizard.tasks:
        return {"ok": False, "error": "Name and at least one task required"}
    create_season_from_wizard(ui, wizard)
    wizard.saved = True
    ui.save_season()
    return {"ok": True, "season": wizard.season_name}


@saddle_app.post("/explore/quick-start")
async def explore_quick_start(anchor: str = Form("self"), entity: str = Form("default")):
    season = quick_start(ui, entity, anchor)
    wizard.saved = True
    wizard.season_name = season.name
    return {"ok": True, "season": season.name}


# ------------------------------------------------------------------
# API: dashboard JSON
# ------------------------------------------------------------------

@saddle_app.get("/api/dashboard")
async def api_dashboard(entity: str = "default", anchor: str = "self"):
    dashboard = get_season_dashboard(ui, entity, AnchorType(anchor))
    return dashboard.to_dict()


@saddle_app.get("/api/gate")
async def api_gate(entity: str = "default", anchor: str = "self"):
    status = ui.engine.check_only(entity, AnchorType(anchor))
    return {
        "state": status.state.value,
        "gate": status.gate.to_dict(),
        "window_remaining": status.window_remaining,
        "checks": [
            {"condition": c.condition, "passed": c.passed, "detail": c.detail}
            for c in status.checks
        ],
    }


# ------------------------------------------------------------------
# Static page routes for the three views
# ------------------------------------------------------------------

@saddle_app.get("/self", response_class=HTMLResponse)
async def page_self(request: Request):
    return templates.TemplateResponse("self.html", {"request": request})


@saddle_app.get("/network", response_class=HTMLResponse)
async def page_network(request: Request):
    return templates.TemplateResponse("network.html", {"request": request})


@saddle_app.get("/reality", response_class=HTMLResponse)
async def page_reality(request: Request):
    return templates.TemplateResponse("reality.html", {"request": request})
