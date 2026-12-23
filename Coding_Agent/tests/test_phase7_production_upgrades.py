"""Phase 7 Tests: Production-Grade Upgrades Distilled from OpensourceReference.

Verifies:
1. Native C-extension AST parsing immune to braces inside JSON strings/comments (Java & TS).
2. Multi-line AST Static Scanner catching split-line @Autowired & comment-only empty catch.
3. Full 12 PostgreSQL Zero-Downtime SQL Guard rules (NOT VALID FK, ALTER TYPE, CHAR, TIMESTAMP, RENAME).
4. Recursive OpenAPI 3.x Codegen (oneOf/anyOf, 3-level nested objects, readOnly, query params).
5. Human-Owned Git Policy in Pre-Tool Hook (blocks all git writes, allows read-only git).
6. Orchestrator Auto-Retry Loop (<=3 rounds -> pass on retry OR ESCALATED in state.json).
"""

from __future__ import annotations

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

from context_compiler import scrub_secrets
from human_edit_lock import extract_symbol_hashes
from lamt1_agent_coding.engines import (
    LamT1CodeMapEngine,
    LamT1ContractEngine,
    LamT1LogCompactor,
    LamT1SqlGuardEngine,
    LamT1StaticScanner,
)
from lamt1_agent_coding.engines._ast_core import has_native_ast
from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator
from permission_guard import check_pre_tool_shell


