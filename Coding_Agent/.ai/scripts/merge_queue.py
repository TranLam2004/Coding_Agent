"""Dependency-Ordered Merge Queue & Conflict/AST-Lock Escalator (0 Token Script — Human-Owned Git Compliant).

Under LamT1 Human-Owned Git Policy:
- CLI defaults to safe `--plan-only` mode (prints exact git merge commands + checks human-edits.lock.json
  without executing any git write/merge/commit commands).
- Passing `--i-am-human-operator` on CLI (or calling `run_merge_queue(...)` directly from human tooling/tests)
  executes dependency-ordered merges (`git merge --no-commit --no-ff`) and escalates if any conflict
  touches a human-locked AST symbol.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Sequence


def _run_git(repo_dir: Path, args: Sequence[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        check=check,
    )


def _load_locked_files(lock_file: Optional[Path]) -> Dict[str, List[str]]:
    if not lock_file or not lock_file.exists():
        return {}
    data = json.loads(lock_file.read_text(encoding="utf-8"))
    locked: Dict[str, List[str]] = {}
    for entry in data.get("locked_symbols", []):
        norm = str(entry.get("file", "")).replace("\\", "/")
        sym = str(entry.get("symbol", ""))
        if norm and sym:
            locked.setdefault(norm, []).append(sym)
    for rel_path, symbols in data.get("files", {}).items():
        norm = rel_path.replace("\\", "/")
        if isinstance(symbols, dict) and symbols:
            locked.setdefault(norm, []).extend(symbols.keys())
    return locked


def plan_merge_queue(
    target_branch: str,
    source_branches: Sequence[str],
    task_id: str,
    lock_file: Optional[Path] = None,
) -> Dict:
    """Human-Owned Git safe mode: emit ordered merge commands for human developer without mutating git."""
    locked_map = _load_locked_files(lock_file)
    commands = [f"git checkout {target_branch}"]
    for br in source_branches:
        commands.append(f"git merge --no-commit --no-ff {br}")
        commands.append(f'git commit -m "merge({task_id}): integrate {br}"')
    return {
        "status": "PLAN_ONLY",
        "git_policy": "human-owned",
        "task_id": task_id,
        "target_branch": target_branch,
        "source_branches": list(source_branches),
        "protected_locked_files": sorted(locked_map.keys()),
        "human_commands": commands,
    }


def run_merge_queue(
    repo_dir: Path,
    target_branch: str,
    source_branches: Sequence[str],
    task_id: str,
    lock_file: Optional[Path] = None,
    plan_only: bool = False,
) -> Dict:
    """Execute (or plan) dependency-ordered merge queue onto target_branch."""
    if plan_only:
        return plan_merge_queue(target_branch, source_branches, task_id, lock_file)

    co = _run_git(repo_dir, ["checkout", target_branch], check=False)
    if co.returncode != 0:
        _run_git(repo_dir, ["checkout", "-b", target_branch], check=True)

    locked_map = _load_locked_files(lock_file)
    merged: List[str] = []

    for branch in source_branches:
        res = _run_git(repo_dir, ["merge", "--no-commit", "--no-ff", branch], check=False)
        if res.returncode == 0:
            status = _run_git(repo_dir, ["status", "--porcelain"], check=True).stdout.strip()
            if status:
                _run_git(
                    repo_dir,
                    ["commit", "-m", f"merge({task_id}): integrate {branch}"],
                    check=True,
                )
            merged.append(branch)
            continue

        diff_u = _run_git(repo_dir, ["diff", "--name-only", "--diff-filter=U"], check=False)
        conflicted = [
            line.strip().replace("\\", "/")
            for line in diff_u.stdout.splitlines()
            if line.strip()
        ]
        _run_git(repo_dir, ["merge", "--abort"], check=False)

        locked_hits = {f: locked_map[f] for f in conflicted if f in locked_map}
        if locked_hits:
            return {
                "status": "ESCALATED_HUMAN_LOCK",
                "task_id": task_id,
                "target_branch": target_branch,
                "merged_branches": merged,
                "failed_branch": branch,
                "conflicted_files": conflicted,
                "locked_human_symbols": locked_hits,
                "action_required": "Human developer must resolve conflict on locked symbols before resuming.",
            }
        return {
            "status": "CONFLICT_RESOLVABLE",
            "task_id": task_id,
            "target_branch": target_branch,
            "merged_branches": merged,
            "failed_branch": branch,
            "conflicted_files": conflicted,
            "next_skill": "conflict-resolver",
        }

    return {
        "status": "MERGED_CLEAN",
        "task_id": task_id,
        "target_branch": target_branch,
        "merged_branches": merged,
        "conflicted_files": [],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Dependency-ordered Merge Queue Helper (Human-Owned Git safe by default)")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--target-branch", required=True)
    parser.add_argument("--branches", nargs="+", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--lock-file", default=None)
    parser.add_argument(
        "--i-am-human-operator",
        action="store_true",
        help="Explicit opt-in for human developers to execute git merges (defaults to --plan-only).",
    )
    args = parser.parse_args(argv)

    result = run_merge_queue(
        repo_dir=Path(args.repo).resolve(),
        target_branch=args.target_branch,
        source_branches=args.branches,
        task_id=args.task,
        lock_file=Path(args.lock_file) if args.lock_file else None,
        plan_only=not args.i_am_human_operator,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] in ("MERGED_CLEAN", "PLAN_ONLY") else 1


if __name__ == "__main__":
    raise SystemExit(main())
