#!/usr/bin/env python3
"""The Saddle UI — CLI launcher.

Usage:
  saddle-ui tui       Launch the terminal UI
  saddle-ui web       Start the web server (FastAPI)
  saddle-ui web --port 8080 --host 0.0.0.0
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        prog="saddle-ui",
        description="The Saddle UI — human-friendly calibration dashboard",
    )
    sub = parser.add_subparsers(dest="mode")

    p_tui = sub.add_parser("tui", help="Launch terminal UI")
    p_tui.add_argument("--data-dir", default="~/.saddle")
    p_tui.add_argument("--entity", default="default")

    p_web = sub.add_parser("web", help="Start web server")
    p_web.add_argument("--port", type=int, default=8796)
    p_web.add_argument("--host", default="127.0.0.1")
    p_web.add_argument("--data-dir", default="~/.saddle")

    args = parser.parse_args()

    if args.mode == "tui":
        _run_tui(args)
    elif args.mode == "web":
        _run_web(args)
    else:
        parser.print_help()
        sys.exit(1)


def _run_tui(args):
    try:
        from the_saddle_ui.tui.app import run_tui
    except ImportError:
        print("TUI requires textual. Install with: pip install textual")
        sys.exit(1)

    run_tui(data_dir=args.data_dir, entity_id=args.entity)


def _run_web(args):
    try:
        import uvicorn
        from the_saddle_ui.web.app import saddle_app
    except ImportError:
        print("Web UI requires fastapi + uvicorn. Install with: pip install fastapi uvicorn jinja2")
        sys.exit(1)

    print(f"The Saddle UI — http://{args.host}:{args.port}")
    print(f"Data dir: {args.data_dir}")
    uvicorn.run(
        saddle_app,
        host=args.host,
        port=args.port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
