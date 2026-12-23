"""Defense-in-Depth Permission Guard (Pre-Tool Runtime Hook + Post-Execution Guard).

Enforces Governance C.3 (Permission Matrix):
- Pre-Tool Hook (--mode pre-tool): Blocks forbidden file writes (shared common modules, src/shared,
  binary keystores, outside Gate 2 allowed_files) and dangerous / git-write shell commands.
- Post-Execution Guard (--mode post): Enforces scope, AST Symbol-Hash Lock, Dependency Whitelist
  (A1/04-allowed-dependencies.json, including pom.xml/package.json diff extraction), and Chunk <= 300 prod LOC (hard cap 350).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from human_edit_lock import verify_lock

DEFAULT_FORBIDDEN_PATHS = [
    "backend/geo-common/*",
    "backend/geo-common/**",
    "frontend/src/shared/*",
    "frontend/src/shared/**",
    ".github/*",
    ".github/**",
    ".env*",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.pem",
    "*.key",
]

DANGEROUS_SHELL_PATTERNS = [
    # Human-Owned Git Policy: block ALL git write/mutation commands (only read-only git status/diff/rev-parse/merge-base/show allowed)
    re.compile(r"\bgit\s+(commit|push|merge(?!-base)|rebase|cherry-pick|reset\s+--hard|worktree\s+add|checkout\s+-b|branch\s+-[dD])\b", re.I),
    re.compile(r"\b(curl|wget|Invoke-WebRequest)\b", re.I),
    re.compile(r"\b(rm\s+-rf\s+/|Remove-Item\s+.*-Recurse\s+C:\\)\b", re.I),
    re.compile(r"\.env\b", re.I),
]


def _norm_path(p: str) -> str:
    return p.replace("\\", "/").lstrip("./")


def check_pre_tool_file_write(
    target_path: str,
    allowed_files: List[str],
    forbidden_paths: Optional[List[str]] = None,
) -> List[str]:
    norm = _norm_path(target_path)
    errors: List[str] = []
    for pat in (forbidden_paths or DEFAULT_FORBIDDEN_PATHS):
        pat_n = _norm_path(pat)
        if fnmatch.fnmatch(norm, pat_n) or (pat_n.endswith("/**") and norm.startswith(pat_n[:-3])):
            errors.append(f"PRE_TOOL_BLOCKED_FORBIDDEN_PATH: '{norm}' matches forbidden pattern '{pat}'")
            return errors
    allowed_norm = {_norm_path(a) for a in allowed_files}
    if allowed_norm and norm not in allowed_norm:
        errors.append(f"PRE_TOOL_BLOCKED_OUT_OF_SCOPE: '{norm}' is not in Gate 2 allowed_files")
    return errors


def check_pre_tool_shell(command: str) -> List[str]:
    errors: List[str] = []
    for pat in DANGEROUS_SHELL_PATTERNS:
        if pat.search(command):
            errors.append(f"PRE_TOOL_BLOCKED_SHELL: Command '{command}' matched forbidden pattern '{pat.pattern}'")
    return errors


def extract_added_deps_from_diff(diff_text: str) -> Tuple[List[str], List[str]]:
    """Extract newly added Maven (groupId:artifactId) and npm package names from a unified git diff."""
    be_deps: List[str] = []
    fe_deps: List[str] = []
    cur_file = ""
    pending_group: Optional[str] = None

    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip()
            pending_group = None
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        content = line[1:].strip()
        if cur_file.endswith("pom.xml"):
            mg = re.search(r"<groupId>([^<]+)</groupId>", content)
            if mg:
                pending_group = mg.group(1).strip()
            ma = re.search(r"<artifactId>([^<]+)</artifactId>", content)
            if ma and pending_group:
                be_deps.append(f"{pending_group}:{ma.group(1).strip()}")
                pending_group = None
        elif cur_file.endswith("package.json"):
            mp = re.match(r'^"(@?[a-zA-Z0-9._/-]+)"\s*:\s*"[^"]+"', content)
            if mp:
                pkg = mp.group(1)
                if pkg not in ("name", "version", "description", "main", "type", "private"):
                    fe_deps.append(pkg)
    return be_deps, fe_deps


def check_dependencies(added_deps: List[str], allowed_deps_path: Path, ecosystem: str = "frontend_npm") -> List[str]:
    cfg = json.loads(allowed_deps_path.read_text(encoding="utf-8"))
    allowed_raw = set(cfg.get(ecosystem, []))
    # For Maven, allow matching both group:artifact and group:artifact:version
    allowed_base = {":".join(a.split(":")[:2]) for a in allowed_raw} if ecosystem == "backend_maven" else allowed_raw
    forbidden_raw = set(cfg.get("explicitly_forbidden", []))
    forbidden_base = {":".join(f.split(":")[:2]) for f in forbidden_raw} | forbidden_raw
    errors: List[str] = []
    for dep in added_deps:
        dep_base = ":".join(dep.split(":")[:2]) if ecosystem == "backend_maven" else dep
        if dep in forbidden_raw or dep_base in forbidden_base:
            errors.append(f"FORBIDDEN_DEPENDENCY: '{dep}' is explicitly forbidden in {ecosystem}")
        elif dep not in allowed_raw and dep_base not in allowed_base:
            errors.append(f"UNAPPROVED_DEPENDENCY: '{dep}' is not in whitelist ({ecosystem})")
    return errors


def check_chunk_size(changed_prod_lines: int, max_loc: int = 300, hard_cap: int = 350) -> List[str]:
    if changed_prod_lines > hard_cap:
        return [f"CHUNK_TOO_LARGE: {changed_prod_lines} prod LOC exceeds hard cap {hard_cap} (target ~{max_loc})"]
    return []


def run_post_guard(
    changed_files: List[str],
    allowed_files: List[str],
    changed_prod_lines: int,
    allowed_deps_path: Optional[Path] = None,
    added_be_deps: Optional[List[str]] = None,
    added_fe_deps: Optional[List[str]] = None,
    lock_data: Optional[Dict] = None,
    current_file_contents: Optional[Dict[str, str]] = None,
    lock_overrides: Optional[List[str]] = None,
    forbidden_paths: Optional[List[str]] = None,
    max_loc: int = 300,
    hard_cap: int = 350,
) -> List[str]:
    errors: List[str] = []
    for f in changed_files:
        errors.extend(check_pre_tool_file_write(f, allowed_files, forbidden_paths=forbidden_paths))
    errors.extend(check_chunk_size(changed_prod_lines, max_loc=max_loc, hard_cap=hard_cap))
    if added_be_deps and allowed_deps_path and allowed_deps_path.exists():
        errors.extend(check_dependencies(added_be_deps, allowed_deps_path, "backend_maven"))
    if added_fe_deps and allowed_deps_path and allowed_deps_path.exists():
        errors.extend(check_dependencies(added_fe_deps, allowed_deps_path, "frontend_npm"))
    if lock_data and current_file_contents is not None:
        errors.extend(verify_lock(lock_data, current_file_contents, lock_overrides))
    return errors


def _collect_git_post_inputs(repo_dir: Path, base_ref: str = "HEAD") -> Tuple[List[str], int, List[str], List[str], Dict[str, str]]:
    """Read-only git diff inspection for --mode post."""
    changed_files: List[str] = []
    prod_loc = 0
    ns = subprocess.run(
        ["git", "diff", "--numstat", base_ref],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    for ln in ns.stdout.splitlines():
        parts = ln.split("\t")
        if len(parts) == 3:
            add_s, del_s, fpath = parts
            norm = _norm_path(fpath)
            changed_files.append(norm)
            is_test_or_gen = any(tok in norm for tok in ("src/test/", "__tests__/", "/generated/", ".test.", ".spec."))
            if not is_test_or_gen and add_s.isdigit():
                prod_loc += int(add_s)

    diff_p = subprocess.run(
        ["git", "diff", "--unified=0", base_ref],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    be_deps, fe_deps = extract_added_deps_from_diff(diff_p.stdout)

    contents: Dict[str, str] = {}
    for rel in changed_files:
        p = repo_dir / rel
        if p.is_file():
            contents[rel] = p.read_text(encoding="utf-8", errors="ignore")
    return changed_files, prod_loc, be_deps, fe_deps, contents


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Pre-Tool & Post-Execution Permission Guard")
    parser.add_argument("--mode", choices=["pre-tool", "post"], required=True)
    parser.add_argument("--file", default="", help="Target file for pre-tool write check")
    parser.add_argument("--shell", default="", help="Shell command for pre-tool check")
    parser.add_argument("--plan", default="", help="Path to gate2-plan.json")
    parser.add_argument("--changed-files", nargs="*", default=[], help="Changed files for post mode")
    parser.add_argument("--changed-loc", type=int, default=0, help="Changed production LOC for post mode")
    parser.add_argument("--repo-dir", default="", help="Git repo root for automatic post-mode diff inspection")
    parser.add_argument("--base-ref", default="HEAD", help="Git base ref for post-mode diff")
    parser.add_argument("--deps-file", default="", help="Path to 04-allowed-dependencies.json")
    parser.add_argument("--added-be-deps", nargs="*", default=[])
    parser.add_argument("--added-fe-deps", nargs="*", default=[])
    parser.add_argument("--lock-file", default="", help="Path to human-edits.lock.json")
    parser.add_argument("--max-loc", type=int, default=300)
    args = parser.parse_args(argv)

    allowed: List[str] = []
    plan_forbidden: Optional[List[str]] = None
    if args.plan and Path(args.plan).exists():
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        for ch in plan.get("chunks", []):
            allowed.extend(ch.get("allowed_files", []))
        if plan.get("forbidden_paths"):
            plan_forbidden = list(set(DEFAULT_FORBIDDEN_PATHS) | set(plan["forbidden_paths"]))

    errors: List[str] = []
    if args.mode == "pre-tool":
        if args.file:
            errors.extend(check_pre_tool_file_write(args.file, allowed, forbidden_paths=plan_forbidden))
        if args.shell:
            errors.extend(check_pre_tool_shell(args.shell))
        if not args.file and not args.shell:
            errors.append("PRE_TOOL_NO_INPUT: Specify --file or --shell.")
    elif args.mode == "post":
        changed_files = list(args.changed_files)
        changed_loc = args.changed_loc
        be_deps = list(args.added_be_deps)
        fe_deps = list(args.added_fe_deps)
        file_contents: Optional[Dict[str, str]] = None

        if args.repo_dir and Path(args.repo_dir).exists():
            g_files, g_loc, g_be, g_fe, g_contents = _collect_git_post_inputs(Path(args.repo_dir), args.base_ref)
            changed_files = sorted(set(changed_files) | set(g_files))
            changed_loc = max(changed_loc, g_loc)
            be_deps = sorted(set(be_deps) | set(g_be))
            fe_deps = sorted(set(fe_deps) | set(g_fe))
            file_contents = g_contents

        lock_data = None
        if args.lock_file and Path(args.lock_file).exists():
            lock_data = json.loads(Path(args.lock_file).read_text(encoding="utf-8"))
            if file_contents is None:
                file_contents = {}
                for entry in lock_data.get("locked_symbols", []):
                    fp = Path(entry["file"])
                    if fp.is_file():
                        file_contents[entry["file"]] = fp.read_text(encoding="utf-8", errors="ignore")

        deps_path = Path(args.deps_file) if args.deps_file else None
        if not changed_files and not be_deps and not fe_deps and lock_data is None and changed_loc == 0:
            errors.append("POST_GUARD_NO_INPUT: Provide --changed-files, --repo-dir, --lock-file, or dependencies to verify.")
        else:
            errors.extend(
                run_post_guard(
                    changed_files=changed_files,
                    allowed_files=allowed,
                    changed_prod_lines=changed_loc,
                    allowed_deps_path=deps_path,
                    added_be_deps=be_deps,
                    added_fe_deps=fe_deps,
                    lock_data=lock_data,
                    current_file_contents=file_contents,
                    forbidden_paths=plan_forbidden,
                    max_loc=args.max_loc,
                    hard_cap=max(args.max_loc + 50, 350),
                )
            )

    if errors:
        for e in errors:
            print(f"[GUARD REJECT] {e}")
        return 1
    print("[GUARD PASS]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
