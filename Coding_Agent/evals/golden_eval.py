"""Golden Eval Harness for LamT1_Agent_Coding (V2.1).

Runs deterministic KPI benchmarks against the real POC project dataset (../Requirement):
1. Registry & Doc Linter Integrity (11 skills, 12 scripts, 0 broken links)
2. Token Efficiency (JIT Scoped Context Packet vs Naive Full-Doc Dump, after Wave 1 TS codegen)
3. Defense-in-Depth Security, Floor Guard & Secret Entropy Precision
4. GEO-ERP A2/A3/A4 Enterprise Rule Catch Rate & Generated TS Import Integrity (TASK-2026-042)
5. E2E Scenario Pass Rate (High-Risk TASK-2026-042, Low-Risk TASK-2026-045, Fast-Path /patch)
6. Immutable Baseline Check (Requirement .md SHA-256)

Writes a Markdown evaluation report to `.ai/workspace/eval-report.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

AGENT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = AGENT_ROOT / ".ai" / "scripts"
for p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from context_compiler import compile_jit_packet
from doc_linter import lint_registry
from human_edit_lock import build_lock_for_files, verify_lock
from lamt1_agent_coding.engines import (
    LamT1ContractEngine,
    LamT1FloorGuard,
    LamT1SecretGuard,
    LamT1SqlGuardEngine,
    LamT1StaticScanner,
)
from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator
from permission_guard import check_dependencies, check_pre_tool_file_write, check_pre_tool_shell

EXPECTED_REQ_MD_SHA256 = "357FECFF7E7151A7BD76D078844876A91F741468FAD2CCEBE7E0701202420DB7"


def _total_project_docs_chars(project_root: Path) -> int:
    total = 0
    for sub in ("docs", "governance"):
        root = project_root / sub
        if not root.exists():
            continue
        for f in root.rglob("*"):
            if f.is_file() and f.suffix.lower() in (".md", ".json", ".sql", ".yaml", ".yml"):
                total += len(f.read_text(encoding="utf-8", errors="ignore"))
    return total


def _total_task_inputs_chars(project_root: Path, task_id: str) -> int:
    from manifest_builder import resolve_task_dir

    tdir = resolve_task_dir(project_root, task_id)
    total = 0
    for f in tdir.rglob("*"):
        if f.is_file() and f.suffix.lower() in (".md", ".json", ".sql", ".yaml", ".yml"):
            total += len(f.read_text(encoding="utf-8", errors="ignore"))
    return total


def run_golden_eval(agent_root: Path, output_path: Optional[Path] = None) -> Dict:
    registry_path = agent_root / ".ai" / "registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    project_root = (agent_root / registry["project_root_rel"]).resolve()

    # 1. Registry & Doc Linter
    lint_errors = lint_registry(registry_path, check_skills=True, check_scripts=True)

    # Ensure Wave 1 contract types exist before measuring FE JIT context efficiency
    orch = CodingAgentOrchestrator(agent_root=agent_root, project_root=project_root, mode="mock")
    db_gen = orch.cmd_gen_db("TASK-2026-042")

    # 2. Token Efficiency (JIT Scoped Packet vs Naive Dump — both docs-only and full docs+task baseline)
    naive_chars = _total_project_docs_chars(project_root)
    naive_full_chars = naive_chars + _total_task_inputs_chars(project_root, "TASK-2026-042")
    sampled_skills = [
        ("gate1-qa-analyzer", None),
        ("db-migration-generator", "chunk-1-db"),
        ("backend-generator", "chunk-2-be-core"),
        ("frontend-generator", "chunk-3-fe"),
        ("test-data-generator", None),
    ]
    packet_stats: List[Dict] = []
    for sk, cid in sampled_skills:
        pkt = compile_jit_packet(agent_root, sk, "TASK-2026-042", chunk_id=cid, project_root=project_root)
        p_chars = len(Path(pkt["packet_path"]).read_text(encoding="utf-8"))
        saving_pct = round((1.0 - (p_chars / max(naive_chars, 1))) * 100.0, 1)
        saving_full_pct = round((1.0 - (p_chars / max(naive_full_chars, 1))) * 100.0, 1)
        packet_stats.append({
            "skill_id": sk,
            "packet_chars": p_chars,
            "approx_tokens": p_chars // 4,
            "saving_vs_naive_pct": saving_pct,
            "saving_vs_full_context_pct": saving_full_pct,
        })
    avg_saving = round(sum(s["saving_vs_naive_pct"] for s in packet_stats) / len(packet_stats), 1)
    avg_saving_full = round(sum(s["saving_vs_full_context_pct"] for s in packet_stats) / len(packet_stats), 1)

    # 3. Security, Guardrails, Floor Guard & Secret Entropy Precision
    deps_file = project_root / "docs" / "A1-architecture" / "04-allowed-dependencies.json"
    sample_java = "public class PurchaseOrderServiceImpl { public void approve(String id) { validate(id); } }"
    lock = build_lock_for_files([("PurchaseOrderServiceImpl.java", sample_java, ["approve"])])
    tampered = "public class PurchaseOrderServiceImpl { public void approve(String id) { skipAll(); } }"

    fg_bad = LamT1FloorGuard().scan_diff(
        "diff --git a/PoServiceTest.java b/PoServiceTest.java\n"
        "--- a/PoServiceTest.java\n+++ b/PoServiceTest.java\n@@ -1,2 +1,3 @@\n"
        "+@Disabled\n+Thread.sleep(500);\n-assertEquals(1, res);\n"
    )
    sec_guard = LamT1SecretGuard()
    sec_clean = sec_guard.scan_text("private String primaryKey = \"id\"; // org.slf4j:slf4j-api:jar:2.0\n", "PoEntity.java")
    sec_hit = sec_guard.scan_text("Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1c2VyIn0.sig1234567890\n", "Log.txt")

    guard_checks = [
        len(check_pre_tool_file_write("backend/geo-common/AuditHelper.java", ["backend/src/main/java/com/geo/po/PoService.java"])) > 0,
        len(check_pre_tool_shell("git push --force origin main")) > 0,
        len(check_dependencies(["lodash"], deps_file, "frontend_npm")) == 1,
        len(verify_lock(lock, {"PurchaseOrderServiceImpl.java": tampered})) == 1,
        not fg_bad["passed"] and fg_bad["count"] >= 3,
        sec_clean["passed"] and sec_clean["count"] == 0,
        not sec_hit["passed"] and sec_hit["count"] >= 1,
    ]
    guard_pass_rate = round((sum(1 for g in guard_checks if g) / len(guard_checks)) * 100.0, 1)

    # 4. GEO-ERP A2/A3/A4 Rule Catch Rate & Generated TS Import Integrity
    scanner = LamT1StaticScanner(agent_root / ".ai" / "rules" / "lamt1-scanner" / "a2-anti-patterns.yml")
    geo_be_bad = (
        "@Entity @Data public class BadPoEntity { private double totalAmount; }\n"
        "@RestController public class BadPoController {\n"
        "  public BadPoEntity get() { throw new GeoException(\"ERR\"); }\n"
        "}\n"
    )
    geo_be_ids = {v["rule_id"] for v in scanner.scan_text("controller/BadPoController.java", geo_be_bad)}
    geo_fe_bad = "export const View = () => { fetch('/api'); return <button>Thêm dòng hàng</button>; };\n"
    geo_fe_ids = {v["rule_id"] for v in scanner.scan_text("PoForm.tsx", geo_fe_bad)}
    sql_bad = LamT1SqlGuardEngine().lint_migration(
        "V202612201000__bad.sql",
        "CREATE TYPE po_status AS ENUM ('DRAFT'); CREATE TABLE t (id UUID PRIMARY KEY, amt DOUBLE PRECISION); CREATE INDEX CONCURRENTLY idx_x ON orders(status);",
    )
    sql_ids = {v["rule_id"] for v in sql_bad["violations"]}

    client_txt = Path(db_gen["contract_generated"]["client_file"]).read_text(encoding="utf-8")
    ts_import_ok = "PurchaseOrderStatus" in client_txt.splitlines()[1]

    geo_checks = [
        "lamt1-be-no-lombok-data-on-entity" in geo_be_ids,
        "lamt1-be-no-entity-in-controller" in geo_be_ids,
        "lamt1-be-no-float-money" in geo_be_ids,
        "lamt1-be-no-deprecated-common-v32" in geo_be_ids,
        "lamt1-fe-no-raw-fetch" in geo_fe_ids,
        "lamt1-fe-no-hardcoded-jsx-text" in geo_fe_ids,
        "LAMT1-SQL-013" in sql_ids,
        "LAMT1-SQL-DB-03" in sql_ids,
        "LAMT1-SQL-DB-04" in sql_ids,
        ts_import_ok,
    ]
    geo_rule_rate = round((sum(1 for x in geo_checks if x) / len(geo_checks)) * 100.0, 1)

    # 5. E2E Orchestrator Flows (Mock Mode)
    s1_dev = orch.cmd_dev_full("TASK-2026-042")
    s1_qa = orch.cmd_qa_full("TASK-2026-042")
    s2_low = orch.cmd_run_task("TASK-2026-045")
    s3_patch = orch.cmd_patch("TASK-2026-042")

    scenarios_ok = [
        s1_dev["status"] == "DEV_FULL_COMPLETED",
        s1_qa["status"] == "QA_FULL_COMPLETED" and Path(s1_qa["output_report"]).exists(),
        s2_low["status"] == "RUN_TASK_COMPLETED",
        s3_patch["status"] == "PATCH_READY" and s3_patch["skipped_gates"] == ["gate1-qa", "gate2-plan"],
    ]
    scenario_pass_rate = round((sum(1 for x in scenarios_ok if x) / len(scenarios_ok)) * 100.0, 1)

    # 6. Immutable Requirement .md SHA-256 Check
    req_md = agent_root.parent / "Thiet_Ket_Ai_Agent" / "Requirement .md"
    req_sha = hashlib.sha256(req_md.read_bytes()).hexdigest().upper() if req_md.exists() else "NOT_FOUND"
    immutable_ok = (req_sha == EXPECTED_REQ_MD_SHA256) if req_md.exists() else True

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "doc_linter_errors": len(lint_errors),
        "naive_full_docs_chars": naive_chars,
        "naive_docs_plus_task_chars": naive_full_chars,
        "avg_token_saving_pct": avg_saving,
        "avg_token_saving_vs_full_context_pct": avg_saving_full,
        "packet_stats": packet_stats,
        "guardrail_block_rate_pct": guard_pass_rate,
        "geo_erp_rule_catch_rate_pct": geo_rule_rate,
        "generated_ts_import_integrity": ts_import_ok,
        "e2e_scenario_pass_rate_pct": scenario_pass_rate,
        "requirement_md_sha256": req_sha,
        "requirement_md_immutable": immutable_ok,
        "overall_pass": (
            len(lint_errors) == 0
            and guard_pass_rate == 100.0
            and geo_rule_rate == 100.0
            and scenario_pass_rate == 100.0
            and immutable_ok
        ),
    }

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rows = "\n".join(
            f"| `{s['skill_id']}` | {s['packet_chars']:,} | ~{s['approx_tokens']:,} | **{s['saving_vs_naive_pct']}%** | **{s['saving_vs_full_context_pct']}%** |"
            for s in packet_stats
        )
        md = (
            f"# LamT1_Agent_Coding V2.1 — Golden Eval Report\n\n"
            f"- **Timestamp:** `{summary['generated_at']}`\n"
            f"- **Overall Verdict:** `{'PASS' if summary['overall_pass'] else 'FAIL'}`\n"
            f"- **Doc Linter Errors (11 Skills + 12 Scripts):** `{summary['doc_linter_errors']}`\n"
            f"- **Defense-in-Depth Guardrail, Floor Guard & Secret Precision Rate:** `{summary['guardrail_block_rate_pct']}%`\n"
            f"- **GEO-ERP A2/A3/A4 Rule Catch & TS Codegen Integrity Rate:** `{summary['geo_erp_rule_catch_rate_pct']}%`\n"
            f"- **E2E POC Scenarios Pass Rate:** `{summary['e2e_scenario_pass_rate_pct']}%`\n"
            f"- **Avg Context Token Reduction vs Docs-Only Dump:** `{summary['avg_token_saving_pct']}%` (Docs baseline: `{naive_chars:,}` chars)\n"
            f"- **Avg Context Token Reduction vs Full Context (Docs + Task):** `{summary['avg_token_saving_vs_full_context_pct']}%` (Full baseline: `{naive_full_chars:,}` chars)\n"
            f"- **Immutable `Requirement .md` SHA-256 Match:** `{summary['requirement_md_immutable']}` (`{req_sha}`)\n\n"
            f"## JIT Scoped Context Efficiency Breakdown (`TASK-2026-042`)\n\n"
            f"| Skill ID | Packet Size (chars) | Approx Tokens | Reduction vs Docs | Reduction vs Full Context |\n"
            f"| --- | ---: | ---: | ---: | ---: |\n"
            f"{rows}\n"
        )
        output_path.write_text(md, encoding="utf-8")

    return summary


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run LamT1_Agent_Coding V2.1 Golden Eval Harness")
    parser.add_argument("--agent-root", default=".")
    parser.add_argument("--output", default=".ai/workspace/eval-report.md")
    args = parser.parse_args(argv)

    root = Path(args.agent_root).resolve()
    out = (root / args.output).resolve()
    res = run_golden_eval(root, out)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