class TestPhase7ProductionUpgrades(unittest.TestCase):
    def test_native_ast_immune_to_braces_in_json_strings_and_comments(self) -> None:
        self.assertTrue(has_native_ast(".java"))
        self.assertTrue(has_native_ast(".tsx"))

        java_tricky = (
            "public class TrickyService {\n"
            "  public String approve(String id) {\n"
            "    // comment with unmatched { brace\n"
            "    String payload = \"{\\\"status\\\": \\\"APPROVED}\\\"}\";\n"
            "    return payload + id;\n"
            "  }\n"
            "  public void reject(String id) { return; }\n"
            "}\n"
        )
        hashes_a = extract_symbol_hashes(java_tricky, ext=".java")
        self.assertIn("approve", hashes_a)
        self.assertIn("reject", hashes_a)

        # Changing the return line AFTER the string with '}' must change approve's hash!
        java_modified = java_tricky.replace("return payload + id;", "return payload;")
        hashes_b = extract_symbol_hashes(java_modified, ext=".java")
        self.assertNotEqual(hashes_a["approve"], hashes_b["approve"])
        self.assertEqual(hashes_a["reject"], hashes_b["reject"])

        # Verify LamT1CodeMapEngine uses native AST + binary search budget
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "TrickyService.java").write_text(java_tricky, encoding="utf-8")
            cm = LamT1CodeMapEngine()
            idx = cm.index_repository(repo)
            self.assertEqual(idx["files"]["TrickyService.java"]["ast_engine"], "native")
            rmap = cm.build_repo_map(repo, max_chars=2000)
            self.assertIn("TrickyService", rmap)
            self.assertLessEqual(len(rmap), 2000)

    def test_multiline_ast_static_scanner_catches_split_autowired_and_comment_catch(self) -> None:
        rules_path = AGENT_ROOT / ".ai" / "rules" / "lamt1-scanner" / "a2-anti-patterns.yml"
        scanner = LamT1StaticScanner(rules_path)

        multiline_java = (
            "public class MultiLineBad {\n"
            "  @Autowired\n"
            "  private OrderRepository orderRepository;\n"
            "  public void process() {\n"
            "    try {\n"
            "      orderRepository.count();\n"
            "    } catch (RuntimeException ex) {\n"
            "      // intentionally ignored\n"
            "    }\n"
            "  }\n"
            "}\n"
        )
        violations = scanner.scan_text("MultiLineBad.java", multiline_java)
        ids = {v["rule_id"] for v in violations}
        self.assertIn("lamt1-be-no-field-injection", ids, violations)
        self.assertIn("lamt1-be-no-empty-catch", ids, violations)

    def test_sql_guard_12_postgresql_zero_downtime_rules(self) -> None:
        guard = LamT1SqlGuardEngine()
        risky_sql = (
            "ALTER TABLE purchase_orders ADD CONSTRAINT fk_sup FOREIGN KEY (supplier_id) REFERENCES suppliers(id);\n"
            "ALTER TABLE purchase_orders ALTER COLUMN total_amount TYPE NUMERIC(18,4);\n"
            "ALTER TABLE purchase_orders RENAME COLUMN note TO remarks;\n"
            "DROP INDEX idx_old_po;\n"
            "CREATE TABLE audit_tmp (id UUID PRIMARY KEY, code CHAR(8), logged_at TIMESTAMP);\n"
        )
        res = guard.lint_migration("V202604201500__risky_changes.sql", risky_sql)
        self.assertFalse(res["passed"])
        ids = {v["rule_id"] for v in res["violations"]}
        self.assertIn("LAMT1-SQL-007", ids)  # DROP INDEX without CONCURRENTLY
        self.assertIn("LAMT1-SQL-008", ids)  # FK without NOT VALID
        self.assertIn("LAMT1-SQL-009", ids)  # ALTER COLUMN TYPE
        self.assertIn("LAMT1-SQL-010", ids)  # CHAR(n)
        self.assertIn("LAMT1-SQL-011", ids)  # naive TIMESTAMP
        self.assertIn("LAMT1-SQL-012", ids)  # RENAME COLUMN

        # Safe FK with NOT VALID must pass with 0 errors
        safe_fk = (
            "ALTER TABLE purchase_orders ADD CONSTRAINT fk_sup FOREIGN KEY (supplier_id) "
            "REFERENCES suppliers(id) NOT VALID;\n"
        )
        res_ok = guard.lint_migration("V202604201501__safe_fk.sql", safe_fk)
        self.assertTrue(res_ok["passed"], res_ok)

    def test_contract_engine_recursive_oneof_nested_objects_and_query_params(self) -> None:
        complex_yaml = """
openapi: 3.0.3
paths:
  /api/v1/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
        - name: includeAudit
          in: query
          required: false
          schema: { type: boolean }
      responses:
        '200':
          content:
            application/json:
              schema: { $ref: '#/components/schemas/OrderEnvelope' }
components:
  schemas:
    PaymentMethod:
      oneOf:
        - $ref: '#/components/schemas/BankTransfer'
        - $ref: '#/components/schemas/CreditCard'
    BankTransfer:
      type: object
      required: [iban]
      properties:
        iban: { type: string }
    CreditCard:
      type: object
      required: [last4]
      properties:
        last4: { type: string }
    OrderEnvelope:
      type: object
      required: [id, payment, meta]
      properties:
        id: { type: string, readOnly: true }
        payment: { $ref: '#/components/schemas/PaymentMethod' }
        meta:
          type: object
          required: [audit]
          properties:
            audit:
              type: object
              properties:
                actor: { type: string, nullable: true }
"""
        engine = LamT1ContractEngine()
        with tempfile.TemporaryDirectory() as tmp:
            spec_p = Path(tmp) / "spec.yaml"
            spec_p.write_text(complex_yaml, encoding="utf-8")
            gen = engine.generate_typescript(spec_p, Path(tmp) / "out")
            types_txt = Path(gen["types_file"]).read_text(encoding="utf-8")
            client_txt = Path(gen["client_file"]).read_text(encoding="utf-8")

            self.assertIn("export type PaymentMethod = BankTransfer | CreditCard;", types_txt)
            self.assertIn("readonly id: string;", types_txt)
            self.assertIn("actor?: string | null;", types_txt)
            self.assertIn("getOrder(id: string, query?: { includeAudit?: boolean }): Promise<OrderEnvelope>", client_txt)

    def test_human_owned_git_policy_blocks_writes_allows_reads(self) -> None:
        for bad_cmd in (
            "git commit -m 'ai auto commit'",
            "git push origin feature/x",
            "git merge feature/be",
            "git rebase develop",
            "git worktree add ../wt feature/x",
            "git checkout -b ai/task",
        ):
            self.assertGreater(len(check_pre_tool_shell(bad_cmd)), 0, f"Should block: {bad_cmd}")

        for ok_cmd in (
            "git status",
            "git diff --stat",
            "git merge-base develop HEAD",
            "git rev-parse HEAD",
        ):
            self.assertEqual(check_pre_tool_shell(ok_cmd), [], f"Should allow read-only: {ok_cmd}")

    def test_orchestrator_auto_retry_loop_passes_on_retry_and_escalates_after_3(self) -> None:
        orch = CodingAgentOrchestrator(agent_root=AGENT_ROOT, mode="mock")

        # Case A: fails initial verify, passes after 1 auto-patch retry
        res_recover = orch.cmd_dev_full(
            "TASK-2026-042",
            max_verify_retries=3,
            verify_fn=lambda attempt: {"command": "verify", "passed": attempt >= 1, "attempt": attempt},
        )
        self.assertEqual(res_recover["status"], "DEV_FULL_COMPLETED")
        self.assertEqual(res_recover["retries_used"], 1)
        self.assertEqual(res_recover["git_policy"], "human-owned")

        # Case B: fails every attempt -> ESCALATED after 3 retries & persisted to state.json
        res_esc = orch.cmd_dev_full(
            "TASK-2026-042",
            max_verify_retries=3,
            verify_fn=lambda attempt: {"command": "verify", "passed": False, "attempt": attempt},
        )
        self.assertEqual(res_esc["status"], "ESCALATED")
        self.assertEqual(res_esc["retries_used"], 3)
        state_file = AGENT_ROOT / ".ai" / "workspace" / "TASK-2026-042" / "state.json"
        saved = json.loads(state_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["status"], "ESCALATED")

    def test_log_compactor_strips_ansi_noise_and_preserves_deepest_caused_by(self) -> None:
        noisy_lines = [
            "\x1b[32m[INFO] Downloading from central: https://repo.maven.org/a.jar\x1b[0m",
            "\x1b[32m[INFO] Downloaded from central: https://repo.maven.org/a.jar\x1b[0m",
        ] * 25 + [
            "[INFO] Compiling 120 source files",
            "[INFO] Compiling 120 source files",
            "[INFO] Compiling 120 source files",
            "[ERROR] PurchaseOrderIT.approveOrder FAILED",
            "Caused by: org.springframework.dao.OptimisticLockingFailureException: row updated by another tx",
            "Caused by: java.sql.SQLException: concurrent update on purchase_orders",
        ]
        raw = "\n".join(noisy_lines)
        res = LamT1LogCompactor().compact(raw, max_lines=20)
        self.assertGreater(res["saving_pct"], 70.0)
        self.assertNotIn("\x1b[32m", res["compacted_log"])
        self.assertIn("[x3]", res["compacted_log"])
        self.assertIn("Caused by: java.sql.SQLException: concurrent update on purchase_orders", res["compacted_log"])

    def test_code_map_god_nodes_communities_and_surgical_symbol_replace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "CoreModel.java").write_text("public class CoreModel { public void id() {} }\n", encoding="utf-8")
            (repo / "ServiceA.java").write_text("import CoreModel;\npublic class ServiceA { public void run() { int x = 1; } public void keep() {} }\n", encoding="utf-8")
            (repo / "ServiceB.java").write_text("import CoreModel;\npublic class ServiceB {}\n", encoding="utf-8")
            (repo / "IsolatedUtil.java").write_text("public class IsolatedUtil {}\n", encoding="utf-8")

            cm = LamT1CodeMapEngine()
            arch = cm.analyze_architecture(repo)
            self.assertEqual(arch["god_nodes"][0]["file"], "CoreModel.java")
            self.assertEqual(arch["god_nodes"][0]["in_degree"], 2)
            self.assertEqual(arch["communities_count"], 2)

            # Surgical AST symbol replacement modifies ONLY run() and preserves keep()
            svc_path = repo / "ServiceA.java"
            found = cm.find_symbol(svc_path, "run")
            self.assertIsNotNone(found)
            replaced = cm.replace_symbol_body(svc_path, "run", "public void run() { int x = 42; }")
            self.assertTrue(replaced)
            new_text = svc_path.read_text(encoding="utf-8")
            self.assertIn("int x = 42;", new_text)
            self.assertIn("public void keep() {}", new_text)

    def test_secret_scrubber_enterprise_tokens_and_template_allowlist(self) -> None:
        sample = (
            "db.password=${DB_PASSWORD}\n"
            "aws_key=AKIAIOSFODNN7EXAMPLE\n"
            "gh=ghp_1234567890abcdefghij1234567890\n"
        )
        cleaned, count = scrub_secrets(sample)
        self.assertEqual(count, 2)
        self.assertIn("db.password=${DB_PASSWORD}", cleaned)
        self.assertIn("[REDACTED_AWS_KEY]", cleaned)
        self.assertIn("[REDACTED_GH_TOKEN]", cleaned)

    def test_contract_engine_detects_removed_enum_value(self) -> None:
        old_y = "openapi: 3.0.3\npaths: {}\ncomponents:\n  schemas:\n    Status:\n      type: string\n      enum: [DRAFT, SUBMITTED, APPROVED]\n"
        new_y = "openapi: 3.0.3\npaths: {}\ncomponents:\n  schemas:\n    Status:\n      type: string\n      enum: [DRAFT, APPROVED]\n"
        diffs = LamT1ContractEngine().diff_breaking_changes(old_y, new_y)
        self.assertTrue(any("BREAKING_REMOVED_ENUM_VALUE" in d and "SUBMITTED" in d for d in diffs), diffs)


if __name__ == "__main__":
    unittest.main()
