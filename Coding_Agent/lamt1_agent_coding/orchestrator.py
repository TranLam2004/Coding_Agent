"""LamT1_Agent_Coding V2.1 Orchestrator (Phase 0 -> Phase 5, 16 Commands, Human-Owned Git).

Implements:
- Risk-First Router (Low fast-track vs Medium/High full B1 + Gates) + Manifest Drift Guard
- Resumable State Machine (state.json: PAUSED_FOR_CONFIRMATION | AWAITING_PLAN_APPROVAL | AWAITING_B1_APPROVAL | RESUMED | COMPLETED | ESCALATED)
- 2-Wave Contract-First DAG:
  Wave 1: DB Migration (only if has_db_changes, validated by 27-rule LamT1SqlGuardEngine) + OpenAPI 0-Token Codegen + B1/Fixtures
  Wave 2: BE || FE Iterative Chunk Loop (<=300 LOC/chunk, filtered by `domain`) with repo_root CodeMap & StackManifest
  Wave 3: Post-Merge Verify Inner (Auto-Retry <= 3..5 rounds) -> Independent Adversarial Two-Stage Review -> QA Integration -> Pre-MR Gate -> Real Output Packager
- Fast-Path /patch (skips Gate 1 & Gate 2, auto-locks human edits from `git merge-base` via AST Symbol-Hash Lock)
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

from lamt1_agent_coding.engines.token_monitor import LamT1TokenMonitor
from lamt1_agent_coding.llm_adapter import LLMAdapter


def _ensure_scripts_on_path(agent_root: Path) -> None:
    scripts_dir = str((agent_root / ".ai" / "scripts").resolve())
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)


_DOMAIN_ALIASES = {
    "be": {"backend", "be", "fullstack-low-risk"},
    "fe": {"frontend", "fe", "fullstack-low-risk"},
    "db": {"database", "db"},
    "test": {"testing", "test", "qa"},
}


class CodingAgentOrchestrator:
    def __init__(
        self,
        agent_root: Path,
        project_root: Optional[Path] = None,
        repo_root: Optional[Path] = None,
        mode: str = "prompt-pack",
    ) -> None:
        self.agent_root = Path(agent_root).resolve()
        _ensure_scripts_on_path(self.agent_root)
        self.registry = json.loads((self.agent_root / ".ai" / "registry.json").read_text(encoding="utf-8"))
        self.project_root = (
            Path(project_root).resolve()
            if project_root
            else (self.agent_root / self.registry["project_root_rel"]).resolve()
        )
        self.repo_root = Path(repo_root).resolve() if repo_root else None
        self.adapter = LLMAdapter(mode=mode)
        self.token_monitor = LamT1TokenMonitor(self.agent_root, project_root=self.project_root)

    def _workspace_dir(self, task_id: str) -> Path:
        ws = self.agent_root / ".ai" / "workspace" / task_id
        ws.mkdir(parents=True, exist_ok=True)
        return ws

    def _preflight(self, task_id: str, fail_on_drift: bool = False) -> Dict:
        from manifest_builder import build_manifest, detect_drift
        from output_packager import save_state

        ws = self._workspace_dir(task_id)
        manifest_path = ws / "manifest.json"
        drifts = detect_drift(manifest_path, self.project_root) if manifest_path.exists() else []
        if fail_on_drift and drifts:
            save_state(ws, task_id, "PAUSED_FOR_CONFIRMATION", "preflight-drift", open_questions=drifts)
            return {"manifest": json.loads(manifest_path.read_text(encoding="utf-8")), "drifts": drifts, "drift_blocked": True}
        manifest = build_manifest(self.agent_root, task_id, project_root=self.project_root)
        return {"manifest": manifest, "drifts": drifts, "drift_blocked": False}

    def _run_skill(
        self,
        skill_id: str,
        task_id: str,
        chunk_id: Optional[str] = None,
        include_optional: bool = False,
        extra_meta: Optional[Dict] = None,
    ) -> Dict:
        from context_compiler import compile_jit_packet

        t0 = time.monotonic()
        pkt = compile_jit_packet(
            agent_root=self.agent_root,
            skill_id=skill_id,
            task_id=task_id,
            include_optional=include_optional,
            chunk_id=chunk_id,
            project_root=self.project_root,
            repo_root=self.repo_root,
            record_telemetry=False,
        )
        skill_cfg = self.registry["skills"][skill_id]
        skill_md = self.agent_root / skill_cfg["skill_file"]
        extra_ctx = {"chunk_id": chunk_id, "wireframes": pkt.get("wireframe_attachments", [])}
        if extra_meta:
            extra_ctx.update(extra_meta)
        llm_res = self.adapter.invoke(
            skill_id=skill_id,
            skill_md_path=skill_md,
            packet_path=Path(pkt["packet_path"]),
            workspace_dir=self._workspace_dir(task_id),
            model_tier=skill_cfg.get("model_tier", "pro"),
            extra_context=extra_ctx,
        )
        duration_ms = int((time.monotonic() - t0) * 1000)
        try:
            usage = llm_res.get("usage") or {}
            self.token_monitor.record_event(
                task_id=task_id,
                skill_id=skill_id,
                mode=str(llm_res.get("mode", self.adapter.mode)),
                provider=str(llm_res.get("provider", "")),
                model_tier=skill_cfg.get("model_tier", "pro"),
                model_name=str(llm_res.get("model_name", "")),
                chunk_id=chunk_id,
                skill_chars=int(llm_res.get("skill_chars", 0)),
                packet_chars=int(llm_res.get("packet_chars", pkt.get("char_count", 0))),
                input_tokens=usage.get("prompt_tokens"),
                output_tokens=int(usage.get("completion_tokens", 0)),
                measurement=str(usage.get("measurement", "estimated")),
                duration_ms=duration_ms,
                status=str(llm_res.get("status", "OK")),
                source="orchestrator",
            )
        except Exception:
            pass
        return {"packet": pkt, "llm": llm_res}

    def _load_plan(self, manifest: Dict) -> Optional[Dict]:
        plan_path = Path(manifest["task_dir"]) / "04-gate2-implementation-plan.json"
        if not plan_path.exists():
            return None
        return json.loads(plan_path.read_text(encoding="utf-8"))

    def _load_plan_chunks(self, manifest: Dict, target: Optional[str] = None) -> List[Dict]:
        """Load Gate 2 chunks filtered cleanly by `domain` (falling back to layer/target/chunk_id)."""
        plan = self._load_plan(manifest)
        if not plan:
            return [{"chunk_id": f"{target or 'main'}-chunk-1", "domain": target or "backend"}]
        chunks = plan.get("chunks", [])
        if not target:
            return chunks

        t_low = target.lower()
        aliases = _DOMAIN_ALIASES.get(t_low, {t_low})

        # 1. Exact `domain` field match (canonical schema in 04-gate2-implementation-plan.json)
        by_domain = [c for c in chunks if str(c.get("domain", "")).lower() in aliases]
        if by_domain:
            return by_domain

        # 2. Fallback to legacy layer/target/owner or chunk_id substring
        fallback = [
            c for c in chunks
            if str(c.get("layer", c.get("target", c.get("owner", "")))).lower().startswith(t_low)
            or t_low in str(c.get("chunk_id", c.get("id", ""))).lower()
        ]
        return fallback or [{"chunk_id": f"{t_low}-chunk-1", "domain": t_low}]

    # ---------------- DEV COMMANDS (7) ----------------

    def cmd_qa(
        self,
        task_id: str,
        simulate_open_questions: bool = False,
        strict: bool = False,
        base_spec: Optional[Path] = None,
    ) -> Dict:
        from lamt1_agent_coding.engines.spec_engine import LamT1SpecEngine
        from output_packager import save_state

        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        ws = self._workspace_dir(task_id)
        res = self._run_skill("gate1-qa-analyzer", task_id, extra_meta={"strict": strict})

        task_dir = Path(manifest["task_dir"])
        # Auto-validate structured Delta-Spec when ADDED/MODIFIED/REMOVED/RENAMED headers are present
        delta_validation: Optional[Dict] = None
        design_path = task_dir / "01-design-spec.md"
        if design_path.exists():
            d_txt = design_path.read_text(encoding="utf-8", errors="ignore")
            if any(h in d_txt for h in ("## ADDED Requirements", "## MODIFIED Requirements", "## REMOVED Requirements", "## RENAMED Requirements")):
                base_txt = Path(base_spec).read_text(encoding="utf-8") if base_spec and Path(base_spec).exists() else None
                delta_validation = LamT1SpecEngine().validate_delta_spec(d_txt, base_spec_md=base_txt)
                if not delta_validation["passed"]:
                    q_list = [i["message"] for i in delta_validation["issues"]]
                    state = save_state(ws, task_id, "PAUSED_FOR_CONFIRMATION", "gate1-qa-delta", open_questions=q_list)
                    return {
                        "command": "qa",
                        "task_id": task_id,
                        "risk_level": manifest["risk_level"],
                        "status": "PAUSED_FOR_CONFIRMATION",
                        "delta_validation": delta_validation,
                        "drifts": pf["drifts"],
                        "state": state,
                        **res,
                    }

        qa_resolved = (task_dir / "03-gate1-qa-resolved.md").exists()
        if simulate_open_questions or (not qa_resolved and (manifest["risk_level"] != "Low" or strict)):
            questions = [
                f"Cần BA/Tech Lead xác nhận các điểm mở trong {task_id} trước khi chạy /plan."
            ]
            state = save_state(
                ws, task_id, "PAUSED_FOR_CONFIRMATION", "gate1-qa", open_questions=questions
            )
            return {
                "command": "qa",
                "task_id": task_id,
                "risk_level": manifest["risk_level"],
                "status": "PAUSED_FOR_CONFIRMATION",
                "delta_validation": delta_validation,
                "drifts": pf["drifts"],
                "state": state,
                **res,
            }

        state = save_state(ws, task_id, "RUNNING", "gate1-qa", completed_phases=["gate1-qa"])
        return {
            "command": "qa",
            "task_id": task_id,
            "risk_level": manifest["risk_level"],
            "status": "GATE1_READY",
            "delta_validation": delta_validation,
            "drifts": pf["drifts"],
            "state": state,
            **res,
        }

    def cmd_plan(self, task_id: str, max_loc: int = 300, approve: bool = False) -> Dict:
        from output_packager import save_state

        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        ws = self._workspace_dir(task_id)
        res = self._run_skill("gate2-planner", task_id, extra_meta={"max_loc": max_loc})
        plan = self._load_plan(manifest)
        chunks = self._load_plan_chunks(manifest)

        plan_approved = bool(approve or (plan and plan.get("approved_by")))
        if not plan_approved:
            state = save_state(
                ws,
                task_id,
                "AWAITING_PLAN_APPROVAL",
                "gate2-plan",
                open_questions=[f"Tech Lead cần duyệt 04-gate2-implementation-plan.json cho {task_id} (hoặc truyền --approve)."],
            )
            return {
                "command": "plan",
                "task_id": task_id,
                "risk_level": manifest["risk_level"],
                "chunks_count": len(chunks),
                "status": "AWAITING_PLAN_APPROVAL",
                "state": state,
                **res,
            }

        save_state(ws, task_id, "RUNNING", "gate2-plan", completed_phases=["gate1-qa", "gate2-plan"])
        return {
            "command": "plan",
            "task_id": task_id,
            "risk_level": manifest["risk_level"],
            "chunks_count": len(chunks),
            "status": "PLAN_READY",
            **res,
        }

    def _generate_contract_types(self, task_id: str, manifest: Dict) -> Optional[Dict[str, str]]:
        """Wave 1 0-token OpenAPI -> TypeScript DTO/client generation via LamT1ContractEngine."""
        from lamt1_agent_coding.engines.contract_engine import LamT1ContractEngine

        openapi_path = Path(manifest["task_dir"]) / "05-api-spec-openapi.yaml"
        if not openapi_path.exists():
            return None
        out_dir = self._workspace_dir(task_id) / "generated"
        return LamT1ContractEngine().generate_typescript(openapi_path, out_dir)

    def cmd_gen_db(
        self,
        task_id: str,
        dry_run: bool = False,
        base_openapi: Optional[Path] = None,
        allow_breaking: bool = False,
    ) -> Dict:
        from lamt1_agent_coding.engines.contract_engine import LamT1ContractEngine

        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        contract_gen = self._generate_contract_types(task_id, manifest)

        # Optional Direction x Effect OpenAPI breaking-change guard against baseline contract
        breaking_changes: List[str] = []
        new_openapi = Path(manifest["task_dir"]) / "05-api-spec-openapi.yaml"
        if base_openapi and Path(base_openapi).exists() and new_openapi.exists():
            breaking_changes = LamT1ContractEngine().diff_breaking_changes(
                Path(base_openapi).read_text(encoding="utf-8"),
                new_openapi.read_text(encoding="utf-8"),
            )
            if breaking_changes and not allow_breaking:
                return {
                    "command": "gen-db",
                    "task_id": task_id,
                    "status": "BREAKING_CONTRACT_DETECTED",
                    "breaking_changes": breaking_changes,
                    "contract_generated": contract_gen,
                }

        if not manifest.get("has_db_changes", False):
            return {
                "command": "gen-db",
                "task_id": task_id,
                "status": "SKIPPED_NO_DB_CHANGES",
                "reason": "07-db-changes.md not present; Wave 1 DB step skipped.",
                "breaking_changes": breaking_changes,
                "contract_generated": contract_gen,
            }
        res = self._run_skill("db-migration-generator", task_id, extra_meta={"dry_run": dry_run})
        return {
            "command": "gen-db",
            "task_id": task_id,
            "dry_run": dry_run,
            "status": "DB_MIGRATION_READY",
            "breaking_changes": breaking_changes,
            "contract_generated": contract_gen,
            **res,
        }

    def cmd_gen_be(self, task_id: str, chunk_id: Optional[str] = None, tdd: bool = True) -> Dict:
        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        chunks = [{"chunk_id": chunk_id}] if chunk_id else self._load_plan_chunks(manifest, target="be")
        results = []
        for idx, ch in enumerate(chunks, 1):
            cid = ch.get("chunk_id") or ch.get("id") or f"be-chunk-{idx}"
            results.append({
                "chunk_id": cid,
                **self._run_skill("backend-generator", task_id, chunk_id=cid, extra_meta={"tdd": tdd}),
            })
        return {"command": "gen-be", "task_id": task_id, "tdd": tdd, "chunks_executed": len(results), "results": results}

    def cmd_gen_fe(self, task_id: str, chunk_id: Optional[str] = None) -> Dict:
        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        chunks = [{"chunk_id": chunk_id}] if chunk_id else self._load_plan_chunks(manifest, target="fe")
        results = []
        for idx, ch in enumerate(chunks, 1):
            cid = ch.get("chunk_id") or ch.get("id") or f"fe-chunk-{idx}"
            results.append({"chunk_id": cid, **self._run_skill("frontend-generator", task_id, chunk_id=cid)})
        return {"command": "gen-fe", "task_id": task_id, "chunks_executed": len(results), "results": results}

    def cmd_review(self, task_id: str, chunk_id: Optional[str] = None, stage: str = "all") -> Dict:
        self._preflight(task_id)
        res = self._run_skill(
            "two-stage-reviewer",
            task_id,
            chunk_id=chunk_id,
            extra_meta={"stage": stage, "adversarial_no_author_claim": True},
        )
        return {
            "command": "review",
            "task_id": task_id,
            "stage": stage,
            "independent_context": True,
            "adversarial_no_author_claim": True,
            "status": "REVIEW_READY",
            **res,
        }

    def cmd_patch(
        self,
        task_id: str,
        feedback_file: Optional[Path] = None,
        base_dir: Optional[Path] = None,
        modified_dir: Optional[Path] = None,
        from_verify: bool = False,
        base_branch: str = "develop",
    ) -> Dict:
        """Fast-Path /patch: skips Gate 1 & Gate 2, auto-computes AST Human-Edit Lock (snapshot or git merge-base)."""
        from human_edit_lock import (
            build_lock_for_files,
            build_lock_from_git_merge_base,
            extract_symbol_hashes,
            verify_lock,
        )

        self._preflight(task_id)
        ws = self._workspace_dir(task_id)
        lock_path = ws / "human-edits.lock.json"
        lock_data: Dict = {"version": "2.0", "lock_type": "ast-symbol-hash", "locked_symbols": []}
        lock_violations: List[str] = []

        if base_dir and modified_dir:
            b_dir, m_dir = Path(base_dir), Path(modified_dir)
            specs = []
            current_files: Dict[str, str] = {}
            for f in sorted(m_dir.rglob("*")):
                if not f.is_file() or f.suffix not in (".java", ".ts", ".tsx", ".js", ".jsx"):
                    continue
                rel = f.relative_to(m_dir).as_posix()
                mod_text = f.read_text(encoding="utf-8")
                current_files[rel] = mod_text
                base_f = b_dir / rel
                base_hashes = extract_symbol_hashes(base_f.read_text(encoding="utf-8"), ext=f.suffix) if base_f.exists() else {}
                mod_hashes = extract_symbol_hashes(mod_text, ext=f.suffix)
                changed_syms = [s for s, h in mod_hashes.items() if base_hashes.get(s) != h]
                if changed_syms:
                    specs.append((rel, mod_text, changed_syms))
            lock_data = build_lock_for_files(specs)
            lock_path.write_text(json.dumps(lock_data, indent=2), encoding="utf-8")
            lock_violations = verify_lock(lock_data, current_files)
        elif self.repo_root and (self.repo_root / ".git").exists():
            lock_data = build_lock_from_git_merge_base(self.repo_root, base_branch=base_branch)
            lock_path.write_text(json.dumps(lock_data, indent=2), encoding="utf-8")

        res = self._run_skill("patch-fixer", task_id, include_optional=True, extra_meta={"from_verify": from_verify})
        return {
            "command": "patch",
            "task_id": task_id,
            "skipped_gates": ["gate1-qa", "gate2-plan"],
            "from_verify": from_verify,
            "feedback_file": str(feedback_file) if feedback_file else "11-previous-round-feedback.md",
            "lock_file": str(lock_path),
            "locked_symbols_count": len(lock_data.get("locked_symbols", [])),
            "lock_violations": lock_violations,
            "status": "PATCH_READY" if not lock_violations else "LOCK_VIOLATION",
            **res,
        }

    # ---------------- QA COMMANDS (4) ----------------

    def cmd_gen_scenario(self, task_id: str, b1_mode: str = "auto", approve: bool = False) -> Dict:
        from output_packager import save_state

        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        ws = self._workspace_dir(task_id)
        if manifest["risk_level"] == "Low" and not manifest.get("b1_required", False):
            return {
                "command": "gen-scenario",
                "task_id": task_id,
                "status": "SKIPPED_LOW_RISK",
                "reason": "Risk=Low fast-track does not require B1 test scenarios.",
            }
        if b1_mode == "ingest":
            mode = "INGEST_AND_VALIDATE"
        elif b1_mode == "draft":
            mode = "DRAFT_B1"
        else:
            mode = "INGEST_AND_VALIDATE" if manifest.get("b1_test_scenario_provided") else "DRAFT_B1"

        res = self._run_skill("test-scenario-b1", task_id, extra_meta={"b1_mode": mode})
        if mode == "DRAFT_B1" and not approve:
            state = save_state(
                ws,
                task_id,
                "AWAITING_B1_APPROVAL",
                "b1-scenarios",
                open_questions=[f"Tester/QA cần review & chốt bản nháp B1 cho {task_id} trước khi sinh Fixtures."],
            )
            return {
                "command": "gen-scenario",
                "task_id": task_id,
                "b1_mode": mode,
                "status": "AWAITING_B1_APPROVAL",
                "state": state,
                **res,
            }
        return {"command": "gen-scenario", "task_id": task_id, "b1_mode": mode, "status": "B1_READY", **res}

    def cmd_gen_fixture(self, task_id: str, scope: str = "all") -> Dict:
        self._preflight(task_id)
        res = self._run_skill("test-data-generator", task_id, extra_meta={"scope": scope})
        return {"command": "gen-fixture", "task_id": task_id, "scope": scope, "status": "FIXTURE_READY", **res}

    def cmd_gen_test(self, task_id: str, scope: str = "all") -> Dict:
        self._preflight(task_id)
        res = self._run_skill("test-generator", task_id, extra_meta={"scope": scope})
        return {
            "command": "gen-test",
            "task_id": task_id,
            "scope": scope,
            "wave": "wave3-post-merge-qa",
            "status": "TEST_READY",
            **res,
        }

    def cmd_verify_trace(
        self,
        task_id: str,
        sidecar_path: Optional[Path] = None,
        source_root: Optional[Path] = None,
        test_root: Optional[Path] = None,
        enforce_inline: bool = False,
    ) -> Dict:
        from req_trace_checker import check_traceability, detect_inline_policy

        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        req_ids: List[str] = manifest.get("requirement_ids", [])
        rules_doc = self.project_root / "docs" / "A5-design-guide" / "03-requirement-id-rules.md"
        inline_policy_detected = detect_inline_policy(rules_doc)

        eff_source = Path(source_root) if source_root else (self.repo_root if self.repo_root else None)
        eff_test = Path(test_root) if test_root else (self.repo_root if self.repo_root else None)

        if eff_source and eff_source.exists() and eff_test and eff_test.exists():
            sidecar_raw = (
                json.loads(Path(sidecar_path).read_text(encoding="utf-8"))
                if sidecar_path and Path(sidecar_path).exists()
                else None
            )
            code_exts = {".java", ".ts", ".tsx", ".js", ".jsx", ".sql"}
            code_files = {
                f.relative_to(eff_source).as_posix(): f.read_text(encoding="utf-8", errors="ignore")
                for f in sorted(eff_source.rglob("*"))
                if f.is_file() and f.suffix.lower() in code_exts
                and not any(p in ("node_modules", "target", "build", ".git", "dist") for p in f.parts)
            }
            test_files = {
                f.relative_to(eff_test).as_posix(): f.read_text(encoding="utf-8", errors="ignore")
                for f in sorted(eff_test.rglob("*"))
                if f.is_file() and f.suffix.lower() in code_exts
                and not any(p in ("node_modules", "target", "build", ".git", "dist") for p in f.parts)
            }
            require_inline = enforce_inline or (inline_policy_detected and sidecar_raw is None)
            passed, rows, errors = check_traceability(
                required_ids=req_ids,
                code_files=code_files,
                test_files=test_files,
                sidecar=sidecar_raw,
                require_inline_comment=require_inline,
            )
            covered = sum(1 for r in rows if r["status"] == "COVERED")
            cov_pct = round((covered / max(len(req_ids), 1)) * 100.0, 1) if req_ids else 100.0
            return {
                "command": "verify-trace",
                "task_id": task_id,
                "status": "PASS" if passed else "FAIL",
                "passed": passed,
                "require_inline": require_inline,
                "inline_policy_detected": inline_policy_detected,
                "coverage_pct": cov_pct,
                "total_requirements": len(req_ids),
                "rows": rows,
                "errors": errors,
            }

        # Never False Green: distinguish NOT_VERIFIED from PASS when no source_root is mounted!
        rows = [
            {"req_id": rid, "code": ["unverified"], "tests": ["unverified"], "status": "NOT_VERIFIED"}
            for rid in req_ids
        ]
        return {
            "command": "verify-trace",
            "task_id": task_id,
            "status": "NOT_VERIFIED",
            "passed": False,
            "inline_policy_detected": inline_policy_detected,
            "coverage_pct": 0.0,
            "total_requirements": len(req_ids),
            "rows": rows,
            "errors": ["NO_SOURCE_MOUNTED: Pass --source-root and --test-root (or --repo-root) to run real traceability checks."],
        }

    # ---------------- SHARED COMMANDS (2) ----------------

    def cmd_verify_e2e(
        self,
        task_id: str,
        base_url: str = "",
        script_path: Optional[Path] = None,
        headed: bool = False,
        detect_only: bool = False,
        allow_http_errors: bool = False,
    ) -> Dict:
        """Wave 3 real-browser E2E verifier: compiles JIT packet and optionally executes e2e_runner."""
        from e2e_runner import run_e2e, validate_local_url

        if base_url:
            validate_local_url(base_url)

        self._preflight(task_id)
        skill_res = self._run_skill(
            "e2e-browser-verifier",
            task_id,
            extra_meta={
                "base_url": base_url,
                "headed": headed,
                "detect_only": detect_only,
            },
        )
        e2e_result: Optional[Dict] = None
        if base_url or script_path or detect_only:
            e2e_result = run_e2e(
                task_id=task_id,
                base_url=base_url,
                script_path=script_path,
                headed=headed,
                allow_http_errors=allow_http_errors,
                detect_only=detect_only,
                agent_root=self.agent_root,
            )

        return {
            "command": "verify-e2e",
            "task_id": task_id,
            "wave": "wave3-e2e-browser",
            "headless": not headed,
            "status": (
                "PASS"
                if (e2e_result and e2e_result.get("passed"))
                else ("FAIL" if e2e_result is not None and not detect_only else "E2E_READY")
            ),
            "e2e": e2e_result,
            **skill_res,
        }

    def cmd_verify(
        self,
        task_id: str,
        mode: str = "inner",
        scope: str = "all",
        junit_xml: Optional[Path] = None,
        checkstyle_xml: Optional[Path] = None,
        eslint_json: Optional[Path] = None,
        vitest_json: Optional[Path] = None,
        scan_dir: Optional[Path] = None,
        sql_file: Optional[Path] = None,
        repo_dir: Optional[Path] = None,
    ) -> Dict:
        from verify_runner import (
            parse_checkstyle_xml,
            parse_eslint_json,
            parse_junit_xml,
            parse_vitest_json,
            run_internal_floor_guard,
            run_internal_sql_guard,
            run_internal_static_scan,
        )

        self._preflight(task_id)
        reports: List[Dict] = []
        strict_sql = mode == "pre-mr"

        if junit_xml and Path(junit_xml).exists():
            reports.append(parse_junit_xml(Path(junit_xml).read_text(encoding="utf-8")))
        if checkstyle_xml and Path(checkstyle_xml).exists():
            reports.append(parse_checkstyle_xml(Path(checkstyle_xml).read_text(encoding="utf-8")))
        if eslint_json and Path(eslint_json).exists():
            reports.append(parse_eslint_json(Path(eslint_json).read_text(encoding="utf-8")))
        if vitest_json and Path(vitest_json).exists():
            reports.append(parse_vitest_json(Path(vitest_json).read_text(encoding="utf-8")))
        if scan_dir and Path(scan_dir).exists():
            reports.append(run_internal_static_scan(Path(scan_dir)))
        if sql_file and Path(sql_file).exists():
            reports.append(run_internal_sql_guard(Path(sql_file), strict_profile=strict_sql))

        eff_repo = Path(repo_dir) if repo_dir else self.repo_root
        if eff_repo and eff_repo.exists():
            if (eff_repo / ".git").exists():
                reports.append(run_internal_floor_guard(eff_repo))
            reports.append(run_internal_static_scan(eff_repo))
            for sf in sorted(eff_repo.rglob("V*__*.sql")):
                reports.append(run_internal_sql_guard(sf, strict_profile=strict_sql))

        if not reports:
            if self.adapter.mode == "mock":
                return {
                    "command": "verify",
                    "task_id": task_id,
                    "mode": mode,
                    "scope": scope,
                    "status": "MOCK_PASS",
                    "passed": True,
                    "reports": [],
                }
            return {
                "command": "verify",
                "task_id": task_id,
                "mode": mode,
                "scope": scope,
                "status": "NO_CHECKS_EXECUTED",
                "passed": False,
                "reports": [],
            }

        passed = all(r.get("passed", False) for r in reports)
        return {
            "command": "verify",
            "task_id": task_id,
            "mode": mode,
            "scope": scope,
            "status": "PASS" if passed else "FAIL",
            "passed": passed,
            "reports": reports,
        }

    def cmd_resume(self, task_id: str, approve: bool = False) -> Dict:
        from output_packager import resume_state

        ws = self._workspace_dir(task_id)
        st = resume_state(ws)
        return {"command": "resume", "task_id": task_id, "approved": approve, "state": st, "status": st["status"]}

    # ---------------- ONE-SHOT COMMANDS (3) ----------------

    def cmd_dev_full(
        self,
        task_id: str,
        simulate_open_questions: bool = False,
        max_verify_retries: int = 3,
        verify_fn=None,
        review_fn=None,
        max_review_cycles: int = 3,
        scope: str = "all",
        approve: bool = False,
        fail_on_drift: bool = False,
    ) -> Dict:
        """One-shot Dev pipeline (Human-Owned Git, true V2 order):
        Preflight -> Gate 1 -> Gate 2 (Approval Gate) -> Wave 1 DB/Contract -> Wave 2 BE/FE ->
        Verify Inner + Auto-Retry (<= max_verify_retries -> ESCALATED) ->
        Independent Adversarial Review Loop (with Doubt-Theater Breaker).
        """
        from output_packager import save_state

        pf = self._preflight(task_id, fail_on_drift=fail_on_drift)
        manifest = pf["manifest"]
        ws = self._workspace_dir(task_id)
        if pf.get("drift_blocked"):
            return {
                "command": "dev-full",
                "task_id": task_id,
                "risk_level": manifest["risk_level"],
                "status": "PAUSED_FOR_CONFIRMATION",
                "drifts": pf["drifts"],
                "steps": [],
            }

        steps: List[Dict] = []

        qa_res = self.cmd_qa(task_id, simulate_open_questions=simulate_open_questions)
        steps.append(qa_res)
        if qa_res["status"] == "PAUSED_FOR_CONFIRMATION":
            return {
                "command": "dev-full",
                "task_id": task_id,
                "risk_level": manifest["risk_level"],
                "status": "PAUSED_FOR_CONFIRMATION",
                "steps": steps,
            }

        plan_res = self.cmd_plan(task_id, approve=approve)
        steps.append(plan_res)
        if plan_res["status"] == "AWAITING_PLAN_APPROVAL":
            return {
                "command": "dev-full",
                "task_id": task_id,
                "risk_level": manifest["risk_level"],
                "status": "AWAITING_PLAN_APPROVAL",
                "steps": steps,
            }

        steps.append(self.cmd_gen_db(task_id))
        if scope in ("be", "all"):
            steps.append(self.cmd_gen_be(task_id))
        if scope in ("fe", "all"):
            steps.append(self.cmd_gen_fe(task_id))

        # True V2 order: Fast Inner Verify + Auto-Retry Loop BEFORE Independent Reviewer!
        retries_used = 0
        verify_res = verify_fn(0) if verify_fn else self.cmd_verify(task_id, mode="inner", scope=scope)
        steps.append(verify_res)

        while not verify_res.get("passed", False) and retries_used < max_verify_retries:
            retries_used += 1
            patch_step = self.cmd_patch(task_id, from_verify=True)
            patch_step["retry_round"] = retries_used
            patch_step["fresh_context_escalation"] = retries_used >= 4
            steps.append(patch_step)
            verify_res = verify_fn(retries_used) if verify_fn else self.cmd_verify(task_id, mode="inner", scope=scope)
            steps.append(verify_res)

        if not verify_res.get("passed", False):
            state = save_state(
                ws,
                task_id,
                "ESCALATED",
                "verify-inner",
                open_questions=[
                    f"Verification failed after {max_verify_retries} auto-patch retries. Human developer intervention required."
                ],
            )
            return {
                "command": "dev-full",
                "task_id": task_id,
                "risk_level": manifest["risk_level"],
                "status": "ESCALATED",
                "retries_used": retries_used,
                "state": state,
                "steps": steps,
            }

        # Independent Adversarial Two-Stage Review + Closed Patch Loop + Doubt-Theater Breaker
        review_cycles = 0
        non_actionable_streak = 0
        rev_res = review_fn(0) if review_fn else self.cmd_review(task_id)
        steps.append(rev_res)

        while rev_res.get("verdict") == "REQUEST_CHANGES":
            if rev_res.get("actionable_count", 1) == 0:
                non_actionable_streak += 1
                if non_actionable_streak >= 2:
                    state = save_state(
                        ws,
                        task_id,
                        "ESCALATED",
                        "adversarial-review",
                        open_questions=["Doubt-Theater Breaker triggered: 2 consecutive review cycles yielded 0 actionable defects."],
                    )
                    return {
                        "command": "dev-full",
                        "task_id": task_id,
                        "risk_level": manifest["risk_level"],
                        "status": "ESCALATED_DOUBT_THEATER",
                        "review_cycles": review_cycles + 1,
                        "state": state,
                        "steps": steps,
                    }
            else:
                non_actionable_streak = 0

            review_cycles += 1
            if review_cycles >= max_review_cycles:
                state = save_state(
                    ws,
                    task_id,
                    "ESCALATED",
                    "adversarial-review",
                    open_questions=[f"Independent review still requested changes after {max_review_cycles} cycles."],
                )
                return {
                    "command": "dev-full",
                    "task_id": task_id,
                    "risk_level": manifest["risk_level"],
                    "status": "ESCALATED",
                    "review_cycles": review_cycles,
                    "state": state,
                    "steps": steps,
                }
            steps.append(self.cmd_patch(task_id, from_verify=False))
            steps.append(verify_fn(retries_used + review_cycles) if verify_fn else self.cmd_verify(task_id, mode="inner", scope=scope))
            rev_res = review_fn(review_cycles) if review_fn else self.cmd_review(task_id)
            steps.append(rev_res)

        return {
            "command": "dev-full",
            "task_id": task_id,
            "risk_level": manifest["risk_level"],
            "scope": scope,
            "status": "DEV_FULL_COMPLETED",
            "retries_used": retries_used,
            "review_cycles": review_cycles,
            "git_policy": "human-owned",
            "steps": steps,
        }

    def cmd_qa_full(
        self,
        task_id: str,
        sidecar_path: Optional[Path] = None,
        source_root: Optional[Path] = None,
        test_root: Optional[Path] = None,
        scope: str = "all",
        b1_mode: str = "auto",
        approve: bool = False,
    ) -> Dict:
        """One-shot QA pipeline: B1 Scenario -> Fixtures -> Wave 3 Post-Merge Test -> Trace -> Pre-MR Verify -> Package."""
        from output_packager import build_output_report, collect_real_git_changed_files, save_state

        pf = self._preflight(task_id)
        manifest = pf["manifest"]
        ws = self._workspace_dir(task_id)
        steps: List[Dict] = []

        b1_res = self.cmd_gen_scenario(task_id, b1_mode=b1_mode, approve=approve)
        steps.append(b1_res)
        if b1_res["status"] == "AWAITING_B1_APPROVAL":
            return {
                "command": "qa-full",
                "task_id": task_id,
                "risk_level": manifest["risk_level"],
                "status": "AWAITING_B1_APPROVAL",
                "steps": steps,
            }

        steps.append(self.cmd_gen_fixture(task_id, scope=scope))
        steps.append(self.cmd_gen_test(task_id, scope=scope))
        trace_res = self.cmd_verify_trace(task_id, sidecar_path, source_root, test_root)
        steps.append(trace_res)
        verify_res = self.cmd_verify(task_id, mode="pre-mr", scope=scope)
        steps.append(verify_res)

        # Real git changed files when repo_root mounted; otherwise list planned files from Gate 2 Plan (never fake placeholders!)
        changed_files = collect_real_git_changed_files(self.repo_root) if self.repo_root else []
        if not changed_files:
            plan = self._load_plan(manifest)
            if plan:
                for ch in plan.get("chunks", []):
                    for af in ch.get("allowed_files", []):
                        changed_files.append({"status": "PLANNED", "path": af, "loc": f"~{ch.get('estimated_loc', '~')} (chunk)"})

        ver_status = verify_res.get("status", "PASS" if verify_res.get("passed") else "FAIL")
        trace_status = trace_res.get("status", "PASS" if trace_res.get("passed") else "FAIL")
        report_path = build_output_report(
            workspace_dir=ws,
            task_id=task_id,
            branch_name=f"feature/{task_id}",
            changed_files=changed_files,
            trace_rows=trace_res.get("rows", []),
            open_questions=[],
            verify_summary=f"Verify={ver_status} | Trace={trace_status} ({trace_res.get('coverage_pct', 0.0)}%)",
        )
        save_state(ws, task_id, "COMPLETED", "output-packaged")

        return {
            "command": "qa-full",
            "task_id": task_id,
            "risk_level": manifest["risk_level"],
            "scope": scope,
            "status": "QA_FULL_COMPLETED",
            "output_report": str(report_path),
            "steps": steps,
        }

    def cmd_run_task(
        self,
        task_id: str,
        simulate_open_questions: bool = False,
        sidecar_path: Optional[Path] = None,
        source_root: Optional[Path] = None,
        test_root: Optional[Path] = None,
        scope: str = "all",
        approve: bool = False,
        from_step: Optional[str] = None,
        until_step: Optional[str] = None,
    ) -> Dict:
        """One-shot End-to-End Dev + QA pipeline (supports --from / --until milestones)."""
        dev_res: Optional[Dict] = None
        if from_step != "qa":
            dev_res = self.cmd_dev_full(
                task_id,
                simulate_open_questions=simulate_open_questions,
                scope=scope,
                approve=approve,
            )
            if dev_res["status"] in ("PAUSED_FOR_CONFIRMATION", "AWAITING_PLAN_APPROVAL", "ESCALATED", "ESCALATED_DOUBT_THEATER"):
                return {
                    "command": "run-task",
                    "task_id": task_id,
                    "risk_level": dev_res["risk_level"],
                    "status": dev_res["status"],
                    "dev": dev_res,
                }
            if until_step == "dev":
                return {
                    "command": "run-task",
                    "task_id": task_id,
                    "risk_level": dev_res["risk_level"],
                    "status": "STOPPED_AT_UNTIL",
                    "dev": dev_res,
                }

        qa_res = self.cmd_qa_full(
            task_id,
            sidecar_path=sidecar_path,
            source_root=source_root,
            test_root=test_root,
            scope=scope,
            approve=approve,
        )
        return {
            "command": "run-task",
            "task_id": task_id,
            "risk_level": dev_res["risk_level"] if dev_res else qa_res["risk_level"],
            "status": "RUN_TASK_COMPLETED" if qa_res["status"] == "QA_FULL_COMPLETED" else qa_res["status"],
            "dev": dev_res,
            "qa": qa_res,
            "output_report": qa_res.get("output_report"),
        }
