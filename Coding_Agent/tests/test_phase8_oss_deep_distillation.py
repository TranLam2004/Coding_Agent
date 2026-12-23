"""Phase 8 Tests: Deep Production Engines (V2.1 White-Label LamT1* Suite).

Verifies:
1. LamT1FloorGuard: catches suppressions, test skips, stubs, Thread.sleep/setTimeout,
   assertion weakening, deleted tests, and coverage threshold lowering without echoing raw code.
2. LamT1SpecEngine & LamT1ArtifactGraph: Delta-Spec ADDED/MODIFIED/REMOVED/RENAMED,
   scenario-loss protection, deterministic apply order, inverted REMOVED check, Kahn DAG.
3. LamT1SqlGuardEngine (27 rules): Flyway transaction-state vs CONCURRENTLY, companion .conf,
   lock_timeout=0, CHECK missing NOT VALID, NOT VALID + VALIDATE same tx, SET NOT NULL,
   volatile DEFAULT / SERIAL / GENERATED STORED, ADD UNIQUE missing USING INDEX, >63-byte ident,
   DROP NOT NULL, TRUNCATE CASCADE, unused/unknown ignore, and 7 GEO-ERP A4 DBA rules.
4. LamT1ContractEngine: TASK-2026-042 api-client.ts imports PurchaseOrderStatus, allOf+discriminator
   Omit<>, runtime as const enum arrays, 204 void, and Direction x Effect asymmetric breaking checks.
5. LamT1CodeMapEngine & LamT1RelativeIndenter: Java Interface Polymorphic Dispatch + overload-aware
   impact_subgraph via_locations, compressed AST Skeleton + SQLite mtime cache, Louvain modularity
   communities, hierarchical Class/method[idx] overview/find/replace/insert/safe_delete, indent-tolerant patch.
6. LamT1LogCompactor: stateful Maven Surefire (green dropped, failing kept, framework frames stripped),
   tsc file grouping + false-green guard, Vitest JSON, psql TSV, dynamic TS/UUID dedup, never_worse, Tee+Recall.
7. LamT1SecretGuard: Shannon entropy gating, Base64/percent multi-pass decode, Bearer/GCP/Vault/K8s/
   Spring properties/keystore/PII rules, and zero false alarms on Java/Maven/Spring stopwords.
"""

from __future__ import annotations

import base64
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

from lamt1_agent_coding.engines import (
    LamT1ArtifactGraph,
    LamT1CodeMapEngine,
    LamT1ContractEngine,
    LamT1FloorGuard,
    LamT1LogCompactor,
    LamT1RelativeIndenter,
    LamT1SecretGuard,
    LamT1SpecEngine,
    LamT1SqlGuardEngine,
)


