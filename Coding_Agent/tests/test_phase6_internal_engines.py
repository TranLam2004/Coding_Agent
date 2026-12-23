"""Phase 6 Tests: 5 Internal White-Labeled LamT1_Agent_Coding Engines + Zero-Leak Brand Gate.

Tests:
1. LamT1CodeMapEngine: Java/TS symbol extraction, PageRank ranking, 1-2 hop impact subgraph.
2. LamT1StaticScanner: Detects A2 anti-patterns (@Autowired field injection, SELECT *, any, console.log).
3. LamT1ContractEngine: 0-token OpenAPI -> TypeScript DTO/client generation on real TASK-2026-042 spec + breaking diff.
4. LamT1SqlGuardEngine: Enforces Flyway naming & PostgreSQL production migration safety.
5. LamT1ProtocolEngine: Injects LamT1 Iron Laws & Anti-Rationalization into JIT Context Packets.
6. Zero-Leak White-Label Brand Gate: 0 external tool/brand mentions across the entire Coding_Agent/ tree.
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = AGENT_ROOT / ".ai" / "scripts"
for p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from context_compiler import compile_jit_packet
from lamt1_agent_coding.engines import (
    LamT1CodeMapEngine,
    LamT1ContractEngine,
    LamT1ProtocolEngine,
    LamT1SqlGuardEngine,
    LamT1StaticScanner,
)
from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator
from verify_runner import run_internal_sql_guard, run_internal_static_scan


class TestPhase6InternalEngines(unittest.TestCase):
    def test_geo_code_map_engine_pagerank_and_impact_subgraph(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "src").mkdir()
            (repo / "src" / "OrderEntity.java").write_text(
                "public class OrderEntity {\n  public Long getId() { return 1L; }\n}\n",
                encoding="utf-8",
            )
            (repo / "src" / "OrderService.java").write_text(
                "import com.geo.OrderEntity;\n"
                "public class OrderService {\n  public void approve(OrderEntity e) {}\n}\n",
                encoding="utf-8",
            )
            (repo / "src" / "OrderController.java").write_text(
                "import com.geo.OrderService;\n"
                "import com.geo.OrderEntity;\n"
                "public class OrderController {\n  public OrderEntity get() { return null; }\n}\n",
                encoding="utf-8",
            )

            engine = LamT1CodeMapEngine()
            idx = engine.index_repository(repo)
            ranked = engine.rank_files(idx)
            # OrderEntity is imported by both OrderService and OrderController -> highest PageRank
            self.assertEqual(ranked[0][0], "src/OrderEntity.java")

            impact = engine.impact_subgraph(repo, ["src/OrderService.java"], hops=1)
            self.assertIn("src/OrderEntity.java", impact["impacted_files"])
            self.assertIn("src/OrderController.java", impact["impacted_files"])

            repo_map = engine.build_repo_map(repo, focus_files=["src/OrderService.java"])
            self.assertIn("LamT1 Internal Code Map", repo_map)
            self.assertIn("OrderService", repo_map)

    def test_lamt1_static_scanner_catches_a2_anti_patterns_and_passes_clean_code(self) -> None:
        rules_path = AGENT_ROOT / ".ai" / "rules" / "lamt1-scanner" / "a2-anti-patterns.yml"
        self.assertTrue(rules_path.exists())
        scanner = LamT1StaticScanner(rules_path)

        bad_java = (
            "public class BadService {\n"
            "  @Autowired private OrderRepo repo;\n"
            "  public void run() {\n"
            "    String q = \"SELECT * FROM orders\";\n"
            "    System.out.println(q);\n"
            "    try { repo.save(); } catch (Exception e) {}\n"
            "  }\n"
            "}\n"
        )
        v_java = scanner.scan_text("BadService.java", bad_java)
        rule_ids = {v["rule_id"] for v in v_java}
        self.assertIn("lamt1-be-no-field-injection", rule_ids)
        self.assertIn("lamt1-be-no-select-star", rule_ids)
        self.assertIn("lamt1-be-no-sysout", rule_ids)
        self.assertIn("lamt1-be-no-empty-catch", rule_ids)

        bad_ts = "export const fn = (x: any) => { console.log(x); return x; };\n"
        v_ts = scanner.scan_text("BadView.tsx", bad_ts)
        ts_ids = {v["rule_id"] for v in v_ts}
        self.assertIn("lamt1-fe-no-any-type", ts_ids)
        self.assertIn("lamt1-fe-no-console-log", ts_ids)

        # Clean code via verify_runner integration
        with tempfile.TemporaryDirectory() as tmp:
            clean_dir = Path(tmp)
            (clean_dir / "GoodService.java").write_text(
                "@RequiredArgsConstructor\npublic class GoodService {\n  private final OrderRepo repo;\n}\n",
                encoding="utf-8",
            )
            res = run_internal_static_scan(clean_dir)
            self.assertTrue(res["passed"], res)
            self.assertEqual(res["error_count"], 0)

    def test_geo_contract_engine_on_real_task_2026_042_openapi_and_breaking_diff(self) -> None:
        openapi_path = (
            AGENT_ROOT / "../Requirement/tasks/TASK-2026-042-purchase-order/05-api-spec-openapi.yaml"
        ).resolve()
        self.assertTrue(openapi_path.exists())
        engine = LamT1ContractEngine()

        with tempfile.TemporaryDirectory() as tmp:
            gen = engine.generate_typescript(openapi_path, Path(tmp))
            types_txt = Path(gen["types_file"]).read_text(encoding="utf-8")
            client_txt = Path(gen["client_file"]).read_text(encoding="utf-8")

            self.assertIn("export type PurchaseOrderStatus = 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'CANCELLED';", types_txt)
            self.assertIn("export interface CreatePurchaseOrderRequest {", types_txt)
            self.assertIn("export interface UpdatePurchaseOrderRequest extends CreatePurchaseOrderRequest {", types_txt)
            self.assertIn("createPurchaseOrder(payload: CreatePurchaseOrderRequest): Promise<ApiResponsePurchaseOrderDetail>", client_txt)
            self.assertIn("approvePurchaseOrder(id: string, payload: VersionedActionRequest): Promise<ApiResponsePurchaseOrderDetail>", client_txt)

        # Verify breaking-change detection
        old_yaml = openapi_path.read_text(encoding="utf-8")
        broken_yaml = old_yaml.replace("/api/v1/purchase-orders/{id}/cancel:", "/api/v1/purchase-orders/{id}/void:")
        diffs = engine.diff_breaking_changes(old_yaml, broken_yaml)
        self.assertTrue(any("BREAKING_REMOVED_ENDPOINT" in d for d in diffs), diffs)

        # Verify Wave 1 orchestrator automatically generates TS contract files
        orch = CodingAgentOrchestrator(agent_root=AGENT_ROOT, mode="mock")
        db_res = orch.cmd_gen_db("TASK-2026-042")
        self.assertIsNotNone(db_res.get("contract_generated"))
        self.assertTrue(Path(db_res["contract_generated"]["types_file"]).exists())

    def test_lamt1_sql_guard_engine_blocks_unsafe_ddl_and_passes_valid_migration(self) -> None:
        guard = LamT1SqlGuardEngine()

        unsafe_sql = (
            "DROP TABLE legacy_orders;\n"
            "ALTER TABLE purchase_orders ADD COLUMN tax_code VARCHAR(20) NOT NULL;\n"
            "CREATE INDEX idx_po_status ON purchase_orders(status);\n"
        )
        res_bad = guard.lint_migration("bad_migration.sql", unsafe_sql)
        self.assertFalse(res_bad["passed"])
        bad_ids = {v["rule_id"] for v in res_bad["violations"]}
        self.assertIn("LAMT1-SQL-001", bad_ids)
        self.assertIn("LAMT1-SQL-002", bad_ids)
        self.assertIn("LAMT1-SQL-003", bad_ids)
        self.assertIn("LAMT1-SQL-006", bad_ids)

        good_sql = (
            "CREATE TABLE purchase_orders (\n"
            "  id UUID PRIMARY KEY,\n"
            "  po_number VARCHAR(32) NOT NULL,\n"
            "  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),\n"
            "  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()\n"
            ");\n"
            "CREATE INDEX idx_po_number ON purchase_orders(po_number);\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            sql_file = Path(tmp) / "V202604201200__create_purchase_orders.sql"
            sql_file.write_text(good_sql, encoding="utf-8")
            res_good = run_internal_sql_guard(sql_file)
            self.assertTrue(res_good["passed"], res_good)
            self.assertEqual(res_good["error_count"], 0)

    def test_lamt1_protocol_engine_injected_into_jit_packet(self) -> None:
        proto = LamT1ProtocolEngine().render_protocol_block("backend-generator")
        self.assertIn("LAMT1 TDD IRON LAW", proto)
        self.assertIn("LAMT1 VERIFICATION GATE", proto)
        self.assertIn("Anti-Rationalization", proto)

        pkt = compile_jit_packet(AGENT_ROOT, "patch-fixer", "TASK-2026-042")
        txt = Path(pkt["packet_path"]).read_text(encoding="utf-8")
        self.assertIn("LAMT1 4-PHASE ROOT-CAUSE PATCH PROTOCOL", txt)

    def test_zero_external_oss_brand_mentions_across_coding_agent(self) -> None:
        """Brand Sanitization Gate: 0 external third-party tool names anywhere in Coding_Agent/."""
        forbidden_parts = [
            ("super", "power"),
            ("addy", "osmani"),
            ("ob", "ra/"),
            ("ai", "der"),
            ("ser", "ena"),
            ("graph", "ify"),
            ("code", "graph"),
            ("ast-", "grep"),
            ("tree-", "sitter"),
            ("sql", "fluff"),
            ("squ", "awk"),
            ("or", "val"),
            ("openapi-", "typescript"),
            ("oas", "diff"),
            ("r", "tk"),
        ]
        patterns = [re.compile(r"\b" + re.escape(a + b), re.I) for a, b in forbidden_parts]

        hits = []
        for f in sorted(AGENT_ROOT.rglob("*")):
            if not f.is_file():
                continue
            if any(part in ("__pycache__", ".git", "workspace") for part in f.parts):
                continue
            if f.suffix.lower() not in (".py", ".md", ".json", ".yml", ".yaml", ".toml", ".txt"):
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            for pat in patterns:
                if pat.search(text):
                    hits.append(f"{f.relative_to(AGENT_ROOT).as_posix()} matched {pat.pattern}")

        self.assertEqual(hits, [], f"External brand mentions found in Coding_Agent: {hits}")


if __name__ == "__main__":
    unittest.main()
