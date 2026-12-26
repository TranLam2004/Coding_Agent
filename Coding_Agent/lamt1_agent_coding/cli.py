"""LamT1_Agent_Coding V2.1 CLI — Exposes all 16 Canonical Commands & Flags (synced with USER_GUIDE.md).

Dev (7):     qa, plan, gen-db, gen-be, gen-fe, review, patch
QA (4):      gen-scenario, gen-fixture, gen-test, verify-trace
Shared (2):  verify, resume
One-Shot (3): dev-full, qa-full, run-task
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator

ALL_16_COMMANDS = [
    "qa",
    "plan",
    "gen-db",
    "gen-be",
    "gen-fe",
    "review",
    "patch",
    "gen-scenario",
    "gen-fixture",
    "gen-test",
    "verify-trace",
    "verify",
    "resume",
    "dev-full",
    "qa-full",
    "run-task",
]

ALL_17_COMMANDS = ALL_16_COMMANDS + ["verify-e2e"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lamt1-agent",
        description="LamT1_Agent_Coding V2.1 CLI (16 commands)",
    )
    parser.add_argument("--agent-root", default=".", help="Path to Coding_Agent root")
    parser.add_argument("--project-root", default=None, help="Override target project docs root")
    parser.add_argument("--repo-root", default=None, help="Live software repository root (for CodeMap, FloorGuard, AST Lock)")
    parser.add_argument(
        "--mode",
        choices=["prompt-pack", "mock", "api"],
        default="prompt-pack",
        help="Execution mode: prompt-pack (Mode A), api (Mode B), or mock (tests)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    def _add_task_cmd(name: str, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--task", required=True, help="Task ID (e.g. TASK-2026-042)")
        return p

    # Dev (7)
    p_qa = _add_task_cmd("qa", "Gate 1: Analyze Design/AC and list open questions")
    p_qa.add_argument("--simulate-open-questions", action="store_true")
    p_qa.add_argument("--strict", action="store_true", help="Require explicit Gate 1 resolution even on Low risk")
    p_qa.add_argument("--base-spec", default=None, help="Optional baseline spec markdown for Delta-Spec validation")

    p_plan = _add_task_cmd("plan", "Gate 2: Generate chunked implementation plan (<=300 LOC/chunk)")
    p_plan.add_argument("--max-loc", type=int, default=300, help="Target max production LOC per chunk")
    p_plan.add_argument("--approve", action="store_true", help="Mark Gate 2 plan as approved")

    p_db = _add_task_cmd("gen-db", "Wave 1: Generate Flyway DB migration + 0-token OpenAPI TS Codegen")
    p_db.add_argument("--dry-run", action="store_true", help="Validate migration rules without applying")
    p_db.add_argument("--base-openapi", default=None, help="Optional baseline OpenAPI YAML for breaking-change diff")
    p_db.add_argument("--allow-breaking", action="store_true", help="Allow detected breaking OpenAPI changes")

    p_be = _add_task_cmd("gen-be", "Wave 2: Generate Backend code + Unit TDD chunk-by-chunk")
    p_be.add_argument("--chunk", default=None, help="Optional single chunk ID")
    p_be.add_argument("--tdd", action="store_true", default=True, help="Enforce TDD Red-Green-Refactor")

    p_fe = _add_task_cmd("gen-fe", "Wave 2: Generate Frontend code + Component Unit tests")
    p_fe.add_argument("--chunk", default=None, help="Optional single chunk ID")

    p_rev = _add_task_cmd("review", "Independent Adversarial Two-Stage Reviewer (spec + 5-axis quality)")
    p_rev.add_argument("--chunk", default=None, help="Optional single chunk ID")
    p_rev.add_argument("--stage", choices=["1", "2", "all"], default="all")

    p_patch = _add_task_cmd("patch", "Fast-Path /patch: Fix MR feedback preserving Human-Edit AST lock")
    p_patch.add_argument("--feedback", default=None, help="Path to MR feedback markdown")
    p_patch.add_argument("--from-verify", action="store_true", help="Patch directly from structured verify failures")
    p_patch.add_argument("--base-dir", default=None, help="Base source snapshot for AST lock")
    p_patch.add_argument("--modified-dir", default=None, help="Human-edited source snapshot for AST lock")
    p_patch.add_argument("--base-branch", default="develop", help="Base branch for git merge-base lock")

    # QA (4)
    p_sc = _add_task_cmd("gen-scenario", "B1 Test Scenarios (Ingest human B1 or Draft new)")
    p_sc.add_argument("--b1-mode", "--mode", dest="b1_mode", choices=["auto", "ingest", "draft"], default="auto")
    p_sc.add_argument("--approve", action="store_true")

    p_fx = _add_task_cmd("gen-fixture", "Generate deterministic test fixtures & builders after DDL")
    p_fx.add_argument("--scope", choices=["be", "fe", "all"], default="all")

    p_gt = _add_task_cmd("gen-test", "Wave 3: Post-merge Integration/API/Screen tests")
    p_gt.add_argument("--scope", choices=["be", "fe", "all"], default="all")

    p_tr = _add_task_cmd("verify-trace", "Verify 100% Requirement ID -> Code -> Test traceability")
    p_tr.add_argument("--sidecar", default=None)
    p_tr.add_argument("--source-root", default=None)
    p_tr.add_argument("--test-root", default=None)
    p_tr.add_argument("--enforce-inline", action="store_true")
    p_tr.add_argument("--format", choices=["md", "json"], default="json")

    p_e2e = _add_task_cmd("verify-e2e", "Wave 3: Real-browser Playwright E2E verification (localhost allowlist)")
    p_e2e.add_argument("--base-url", default="", help="Local target URL (http://localhost:5173)")
    p_e2e.add_argument("--script", default=None, help="Optional custom E2E verification .mjs script")
    p_e2e.add_argument("--headed", action="store_true", help="Show browser window (default: headless)")
    p_e2e.add_argument("--detect-only", action="store_true", help="Detect active local dev servers only")
    p_e2e.add_argument("--allow-http-errors", action="store_true", help="Do not fail on HTTP >= 400")

    # Shared (2)
    p_ver = _add_task_cmd("verify", "Run deterministic build/lint/test verifier (inner or pre-mr)")
    p_ver.add_argument("--verify-mode", "--mode", dest="verify_mode", choices=["inner", "pre-mr"], default="inner")
    p_ver.add_argument("--scope", choices=["be", "fe", "all"], default="all")
    p_ver.add_argument("--junit-xml", default=None)
    p_ver.add_argument("--checkstyle-xml", default=None)
    p_ver.add_argument("--eslint-json", default=None)
    p_ver.add_argument("--vitest-json", default=None)
    p_ver.add_argument("--scan-dir", default=None)
    p_ver.add_argument("--sql-file", default=None)

    p_res = _add_task_cmd("resume", "Resume task from paused/awaiting-approval state.json")
    p_res.add_argument("--approve", action="store_true")

    # One-Shot (3)
    p_df = _add_task_cmd("dev-full", "One-shot Dev pipeline (Gate 1 -> Gate 2 -> DB -> BE||FE -> Verify -> Review)")
    p_df.add_argument("--simulate-open-questions", action="store_true")
    p_df.add_argument("--scope", choices=["be", "fe", "all"], default="all")
    p_df.add_argument("--approve", action="store_true")

    p_qf = _add_task_cmd("qa-full", "One-shot QA pipeline (B1 -> Fixtures -> Wave 3 Test -> Trace -> Output)")
    p_qf.add_argument("--scope", choices=["be", "fe", "all"], default="all")
    p_qf.add_argument("--b1-mode", "--mode", dest="b1_mode", choices=["auto", "ingest", "draft"], default="auto")
    p_qf.add_argument("--approve", action="store_true")
    p_qf.add_argument("--sidecar", default=None)
    p_qf.add_argument("--source-root", default=None)
    p_qf.add_argument("--test-root", default=None)

    p_rt = _add_task_cmd("run-task", "One-shot Full Task pipeline (Dev + QA end-to-end)")
    p_rt.add_argument("--simulate-open-questions", action="store_true")
    p_rt.add_argument("--scope", choices=["be", "fe", "all"], default="all")
    p_rt.add_argument("--approve", action="store_true")
    p_rt.add_argument("--from", dest="from_step", choices=["dev", "qa"], default=None, help="Start pipeline from milestone")
    p_rt.add_argument("--until", dest="until_step", default=None, help="Stop early at milestone (e.g. dev, pre-mr)")
    p_rt.add_argument("--sidecar", default=None)
    p_rt.add_argument("--source-root", default=None)
    p_rt.add_argument("--test-root", default=None)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    orch = CodingAgentOrchestrator(
        agent_root=Path(args.agent_root),
        project_root=Path(args.project_root) if args.project_root else None,
        repo_root=Path(args.repo_root) if args.repo_root else None,
        mode=args.mode,
    )

    cmd = args.command
    if cmd == "qa":
        out = orch.cmd_qa(
            args.task,
            simulate_open_questions=args.simulate_open_questions,
            strict=args.strict,
            base_spec=Path(args.base_spec) if args.base_spec else None,
        )
    elif cmd == "plan":
        out = orch.cmd_plan(args.task, max_loc=args.max_loc, approve=args.approve)
    elif cmd == "gen-db":
        out = orch.cmd_gen_db(
            args.task,
            dry_run=args.dry_run,
            base_openapi=Path(args.base_openapi) if args.base_openapi else None,
            allow_breaking=args.allow_breaking,
        )
    elif cmd == "gen-be":
        out = orch.cmd_gen_be(args.task, chunk_id=args.chunk, tdd=args.tdd)
    elif cmd == "gen-fe":
        out = orch.cmd_gen_fe(args.task, chunk_id=args.chunk)
    elif cmd == "review":
        out = orch.cmd_review(args.task, chunk_id=args.chunk, stage=args.stage)
    elif cmd == "patch":
        out = orch.cmd_patch(
            args.task,
            feedback_file=Path(args.feedback) if args.feedback else None,
            base_dir=Path(args.base_dir) if args.base_dir else None,
            modified_dir=Path(args.modified_dir) if args.modified_dir else None,
            from_verify=args.from_verify,
            base_branch=args.base_branch,
        )
    elif cmd == "gen-scenario":
        out = orch.cmd_gen_scenario(args.task, b1_mode=args.b1_mode, approve=args.approve)
    elif cmd == "gen-fixture":
        out = orch.cmd_gen_fixture(args.task, scope=args.scope)
    elif cmd == "gen-test":
        out = orch.cmd_gen_test(args.task, scope=args.scope)
    elif cmd == "verify-trace":
        out = orch.cmd_verify_trace(
            args.task,
            sidecar_path=Path(args.sidecar) if args.sidecar else None,
            source_root=Path(args.source_root) if args.source_root else None,
            test_root=Path(args.test_root) if args.test_root else None,
            enforce_inline=args.enforce_inline,
        )
    elif cmd == "verify-e2e":
        out = orch.cmd_verify_e2e(
            args.task,
            base_url=args.base_url,
            script_path=Path(args.script) if args.script else None,
            headed=args.headed,
            detect_only=args.detect_only,
            allow_http_errors=args.allow_http_errors,
        )
    elif cmd == "verify":
        out = orch.cmd_verify(
            args.task,
            mode=args.verify_mode,
            scope=args.scope,
            junit_xml=Path(args.junit_xml) if args.junit_xml else None,
            checkstyle_xml=Path(args.checkstyle_xml) if args.checkstyle_xml else None,
            eslint_json=Path(args.eslint_json) if args.eslint_json else None,
            vitest_json=Path(args.vitest_json) if args.vitest_json else None,
            scan_dir=Path(args.scan_dir) if args.scan_dir else None,
            sql_file=Path(args.sql_file) if args.sql_file else None,
        )
    elif cmd == "resume":
        out = orch.cmd_resume(args.task, approve=args.approve)
    elif cmd == "dev-full":
        out = orch.cmd_dev_full(
            args.task,
            simulate_open_questions=args.simulate_open_questions,
            scope=args.scope,
            approve=args.approve,
        )
    elif cmd == "qa-full":
        out = orch.cmd_qa_full(
            args.task,
            sidecar_path=Path(args.sidecar) if args.sidecar else None,
            source_root=Path(args.source_root) if args.source_root else None,
            test_root=Path(args.test_root) if args.test_root else None,
            scope=args.scope,
            b1_mode=args.b1_mode,
            approve=args.approve,
        )
    elif cmd == "run-task":
        out = orch.cmd_run_task(
            args.task,
            simulate_open_questions=args.simulate_open_questions,
            sidecar_path=Path(args.sidecar) if args.sidecar else None,
            source_root=Path(args.source_root) if args.source_root else None,
            test_root=Path(args.test_root) if args.test_root else None,
            scope=args.scope,
            approve=args.approve,
            from_step=args.from_step,
            until_step=args.until_step,
        )
    else:
        raise ValueError(f"Unknown command: {cmd}")

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