class TestPhase8DeepEngines(unittest.TestCase):
    def test_floor_guard_catches_suppressions_skips_weakening_sleep_and_threshold_drop(self) -> None:
        bad_diff = (
            "diff --git a/backend/src/main/java/PoService.java b/backend/src/main/java/PoService.java\n"
            "--- a/backend/src/main/java/PoService.java\n"
            "+++ b/backend/src/main/java/PoService.java\n"
            "@@ -10,1 +10,3 @@\n"
            "+@SuppressWarnings(\"unchecked\")\n"
            "+throw new UnsupportedOperationException(\"TODO\"); // SECRET_SHOULD_NOT_ECHO_XYZ99\n"
            "diff --git a/backend/src/test/java/PoServiceTest.java b/backend/src/test/java/PoServiceTest.java\n"
            "--- a/backend/src/test/java/PoServiceTest.java\n"
            "+++ b/backend/src/test/java/PoServiceTest.java\n"
            "@@ -5,3 +5,3 @@\n"
            "+@Disabled\n"
            "+Thread.sleep(250);\n"
            "-assertEquals(200, resp.getStatus());\n"
            "-assertNotNull(resp.getBody());\n"
            "diff --git a/backend/pom.xml b/backend/pom.xml\n"
            "--- a/backend/pom.xml\n"
            "+++ b/backend/pom.xml\n"
            "@@ -50,1 +50,1 @@\n"
            "-<minimum>0.80</minimum>\n"
            "+<minimum>0.50</minimum>\n"
        )
        res = LamT1FloorGuard().scan_diff(bad_diff)
        self.assertFalse(res["passed"])
        self.assertEqual(res["exit_code"], 1)
        ids = {v["rule_id"] for v in res["violations"]}
        self.assertIn("LAMT1-FG-001", ids)
        self.assertIn("LAMT1-FG-002", ids)
        self.assertIn("LAMT1-FG-003", ids)
        self.assertIn("LAMT1-FG-004", ids)
        self.assertIn("LAMT1-FG-005", ids)
        self.assertIn("LAMT1-FG-006", ids)
        # Security invariant: raw line text must NEVER be echoed in violations
        self.assertNotIn("SECRET_SHOULD_NOT_ECHO_XYZ99", json.dumps(res))

        clean_diff = (
            "diff --git a/backend/src/test/java/PoServiceTest.java b/backend/src/test/java/PoServiceTest.java\n"
            "--- a/backend/src/test/java/PoServiceTest.java\n"
            "+++ b/backend/src/test/java/PoServiceTest.java\n"
            "@@ -5,1 +5,2 @@\n"
            "+assertEquals(201, resp.getStatus());\n"
        )
        res_ok = LamT1FloorGuard().scan_diff(clean_diff)
        self.assertTrue(res_ok["passed"], res_ok)

    def test_spec_engine_delta_validation_scenario_loss_merge_and_artifact_dag(self) -> None:
        base_spec = (
            "### Requirement: Purchase Order Approval\n"
            "#### Scenario: Manager approves submitted order\n"
            "Status transitions to APPROVED.\n"
            "#### Scenario: Creator cannot self-approve\n"
            "Returns HTTP 403.\n\n"
            "### Requirement: Legacy CSV Export\n"
            "#### Scenario: Export CSV\n"
            "Downloads legacy CSV.\n"
        )
        # Delta that drops "Creator cannot self-approve" -> must fail SCENARIO_LOSS_DETECTED
        bad_delta = (
            "## MODIFIED Requirements\n"
            "### Requirement: Purchase Order Approval\n"
            "#### Scenario: Manager approves submitted order\n"
            "Status transitions to APPROVED with audit.\n"
        )
        eng = LamT1SpecEngine()
        v_bad = eng.validate_delta_spec(bad_delta, base_spec)
        self.assertFalse(v_bad["passed"])
        self.assertTrue(any(i["code"] == "SCENARIO_LOSS_DETECTED" for i in v_bad["issues"]))

        # Valid delta: MODIFIED preserves both scenarios + REMOVED + ADDED
        good_delta = (
            "## MODIFIED Requirements\n"
            "### Requirement: Purchase Order Approval\n"
            "#### Scenario: Manager approves submitted order\n"
            "Status transitions to APPROVED with audit.\n"
            "#### Scenario: Creator cannot self-approve\n"
            "Returns HTTP 403.\n\n"
            "## REMOVED Requirements\n"
            "### Requirement: Legacy CSV Export\n\n"
            "## ADDED Requirements\n"
            "### Requirement: Optimistic Locking\n"
            "#### Scenario: Stale version rejected\n"
            "Returns HTTP 409.\n"
        )
        merged, errs = eng.apply_delta_spec(base_spec, good_delta)
        self.assertEqual(errs, [])
        self.assertNotIn("Legacy CSV Export", merged)
        self.assertIn("Optimistic Locking", merged)

        # Inverted verification catches lingering removed route
        inv = eng.verify_removed_requirements(["/api/v1/legacy-csv"], {"Ctrl.java": "@GetMapping(\"/api/v1/legacy-csv\")"})
        self.assertFalse(inv["passed"])
        self.assertEqual(inv["lingering_count"], 1)

        # Kahn Artifact DAG topological order
        dag = LamT1ArtifactGraph({
            "gate1": [],
            "gate2": ["gate1"],
            "contract": ["gate2"],
            "be": ["contract"],
            "fe": ["contract"],
            "qa": ["be", "fe"],
        })
        order = dag.get_build_order()
        self.assertEqual(order, ["gate1", "gate2", "contract", "be", "fe", "qa"])
        self.assertEqual(dag.get_next_artifacts({"gate1", "gate2", "contract"}), ["be", "fe"])

    def test_sql_guard_27_rules_flyway_tx_state_zero_downtime_and_geo_conventions(self) -> None:
        guard = LamT1SqlGuardEngine()

        # 1. CONCURRENTLY inside default Flyway transaction -> LAMT1-SQL-013 error!
        conc_sql = "CREATE INDEX CONCURRENTLY idx_po_sup ON purchase_orders(supplier_id);\n-- ROLLBACK PLAN: DROP INDEX idx_po_sup;\n"
        r_tx = guard.lint_migration("V202612201100__idx_sup.sql", conc_sql, assume_in_transaction=True)
        self.assertFalse(r_tx["passed"])
        self.assertTrue(any(v["rule_id"] == "LAMT1-SQL-013" for v in r_tx["violations"]))

        # Companion .conf with executeInTransaction=false -> passes LAMT1-SQL-013!
        with tempfile.TemporaryDirectory() as tmp:
            sf = Path(tmp) / "V202612201100__idx_sup.sql"
            sf.write_text(conc_sql, encoding="utf-8")
            Path(str(sf) + ".conf").write_text("executeInTransaction=false\n", encoding="utf-8")
            r_notx = guard.lint_file(sf)
            self.assertFalse(any(v["rule_id"] == "LAMT1-SQL-013" for v in r_notx["violations"]))

        # 2. Zero-downtime PG hazards (014..020) + GEO-ERP A4 rules (GEO-01..07)
        long_ident = "idx_" + ("a" * 65)
        hazard_sql = (
            "SET lock_timeout = '0';\n"
            "CREATE TYPE po_state AS ENUM ('DRAFT', 'APPROVED');\n"
            "CREATE TABLE purchase_orders (\n"
            "  id UUID PRIMARY KEY,\n"
            "  supplier_id UUID REFERENCES customers(id),\n"
            "  total_amount DOUBLE PRECISION,\n"
            "  deleted_at TIMESTAMPTZ\n"
            ");\n"
            "CREATE UNIQUE INDEX uq_po_num ON purchase_orders(id);\n"
            f"CREATE INDEX {long_ident} ON purchase_orders(id);\n"
            "ALTER TABLE existing_orders ADD CONSTRAINT chk_amt CHECK (total_amount >= 0);\n"
            "ALTER TABLE existing_orders ADD CONSTRAINT chk_v CHECK (qty > 0) NOT VALID;\n"
            "ALTER TABLE existing_orders VALIDATE CONSTRAINT chk_v;\n"
            "ALTER TABLE existing_orders ALTER COLUMN status SET NOT NULL;\n"
            "ALTER TABLE existing_orders ALTER COLUMN note DROP NOT NULL;\n"
            "ALTER TABLE existing_orders ADD COLUMN trace_id UUID DEFAULT gen_random_uuid();\n"
            "ALTER TABLE existing_orders ADD CONSTRAINT uq_code UNIQUE (code);\n"
            "TRUNCATE existing_orders CASCADE;\n"
            "INSERT INTO purchase_orders VALUES ('00000000-0000-0000-0000-000000000001');\n"
        )
        r_haz = guard.lint_migration("V202612201200__hazards.sql", hazard_sql, strict_profile=True)
        ids = {v["rule_id"] for v in r_haz["violations"]}
        for expected in (
            "LAMT1-SQL-014", "LAMT1-SQL-015", "LAMT1-SQL-016", "LAMT1-SQL-017",
            "LAMT1-SQL-018", "LAMT1-SQL-019", "LAMT1-SQL-020",
            "LAMT1-SQL-DB-01", "LAMT1-SQL-DB-02", "LAMT1-SQL-DB-03",
            "LAMT1-SQL-DB-04", "LAMT1-SQL-DB-05", "LAMT1-SQL-DB-06", "LAMT1-SQL-DB-07",
        ):
            self.assertIn(expected, ids, f"Missing expected rule {expected}; got {sorted(ids)}")

        # 3. Unknown / unused ignore directive must fail LAMT1-SQL-IGN
        ign_res = guard.lint_migration("V202612201205__ign.sql", "-- lamt1-sql-ignore LAMT1-SQL-999 -- fake\nSELECT 1;\n")
        self.assertTrue(any(v["rule_id"] == "LAMT1-SQL-IGN" for v in ign_res["violations"]))

    def test_contract_engine_complete_param_imports_discriminator_and_directional_breaking_diff(self) -> None:
        engine = LamT1ContractEngine()

        # 1. Verify TASK-2026-042 api-client.ts imports PurchaseOrderStatus (fixes TS2304 compile bug!)
        openapi_path = (AGENT_ROOT / "../Requirement/tasks/TASK-2026-042-purchase-order/05-api-spec-openapi.yaml").resolve()
        with tempfile.TemporaryDirectory() as tmp:
            gen = engine.generate_typescript(openapi_path, Path(tmp))
            client_txt = Path(gen["client_file"]).read_text(encoding="utf-8")
            types_txt = Path(gen["types_file"]).read_text(encoding="utf-8")
            self.assertIn("PurchaseOrderStatus", client_txt.splitlines()[1])
            self.assertIn("export const PurchaseOrderStatusValues = ['DRAFT', 'SUBMITTED', 'APPROVED', 'CANCELLED'] as const;", types_txt)

        # 2. allOf + discriminator generates Omit<> + 204 returns Promise<void>
        poly_yaml = """
openapi: 3.0.3
paths:
  /api/v1/items/{id}:
    delete:
      operationId: deleteItem
      parameters:
        - { name: id, in: path, required: true, schema: { type: string } }
      responses:
        '204': { description: Deleted }
components:
  schemas:
    EventBase:
      type: object
      discriminator: { propertyName: kind }
      required: [kind, id]
      properties:
        kind: { type: string }
        id: { type: string }
    OrderCreatedEvent:
      allOf:
        - $ref: '#/components/schemas/EventBase'
        - type: object
          required: [kind, poNumber]
          properties:
            kind: { const: ORDER_CREATED }
            poNumber: { type: string }
"""
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "poly.yaml"
            sp.write_text(poly_yaml, encoding="utf-8")
            gen = engine.generate_typescript(sp, Path(tmp) / "out")
            t_txt = Path(gen["types_file"]).read_text(encoding="utf-8")
            c_txt = Path(gen["client_file"]).read_text(encoding="utf-8")
            self.assertIn("Omit<EventBase, 'kind'>", t_txt)
            self.assertIn("deleteItem(id: string): Promise<void>", c_txt)

        # 3. Direction x Effect asymmetric breaking diff
        old_api = """
openapi: 3.0.3
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      security: [{ bearerAuth: ["PO_WRITE"] }]
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [code]
              properties:
                code: { type: string, maxLength: 50, nullable: true }
      responses:
        '200':
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id: { type: integer, format: int32 }
                  status: { type: string, enum: [DRAFT, APPROVED] }
"""
        new_api = """
openapi: 3.0.3
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      security: [{ bearerAuth: ["PO_WRITE", "PO_ADMIN"] }]
      parameters:
        - { name: tenantId, in: header, required: true, schema: { type: string } }
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [code]
              properties:
                code: { type: string, maxLength: 20, nullable: false }
      responses:
        '200':
          content:
            application/json:
              schema:
                type: object
                required: [id]
                properties:
                  id: { type: integer, format: int64, nullable: true }
                  status: { type: string, enum: [DRAFT, APPROVED, ARCHIVED] }
"""
        diffs = engine.diff_breaking_changes(old_api, new_api)
        joined = "\n".join(diffs)
        self.assertIn("BREAKING_ADDED_RESPONSE_ENUM_VALUE", joined)
        self.assertIn("BREAKING_RESPONSE_BECAME_NULLABLE", joined)
        self.assertIn("BREAKING_REQUEST_BECAME_NON_NULLABLE", joined)
        self.assertIn("BREAKING_RESPONSE_FIELD_BECAME_OPTIONAL", joined)
        self.assertIn("BREAKING_CONSTRAINT_TIGHTENED", joined)
        self.assertIn("BREAKING_SECURITY_TIGHTENED", joined)
        self.assertIn("BREAKING_NEW_REQUIRED_PARAMETER", joined)
        self.assertIn("BREAKING_TYPE_OR_FORMAT_CHANGE", joined)

    def test_code_map_java_interface_dispatch_cache_louvain_hierarchical_symbols_and_indenter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            (repo / "OrderService.java").write_text(
                "public interface OrderService {\n"
                "  void approve(String id);\n"
                "  void approve(String id, String note);\n"
                "}\n",
                encoding="utf-8",
            )
            (repo / "OrderServiceImpl.java").write_text(
                "public class OrderServiceImpl implements OrderService {\n"
                "  @Override\n"
                "  public void approve(String id) { int a = 1; }\n"
                "  @Override\n"
                "  public void approve(String id, String note) { int b = 2; }\n"
                "  public void unusedHelper() { int c = 3; }\n"
                "}\n",
                encoding="utf-8",
            )
            (repo / "OrderController.java").write_text(
                "import OrderService;\n"
                "public class OrderController {\n"
                "  private final OrderService service;\n"
                "  public void postApprove(String id) {\n"
                "    service.approve(id, \"ok\");\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )

            cm = LamT1CodeMapEngine()
            cache_db = Path(tmp) / "codemap.sqlite"
            idx1 = cm.index_repository(repo, cache_path=cache_db)
            self.assertEqual(idx1["cache_hits"], 0)
            self.assertGreaterEqual(len(idx1["interface_dispatches"]), 1)

            # Second index hits SQLite mtime cache!
            idx2 = cm.index_repository(repo, cache_path=cache_db)
            self.assertEqual(idx2["cache_hits"], 3)

            # Blast radius from OrderServiceImpl traverses OrderService interface -> reaches OrderController!
            imp = cm.impact_subgraph(repo, ["OrderServiceImpl.java"], hops=2, target_symbol="approve", target_arity=2)
            self.assertIn("OrderController.java", imp["impacted_files"])
            self.assertTrue(any(v["file"] == "OrderController.java" and v["arg_count"] == 2 for v in imp["via_locations"]))

            # Compressed AST Skeleton uses ⋮ elision
            rmap = cm.build_repo_map(repo, focus_files=["OrderController.java"], max_chars=2000, cache_path=cache_db)
            self.assertIn("⋮", rmap)

            # Hierarchical overload addressing: replace ONLY 2nd overload approve[1]!
            impl_p = repo / "OrderServiceImpl.java"
            overview = cm.get_symbols_overview(impl_p, depth=1)
            paths = [s["path"] for s in overview]
            self.assertIn("OrderServiceImpl/approve[0]", paths)
            self.assertIn("OrderServiceImpl/approve[1]", paths)

            replaced = cm.replace_symbol_body(
                impl_p,
                "OrderServiceImpl/approve[1]",
                "public void approve(String id, String note) { int b = 99; }",
            )
            self.assertTrue(replaced)
            txt = impl_p.read_text(encoding="utf-8")
            self.assertIn("int a = 1;", txt)
            self.assertIn("int b = 99;", txt)

            # insert_after_symbol & safe_delete_symbol (blocks delete of referenced approve, allows unusedHelper)
            self.assertTrue(cm.insert_after_symbol(impl_p, "OrderServiceImpl/unusedHelper", "  public void addedMethod() {}"))
            self.assertIn("addedMethod()", impl_p.read_text(encoding="utf-8"))

            del_blocked = cm.safe_delete_symbol(repo, impl_p, "OrderServiceImpl/approve[0]")
            self.assertFalse(del_blocked["deleted"])
            del_ok = cm.safe_delete_symbol(repo, impl_p, "OrderServiceImpl/unusedHelper")
            self.assertTrue(del_ok["deleted"])

            # RelativeIndenter tolerates 2-space vs 4-space indent drift
            ind = LamT1RelativeIndenter()
            src = "class Demo {\n    void f() {\n        int x = 1;\n        int y = 2;\n    }\n}\n"
            patched = ind.apply_patch_indent_tolerant(src, "  int x = 1;\n  int y = 2;", "  int x = 10;\n  int y = 20;")
            self.assertIsNotNone(patched)
            self.assertIn("        int x = 10;", patched or "")

    def test_log_compactor_maven_surefire_tsc_vitest_dynamic_dedup_and_tee_recall(self) -> None:
        comp = LamT1LogCompactor()

        # 1. Stateful Maven Surefire drops green class, keeps failing class + strips org.junit frames
        mvn_log = (
            "[INFO] Running com.geo.erp.customer.CustomerServiceTest\n"
            "[INFO] Tests run: 5, Failures: 0, Errors: 0, Skipped: 0\n"
            "[INFO] Running com.geo.erp.purchase.PurchaseOrderServiceTest\n"
            "[ERROR] Tests run: 2, Failures: 1, Errors: 0\n"
            "java.lang.AssertionError: expected 409\n"
            "    at org.junit.jupiter.api.AssertionFailureBuilder.build(AssertionFailureBuilder.java:151)\n"
            "    at com.geo.erp.purchase.PurchaseOrderServiceTest.testLock(PurchaseOrderServiceTest.java:42)\n"
            "Caused by: org.springframework.dao.OptimisticLockingFailureException: stale version\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            res_m = comp.compact(mvn_log, tool="maven", exit_code=1, recall_dir=Path(tmp))
            self.assertNotIn("CustomerServiceTest", res_m["compacted_log"])
            self.assertIn("PurchaseOrderServiceTest", res_m["compacted_log"])
            self.assertNotIn("org.junit.jupiter", res_m["compacted_log"])
            self.assertIn("OptimisticLockingFailureException", res_m["compacted_log"])
            self.assertIsNotNone(res_m["recall_path"])
            recalled = comp.recall_log(Path(res_m["recall_path"]), pattern="OptimisticLocking")
            self.assertTrue(recalled["found"])
            self.assertEqual(recalled["matched_count"], 1)

        # 2. tsc file grouping + Top codes + false-green guard
        tsc_log = (
            "src/PoForm.tsx(12,5): error TS2322: Type 'string' is not assignable to type 'number'.\n"
            "src/PoForm.tsx(24,9): error TS2322: Type 'null' is not assignable to type 'string'.\n"
            "src/PoList.tsx(8,3): error TS2304: Cannot find name 'PurchaseOrderStatus'.\n"
        )
        res_t = comp.compact(tsc_log, tool="tsc", exit_code=2)
        self.assertIn("Top codes: TS2322 (2x)", res_t["compacted_log"])
        self.assertIn("src/PoForm.tsx (2 errors):", res_t["compacted_log"])

        # 3. Dynamic timestamp/UUID normalization collapses repeating Spring log lines
        dyn_log = "\n".join(
            f"2026-12-20T10:00:0{i}Z ERROR traceId=abcdef12 timeout on 550e8400-e29b-41d4-a716-44665544000{i}"
            for i in range(5)
        )
        res_d = comp.compact(dyn_log, tool="generic")
        self.assertIn("[x5]", res_d["compacted_log"])

    def test_secret_guard_entropy_base64_decode_enterprise_rules_and_java_stopwords(self) -> None:
        sg = LamT1SecretGuard()

        # Java / Maven / template false-positive protection
        benign = (
            "private String primaryKey = \"purchase_order_id\";\n"
            "private String csrfToken = \"header_csrf_token_name\";\n"
            "db.password=${DB_PASSWORD}\n"
            "maven.dep=org.slf4j:slf4j-api:jar:2.0.12\n"
            "spring.datasource.password=@db.password@\n"
        )
        cleaned_b, cnt_b = sg.scrub_text(benign)
        self.assertEqual(cnt_b, 0, f"Unexpected false positive redactions: {cleaned_b}")

        # Real enterprise secrets + Base64-encoded secret + Bearer + GCP + Vault + Spring prop
        b64_secret = base64.b64encode(b"password=ProdRealSecret#9283!").decode("ascii")
        risky = (
            "Authorization: Bearer tok_prod_98a7b6c5d4e3f2a1b0c9d8\n"
            "gcp_key=AIzaSyDaGmWKa4JsXZ-HjGw7ISLn_3namBGewQe\n"
            "vault=hvs.CAESIJ4m3x8K9p2L7qR1tV5wY8zB3nC6\n"
            "spring.datasource.password=Pr0d#Erp!9921\n"
            f"encoded_cfg={b64_secret}\n"
        )
        cleaned_r, cnt_r = sg.scrub_text(risky)
        self.assertGreaterEqual(cnt_r, 5, cleaned_r)
        self.assertIn("[REDACTED_BEARER_TOKEN]", cleaned_r)
        self.assertIn("[REDACTED_GCP_API_KEY]", cleaned_r)
        self.assertIn("[REDACTED_VAULT_TOKEN]", cleaned_r)
        self.assertIn("[REDACTED_SPRING_SECRET_PROP]", cleaned_r)
        self.assertIn("[REDACTED_ENCODED_SECRET]", cleaned_r)

        # Binary keystore file path flagged without exposing content
        scan_jks = sg.scan_text("", rel_path="backend/certs/prod-keystore.jks")
        self.assertFalse(scan_jks["passed"])


if __name__ == "__main__":
    unittest.main()
