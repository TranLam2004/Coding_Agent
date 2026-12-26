"""LamT1_Agent_Coding E2E Browser Verification Orchestrator (0-Token Script).

Provides a deterministic, SSRF-safe, secret-redacted Python entry point that
bridges LamT1 verification pipelines to `lamt1_e2e_runner.mjs` (Playwright):
- Enforces localhost / 127.0.0.1 / ::1 URL allowlist (blocks SSRF).
- Defaults to headless=true (`--headed` opts into visible browser for local debug).
- Redacts sensitive headers/tokens via LamT1SecretGuard before saving or printing reports.
- Never returns False Green when zero checks executed or Playwright is missing.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

AGENT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = Path(__file__).resolve().parent
for _p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ALLOWED_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
SENSITIVE_HEADER_KEYS = {"authorization", "cookie", "set-cookie", "x-api-key", "proxy-authorization"}


def validate_local_url(raw_url: str) -> str:
    """Validate that the E2E target URL strictly points to localhost/127.0.0.1/::1."""
    if not raw_url or not raw_url.strip():
        raise ValueError("LAMT1_E2E_INVALID_URL: Target URL must not be empty.")
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"LAMT1_E2E_SSRF_BLOCKED: Scheme '{parsed.scheme}' is not allowed (use http/https).")
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_LOCAL_HOSTS:
        raise ValueError(
            f"LAMT1_E2E_SSRF_BLOCKED: Host '{host}' is outside local allowlist {sorted(ALLOWED_LOCAL_HOSTS)}."
        )
    return raw_url.strip()


def sanitize_headers(headers: Optional[Dict[str, str]]) -> Dict[str, str]:
    """Return a copy of headers with sensitive values redacted for safe logging."""
    if not headers:
        return {}
    return {
        k: ("[REDACTED]" if k.lower() in SENSITIVE_HEADER_KEYS else str(v))
        for k, v in headers.items()
    }


def redact_report_secrets(payload: Dict) -> Dict:
    """Pass serialized E2E report through LamT1SecretGuard redaction."""
    from lamt1_agent_coding.engines.secret_guard import LamT1SecretGuard

    raw = json.dumps(payload, ensure_ascii=False)
    redacted, count = LamT1SecretGuard().scrub_text(raw)
    result = json.loads(redacted)
    if isinstance(result, dict):
        result["secrets_redacted"] = count
    return result


def parse_e2e_report(report_text: str) -> Dict:
    """Parse a LamT1 E2E JSON report or Playwright JSON reporter output into a unified verify summary."""
    data = json.loads(report_text)
    if data.get("tool") == "lamt1-e2e-runner":
        checks = int(data.get("checks_executed", 0))
        passed = bool(data.get("passed", False)) and checks > 0
        return {
            "tool": "lamt1-e2e",
            "checks_executed": checks,
            "console_errors": len(data.get("console_errors") or []),
            "page_errors": len(data.get("page_errors") or []),
            "failed_requests": len(data.get("failed_requests") or []),
            "screenshots": data.get("screenshots") or [],
            "passed": passed,
            "error": data.get("error"),
        }

    # Standard Playwright JSON reporter format: { suites: [...], stats: { expected, unexpected, flaky, skipped } }
    stats = data.get("stats") or {}
    expected = int(stats.get("expected", 0))
    unexpected = int(stats.get("unexpected", 0))
    flaky = int(stats.get("flaky", 0))
    skipped = int(stats.get("skipped", 0))
    total = expected + unexpected + flaky
    passed = total > 0 and unexpected == 0 and skipped == 0
    return {
        "tool": "playwright-e2e",
        "total": total,
        "expected": expected,
        "failed": unexpected,
        "flaky": flaky,
        "skipped": skipped,
        "passed": passed,
    }


def run_e2e(
    task_id: str,
    base_url: str = "",
    script_path: Optional[Path] = None,
    headed: bool = False,
    allow_http_errors: bool = False,
    detect_only: bool = False,
    extra_headers: Optional[Dict[str, str]] = None,
    timeout: int = 120,
    agent_root: Path = AGENT_ROOT,
) -> Dict:
    """Execute lamt1_e2e_runner.mjs with SSRF guard and secret redaction."""
    if base_url:
        base_url = validate_local_url(base_url)

    ws_e2e_dir = Path(agent_root) / ".ai" / "workspace" / task_id / "e2e"
    ws_e2e_dir.mkdir(parents=True, exist_ok=True)
    report_path = ws_e2e_dir / "e2e-report.json"
    runner_mjs = Path(agent_root) / ".ai" / "scripts" / "lamt1_e2e_runner.mjs"

    cmd: List[str] = ["node", str(runner_mjs)]
    if detect_only:
        cmd.append("--detect-only")
    else:
        cmd.extend(["--artifact-dir", str(ws_e2e_dir), "--report", str(report_path)])
        if base_url:
            cmd.extend(["--url", base_url])
        if script_path:
            cmd.extend(["--script", str(Path(script_path).resolve())])
        if allow_http_errors:
            cmd.append("--allow-http-errors")

    env = os.environ.copy()
    env["LAMT1_E2E_HEADLESS"] = "0" if headed else "1"
    repos_cfg = Path(agent_root) / ".ai" / "repos.json"
    if repos_cfg.exists() and not env.get("LAMT1_E2E_FRONTEND_DIR"):
        try:
            rcfg = json.loads(repos_cfg.read_text(encoding="utf-8"))
            drepo = rcfg.get("default_repo", "main")
            entry = (rcfg.get("repos") or {}).get(drepo) or {}
            repo_rel = entry.get("path", "")
            fe_dir = entry.get("frontend_dir", "frontend")
            if repo_rel:
                candidate = (Path(agent_root) / repo_rel / fe_dir).resolve()
                if candidate.exists():
                    env["LAMT1_E2E_FRONTEND_DIR"] = str(candidate)
        except Exception:
            pass
    if extra_headers:
        env["LAMT1_E2E_EXTRA_HEADERS"] = json.dumps(extra_headers)

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(Path(agent_root).parent),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        payload = {
            "tool": "lamt1-e2e-runner",
            "status": "BLOCKED",
            "passed": False,
            "error": "LAMT1_E2E_NODE_NOT_FOUND: Node.js binary ('node') is not installed on PATH.",
            "checks_executed": 0,
        }
        return redact_report_secrets(payload)

    if report_path.exists() and not detect_only:
        payload = json.loads(report_path.read_text(encoding="utf-8"))
    else:
        try:
            payload = json.loads((proc.stdout or "").strip() or "{}")
        except json.JSONDecodeError:
            payload = {
                "tool": "lamt1-e2e-runner",
                "status": "FAIL",
                "passed": False,
                "exit_code": proc.returncode,
                "error": (proc.stderr or proc.stdout or "Unknown E2E runner failure").strip()[:500],
                "checks_executed": 0,
            }

    safe_payload = redact_report_secrets(payload)
    if not detect_only:
        report_path.write_text(json.dumps(safe_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return safe_payload


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="LamT1 E2E Browser Verifier Runner (0-Token)")
    parser.add_argument("--task", required=True, help="Task ID (artifacts saved under .ai/workspace/<TASK>/e2e/)")
    parser.add_argument("--base-url", default="", help="Local allowlisted target URL (http://localhost:5173)")
    parser.add_argument("--script", default="", help="Optional custom E2E verification .mjs script")
    parser.add_argument("--headed", action="store_true", help="Run visible browser window (default: headless)")
    parser.add_argument("--allow-http-errors", action="store_true", help="Do not fail automatically on HTTP >= 400")
    parser.add_argument("--detect-only", action="store_true", help="Detect active local dev servers only")
    args = parser.parse_args(argv)

    try:
        out = run_e2e(
            task_id=args.task,
            base_url=args.base_url,
            script_path=Path(args.script) if args.script else None,
            headed=args.headed,
            allow_http_errors=args.allow_http_errors,
            detect_only=args.detect_only,
        )
    except ValueError as exc:
        err = {"tool": "lamt1-e2e-runner", "status": "BLOCKED", "passed": False, "error": str(exc)}
        print(json.dumps(err, indent=2, ensure_ascii=False))
        return 1

    print(json.dumps(out, indent=2, ensure_ascii=False))
    if args.detect_only:
        return 0
    return 0 if out.get("passed", False) else 1


if __name__ == "__main__":
    raise SystemExit(main())
