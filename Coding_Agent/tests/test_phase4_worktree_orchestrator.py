"""Phase 4 Tests: Staged Worktrees, Merge Queue (Clean + Conflict + AST Lock Escalation) & 16-Command CLI."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = AGENT_ROOT / ".ai" / "scripts"
for p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lamt1_agent_coding.cli import ALL_16_COMMANDS, build_parser
from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator
from merge_queue import run_merge_queue
from worktree_manager import cleanup_worktrees, list_worktrees, spawn_staged_worktrees


def _init_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@geo.local"], cwd=str(repo_dir), check=True)
    subprocess.run(["git", "config", "user.name", "GEO Test"], cwd=str(repo_dir), check=True)
    (repo_dir / "README.md").write_text("# GEO Repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo_dir), check=True, capture_output=True)


class TestPhase4WorktreeAndOrchestrator(unittest.TestCase):
    def test_staged_worktrees_parallel_commits_and_clean_merge_queue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            _init_git_repo(repo)

            # Simulate Wave 1 Contract Lock commit on branch contract-base
            subprocess.run(["git", "checkout", "-b", "contract-base"], cwd=str(repo), check=True, capture_output=True)
            (repo / "db").mkdir()
            (repo / "db" / "V202604__po.sql").write_text("CREATE TABLE purchase_orders(id BIGSERIAL);\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-m", "wave1: contract lock"], cwd=str(repo), check=True, capture_output=True)

            # Spawn Wave 2 staged worktrees from contract-base
            wt_root = tmp_path / "worktrees"
            wts = spawn_staged_worktrees(repo, "TASK-2026-042", base_ref="contract-base", roles=("be", "fe"), worktrees_root=wt_root)
            self.assertIn("be", wts)
            self.assertIn("fe", wts)

            be_wt = Path(wts["be"]["path"])
            fe_wt = Path(wts["fe"]["path"])
            # Both worktrees must inherit Wave 1 DB contract
            self.assertTrue((be_wt / "db" / "V202604__po.sql").exists())
            self.assertTrue((fe_wt / "db" / "V202604__po.sql").exists())

            # Parallel non-conflicting commits in BE and FE worktrees
            (be_wt / "backend").mkdir()
            (be_wt / "backend" / "PoService.java").write_text("class PoService {}\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(be_wt), check=True)
            subprocess.run(["git", "commit", "-m", "be: PoService"], cwd=str(be_wt), check=True, capture_output=True)

            (fe_wt / "frontend").mkdir()
            (fe_wt / "frontend" / "PoPage.tsx").write_text("export const PoPage = () => null;\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(fe_wt), check=True)
            subprocess.run(["git", "commit", "-m", "fe: PoPage"], cwd=str(fe_wt), check=True, capture_output=True)

            self.assertGreaterEqual(len(list_worktrees(repo)), 3)

            # Dependency-ordered Merge Queue onto integration branch
            mq = run_merge_queue(
                repo_dir=repo,
                target_branch="feature/TASK-2026-042",
                source_branches=[wts["be"]["branch"], wts["fe"]["branch"]],
                task_id="TASK-2026-042",
            )
            self.assertEqual(mq["status"], "MERGED_CLEAN", mq)
            self.assertTrue((repo / "backend" / "PoService.java").exists())
            self.assertTrue((repo / "frontend" / "PoPage.tsx").exists())

            # Cleanup worktrees safely on Windows
            cleanup_worktrees(repo, [be_wt, fe_wt])
            self.assertEqual(len(list_worktrees(repo)), 1)

    def test_merge_queue_conflict_and_human_lock_escalation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            _init_git_repo(repo)
            (repo / "Shared.java").write_text("class Shared { int x = 1; }\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-m", "add shared"], cwd=str(repo), check=True, capture_output=True)

            wts = spawn_staged_worktrees(repo, "TASK-CONFLICT", base_ref="HEAD", roles=("be", "fe"), worktrees_root=tmp_path / "wts")
            be_wt = Path(wts["be"]["path"])
            fe_wt = Path(wts["fe"]["path"])

            (be_wt / "Shared.java").write_text("class Shared { int x = 2; }\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(be_wt), check=True)
            subprocess.run(["git", "commit", "-m", "be edit"], cwd=str(be_wt), check=True, capture_output=True)

            (fe_wt / "Shared.java").write_text("class Shared { int x = 3; }\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(fe_wt), check=True)
            subprocess.run(["git", "commit", "-m", "fe edit"], cwd=str(fe_wt), check=True, capture_output=True)

            # Case A: No human lock -> CONFLICT_RESOLVABLE
            mq_a = run_merge_queue(
                repo_dir=repo,
                target_branch="feature/conflict-a",
                source_branches=[wts["be"]["branch"], wts["fe"]["branch"]],
                task_id="TASK-CONFLICT",
            )
            self.assertEqual(mq_a["status"], "CONFLICT_RESOLVABLE")
            self.assertIn("Shared.java", mq_a["conflicted_files"])
            self.assertEqual(mq_a["next_skill"], "conflict-resolver")

            # Case B: Shared.java is in human-edits.lock.json -> ESCALATED_HUMAN_LOCK
            lock_file = tmp_path / "human-edits.lock.json"
            lock_file.write_text(json.dumps({"files": {"Shared.java": {"Shared": "abc123"}}}), encoding="utf-8")
            mq_b = run_merge_queue(
                repo_dir=repo,
                target_branch="feature/conflict-b",
                source_branches=[wts["be"]["branch"], wts["fe"]["branch"]],
                task_id="TASK-CONFLICT",
                lock_file=lock_file,
            )
            self.assertEqual(mq_b["status"], "ESCALATED_HUMAN_LOCK")
            self.assertIn("Shared.java", mq_b["locked_human_symbols"])

            cleanup_worktrees(repo, [be_wt, fe_wt])

    def test_all_16_cli_commands_registered_and_parseable(self) -> None:
        self.assertEqual(len(ALL_16_COMMANDS), 16)
        parser = build_parser()
        for cmd in ALL_16_COMMANDS:
            ns = parser.parse_args(["--mode", "mock", cmd, "--task", "TASK-2026-042"])
            self.assertEqual(ns.command, cmd)
            self.assertEqual(ns.task, "TASK-2026-042")

    def test_orchestrator_core_commands_in_mock_mode(self) -> None:
        orch = CodingAgentOrchestrator(agent_root=AGENT_ROOT, mode="mock")

        # Pause/Resume flow on Gate 1
        qa_paused = orch.cmd_qa("TASK-2026-042", simulate_open_questions=True)
        self.assertEqual(qa_paused["status"], "PAUSED_FOR_CONFIRMATION")
        resumed = orch.cmd_resume("TASK-2026-042")
        self.assertEqual(resumed["status"], "RESUMED")

        # Low-risk task skips B1 scenario
        b1_low = orch.cmd_gen_scenario("TASK-2026-045")
        self.assertEqual(b1_low["status"], "SKIPPED_LOW_RISK")

        # Fast-Path /patch skips Gate 1 & Gate 2
        patch_res = orch.cmd_patch("TASK-2026-042")
        self.assertEqual(patch_res["skipped_gates"], ["gate1-qa", "gate2-plan"])
        self.assertEqual(patch_res["status"], "PATCH_READY")


if __name__ == "__main__":
    unittest.main()
