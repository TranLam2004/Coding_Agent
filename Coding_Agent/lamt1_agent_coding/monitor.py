"""LamT1 Token Monitor CLI & Live Local Dashboard Server.

Usage (from Coding_Agent/):
  python -B -m lamt1_agent_coding.monitor sync
  python -B -m lamt1_agent_coding.monitor report [--task SCR-GRN-001] [--json]
  python -B -m lamt1_agent_coding.monitor export [--task SCR-GRN-001] [--out <file.html>]
  python -B -m lamt1_agent_coding.monitor serve [--port 8765]
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qs, urlparse

from lamt1_agent_coding.engines.token_monitor import LamT1TokenMonitor


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lamt1-monitor",
        description="LamT1 Token Usage Monitor (CLI Report, Workspace Sync, HTML Export, Live Server)",
    )
    parser.add_argument("--agent-root", default=".", help="Path to Coding_Agent root")
    parser.add_argument("--project-root", default=None, help="Optional override for project docs root")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("sync", help="Backfill telemetry from existing .ai/workspace/* prompts & context packets")

    p_rep = sub.add_parser("report", help="Print token usage summary by Phase & Skill")
    p_rep.add_argument("--task", default=None, help="Optional Task ID filter (e.g. SCR-GRN-001)")
    p_rep.add_argument("--provider", default=None, help="Simulate pricing under provider (google/openai/anthropic/local)")
    p_rep.add_argument("--model", default=None, help="Simulate pricing under model (e.g. gemini-2.5-pro, gpt-4.1, claude-sonnet-4)")
    p_rep.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON instead of ASCII table")

    p_exp = sub.add_parser("export", help="Export standalone offline HTML dashboard")
    p_exp.add_argument("--task", default=None, help="Optional Task ID filter")
    p_exp.add_argument("--provider", default=None, help="Simulate pricing under provider")
    p_exp.add_argument("--model", default=None, help="Simulate pricing under model")
    p_exp.add_argument("--out", default="", help="Output HTML file path")

    p_srv = sub.add_parser("serve", help="Start live auto-refreshing local web dashboard")
    p_srv.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    p_srv.add_argument("--port", type=int, default=8765, help="Bind port (default 8765)")

    return parser


def _make_handler(monitor: LamT1TokenMonitor):
    class MonitorHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            task_filter = (qs.get("task") or [None])[0] or None

            if parsed.path == "/api/metrics":
                summary = monitor.aggregate(task_id=task_filter)
                body = json.dumps(summary, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path in ("/", "/index.html"):
                summary = monitor.aggregate(task_id=task_filter)
                html = monitor.render_dashboard_html(summary, live_api=True).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return

            self.send_response(404)
            self.end_headers()

    return MonitorHandler


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    monitor = LamT1TokenMonitor(
        agent_root=Path(args.agent_root),
        project_root=Path(args.project_root) if args.project_root else None,
    )

    if args.command == "sync":
        res = monitor.backfill_from_workspace()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.command == "report":
        summary = monitor.aggregate(task_id=args.task, override_provider=args.provider, override_model=args.model)
        if args.as_json:
            print(json.dumps(summary, indent=2, ensure_ascii=False))
        else:
            print(monitor.render_cli_table(summary))
        return 0

    if args.command == "export":
        summary = monitor.aggregate(task_id=args.task, override_provider=args.provider, override_model=args.model)
        out_path = (
            Path(args.out)
            if args.out
            else (monitor.telemetry_dir / "token-dashboard.html")
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(monitor.render_dashboard_html(summary, live_api=False), encoding="utf-8")
        print(json.dumps({"exported": str(out_path.resolve()), "kpis": summary["kpis"]}, indent=2, ensure_ascii=False))
        return 0

    if args.command == "serve":
        server = ThreadingHTTPServer((args.host, args.port), _make_handler(monitor))
        print(f"LamT1 Token Monitor listening at http://{args.host}:{args.port} (Ctrl+C to stop)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
