"""Staged Git Worktree Helper (0 Token Script — Human-Owned Git Compliant).

Supports Monorepo and Multi-repo (.ai/repos.json) staged worktree planning & management:
- Under LamT1 Human-Owned Git Policy, CLI defaults to `--plan-only` (emits exact git commands
  for the human developer to run manually without executing any git write commands).
- Passing `--i-am-human-operator` on CLI (or calling Python helpers directly from human tooling/tests)
  executes staged worktree creation/cleanup safely on Windows (`git worktree remove --force` + `prune`).
"""

from __future__ import annotations

import argparse
import json
import shutil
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


def resolve_repo_path(agent_root: Path, repo_name: Optional[str] = None) -> Path:
    repos_file = agent_root / ".ai" / "repos.json"
    if not repos_file.exists():
        return agent_root.resolve()
    cfg = json.loads(repos_file.read_text(encoding="utf-8"))
    target = repo_name or cfg.get("default_repo", "main")
    repos = cfg.get("repos", {})
    if target not in repos:
        raise ValueError(f"Repo '{target}' not found in .ai/repos.json")
    return (agent_root / repos[target]["path"]).resolve()


def plan_staged_worktrees(
    repo_dir: Path,
    task_id: str,
    base_ref: str = "HEAD",
    roles: Sequence[str] = ("be", "fe"),
    worktrees_root: Optional[Path] = None,
) -> Dict:
    """Human-Owned Git safe mode: emit exact git commands for human developer without mutating git."""
    root = worktrees_root or (repo_dir.parent / f".worktrees-{task_id}")
    commands: List[str] = []
    targets: Dict[str, Dict[str, str]] = {}
    for role in roles:
        branch = f"ai/{task_id}/{role}"
        wt_path = (root / role).resolve()
        commands.append(f'git worktree add -b {branch} "{wt_path}" {base_ref}')
        targets[role] = {"branch": branch, "path": str(wt_path), "base_ref": base_ref}
    return {
        "mode": "plan-only",
        "git_policy": "human-owned",
        "worktrees": targets,
        "human_commands": commands,
    }


def spawn_worktree(
    repo_dir: Path,
    base_ref: str,
    branch_name: str,
    worktree_path: Path,
) -> Dict[str, str]:
    """Create a single git worktree branched from base_ref (human-operator helper)."""
    worktree_path.parent.mkdir(parents=True, exist_ok=True)
    if worktree_path.exists():
        cleanup_worktrees(repo_dir, [worktree_path])

    branch_check = _run_git(repo_dir, ["rev-parse", "--verify", branch_name], check=False)
    if branch_check.returncode == 0:
        _run_git(repo_dir, ["branch", "-D", branch_name], check=False)

    res = _run_git(
        repo_dir,
        ["worktree", "add", "-b", branch_name, str(worktree_path), base_ref],
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"git worktree add failed: {res.stderr.strip()}")
    return {
        "branch": branch_name,
        "path": str(worktree_path.resolve()),
        "base_ref": base_ref,
    }


def spawn_staged_worktrees(
    repo_dir: Path,
    task_id: str,
    base_ref: str = "HEAD",
    roles: Sequence[str] = ("be", "fe"),
    worktrees_root: Optional[Path] = None,
    plan_only: bool = False,
) -> Dict:
    """Spawn (or plan) Wave 2 parallel worktrees (be, fe) branched from Wave 1 contract-base."""
    if plan_only:
        return plan_staged_worktrees(repo_dir, task_id, base_ref, roles, worktrees_root)
    root = worktrees_root or (repo_dir.parent / f".worktrees-{task_id}")
    root.mkdir(parents=True, exist_ok=True)
    created: Dict[str, Dict[str, str]] = {}
    for role in roles:
        branch = f"ai/{task_id}/{role}"
        wt_path = root / role
        created[role] = spawn_worktree(repo_dir, base_ref, branch, wt_path)
    return created


def list_worktrees(repo_dir: Path) -> List[Dict[str, str]]:
    res = _run_git(repo_dir, ["worktree", "list", "--porcelain"], check=True)
    items: List[Dict[str, str]] = []
    current: Dict[str, str] = {}
    for line in res.stdout.splitlines():
        line = line.strip()
        if not line:
            if current:
                items.append(current)
                current = {}
            continue
        if line.startswith("worktree "):
            current["path"] = line[len("worktree "):]
        elif line.startswith("HEAD "):
            current["head"] = line[len("HEAD "):]
        elif line.startswith("branch "):
            current["branch"] = line[len("branch "):].replace("refs/heads/", "")
    if current:
        items.append(current)
    return items


def cleanup_worktrees(repo_dir: Path, worktree_paths: Sequence[Path]) -> List[str]:
    removed: List[str] = []
    for wt in worktree_paths:
        wt_path = Path(wt)
        _run_git(repo_dir, ["worktree", "remove", "--force", str(wt_path)], check=False)
        if wt_path.exists():
            shutil.rmtree(wt_path, ignore_errors=True)
        removed.append(str(wt_path))
    _run_git(repo_dir, ["worktree", "prune"], check=False)
    return removed


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Staged Git Worktree Helper (Human-Owned Git safe by default)")
    parser.add_argument("--repo", required=True, help="Path to git repository")
    parser.add_argument("--action", choices=["spawn", "list", "cleanup"], required=True)
    parser.add_argument("--task", default="TASK", help="Task ID")
    parser.add_argument("--base-ref", default="HEAD", help="Base ref/commit (e.g. contract-base)")
    parser.add_argument("--roles", nargs="+", default=["be", "fe"])
    parser.add_argument("--worktrees-root", default=None)
    parser.add_argument("--paths", nargs="*", default=[])
    parser.add_argument(
        "--i-am-human-operator",
        action="store_true",
        help="Explicit opt-in for human developers to execute git write commands (defaults to --plan-only).",
    )
    args = parser.parse_args(argv)

    repo_dir = Path(args.repo).resolve()
    if args.action == "list":
        print(json.dumps(list_worktrees(repo_dir), indent=2))
    elif args.action == "spawn":
        root = Path(args.worktrees_root) if args.worktrees_root else None
        out = spawn_staged_worktrees(
            repo_dir, args.task, args.base_ref, args.roles, root, plan_only=not args.i_am_human_operator
        )
        print(json.dumps(out, indent=2))
    elif args.action == "cleanup":
        if not args.i_am_human_operator:
            cmds = [f'git worktree remove --force "{p}"' for p in args.paths] + ["git worktree prune"]
            print(json.dumps({"mode": "plan-only", "git_policy": "human-owned", "human_commands": cmds}, indent=2))
        else:
            removed = cleanup_worktrees(repo_dir, [Path(p) for p in args.paths])
            print(json.dumps({"removed": removed}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
