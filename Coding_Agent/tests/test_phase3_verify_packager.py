import json
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT_ROOT / ".ai" / "scripts"))

import doc_linter
import output_packager
import verify_runner

SAMPLE_JUNIT_XML = """<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="PurchaseOrderControllerIT" tests="2" failures="1" errors="0">
  <testcase classname="com.geo.erp.purchase.controller.PurchaseOrderControllerIT" name="[REQ-PO-001] create PO"/>
  <testcase classname="com.geo.erp.purchase.controller.PurchaseOrderControllerIT" name="[REQ-PO-003] approve PO">
    <failure type="org.springframework.dao.DataIntegrityViolationException" message="could not execute statement">
org.springframework.dao.DataIntegrityViolationException: could not execute statement
    at com.geo.erp.purchase.service.impl.PurchaseOrderServiceImpl.approve(PurchaseOrderServiceImpl.java:92)
Caused by: org.hibernate.exception.ConstraintViolationException: could not execute statement
Caused by: org.postgresql.util.PSQLException: ERROR: null value in column "approved_by" violates not-null constraint
    </failure>
  </testcase>
</testsuite>
"""

SAMPLE_CHECKSTYLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<checkstyle version="10.17">
  <file name="PurchaseOrderServiceImpl.java">
    <error line="14" severity="error" message="Using the '.*' form of import should be avoided." source="com.puppycrawl.tools.checkstyle.checks.imports.AvoidStarImportCheck"/>
  </file>
</checkstyle>
"""

SAMPLE_ESLINT_JSON = json.dumps([
    {
        "filePath": "PurchaseOrderForm.tsx",
        "messages": [
            {"ruleId": "@typescript-eslint/no-explicit-any", "severity": 2, "line": 44, "message": "Unexpected any."}
        ],
    }
])


class TestPhase3VerifyPackager(unittest.TestCase):
    def test_all_11_skills_pass_doc_linter(self):
        errs = doc_linter.lint_registry(AGENT_ROOT / ".ai" / "registry.json", check_skills=True, check_scripts=False)
        self.assertEqual(errs, [], f"Skill lint failures: {errs}")

    def test_structured_junit_parser_preserves_deepest_caused_by(self):
        res = verify_runner.parse_junit_xml(SAMPLE_JUNIT_XML)
        self.assertFalse(res["passed"])
        self.assertEqual(res["total"], 2)
        self.assertEqual(res["failed"], 1)
        rc = res["failures"][0]["root_cause"]
        self.assertIn("PSQLException", rc)
        self.assertIn("approved_by", rc)
        self.assertIn("PurchaseOrderServiceImpl.java:92", rc)

    def test_structured_checkstyle_and_eslint_parsers(self):
        cs = verify_runner.parse_checkstyle_xml(SAMPLE_CHECKSTYLE_XML)
        self.assertFalse(cs["passed"])
        self.assertEqual(cs["violations"][0]["rule"], "AvoidStarImportCheck")
        self.assertEqual(cs["violations"][0]["line"], 14)

        es = verify_runner.parse_eslint_json(SAMPLE_ESLINT_JSON)
        self.assertFalse(es["passed"])
        self.assertEqual(es["violations"][0]["rule"], "@typescript-eslint/no-explicit-any")

    def test_state_pause_resume_and_output_report_4_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            st1 = output_packager.save_state(ws, "TASK-2026-042", "PAUSED_FOR_CONFIRMATION", "Phase 1A", open_questions=["[Q-01] Reset poNumber?"])
            self.assertEqual(st1["status"], "PAUSED_FOR_CONFIRMATION")

            st2 = output_packager.resume_state(ws)
            self.assertEqual(st2["status"], "RESUMED")
            self.assertEqual(st2["open_questions"], [])

            rpt = output_packager.build_output_report(
                ws,
                "TASK-2026-042",
                "ai/TASK-2026-042/integration",
                [{"status": "NEW", "path": "PurchaseOrderServiceImpl.java", "loc": "+210"}],
                [{"req_id": "REQ-PO-001", "code": ["PurchaseOrderServiceImpl::create"], "tests": ["TC-PO-01"], "status": "COVERED"}],
                open_questions=[],
            )
            txt = rpt.read_text(encoding="utf-8")
            self.assertIn("## 1. Diff / Patch trên Branch", txt)
            self.assertIn("## 2. Danh sách File Thay đổi", txt)
            self.assertIn("## 3. Bảng Mapping Requirement ID → Code → Test", txt)
            self.assertIn("## 4. Danh sách Điểm Cần Xác Nhận", txt)
            self.assertIn("Không có điểm Cần xác nhận.", txt)


if __name__ == "__main__":
    unittest.main()
