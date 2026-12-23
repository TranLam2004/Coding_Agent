"""Output Packager (Mục C — 4 Mandatory Parts) & Resumable State Machine (state.json).

Manages:
1. .ai/workspace/<TASK-ID>/state.json:
   INIT | RUNNING | PAUSED_FOR_CONFIRMATION | AWAITING_PLAN_APPROVAL | AWAITING_B1_APPROVAL | RESUMED | COMPLETED | ESCALATED
2. .ai/workspace/<TASK-ID>/output-report.md:
   (1) Diff / Patch summary on feature branch (via read-only git diff --numstat when repo_root mounted)
   (2) Changed File List
   (3) Mapping Requirement ID -> Code -> Test
   (4) Danh sách điểm 'Cần xác nhận' (Open Questions)
"""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from req_trace_checker import format_matrix_md

VALID_STATES = {
    "INIT",
    "RUNNING",
    "PAUSED_FOR_CONFIRMATION",
    "AWAITING_PLAN_APPROVAL",
    "AWAITING_B1_APPROVAL",
    "RESUMED",
    "COMPLETED",
    "ESCALATED",
}


def save_state(
    workspace_dir: Path,
    task_id: str,
    status: str,
    current_phase: str,
    current_chunk: Optional[str] = None,
    open_questions: Optional[List[str]] = None,
    completed_phases: Optional[List[str]] = None,
) -> Dict:
    assert status in VALID_STATES, f"Invalid state: {status}"
    workspace_dir.mkdir(parents=True, exist_ok=True)
    state_file = workspace_dir / "state.json"
    prev = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    done = list(completed_phases if completed_phases is not None else prev.get("completed_phases", []))
    state = {
        "task_id": task_id,
        "status": status,
        "current_phase": current_phase,
        "current_chunk": current_chunk,
        "completed_phases": done,
        "open_questions": open_questions if open_questions is not None else prev.get("open_questions", []),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def resume_state(workspace_dir: Path) -> Dict:
    state_file = workspace_dir / "state.json"
    if not state_file.exists():
        raise FileNotFoundError(f"state.json not found in {workspace_dir}")
    state = json.loads(state_file.read_text(encoding="utf-8"))
    if state["status"] not in ("PAUSED_FOR_CONFIRMATION", "AWAITING_PLAN_APPROVAL", "AWAITING_B1_APPROVAL", "ESCALATED"):
        return state
    state["status"] = "RESUMED"
    state["open_questions"] = []
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def collect_real_git_changed_files(repo_dir: Path, base_ref: str = "HEAD") -> List[Dict[str, str]]:
    """Collect real changed files and LOC (+/-) from git via strictly read-only git commands."""
    repo = Path(repo_dir).resolve()
    if not (repo / ".git").exists():
        return []

    status_map: Dict[str, str] = {}
    ns_proc = subprocess.run(
        ["git", "diff", "--name-status", base_ref],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    code_map = {"A": "ADD", "M": "MODIFY", "D": "DELETE", "R": "RENAME"}
    for ln in ns_proc.stdout.splitlines():
        parts = ln.split("\t")
        if len(parts) >= 2:
            st_code = code_map.get(parts[0][0].upper(), "MODIFY")
            status_map[parts[-1].replace("\\", "/")] = st_code

    rows: List[Dict[str, str]] = []
    num_proc = subprocess.run(
        ["git", "diff", "--numstat", base_ref],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    for ln in num_proc.stdout.splitlines():
        parts = ln.split("\t")
        if len(parts) == 3:
            add_s, del_s, fpath = parts
            norm = fpath.replace("\\", "/")
            rows.append({
                "status": status_map.get(norm, "MODIFY"),
                "path": norm,
                "loc": f"+{add_s}/-{del_s}",
            })
    return rows


def build_output_report(
    workspace_dir: Path,
    task_id: str,
    branch_name: str,
    changed_files: List[Dict[str, str]],
    trace_rows: List[Dict],
    open_questions: Optional[List[str]] = None,
    verify_summary: str = "PASS 100%",
) -> Path:
    workspace_dir.mkdir(parents=True, exist_ok=True)
    file_lines = [
        "| Status | File | LOC (+/-) |",
        "| :---: | --- | :---: |",
    ]
    for f in changed_files:
        file_lines.append(f"| `{f.get('status', 'MODIFY')}` | `{f['path']}` | `{f.get('loc', '~')}` |")

    q_list = open_questions or []
    q_md = "Không có điểm Cần xác nhận." if not q_list else "\n".join(f"- {q}" for q in q_list)

    report = (
        f"# Output Package (Mục C) — `{task_id}`\n\n"
        f"## 1. Diff / Patch trên Branch\n"
        f"- **Branch:** `{branch_name}`\n"
        f"- **Verification Status:** `{verify_summary}`\n\n"
        f"## 2. Danh sách File Thay đổi ({len(changed_files)} files)\n\n"
        + "\n".join(file_lines)
        + "\n\n## 3. Bảng Mapping Requirement ID → Code → Test\n\n"
        + format_matrix_md(trace_rows)
        + "\n\n## 4. Danh sách Điểm Cần Xác Nhận\n\n"
        + q_md
        + "\n"
    )
    out_path = workspace_dir / "output-report.md"
    out_path.write_text(report, encoding="utf-8")
    return out_path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Manage state.json or build Mục C output-report.md")
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    if args.resume:
        st = resume_state(Path(args.workspace))
        print(json.dumps(st, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
