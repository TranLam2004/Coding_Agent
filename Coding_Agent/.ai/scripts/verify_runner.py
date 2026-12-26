"""Tiered Verification Runner + Structured XML/JSON Report Parser + Live Runner (0 Token Script).

Connects all deterministic LamT1 verification engines without false-green loopholes:
- JUnit Surefire/Failsafe XML -> preserves deepest Java 'Caused by:' root cause.
- Checkstyle XML -> exact file:line + rule violation.
- ESLint JSON / Vitest JSON -> compact failing items only (90-98% token reduction).
- LamT1StaticScanner -> Project A1-A3 AST & relational anti-patterns (23 rules).
- LamT1SqlGuardEngine -> 27-rule PostgreSQL/Flyway/DBA migration guard (strict_profile in pre-mr).
- LamT1FloorGuard -> Diff-scoped suppression/test-skip/assertion-weakening/threshold-ratchet blocker.
- LamT1LogCompactor -> Command-aware live CLI build/test compaction + lossless Tee/Recall archival.
- Auto-loads build/test commands from `.ai/repos.json`, supports `--auto-format` (Spotless/Prettier/ESLint),
  and wires `permission_guard --post` + `req_trace_checker` automatically at `--mode pre-mr`.
- Never returns False Green when zero checks were executed or when a command exits non-zero.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple

AGENT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = Path(__file__).resolve().parent
for _p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _load_project_package_prefix() -> str:
    repos_cfg = AGENT_ROOT / ".ai" / "repos.json"
    if repos_cfg.exists():
        try:
            data = json.loads(repos_cfg.read_text(encoding="utf-8"))
            default_repo = data.get("default_repo", "main")
            prefix = (data.get("repos", {}).get(default_repo) or {}).get("project_package_prefix", "")
            if prefix:
                return str(prefix)
        except Exception:
            pass
    return ""


def extract_deepest_caused_by(stacktrace: str, project_package_prefix: Optional[str] = None) -> str:
    """Extract the deepest 'Caused by:' line (root cause) plus top project frame."""
    lines = [ln.strip() for ln in stacktrace.splitlines() if ln.strip()]
    caused_lines = [ln for ln in lines if ln.startswith("Caused by:")]
    root_cause = caused_lines[-1] if caused_lines else (lines[0] if lines else "Unknown error")
    prefix = project_package_prefix if project_package_prefix is not None else _load_project_package_prefix()
    proj_frames = [ln for ln in lines if prefix and prefix in ln][:2]
    if proj_frames:
        return f"{root_cause} | Frames: {' ; '.join(proj_frames)}"
    return root_cause


def parse_junit_xml(xml_text: str) -> Dict:
    root = ET.fromstring(xml_text)
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    total = 0
    failures: List[Dict] = []
    for suite in suites:
        for tc in suite.findall("testcase"):
            total += 1
            fail_el = tc.find("failure")
            err_el = tc.find("error")
            bad = fail_el if fail_el is not None else err_el
            if bad is not None:
                stack = bad.text or bad.attrib.get("message", "")
                failures.append({
                    "class": tc.attrib.get("classname", ""),
                    "test": tc.attrib.get("name", ""),
                    "type": bad.attrib.get("type", "AssertionError"),
                    "root_cause": extract_deepest_caused_by(stack),
                })
    return {"tool": "junit", "total": total, "failed": len(failures), "passed": len(failures) == 0, "failures": failures}


def parse_checkstyle_xml(xml_text: str) -> Dict:
    root = ET.fromstring(xml_text)
    violations: List[Dict] = []
    for f_el in root.findall("file"):
        fname = f_el.attrib.get("name", "")
        for err in f_el.findall("error"):
            violations.append({
                "file": fname,
                "line": int(err.attrib.get("line", "0")),
                "severity": err.attrib.get("severity", "error"),
                "message": err.attrib.get("message", ""),
                "rule": err.attrib.get("source", "").split(".")[-1],
            })
    return {"tool": "checkstyle", "count": len(violations), "passed": len(violations) == 0, "violations": violations}


def parse_eslint_json(json_text: str) -> Dict:
    data = json.loads(json_text)
    violations: List[Dict] = []
    for f_obj in data:
        fname = f_obj.get("filePath", "")
        for msg in f_obj.get("messages", []):
            if msg.get("severity", 1) >= 2:
                violations.append({
                    "file": fname,
                    "line": msg.get("line", 0),
                    "rule": msg.get("ruleId", ""),
                    "message": msg.get("message", ""),
                })
    return {"tool": "eslint", "count": len(violations), "passed": len(violations) == 0, "violations": violations}


def parse_vitest_json(json_text: str) -> Dict:
    data = json.loads(json_text)
    failures: List[Dict] = []
    for tr in data.get("testResults", []):
        for a in tr.get("assertionResults", []):
            if a.get("status") == "failed":
                msgs = a.get("failureMessages", [])
                first = msgs[0].splitlines()[0] if msgs else "Test failed"
                failures.append({"file": tr.get("name", ""), "test": a.get("fullName", a.get("title", "")), "root_cause": first})
    return {
        "tool": "vitest",
        "total": data.get("numTotalTests", 0),
        "failed": len(failures),
        "passed": len(failures) == 0,
        "failures": failures,
    }


def run_internal_static_scan(source_dir: Path, rules_path: Optional[Path] = None) -> Dict:
    from lamt1_agent_coding.engines.static_scanner import LamT1StaticScanner

    r_path = rules_path or (AGENT_ROOT / ".ai" / "rules" / "lamt1-scanner" / "a2-anti-patterns.yml")
    return LamT1StaticScanner(r_path).scan_directory(source_dir)


def run_internal_sql_guard(sql_file: Path, strict_profile: bool = False) -> Dict:
    from lamt1_agent_coding.engines.sql_guard import LamT1SqlGuardEngine

    return LamT1SqlGuardEngine().lint_file(sql_file, strict_profile=strict_profile)


def run_internal_floor_guard(repo_dir: Path, base_ref: str = "HEAD") -> Dict:
    from lamt1_agent_coding.engines.floor_guard import LamT1FloorGuard

    return LamT1FloorGuard().scan_git_repo(repo_dir, base_ref=base_ref)


def run_internal_floor_guard_diff(diff_text: str) -> Dict:
    from lamt1_agent_coding.engines.floor_guard import LamT1FloorGuard

    return LamT1FloorGuard().scan_diff(diff_text)


def load_repo_build_commands(
    agent_root: Path = AGENT_ROOT,
    repo_name: Optional[str] = None,
    mode: str = "inner",
    scope: str = "all",
    include_e2e: bool = False,
) -> List[Tuple[str, str, str]]:
    """Read build/test commands from `.ai/repos.json` returning [(subdir, command, compactor_tool)]."""
    repos_file = Path(agent_root) / ".ai" / "repos.json"
    if not repos_file.exists():
        return []
    cfg = json.loads(repos_file.read_text(encoding="utf-8"))
    target = repo_name or cfg.get("default_repo", "main")
    rcfg = (cfg.get("repos") or {}).get(target) or {}
    cmds_cfg = rcfg.get("build_commands") or {}
    be_dir = rcfg.get("backend_dir", "backend")
    fe_dir = rcfg.get("frontend_dir", "frontend")

    plan: List[Tuple[str, str, str]] = []
    if scope in ("be", "all"):
        if cmds_cfg.get("be_inner"):
            plan.append((be_dir, cmds_cfg["be_inner"], "maven"))
        if cmds_cfg.get("be_unit"):
            plan.append((be_dir, cmds_cfg["be_unit"], "maven"))
        if mode == "pre-mr" and cmds_cfg.get("be_it"):
            plan.append((be_dir, cmds_cfg["be_it"], "maven"))
    if scope in ("fe", "all"):
        if cmds_cfg.get("fe_inner"):
            plan.append((fe_dir, cmds_cfg["fe_inner"], "tsc"))
        if cmds_cfg.get("fe_unit"):
            plan.append((fe_dir, cmds_cfg["fe_unit"], "vitest"))
        if include_e2e and mode == "pre-mr" and cmds_cfg.get("e2e"):
            plan.append((fe_dir, cmds_cfg["e2e"], "auto"))
    return plan


def run_auto_format(repo_dir: Path, scope: str = "all") -> List[Dict]:
    """Run 0-token auto-formatters (Spotless for Java BE, Prettier/ESLint --fix for React FE) when present."""
    repo = Path(repo_dir).resolve()
    results: List[Dict] = []
    if scope in ("be", "all"):
        be_dir = repo / "backend"
        if (be_dir / "mvnw").exists() or (be_dir / "mvnw.cmd").exists():
            wrapper = "mvnw.cmd" if (be_dir / "mvnw.cmd").exists() else "./mvnw"
            results.append(run_live_command(f"{wrapper} spotless:apply", cwd=be_dir, tool="maven"))
    if scope in ("fe", "all"):
        fe_dir = repo / "frontend"
        if (fe_dir / "package.json").exists():
            results.append(run_live_command("npx prettier --write src && npx eslint --fix src", cwd=fe_dir, tool="eslint"))
    return results


def run_post_permission_gate(
    repo_dir: Path,
    plan_path: Optional[Path] = None,
    deps_file: Optional[Path] = None,
    lock_file: Optional[Path] = None,
    base_ref: str = "HEAD",
) -> Dict:
    """Run deterministic permission_guard --mode post over a git repo."""
    import permission_guard

    allowed: List[str] = []
    forbidden: Optional[List[str]] = None
    if plan_path and Path(plan_path).exists():
        plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
        for ch in plan.get("chunks", []):
            allowed.extend(ch.get("allowed_files", []))
        if plan.get("forbidden_paths"):
            forbidden = list(set(permission_guard.DEFAULT_FORBIDDEN_PATHS) | set(plan["forbidden_paths"]))

    changed_files, prod_loc, be_deps, fe_deps, contents = permission_guard._collect_git_post_inputs(Path(repo_dir), base_ref)
    lock_data = json.loads(Path(lock_file).read_text(encoding="utf-8")) if lock_file and Path(lock_file).exists() else None
    errors = permission_guard.run_post_guard(
        changed_files=changed_files,
        allowed_files=allowed,
        changed_prod_lines=prod_loc,
        allowed_deps_path=Path(deps_file) if deps_file else None,
        added_be_deps=be_deps,
        added_fe_deps=fe_deps,
        lock_data=lock_data,
        current_file_contents=contents,
        forbidden_paths=forbidden,
    )
    return {
        "tool": "lamt1-permission-post",
        "changed_files_count": len(changed_files),
        "changed_prod_loc": prod_loc,
        "passed": len(errors) == 0,
        "violations": errors,
    }


def run_trace_gate(
    meta_path: Path,
    source_root: Path,
    test_root: Path,
    sidecar_path: Optional[Path] = None,
    rules_doc: Optional[Path] = None,
) -> Dict:
    """Run deterministic req_trace_checker gate (auto-detects inline @req() policy from A5 rules doc)."""
    import req_trace_checker

    meta = json.loads(Path(meta_path).read_text(encoding="utf-8"))
    req_ids = meta.get("requirement_ids", [])
    sidecar = json.loads(Path(sidecar_path).read_text(encoding="utf-8")) if sidecar_path and Path(sidecar_path).exists() else None
    code_files = req_trace_checker._load_tree(Path(source_root))
    test_files = req_trace_checker._load_tree(Path(test_root))
    require_inline = req_trace_checker.detect_inline_policy(rules_doc)
    passed, rows, errors = req_trace_checker.check_traceability(
        required_ids=req_ids,
        code_files=code_files,
        test_files=test_files,
        sidecar=sidecar,
        require_inline_comment=require_inline,
    )
    covered = sum(1 for r in rows if r["status"] == "COVERED")
    return {
        "tool": "lamt1-req-trace",
        "require_inline": require_inline,
        "coverage_pct": round((covered / max(len(req_ids), 1)) * 100.0, 1) if req_ids else 100.0,
        "passed": passed,
        "errors": errors,
    }


def run_live_command(
    command: str,
    cwd: Path,
    tool: str = "auto",
    recall_dir: Optional[Path] = None,
    timeout: int = 300,
) -> Dict:
    """Execute a build/test/lint command and compact output through LamT1LogCompactor (with Tee/Recall)."""
    from lamt1_agent_coding.engines.log_compactor import LamT1LogCompactor

    proc = subprocess.run(
        command,
        cwd=str(cwd),
        shell=True,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    compacted = LamT1LogCompactor().compact(
        combined,
        max_lines=80,
        tool=tool,
        exit_code=proc.returncode,
        recall_dir=recall_dir,
    )
    return {
        "tool": f"live-{compacted['detected_tool']}",
        "command": command,
        "exit_code": proc.returncode,
        "passed": proc.returncode == 0,
        "saving_pct": compacted["saving_pct"],
        "recall_path": compacted["recall_path"],
        "compacted_log": compacted["compacted_log"],
    }


def parse_jacoco_xml(xml_text: str, min_line_pct: float = 80.0) -> Dict:
    """Parse JaCoCo XML report root counters and enforce minimum line coverage."""
    root = ET.fromstring(xml_text)
    metrics: Dict[str, Dict] = {}
    for counter in root.findall("counter"):
        ctype = counter.attrib.get("type", "").lower()
        missed = int(counter.attrib.get("missed", "0"))
        covered = int(counter.attrib.get("covered", "0"))
        total = missed + covered
        pct = round((covered / total) * 100.0, 2) if total > 0 else 0.0
        metrics[ctype] = {"covered": covered, "missed": missed, "total": total, "pct": pct}
    line_pct = metrics.get("line", {}).get("pct", 0.0)
    branch_pct = metrics.get("branch", {}).get("pct", 0.0)
    return {
        "tool": "jacoco",
        "min_line_pct": min_line_pct,
        "line_pct": line_pct,
        "branch_pct": branch_pct,
        "passed": line_pct >= min_line_pct,
        "metrics": metrics,
    }


def parse_vitest_coverage_summary(json_text: str, min_line_pct: float = 80.0) -> Dict:
    """Parse Vitest/Istanbul coverage-summary.json total section."""
    data = json.loads(json_text)
    total = data.get("total", {})
    line_pct = float((total.get("lines") or {}).get("pct", 0.0))
    branch_pct = float((total.get("branches") or {}).get("pct", 0.0))
    stmt_pct = float((total.get("statements") or {}).get("pct", 0.0))
    func_pct = float((total.get("functions") or {}).get("pct", 0.0))
    return {
        "tool": "vitest-coverage",
        "min_line_pct": min_line_pct,
        "line_pct": round(line_pct, 2),
        "branch_pct": round(branch_pct, 2),
        "statement_pct": round(stmt_pct, 2),
        "function_pct": round(func_pct, 2),
        "passed": line_pct >= min_line_pct,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Tiered Verify Runner & Structured Report Parser")
    parser.add_argument("--mode", choices=["inner", "pre-mr"], default="inner")
    parser.add_argument("--scope", choices=["be", "fe", "all"], default="all")
    parser.add_argument("--junit-xml", default="")
    parser.add_argument("--checkstyle-xml", default="")
    parser.add_argument("--eslint-json", default="")
    parser.add_argument("--vitest-json", default="")
    parser.add_argument("--e2e-report", default="", help="LamT1 or Playwright E2E JSON report path")
    parser.add_argument("--e2e", action="store_true", help="Include repos.json e2e command in pre-mr live runs")
    parser.add_argument("--jacoco-xml", default="", help="JaCoCo XML coverage report path")
    parser.add_argument("--vitest-coverage-json", default="", help="Vitest coverage-summary.json path")
    parser.add_argument("--min-coverage-pct", type=float, default=80.0, help="Minimum line coverage percentage")
    parser.add_argument("--scan-dir", default="", help="Run LamT1 Internal Static Scanner on source dir")
    parser.add_argument("--sql-file", default="", help="Run LamT1 Internal SQL Guard on Flyway SQL file")
    parser.add_argument("--repo-dir", default="", help="Run Floor Guard, Static Scanner & SQL Guard on repo")
    parser.add_argument("--base-ref", default="HEAD")
    parser.add_argument("--auto-format", action="store_true", help="Run 0-token Spotless/Prettier auto-format before checks")
    parser.add_argument("--run-repo-commands", action="store_true", help="Execute live build/test commands from .ai/repos.json")
    parser.add_argument("--live-cmd", action="append", default=[], help="Extra live build/test command to run & compact")
    parser.add_argument("--recall-dir", default="", help="Directory to archive raw failure logs")
    parser.add_argument("--plan", default="", help="Gate 2 plan JSON for pre-mr permission_guard --post")
    parser.add_argument("--deps-file", default="", help="Allowed dependencies JSON for pre-mr permission_guard --post")
    parser.add_argument("--lock-file", default="", help="human-edits.lock.json for pre-mr permission_guard --post")
    parser.add_argument("--meta", default="", help="00-task-meta.json for pre-mr req_trace_checker")
    parser.add_argument("--sidecar", default="", help="traceability-sidecar.json for pre-mr req_trace_checker")
    parser.add_argument("--rules-doc", default="", help="A5/03-requirement-id-rules.md for auto-inline policy")
    args = parser.parse_args(argv)

    reports: List[Dict] = []
    strict_sql = args.mode == "pre-mr"

    if args.junit_xml and Path(args.junit_xml).exists():
        reports.append(parse_junit_xml(Path(args.junit_xml).read_text(encoding="utf-8")))
    if args.checkstyle_xml and Path(args.checkstyle_xml).exists():
        reports.append(parse_checkstyle_xml(Path(args.checkstyle_xml).read_text(encoding="utf-8")))
    if args.eslint_json and Path(args.eslint_json).exists():
        reports.append(parse_eslint_json(Path(args.eslint_json).read_text(encoding="utf-8")))
    if args.vitest_json and Path(args.vitest_json).exists():
        reports.append(parse_vitest_json(Path(args.vitest_json).read_text(encoding="utf-8")))
    if args.e2e_report and Path(args.e2e_report).exists():
        import e2e_runner

        reports.append(e2e_runner.parse_e2e_report(Path(args.e2e_report).read_text(encoding="utf-8")))
    if args.jacoco_xml and Path(args.jacoco_xml).exists():
        reports.append(
            parse_jacoco_xml(
                Path(args.jacoco_xml).read_text(encoding="utf-8"),
                min_line_pct=args.min_coverage_pct,
            )
        )
    if args.vitest_coverage_json and Path(args.vitest_coverage_json).exists():
        reports.append(
            parse_vitest_coverage_summary(
                Path(args.vitest_coverage_json).read_text(encoding="utf-8"),
                min_line_pct=args.min_coverage_pct,
            )
        )
    if args.scan_dir and Path(args.scan_dir).exists():
        reports.append(run_internal_static_scan(Path(args.scan_dir)))
    if args.sql_file and Path(args.sql_file).exists():
        reports.append(run_internal_sql_guard(Path(args.sql_file), strict_profile=strict_sql))
    if args.repo_dir and Path(args.repo_dir).exists():
        repo_p = Path(args.repo_dir)
        recall_p = Path(args.recall_dir) if args.recall_dir else None
        if args.auto_format:
            reports.extend(run_auto_format(repo_p, scope=args.scope))
        if (repo_p / ".git").exists():
            reports.append(run_internal_floor_guard(repo_p, base_ref=args.base_ref))
        reports.append(run_internal_static_scan(repo_p))
        for sql_f in sorted(repo_p.rglob("V*__*.sql")):
            reports.append(run_internal_sql_guard(sql_f, strict_profile=strict_sql))
        if args.run_repo_commands:
            for sub_dir, cmd_str, c_tool in load_repo_build_commands(
                AGENT_ROOT, mode=args.mode, scope=args.scope, include_e2e=args.e2e
            ):
                target_cwd = (repo_p / sub_dir) if (repo_p / sub_dir).exists() else repo_p
                reports.append(run_live_command(cmd_str, cwd=target_cwd, tool=c_tool, recall_dir=recall_p))
        for cmd in args.live_cmd:
            reports.append(run_live_command(cmd, cwd=repo_p, recall_dir=recall_p))
        if args.mode == "pre-mr":
            if (repo_p / ".git").exists() and (args.plan or args.deps_file or args.lock_file):
                reports.append(
                    run_post_permission_gate(
                        repo_p,
                        plan_path=Path(args.plan) if args.plan else None,
                        deps_file=Path(args.deps_file) if args.deps_file else None,
                        lock_file=Path(args.lock_file) if args.lock_file else None,
                        base_ref=args.base_ref,
                    )
                )
            if args.meta and Path(args.meta).exists():
                reports.append(
                    run_trace_gate(
                        meta_path=Path(args.meta),
                        source_root=repo_p,
                        test_root=repo_p,
                        sidecar_path=Path(args.sidecar) if args.sidecar else None,
                        rules_doc=Path(args.rules_doc) if args.rules_doc else None,
                    )
                )

    if not reports:
        payload = {"mode": args.mode, "scope": args.scope, "status": "NO_CHECKS_EXECUTED", "passed": False, "reports": []}
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 1

    all_ok = all(r.get("passed", False) for r in reports)
    print(json.dumps({"mode": args.mode, "scope": args.scope, "status": "PASS" if all_ok else "FAIL", "passed": all_ok, "reports": reports}, indent=2, ensure_ascii=False))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
