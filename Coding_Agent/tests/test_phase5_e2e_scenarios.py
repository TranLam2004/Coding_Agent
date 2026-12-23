"""Phase 5 End-to-End POC Scenarios & Immutable Baseline Verification Tests.

Covers all 4 real-world scenarios from USER_GUIDE.md against ../Requirement/tasks/:
1. TASK-2026-042 (High Risk): Gate 1 Pause/Resume -> /dev-full -> /qa-full -> 6/6 Req-ID 100% + 4-part output-report.md
2. TASK-2026-045 (Low Risk): One-shot /run-task Fast-Track (auto-skips B1)
3. Fast-Path /patch (MR Feedback): Skips Gate 1/2 + AST Lock protects PurchaseOrderServiceImpl.approve()
4. Defense-in-Depth Security Guardrail: Pre-Tool Hook blocks geo-common write & destructive shell; Post-Check blocks lodash
5. Immutability & Zero Project-Doc Pollution check on Requirement .md and ../Requirement/
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = AGENT_ROOT / ".ai" / "scripts"
for p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from evals.golden_eval import EXPECTED_REQ_MD_SHA256, run_golden_eval
from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator
from human_edit_lock import verify_lock
from permission_guard import check_dependencies, check_pre_tool_file_write, check_pre_tool_shell


class TestPhase5E2EScenarios(unittest.TestCase):
    def setUp(self) -> None:
        self.orch = CodingAgentOrchestrator(agent_root=AGENT_ROOT, mode="mock")

    def test_scenario1_high_risk_task_2026_042_dev_full_and_qa_full_with_100pct_traceability(self) -> None:
        # 1a. Simulate Gate 1 Pause when BA confirmation is pending, then Resume
        paused = self.orch.cmd_dev_full("TASK-2026-042", simulate_open_questions=True)
        self.assertEqual(paused["status"], "PAUSED_FOR_CONFIRMATION")
        resumed = self.orch.cmd_resume("TASK-2026-042")
        self.assertEqual(resumed["status"], "RESUMED")

        # 1b. Run full Dev pipeline after BA resolves Gate 1
        dev_res = self.orch.cmd_dev_full("TASK-2026-042")
        self.assertEqual(dev_res["status"], "DEV_FULL_COMPLETED")
        self.assertEqual(dev_res["risk_level"], "High")
        step_cmds = [s["command"] for s in dev_res["steps"]]
        self.assertEqual(step_cmds, ["qa", "plan", "gen-db", "gen-be", "gen-fe", "verify", "review"])

        # 1c. Mount a realistic sidecar + source + test tree for all 6 REQ-PO-* IDs and run /qa-full
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            src = t / "src"
            tst = t / "test"
            src.mkdir()
            tst.mkdir()

            req_ids = ["REQ-PO-001", "REQ-PO-002", "REQ-PO-003", "REQ-PO-004", "REQ-PO-005", "REQ-PO-006"]
            (src / "PurchaseOrderServiceImpl.java").write_text(
                "public class PurchaseOrderServiceImpl {\n"
                "  public void createOrder() {}\n"
                "  public void submitOrder() {}\n"
                "  public void approveOrder() {}\n"
                "  public void rejectOrder() {}\n"
                "  public void listOrders() {}\n"
                "  public void exportAudit() {}\n"
                "}\n",
                encoding="utf-8",
            )
            (tst / "PurchaseOrderIT.java").write_text(
                "\n".join(f'@Tag("{rid}") // [{rid}]' for rid in req_ids),
                encoding="utf-8",
            )
            sidecar = t / "traceability.json"
            methods = ["createOrder", "submitOrder", "approveOrder", "rejectOrder", "listOrders", "exportAudit"]
            sidecar.write_text(
                json.dumps({
                    rid: [{"file": "PurchaseOrderServiceImpl.java", "symbol": m}]
                    for rid, m in zip(req_ids, methods)
                }),
                encoding="utf-8",
            )

            qa_res = self.orch.cmd_qa_full(
                "TASK-2026-042", sidecar_path=sidecar, source_root=src, test_root=tst
            )
            self.assertEqual(qa_res["status"], "QA_FULL_COMPLETED")
            trace_step = next(s for s in qa_res["steps"] if s["command"] == "verify-trace")
            self.assertTrue(trace_step["passed"])
            self.assertEqual(trace_step["coverage_pct"], 100.0)

            report_text = Path(qa_res["output_report"]).read_text(encoding="utf-8")
            for heading in (
                "## 1. Diff / Patch",
                "## 2. Danh sách File Thay đổi",
                "## 3. Bảng Mapping Requirement ID",
                "## 4. Danh sách Điểm Cần Xác Nhận",
            ):
                self.assertIn(heading, report_text)
            for rid in req_ids:
                self.assertIn(rid, report_text)

    def test_scenario2_low_risk_task_2026_045_run_task_fast_track(self) -> None:
        res = self.orch.cmd_run_task("TASK-2026-045")
        self.assertEqual(res["status"], "RUN_TASK_COMPLETED")
        self.assertEqual(res["risk_level"], "Low")
        # Verify B1 scenario step was automatically skipped on Low-risk task
        qa_steps = res["qa"]["steps"]
        b1_step = next(s for s in qa_steps if s["command"] == "gen-scenario")
        self.assertEqual(b1_step["status"], "SKIPPED_LOW_RISK")
        self.assertTrue(Path(res["output_report"]).exists())

    def test_scenario3_fast_path_patch_protects_human_edited_approve_method(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            base_dir = t / "base"
            mod_dir = t / "modified"
            base_dir.mkdir()
            mod_dir.mkdir()

            base_code = (
                "public class PurchaseOrderServiceImpl {\n"
                "  public void approve(String id) {\n"
                "    repo.save(id);\n"
                "  }\n"
                "  public void list() { repo.findAll(); }\n"
                "}\n"
            )
            human_edited_code = (
                "public class PurchaseOrderServiceImpl {\n"
                "  public void approve(String id) {\n"
                "    auditGuard.checkBudget(id);\n"
                "    repo.save(id);\n"
                "  }\n"
                "  public void list() { repo.findAll(); }\n"
                "}\n"
            )
            (base_dir / "PurchaseOrderServiceImpl.java").write_text(base_code, encoding="utf-8")
            (mod_dir / "PurchaseOrderServiceImpl.java").write_text(human_edited_code, encoding="utf-8")

            patch_res = self.orch.cmd_patch(
                "TASK-2026-042",
                base_dir=base_dir,
                modified_dir=mod_dir,
            )
            self.assertEqual(patch_res["skipped_gates"], ["gate1-qa", "gate2-plan"])
            self.assertEqual(patch_res["status"], "PATCH_READY")
            self.assertEqual(patch_res["locked_symbols_count"], 1)

            # Verify lock catches AI overwriting human-edited approve(), while allowing line shifts
            lock_data = json.loads(Path(patch_res["lock_file"]).read_text(encoding="utf-8"))
            shifted_ok = "// added import\nimport java.util.List;\n\n" + human_edited_code
            self.assertEqual(verify_lock(lock_data, {"PurchaseOrderServiceImpl.java": shifted_ok}), [])

            overwritten = human_edited_code.replace("auditGuard.checkBudget(id);", "// removed by AI")
            violations = verify_lock(lock_data, {"PurchaseOrderServiceImpl.java": overwritten})
            self.assertEqual(len(violations), 1)
            self.assertIn("HUMAN_EDIT_OVERWRITTEN", violations[0])

    def test_scenario4_security_guardrail_blocks_common_write_and_lodash(self) -> None:
        file_errors = check_pre_tool_file_write(
            "backend/geo-common/src/main/java/AuditHelper.java",
            allowed_files=["backend/src/main/java/com/geo/po/PurchaseOrderServiceImpl.java"],
        )
        self.assertGreater(len(file_errors), 0)
        self.assertIn("PRE_TOOL_BLOCKED_FORBIDDEN_PATH", file_errors[0])

        shell_errors = check_pre_tool_shell("rm -rf / && git push --force origin main")
        self.assertGreater(len(shell_errors), 0)

        deps_file = (AGENT_ROOT / "../Requirement/docs/A1-architecture/04-allowed-dependencies.json").resolve()
        dep_violations = check_dependencies(
            added_deps=["lodash"],
            allowed_deps_path=deps_file,
            ecosystem="frontend_npm",
        )
        self.assertEqual(len(dep_violations), 1)
        self.assertIn("lodash", dep_violations[0])

    def test_scenario5_immutable_requirement_md_and_clean_project_docs(self) -> None:
        req_md = AGENT_ROOT.parent / "Thiet_Ket_Ai_Agent" / "Requirement .md"
        self.assertTrue(req_md.exists())
        actual_sha = hashlib.sha256(req_md.read_bytes()).hexdigest().upper()
        self.assertEqual(actual_sha, EXPECTED_REQ_MD_SHA256)

        # Ensure ../Requirement/ has zero .ai directories or AI-agent config pollution
        proj_root = (AGENT_ROOT / "../Requirement").resolve()
        self.assertFalse((proj_root / ".ai").exists())

        # Run Golden Eval Harness end-to-end
        eval_out = AGENT_ROOT / ".ai" / "workspace" / "eval-report.md"
        eval_res = run_golden_eval(AGENT_ROOT, eval_out)
        self.assertTrue(eval_res["overall_pass"], eval_res)
        self.assertTrue(eval_out.exists())


if __name__ == "__main__":
    unittest.main()
