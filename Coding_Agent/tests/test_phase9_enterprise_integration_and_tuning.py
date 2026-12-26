"""Phase 9 Tests: Enterprise Integration Fixes & GEO-ERP Domain Tuning (V2.1).

Verifies every P0/P1 fix & GEO-ERP customization from the review plan:
1. LamT1StaticScanner catches 100% of GEO-ERP A2.3 anti-patterns, A3.3 deprecated v3.2 APIs,
   A3.4 KI-01/KI-02 known issues, A1.2 Clean Architecture layer violations, and React/TS AST traps.
2. permission_guard.py --mode post CLI enforces scope, deps, and chunk LOC (no longer silently passes!).
3. human_edit_lock.py builds AST lock automatically from `git merge-base` and handles overloaded methods.
4. req_trace_checker.py auto-detects inline @req(...) from A5/03-requirement-id-rules.md & scans SQL `-- @req(...)`.
5. verify_runner.py CLI never returns False Green when zero checks run, and wires StaticScanner + SQLGuard + FloorGuard.
6. orchestrator.py filters chunks by `domain`, enforces Gate 2 / B1 approval gates, runs Verify BEFORE Review,
   blocks False Green on unmounted trace, and exposes full USER_GUIDE.md CLI flags.
7. worktree_manager.py & merge_queue.py default to Human-Owned Git safe `--plan-only` mode on CLI.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]
PROJ_ROOT = (AGENT_ROOT / "../Requirement").resolve()
SCRIPTS_DIR = AGENT_ROOT / ".ai" / "scripts"
for p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import human_edit_lock
import merge_queue
import permission_guard
import req_trace_checker
import verify_runner
import worktree_manager
from lamt1_agent_coding.cli import build_parser
from lamt1_agent_coding.engines import LamT1StaticScanner
from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator


def _init_git(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "develop"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev@geo.local"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "GEO Dev"], cwd=str(repo), check=True)


class TestPhase9EnterpriseIntegrationAndTuning(unittest.TestCase):
    def test_geo_erp_a1_a2_a3_static_scanner_full_coverage(self) -> None:
        scanner = LamT1StaticScanner(AGENT_ROOT / ".ai" / "rules" / "lamt1-scanner" / "a2-anti-patterns.yml")

        # Backend: AP-BE-02, AP-BE-03, AP-BE-04, A3.3, KI-01, KI-02, private @Transactional, mutable singleton, layer guard
        be_controller = (
            "package com.geo.erp.purchase.controller;\n"
            "import com.geo.erp.purchase.repository.PoRepo;\n"
            "import com.geo.erp.purchase.entity.PoEntity;\n"
            "@RestController\n"
            "public class PoController {\n"
            "  public PoEntity getOne() { return null; }\n"
            "}\n"
        )
        ctrl_ids = {v["rule_id"] for v in scanner.scan_text("backend/controller/PoController.java", be_controller)}
        self.assertIn("lamt1-be-layer-import-guard", ctrl_ids)
        self.assertIn("lamt1-be-no-entity-in-controller", ctrl_ids)

        be_service = (
            "@Entity @Data\n"
            "public class PoEntity { private double totalAmount; }\n"
            "@Service\n"
            "public class PoServiceImpl {\n"
            "  private SimpleDateFormat fmt = new SimpleDateFormat();\n"
            "  private ApplicationContext ctx;\n"
            "  @GeoAuditLog public void audited() {}\n"
            "  public void run() {\n"
            "    this.audited();\n"
            "    entity.setDeleted(true);\n"
            "    LegacyResponse.ok(null);\n"
            "  }\n"
            "  @Transactional private void hiddenTx() {}\n"
            "  @Query(value = \"SELECT id FROM purchase_orders\", nativeQuery = true)\n"
            "  void rawList() {}\n"
            "}\n"
        )
        svc_ids = {v["rule_id"] for v in scanner.scan_text("backend/service/PoServiceImpl.java", be_service)}
        for rid in (
            "lamt1-be-no-lombok-data-on-entity",
            "lamt1-be-no-float-money",
            "lamt1-be-no-deprecated-common-v32",
            "lamt1-be-no-audit-self-invocation",
            "lamt1-be-native-query-soft-delete",
            "lamt1-be-no-private-transactional",
            "lamt1-be-no-mutable-singleton-field",
        ):
            self.assertIn(rid, svc_ids, f"Missing {rid}; got {sorted(svc_ids)}")

        # Frontend: AP-FE-01 raw fetch, AP-FE-02 hardcoded JSX, JSX .length &&, await in Promise.all, nested links, console outside catch
        fe_bad = (
            "export const PoView = ({ items }: { items: string[] }) => {\n"
            "  const load = async () => {\n"
            "    fetch('/api/v1/po');\n"
            "    await Promise.all([await getA(), getB()]);\n"
            "    try { getA(); } catch (e) { console.error(e); }\n"
            "    console.error('outside catch');\n"
            "  };\n"
            "  return <div>{items.length && <a href='/1'><a href='/2'>Thêm dòng hàng</a></a>}</div>;\n"
            "};\n"
        )
        fe_vs = scanner.scan_text("frontend/src/features/po/PoView.tsx", fe_bad)
        fe_ids = {v["rule_id"] for v in fe_vs}
        for rid in (
            "lamt1-fe-no-raw-fetch",
            "lamt1-fe-no-hardcoded-jsx-text",
            "lamt1-fe-no-jsx-numeric-short-circuit",
            "lamt1-fe-no-await-in-promise-all",
            "lamt1-fe-no-nested-links",
            "lamt1-fe-no-console-log",
        ):
            self.assertIn(rid, fe_ids, f"Missing {rid}; got {sorted(fe_ids)}")
        # console.error INSIDE catch (line 5) must NOT be flagged, only line 6!
        console_lines = [v["line"] for v in fe_vs if v["rule_id"] == "lamt1-fe-no-console-log"]
        self.assertEqual(console_lines, [6])

    def test_permission_guard_post_cli_enforces_rules_and_rejects_violations(self) -> None:
        plan = PROJ_ROOT / "tasks" / "TASK-2026-042-purchase-order" / "04-gate2-implementation-plan.json"
        deps = PROJ_ROOT / "docs" / "A1-architecture" / "04-allowed-dependencies.json"

        # Forbidden path -> MUST exit 1!
        rc_bad = permission_guard.main([
            "--mode", "post",
            "--plan", str(plan),
            "--changed-files", "backend/geo-common/AuditHelper.java",
        ])
        self.assertEqual(rc_bad, 1)

        # Forbidden dependency -> MUST exit 1!
        rc_dep = permission_guard.main([
            "--mode", "post",
            "--plan", str(plan),
            "--deps-file", str(deps),
            "--added-fe-deps", "lodash",
        ])
        self.assertEqual(rc_dep, 1)

        # Empty post invocation -> MUST exit 1 (never fail-open!)
        self.assertEqual(permission_guard.main(["--mode", "post"]), 1)

        # Valid allowed file + clean LOC -> exit 0!
        rc_ok = permission_guard.main([
            "--mode", "post",
            "--plan", str(plan),
            "--changed-files", "backend/geo-erp-app/src/main/java/com/geo/erp/purchase/controller/PurchaseOrderController.java",
            "--changed-loc", "120",
        ])
        self.assertEqual(rc_ok, 0)

    def test_human_edit_lock_from_git_merge_base_and_overloaded_methods(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_git(repo)
            svc = repo / "PurchaseOrderServiceImpl.java"
            svc.write_text(
                "public class PurchaseOrderServiceImpl {\n"
                "  public void approve(String id) { repo.save(id); }\n"
                "  public void approve(String id, String note) { repo.save(id); }\n"
                "}\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-m", "base"], cwd=str(repo), check=True, capture_output=True)

            # Dev creates feature branch and hand-edits ONLY the 2nd overload
            subprocess.run(["git", "checkout", "-b", "feature/po"], cwd=str(repo), check=True, capture_output=True)
            svc.write_text(
                "public class PurchaseOrderServiceImpl {\n"
                "  public void approve(String id) { repo.save(id); }\n"
                "  public void approve(String id, String note) { lockRow(id); repo.save(id); }\n"
                "}\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-m", "human edit"], cwd=str(repo), check=True, capture_output=True)

            lock = human_edit_lock.build_lock_from_git_merge_base(repo, base_branch="develop")
            locked_syms = [e["symbol"] for e in lock["locked_symbols"]]
            self.assertEqual(locked_syms, ["PurchaseOrderServiceImpl/approve[1]"])

            # AI editing overload [0] passes; AI altering overload [1] is rejected!
            ok_edit = svc.read_text(encoding="utf-8").replace("public void approve(String id) { repo.save(id); }", "public void approve(String id) { validate(id); repo.save(id); }")
            self.assertEqual(human_edit_lock.verify_lock(lock, {"PurchaseOrderServiceImpl.java": ok_edit}), [])
            bad_edit = svc.read_text(encoding="utf-8").replace("lockRow(id);", "")
            self.assertEqual(len(human_edit_lock.verify_lock(lock, {"PurchaseOrderServiceImpl.java": bad_edit})), 1)

    def test_req_trace_auto_inline_policy_and_sql_scanning(self) -> None:
        rules_doc = PROJ_ROOT / "docs" / "A5-design-guide" / "03-requirement-id-rules.md"
        self.assertTrue(req_trace_checker.detect_inline_policy(rules_doc))

        ok, rows, errs = req_trace_checker.check_traceability(
            required_ids=["REQ-PO-001", "REQ-PO-002"],
            code_files={
                "V202612201000__po.sql": "-- @req(REQ-PO-001)\nCREATE TABLE po (id UUID PRIMARY KEY);\n",
                "PoService.java": "// @req(REQ-PO-002)\npublic class PoService { public void search() {} }\n",
            },
            test_files={"PoIT.java": "// [REQ-PO-001]\n// [REQ-PO-002]\n"},
            require_inline_comment=True,
        )
        self.assertTrue(ok, errs)
        self.assertEqual(len(rows), 2)

    def test_verify_runner_never_false_green_and_orchestrator_domain_and_flags(self) -> None:
        # 1. verify_runner CLI with zero inputs -> exit 1 (NO_CHECKS_EXECUTED)
        self.assertEqual(verify_runner.main(["--mode", "inner"]), 1)

        # 2. Orchestrator in prompt-pack mode: unmounted verify & verify-trace must NEVER return False Green!
        orch_a = CodingAgentOrchestrator(agent_root=AGENT_ROOT, mode="prompt-pack")
        v_empty = orch_a.cmd_verify("TASK-2026-042", mode="inner")
        self.assertFalse(v_empty["passed"])
        self.assertEqual(v_empty["status"], "NO_CHECKS_EXECUTED")

        tr_empty = orch_a.cmd_verify_trace("TASK-2026-042")
        self.assertFalse(tr_empty["passed"])
        self.assertEqual(tr_empty["status"], "NOT_VERIFIED")

        # 3. Domain-based chunk loading works even when chunk_id has NO 'be'/'fe' substring!
        fake_manifest = {"task_dir": str(PROJ_ROOT / "tasks" / "TASK-2026-042-purchase-order")}
        be_chunks = orch_a._load_plan_chunks(fake_manifest, target="be")
        self.assertEqual([c["chunk_id"] for c in be_chunks], ["chunk-2-be-core"])
        fe_chunks = orch_a._load_plan_chunks(fake_manifest, target="fe")
        self.assertEqual([c["chunk_id"] for c in fe_chunks], ["chunk-3-fe"])

        # 4. Unapproved Gate 2 plan pauses at AWAITING_PLAN_APPROVAL
        with tempfile.TemporaryDirectory() as tmp:
            t_root = Path(tmp) / "proj"
            t_dir = t_root / "tasks" / "TASK-NEW"
            t_dir.mkdir(parents=True)
            (t_dir / "00-task-meta.json").write_text(json.dumps({"task_id": "TASK-NEW", "risk_level": "High", "requirement_ids": ["REQ-X-001"]}), encoding="utf-8")
            (t_dir / "03-gate1-qa-resolved.md").write_text("# Resolved\n", encoding="utf-8")
            (t_dir / "04-gate2-implementation-plan.json").write_text(
                json.dumps({"task_id": "TASK-NEW", "chunks": [{"chunk_id": "c1", "domain": "backend", "allowed_files": ["A.java"]}]}),
                encoding="utf-8",
            )
            orch_tmp = CodingAgentOrchestrator(agent_root=AGENT_ROOT, project_root=t_root, mode="mock")
            plan_wait = orch_tmp.cmd_plan("TASK-NEW", approve=False)
            self.assertEqual(plan_wait["status"], "AWAITING_PLAN_APPROVAL")
            plan_ok = orch_tmp.cmd_plan("TASK-NEW", approve=True)
            self.assertEqual(plan_ok["status"], "PLAN_READY")

        # 5. CLI parser accepts all USER_GUIDE.md flags
        parser = build_parser()
        ns1 = parser.parse_args(["--mode", "mock", "--repo-root", ".", "dev-full", "--task", "TASK-2026-042", "--scope", "be", "--approve"])
        self.assertEqual(ns1.scope, "be")
        self.assertTrue(ns1.approve)
        ns2 = parser.parse_args(["--mode", "mock", "gen-scenario", "--task", "TASK-2026-042", "--mode", "ingest"])
        self.assertEqual(ns2.b1_mode, "ingest")
        ns3 = parser.parse_args(["--mode", "mock", "verify", "--task", "TASK-2026-042", "--mode", "pre-mr", "--scope", "fe"])
        self.assertEqual(ns3.verify_mode, "pre-mr")
        self.assertEqual(ns3.scope, "fe")

    def test_worktree_and_merge_queue_default_to_human_owned_plan_only_on_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_git(repo)
            (repo / "README.md").write_text("hi\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo), check=True, capture_output=True)

            # CLI without --i-am-human-operator MUST NOT create worktrees or branches!
            rc_wt = worktree_manager.main(["--repo", str(repo), "--action", "spawn", "--task", "TASK-X"])
            self.assertEqual(rc_wt, 0)
            self.assertEqual(len(worktree_manager.list_worktrees(repo)), 1)

            rc_mq = merge_queue.main([
                "--repo", str(repo), "--target-branch", "feature/x", "--branches", "ai/TASK-X/be", "--task", "TASK-X"
            ])
            self.assertEqual(rc_mq, 0)

    def test_schema_graph_bridges_jpa_entities_and_postgres_fk_dependents(self) -> None:
        from lamt1_agent_coding.engines import LamT1SchemaGraph

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            java_dir = t / "java"
            java_dir.mkdir()
            (java_dir / "CustomerEntity.java").write_text(
                '@Entity\n@Table(name = "customers")\npublic class CustomerEntity {}\n',
                encoding="utf-8",
            )
            (java_dir / "PurchaseOrderEntity.java").write_text(
                '@Entity\n@Table(name = "purchase_orders")\npublic class PurchaseOrderEntity {}\n',
                encoding="utf-8",
            )
            ddl = t / "schema.sql"
            ddl.write_text(
                "CREATE TABLE customers (id UUID PRIMARY KEY);\n"
                "CREATE TABLE purchase_orders (id UUID PRIMARY KEY, supplier_id UUID REFERENCES customers(id));\n",
                encoding="utf-8",
            )
            sg = LamT1SchemaGraph()
            graph = sg.build_graph(java_root=java_dir, sql_paths=[ddl])
            impact = sg.impacted_entities_for_table(graph, "customers", hops=1)
            self.assertIn("purchase_orders", impact["impacted_tables"])
            self.assertTrue(any("PurchaseOrderEntity" in e for e in impact["impacted_entities"]))

    def test_orchestrator_review_loop_doubt_theater_openapi_breaking_and_delta_spec(self) -> None:
        orch = CodingAgentOrchestrator(agent_root=AGENT_ROOT, mode="mock")

        # 1. Review -> Patch -> Verify -> Approve closed loop
        rev_calls = []

        def _rev_recover(cycle: int) -> dict:
            rev_calls.append(cycle)
            return {
                "command": "review",
                "verdict": "REQUEST_CHANGES" if cycle == 0 else "APPROVE",
                "actionable_count": 1 if cycle == 0 else 0,
            }

        res_ok = orch.cmd_dev_full("TASK-2026-042", review_fn=_rev_recover)
        self.assertEqual(res_ok["status"], "DEV_FULL_COMPLETED")
        self.assertEqual(res_ok["review_cycles"], 1)
        self.assertEqual(rev_calls, [0, 1])

        # 2. Doubt-Theater Breaker: 2 consecutive REQUEST_CHANGES with 0 actionable fixes -> ESCALATED_DOUBT_THEATER
        res_dt = orch.cmd_dev_full(
            "TASK-2026-042",
            review_fn=lambda c: {"command": "review", "verdict": "REQUEST_CHANGES", "actionable_count": 0},
        )
        self.assertEqual(res_dt["status"], "ESCALATED_DOUBT_THEATER")

        # 3. gen-db detects breaking OpenAPI change against a baseline YAML
        with tempfile.TemporaryDirectory() as tmp:
            base_oa = Path(tmp) / "base.yaml"
            real_oa = (PROJ_ROOT / "tasks" / "TASK-2026-042-purchase-order" / "05-api-spec-openapi.yaml").read_text(encoding="utf-8")
            base_oa.write_text(
                real_oa.replace(
                    "paths:\n",
                    "paths:\n  /api/v1/legacy-endpoint:\n    get:\n      operationId: legacyGet\n      responses:\n        '200': { description: OK }\n",
                    1,
                ),
                encoding="utf-8",
            )
            db_brk = orch.cmd_gen_db("TASK-2026-042", base_openapi=base_oa)
            self.assertEqual(db_brk["status"], "BREAKING_CONTRACT_DETECTED")
            self.assertGreaterEqual(len(db_brk["breaking_changes"]), 1)

        # 4. verify_runner loads repo build commands from .ai/repos.json and A2.4 rules catch internal import & new Date()
        be_cmds = verify_runner.load_repo_build_commands(AGENT_ROOT, mode="pre-mr", scope="be")
        self.assertEqual(len(be_cmds), 3)  # be_inner, be_unit, be_it
        scanner = LamT1StaticScanner(AGENT_ROOT / ".ai" / "rules" / "lamt1-scanner" / "a2-anti-patterns.yml")
        v_a24 = scanner.scan_text("Svc.java", "import com.geo.common.internal.SecretUtil;\nclass Svc { Object d = new Date(); }\n")
        ids_a24 = {v["rule_id"] for v in v_a24}
        self.assertIn("lamt1-be-no-internal-common-import", ids_a24)
        self.assertIn("lamt1-be-no-java-util-date", ids_a24)

    def test_expanded_zero_brand_leak_includes_all_reference_repos(self) -> None:
        import re

        extra_forbidden = [re.compile(r"\b" + re.escape(a + b), re.I) for a, b in [("open", "spec"), ("git", "leaks")]]
        hits = []
        for f in sorted(AGENT_ROOT.rglob("*")):
            if not f.is_file() or any(part in ("__pycache__", ".git", "workspace") for part in f.parts):
                continue
            if f.suffix.lower() not in (".py", ".md", ".json", ".yml", ".yaml", ".toml", ".txt"):
                continue
            txt = f.read_text(encoding="utf-8", errors="ignore")
            for pat in extra_forbidden:
                if pat.search(txt):
                    hits.append(f"{f.relative_to(AGENT_ROOT).as_posix()} matched {pat.pattern}")
        self.assertEqual(hits, [], f"Extra brand leak found: {hits}")

    def test_skills_depth_tier3_references_and_ondemand_loading(self) -> None:
        import context_compiler
        import doc_linter

        skills_dir = AGENT_ROOT / ".ai" / "skills"
        skill_mds = sorted(skills_dir.glob("*/SKILL.md"))
        self.assertEqual(len(skill_mds), 12)
        for sf in skill_mds:
            line_cnt = len(sf.read_text(encoding="utf-8").splitlines())
            self.assertGreaterEqual(line_cnt, 130, f"{sf.parent.name}/SKILL.md too thin ({line_cnt} lines)")
            self.assertLessEqual(line_cnt, 350, f"{sf.parent.name}/SKILL.md exceeds 350 lines ({line_cnt} lines)")

        ref_files = sorted(skills_dir.glob("*/references/*.md"))
        self.assertEqual(len(ref_files), 16, f"Expected 16 Tier-3 references, got {[str(r) for r in ref_files]}")
        for rf in ref_files:
            rcnt = len(rf.read_text(encoding="utf-8").splitlines())
            self.assertGreaterEqual(rcnt, 35, f"{rf} too short ({rcnt} lines)")

        lint_errs = doc_linter.lint_registry(AGENT_ROOT / ".ai" / "registry.json", check_skills=True, check_scripts=True)
        self.assertEqual(lint_errs, [], f"doc_linter failed: {lint_errs}")

        # Verify on-demand loading: default packet omits reference bodies; --ref loads ONLY requested file
        default_pkt = context_compiler.compile_jit_packet(AGENT_ROOT, "backend-generator", "TASK-2026-042", chunk_id="chunk-2-be-core")
        self.assertEqual(default_pkt["loaded_references"], [])
        self.assertIn("spring-boot-patterns.md", default_pkt["available_references"])
        default_txt = Path(default_pkt["packet_path"]).read_text(encoding="utf-8")
        self.assertNotIn("## Tier-3 On-Demand Reference:", default_txt)

        loaded_pkt = context_compiler.compile_jit_packet(
            AGENT_ROOT,
            "backend-generator",
            "TASK-2026-042",
            chunk_id="chunk-2-be-core",
            include_references=["spring-boot-patterns.md"],
        )
        self.assertEqual(loaded_pkt["loaded_references"], ["spring-boot-patterns.md"])
        loaded_txt = Path(loaded_pkt["packet_path"]).read_text(encoding="utf-8")
        self.assertIn("## Tier-3 On-Demand Reference: `spring-boot-patterns.md`", loaded_txt)
        self.assertGreater(loaded_pkt["char_count"], default_pkt["char_count"])

    def test_skills_and_references_are_project_agnostic(self) -> None:
        import re

        forbidden_project_tokens = [
            "GEO-ERP",
            "GeoErrorCode",
            "GeoBusinessException",
            "GeoSecurityContext",
            "@GeoAuditLog",
            "geo-common",
            "geo-erp",
            "@geo-erp",
            "com.geo.",
            "BaseAuditableEntity",
            "KI-01",
            "KI-02",
            "v3.4.2",
            "v3.2",
            "purchase_orders",
            "PurchaseOrder",
            "PO_APPROVE",
            "PO_READ",
            "PO_WRITE",
            "REQ-PO-",
            "TASK-2026-042",
            "PO-202612",
            "PO-YYYYMM",
            "GEO-400",
            "GEO-403",
            "GEO-409",
        ]
        skills_dir = AGENT_ROOT / ".ai" / "skills"
        md_files = sorted(skills_dir.glob("*/SKILL.md")) + sorted(skills_dir.glob("*/references/*.md"))
        self.assertEqual(len(md_files), 28)
        hits = []
        for f in md_files:
            txt = f.read_text(encoding="utf-8")
            for tok in forbidden_project_tokens:
                if re.search(re.escape(tok), txt, re.IGNORECASE):
                    hits.append(f"{f.relative_to(skills_dir).as_posix()} matched '{tok}'")
            if f.name == "SKILL.md":
                self.assertIn(
                    "Nguồn sự thật động (Project-Agnostic):",
                    txt,
                    f"{f.parent.name}/SKILL.md missing dynamic source-of-truth rule",
                )
        self.assertEqual(hits, [], f"Project-specific hardcoding leaked into skills: {hits}")

    def test_all_skills_conform_to_canonical_format_standard(self) -> None:
        import json
        import shutil
        import tempfile
        import doc_linter

        skills_dir = AGENT_ROOT / ".ai" / "skills"
        for sf in sorted(skills_dir.glob("*/SKILL.md")):
            txt = sf.read_text(encoding="utf-8")
            for key in doc_linter.REQUIRED_FRONTMATTER_KEYS:
                self.assertIn(key, txt, f"{sf.parent.name}/SKILL.md missing frontmatter key '{key}'")
            last_pos = -1
            for sec in doc_linter.REQUIRED_SKILL_SECTIONS:
                pos = txt.find(sec)
                self.assertNotEqual(pos, -1, f"{sf.parent.name}/SKILL.md missing section '{sec}'")
                self.assertGreater(pos, last_pos, f"{sf.parent.name}/SKILL.md section out of order: '{sec}'")
                last_pos = pos
            sec4 = txt.split("## 4. Core Playbook & Technical Standards", 1)[1].split(
                "## 5. Do vs Don't Guardrails", 1
            )[0]
            self.assertTrue(
                "[RULE-" in sec4 or "[GATE-" in sec4,
                f"{sf.parent.name}/SKILL.md Section 4 missing [RULE-XX]/[GATE-XX] tags",
            )
            sec8 = txt.split("## 8. Companion References & Change Log", 1)[1]
            self.assertIn("### Change Log", sec8, f"{sf.parent.name}/SKILL.md missing Change Log in Section 8")
            self.assertIn("`2.0.0`", sec8, f"{sf.parent.name}/SKILL.md missing 2.0.0 Change Log entry")

        self.assertEqual(
            doc_linter.lint_registry(AGENT_ROOT / ".ai" / "registry.json", check_skills=True, check_scripts=True),
            [],
        )

        # Negative test: doc_linter catches a skill missing a canonical section
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            tmp_ai = tmp_root / ".ai"
            shutil.copytree(AGENT_ROOT / ".ai" / "skills", tmp_ai / "skills")
            bad_skill = tmp_ai / "skills" / "gate1-qa-analyzer" / "SKILL.md"
            bad_skill.write_text(
                bad_skill.read_text(encoding="utf-8").replace("## 7. Anti-Rationalization (Red Flags)", "## 7. Custom"),
                encoding="utf-8",
            )
            reg_data = json.loads((AGENT_ROOT / ".ai" / "registry.json").read_text(encoding="utf-8"))
            reg_data["project_root_rel"] = str((AGENT_ROOT / reg_data["project_root_rel"]).resolve())
            tmp_reg = tmp_ai / "registry.json"
            tmp_reg.write_text(json.dumps(reg_data), encoding="utf-8")
            errs = doc_linter.lint_registry(tmp_reg, check_skills=True, check_scripts=False)
            self.assertTrue(
                any("missing canonical section '## 7. Anti-Rationalization (Red Flags)'" in e for e in errs),
                f"Expected doc_linter to catch missing section, got: {errs}",
            )


if __name__ == "__main__":
    unittest.main()
