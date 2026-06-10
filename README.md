# The Saddle UI

Human-friendly dashboard for [The Saddle](https://github.com/Marvin-The-Bodega-Cat/the-saddle) — a calibration-first harness for trust-bounded agent benchmarks.

## Two interfaces

- **TUI** — Textual-powered terminal dashboard. Keyboard-driven. Fast.
- **Web UI** — FastAPI + HTMX + dark theme. Browser-based. Self-hosted.

## Three views per interface

| View | Anchor | Resolves |
|---|---|---|
| 🎯 Self-Improvement | SELF | hours–weeks |
| 🔗 Relationship Improvement | NETWORK | days–weeks |
| 🌐 World Understanding | REALITY | months |

## Two phases

- **Explore (0→1)** — Design the game. Define tasks, rubrics, thresholds.
- **Exploit (1→n)** — Run the seasons. Watch calibration. Cross the gate.

## Install

```bash
# Base (TUI + web both available)
pip install the-saddle-ui[web,tui]

# Or just one mode
pip install the-saddle-ui[web]
pip install the-saddle-ui[tui]
```

## Quick start

```bash
# Terminal dashboard
saddle-ui tui

# Web server (default: http://127.0.0.1:8796)
saddle-ui web

# Custom port
saddle-ui web --port 8080 --host 0.0.0.0
```

## Dependencies

- [the-saddle](https://github.com/Marvin-The-Bodega-Cat/the-saddle) — the calibration harness (ledger, store, runner, state machine)
- `textual` — terminal UI framework
- `fastapi` + `uvicorn` + `jinja2` — web UI stack

## License

MIT
