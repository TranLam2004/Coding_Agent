import shutil
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parent.parent
PROJ_ROOT = (AGENT_ROOT / "../Requirement").resolve()
sys.path.insert(0, str(AGENT_ROOT / ".ai" / "scripts"))

import common_stub_extractor
import context_compiler
import manifest_builder
import schema_indexer


class TestPhase1Context(unittest.TestCase):
    def test_manifest_builder_and_drift_detector(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_proj = Path(tmp) / "Requirement"
            shutil.copytree(PROJ_ROOT, tmp_proj)
            out_m = Path(tmp) / "manifest.json"
            m = manifest_builder.build_manifest(AGENT_ROOT, "TASK-2026-042", project_root=tmp_proj, output_path=out_m)
            self.assertEqual(m["risk_level"], "High")
            self.assertTrue(m["has_db_changes"])
            self.assertTrue(m["b1_test_scenario_provided"])
            self.assertEqual(manifest_builder.detect_drift(out_m, tmp_proj), [])

            # Simulate mid-task Design spec edit -> Drift Detector must catch it
            design = tmp_proj / "tasks" / "TASK-2026-042-purchase-order" / "01-design-spec.md"
            design.write_text(design.read_text(encoding="utf-8") + "\n<!-- changed -->", encoding="utf-8")
            drifts = manifest_builder.detect_drift(out_m, tmp_proj)
            self.assertEqual(len(drifts), 1)
            self.assertIn("DRIFT: Design spec changed", drifts[0])

    def test_zero_context_bleed_be_vs_fe_vs_db(self):
        be = context_compiler.compile_jit_packet(AGENT_ROOT, "backend-generator", "TASK-2026-042")
        fe = context_compiler.compile_jit_packet(AGENT_ROOT, "frontend-generator", "TASK-2026-042")
        db = context_compiler.compile_jit_packet(AGENT_ROOT, "db-migration-generator", "TASK-2026-042")

        # BE must NOT receive FE docs
        self.assertNotIn("docs/A2-guidelines/02-coding-guideline-fe.md", be["included_files"])
        self.assertNotIn("docs/A3-common-framework/05-fe-shared-components.md", be["included_files"])
        self.assertIn("docs/A3-common-framework/01-common-public-api.md", be["included_files"])

        # FE must NOT receive DB or Java Common docs
        self.assertNotIn("docs/A4-database/01-current-schema.sql", fe["included_files"])
        self.assertNotIn("docs/A3-common-framework/01-common-public-api.md", fe["included_files"])
        self.assertIn("docs/A3-common-framework/05-fe-shared-components.md", fe["included_files"])

        # DB must ONLY receive A4 + DB changes, NOT FE UI
        self.assertNotIn("docs/A2-guidelines/02-coding-guideline-fe.md", db["included_files"])
        self.assertIn("docs/A4-database/03-migration-rules.md", db["included_files"])

    def test_secret_scrubber_redacts_credentials(self):
        sample = (
            "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1c2VyMSJ9.signature12345\n"
            "api_key = sk_live_9876543210abcdef\n"
            "password=SuperSecret99!\n"
            "jdbc:postgresql://prod-db:5432/geo_erp?user=admin\n"
        )
        cleaned, count = context_compiler.scrub_secrets(sample)
        self.assertGreaterEqual(count, 4)
        self.assertNotIn("sk_live_9876543210abcdef", cleaned)
        self.assertNotIn("SuperSecret99!", cleaned)
        self.assertIn("[REDACTED_JWT]", cleaned)
        self.assertIn("[REDACTED_CONN_STR]", cleaned)

    def test_schema_indexer_slices_tables(self):
        sql = PROJ_ROOT / "docs" / "A4-database" / "01-current-schema.sql"
        idx = schema_indexer.index_schema_sql(sql)
        self.assertIn("customers", idx)
        self.assertIn("products", idx)
        sliced = schema_indexer.slice_tables_for_text(idx, "Alter table products add category")
        self.assertIn("CREATE TABLE products", sliced)
        self.assertNotIn("CREATE TABLE warehouses", sliced)

    def test_hybrid_common_stubs_be_and_fe(self):
        be_stub = common_stub_extractor.extract_be_stub(PROJ_ROOT)
        fe_stub = common_stub_extractor.extract_fe_stub(PROJ_ROOT)
        self.assertIn("BaseAuditableEntity", be_stub)
        self.assertIn("LegacyResponse", be_stub)  # Deprecated guard present
        self.assertIn("DataTable", fe_stub)
        self.assertIn("httpClient", fe_stub)


if __name__ == "__main__":
    unittest.main()
