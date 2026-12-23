"""AST Symbol-Hash Human-Edit Lock (0 Token Script).

Instead of fragile line-range locks (which break on added imports or auto-format),
extracts Java / TypeScript method & function symbols structurally (overload-safe via
hierarchical `Class/method[idx]` when overloaded), normalizes whitespace, and hashes
each symbol body with SHA-256.
Works automatically from Round 1 via read-only `git merge-base <base> HEAD` as well as MR re-patch rounds.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_AGENT_ROOT = Path(__file__).resolve().parents[2]
if str(_AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(_AGENT_ROOT))

# Matches Java methods or TypeScript/JS functions & exported arrow functions (fallback only)
SYMBOL_HEADER_RE = re.compile(
    r"(?:public|protected|private)\s+(?:static\s+|final\s+|synchronized\s+)*"
    r"[\w<>\[\], ?]+\s+([a-zA-Z_]\w*)\s*\([^;{]*\)\s*(?:throws\s+[\w,\s]+)?\{"
    r"|(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z_]\w*)\s*\([^;{]*\)\s*(?::\s*[\w<>|\[\]\s]+)?\{"
    r"|(?:export\s+)?const\s+([a-zA-Z_]\w*)\s*=\s*(?:async\s+)?\([^;{]*\)\s*(?::\s*[\w<>|\[\]\s]+)?=>\s*\{",
    re.MULTILINE,
)

LOCK_EXTS = {".java", ".ts", ".tsx", ".js", ".jsx"}


def _normalize_code(text: str) -> str:
    """Strip comments and normalize whitespace around tokens/punctuation so auto-formatters don't change the hash."""
    no_comments = re.sub(r"//[^\n]*", "", text)
    no_comments = re.sub(r"/\*[\s\S]*?\*/", "", no_comments)
    collapsed = re.sub(r"\s+", " ", no_comments).strip()
    return re.sub(r"\s*([(){}\[\];,.=])\s*", r"\1", collapsed)


