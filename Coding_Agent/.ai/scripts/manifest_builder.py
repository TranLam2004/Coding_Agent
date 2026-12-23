"""Manifest Builder & Version Drift Detector (0 Token Script).

Generates .ai/workspace/<TASK-ID>/manifest.json freezing Design SHA-256,
Common Framework version, Registry version, and Git base commits (Monorepo / Multi-repo).
Also detects drift if Design or Common docs changed mid-task.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_task_dir(project_root: Path, task_id: str) -> Path:
    tasks_root = project_root / "tasks"
    if not tasks_root.exists():
        raise FileNotFoundError(f"Tasks directory not found: {tasks_root}")
    for entry in sorted(tasks_root.iterdir()):
        if entry.is_dir() and (entry.name == task_id or entry.name.startswith(f"{task_id}-")):
            return entry
    raise FileNotFoundError(f"Task directory not found for {task_id} under {tasks_root}")


def get_git_head(repo_dir: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(repo_dir), stderr=subprocess.DEVNULL, text=True
        ).strip()
        return out
    except Exception:
        return "unknown"


def build_manifest(
    agent_root: Path,
    task_id: str,
    project_root: Optional[Path] = None,
    output_path: Optional[Path] = None,
) -> Dict:
    registry = json.loads((agent_root / ".ai" / "registry.json").read_text(encoding="utf-8"))
    proj_root = (project_root or (agent_root / registry["project_root_rel"])).resolve()
    task_dir = resolve_task_dir(proj_root, task_id)

    meta_path = task_dir / "00-task-meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    design_path = task_dir / "01-design-spec.md"
    common_rel_path = proj_root / "docs" / "A3-common-framework" / "03-version-and-release-notes.md"

    repos_cfg = json.loads((agent_root / ".ai" / "repos.json").read_text(encoding="utf-8"))
    base_commits: Dict[str, str] = {}
    for repo_name, rcfg in repos_cfg.get("repos", {}).items():
        rpath = (agent_root / rcfg["path"]).resolve()
        commit = get_git_head(rpath) if (rpath / ".git").exists() else meta.get("base_commit", "unknown")
        base_commits[repo_name] = commit

    workspace_dir = agent_root / ".ai" / "workspace" / task_id
    workspace_dir.mkdir(parents=True, exist_ok=True)
    out_file = output_path or (workspace_dir / "manifest.json")

    manifest = {
        "task_id": task_id,
        "task_dir": str(task_dir),
        "risk_level": meta.get("risk_level", "Medium"),
        "requirement_ids": meta.get("requirement_ids", []),
        "b1_required": bool(meta.get("b1_required", meta.get("risk_level", "Medium") in ("Medium", "High"))),
        "b1_test_scenario_provided": (task_dir / "09-b1-test-scenarios.md").exists(),
        "has_db_changes": (task_dir / "07-db-changes.md").exists(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repo_mode": repos_cfg.get("mode", "monorepo"),
        "base_commits": base_commits,
        "versions": {
            "design_sha256": sha256_file(design_path) if design_path.exists() else "",
            "common_release_sha256": sha256_file(common_rel_path) if common_rel_path.exists() else "",
            "registry_version": registry.get("version", "2.0.0"),
        },
        "human_edits_lock_file": str(workspace_dir / "human-edits.lock.json"),
        "state_file": str(workspace_dir / "state.json"),
    }
    out_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def detect_drift(manifest_path: Path, project_root: Path) -> List[str]:
    """Compare current SHA-256 of Design & Common release notes against frozen manifest."""
    if not manifest_path.exists():
        return [f"Manifest not found: {manifest_path}"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    drifts: List[str] = []
    task_dir = Path(manifest["task_dir"])
    design_path = task_dir / "01-design-spec.md"
    if design_path.exists():
        cur_sha = sha256_file(design_path)
        old_sha = manifest.get("versions", {}).get("design_sha256", "")
        if old_sha and cur_sha != old_sha:
            drifts.append(f"DRIFT: Design spec changed (manifest={old_sha[:10]}, current={cur_sha[:10]})")

    common_rel = project_root / "docs" / "A3-common-framework" / "03-version-and-release-notes.md"
    if common_rel.exists():
        cur_csha = sha256_file(common_rel)
        old_csha = manifest.get("versions", {}).get("common_release_sha256", "")
        if old_csha and cur_csha != old_csha:
            drifts.append(f"DRIFT: Common release notes changed (manifest={old_csha[:10]}, current={cur_csha[:10]})")
    return drifts


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build manifest.json and check version drift")
    parser.add_argument("--task", required=True, help="Task ID (e.g. TASK-2026-042)")
    parser.add_argument("--agent-root", default=".", help="Path to Coding_Agent root")
    parser.add_argument("--check-drift", action="store_true", help="Check drift against existing manifest")
    args = parser.parse_args(argv)

    agent_root = Path(args.agent_root).resolve()
    registry = json.loads((agent_root / ".ai" / "registry.json").read_text(encoding="utf-8"))
    proj_root = (agent_root / registry["project_root_rel"]).resolve()

    if args.check_drift:
        mpath = agent_root / ".ai" / "workspace" / args.task / "manifest.json"
        drifts = detect_drift(mpath, proj_root)
        if drifts:
            for d in drifts:
                print(d)
            return 2
        print("NO DRIFT: Design and Common versions match manifest.")
        return 0

    manifest = build_manifest(agent_root, args.task, project_root=proj_root)
    print(f"Manifest built for {manifest['task_id']} (risk={manifest['risk_level']}, db={manifest['has_db_changes']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