def extract_symbol_hashes(code: str, ext: str = ".java", hierarchical: bool = False) -> Dict[str, str]:
    """Return {symbol_key: sha256(normalized_body)} using native AST (overload-safe, brace-in-string immune)."""
    try:
        from lamt1_agent_coding.engines._ast_core import extract_method_bodies_ast

        eff_ext = ext
        if ext == ".java" and ("export " in code or "=>" in code or "function " in code):
            eff_ext = ".tsx"
        ast_bodies = extract_method_bodies_ast(eff_ext, code, hierarchical=hierarchical)
        if ast_bodies:
            return {
                name: hashlib.sha256(_normalize_code(body).encode("utf-8")).hexdigest()
                for name, body in ast_bodies.items()
            }
    except Exception:
        pass

    symbols: Dict[str, str] = {}
    for m in SYMBOL_HEADER_RE.finditer(code):
        name = m.group(1) or m.group(2) or m.group(3)
        if not name or name in ("if", "for", "while", "switch", "catch"):
            continue
        start_brace = m.end() - 1
        depth = 0
        end_idx = start_brace
        for i in range(start_brace, len(code)):
            ch = code[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end_idx = i + 1
                    break
        body = code[m.start() : end_idx]
        norm = _normalize_code(body)
        symbols[name] = hashlib.sha256(norm.encode("utf-8")).hexdigest()
    return symbols


def build_lock_for_files(file_symbol_specs: List[Tuple[str, str, List[str]]]) -> Dict:
    """Build human-edits.lock.json payload from [(rel_path, code_text, [locked_symbol_names])]."""
    locks: List[Dict] = []
    for rel_path, code_text, target_symbols in file_symbol_specs:
        ext = Path(rel_path).suffix.lower() or ".java"
        hashes = extract_symbol_hashes(code_text, ext=ext)
        hier_hashes = extract_symbol_hashes(code_text, ext=ext, hierarchical=True)
        for sym in target_symbols:
            if sym in hashes:
                locks.append({"file": rel_path, "symbol": sym, "ast_sha256": hashes[sym]})
            elif sym in hier_hashes:
                locks.append({"file": rel_path, "symbol": sym, "ast_sha256": hier_hashes[sym]})
    return {"version": "2.0", "lock_type": "ast-symbol-hash", "locked_symbols": locks}


def build_lock_from_git_merge_base(repo_dir: Path, base_branch: str = "develop") -> Dict:
    """Build AST Symbol-Hash Lock automatically from Round 1 using read-only `git merge-base <base> HEAD`."""
    repo = Path(repo_dir).resolve()
    mb_proc = subprocess.run(
        ["git", "merge-base", base_branch, "HEAD"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    base_ref = mb_proc.stdout.strip() if mb_proc.returncode == 0 and mb_proc.stdout.strip() else "HEAD"

    # Diff both committed branch edits (merge-base..HEAD) and uncommitted working-tree edits
    diff_proc = subprocess.run(
        ["git", "diff", "--name-only", base_ref],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    changed_paths = [
        ln.strip().replace("\\", "/")
        for ln in diff_proc.stdout.splitlines()
        if ln.strip() and Path(ln.strip()).suffix.lower() in LOCK_EXTS
    ]

    specs: List[Tuple[str, str, List[str]]] = []
    for rel in sorted(set(changed_paths)):
        cur_p = repo / rel
        if not cur_p.is_file():
            continue
        ext = cur_p.suffix.lower()
        cur_text = cur_p.read_text(encoding="utf-8", errors="ignore")
        cur_hashes = extract_symbol_hashes(cur_text, ext=ext)

        base_show = subprocess.run(
            ["git", "show", f"{base_ref}:{rel}"],
            cwd=str(repo),
            capture_output=True,
            text=True,
            check=False,
        )
        base_hashes = extract_symbol_hashes(base_show.stdout, ext=ext) if base_show.returncode == 0 else {}
        changed_syms = [s for s, h in cur_hashes.items() if base_hashes.get(s) != h]
        if changed_syms:
            specs.append((rel, cur_text, changed_syms))

    lock = build_lock_for_files(specs)
    lock["base_ref"] = base_ref
    lock["base_branch"] = base_branch
    return lock


def verify_lock(lock_data: Dict, current_files: Dict[str, str], allowed_overrides: Optional[List[str]] = None) -> List[str]:
    """Verify no locked symbol was modified unless explicitly listed in allowed_overrides ('file::symbol')."""
    overrides = set(allowed_overrides or [])
    violations: List[str] = []
    for entry in lock_data.get("locked_symbols", []):
        rel = entry["file"]
        sym = entry["symbol"]
        expected = entry["ast_sha256"]
        if f"{rel}::{sym}" in overrides:
            continue
        if rel not in current_files:
            continue
        ext = Path(rel).suffix.lower() or ".java"
        cur_hashes = extract_symbol_hashes(current_files[rel], ext=ext)
        hier_hashes = extract_symbol_hashes(current_files[rel], ext=ext, hierarchical=True)
        actual = cur_hashes.get(sym) or hier_hashes.get(sym)
        if actual is None:
            violations.append(f"HUMAN_EDIT_DELETED: {rel}::{sym} was removed or renamed")
        elif actual != expected:
            violations.append(
                f"HUMAN_EDIT_OVERWRITTEN: {rel}::{sym} AST hash changed (expected {expected[:10]}, got {actual[:10]})"
            )
    return violations


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build or verify AST Symbol-Hash Human-Edit Lock")
    parser.add_argument("--file", default="", help="Single source file to inspect")
    parser.add_argument("--symbols", nargs="+", default=[], help="Symbol names to lock")
    parser.add_argument("--repo", default="", help="Git repo root for automatic merge-base lock generation")
    parser.add_argument("--base-branch", default="develop", help="Base branch for git merge-base")
    parser.add_argument("--out", default="", help="Output lock JSON path")
    args = parser.parse_args(argv)

    if args.repo:
        lock = build_lock_from_git_merge_base(Path(args.repo), base_branch=args.base_branch)
    elif args.file:
        p = Path(args.file)
        code = p.read_text(encoding="utf-8")
        hashes = extract_symbol_hashes(code, ext=p.suffix.lower() or ".java")
        targets = args.symbols or list(hashes.keys())
        lock = build_lock_for_files([(str(p), code, targets)])
    else:
        raise SystemExit("Specify --file or --repo")

    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(lock, indent=2), encoding="utf-8")
    else:
        print(json.dumps(lock, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
