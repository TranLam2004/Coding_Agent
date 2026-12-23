"""Requirement Traceability Checker (0 Token Script).

Verifies 100% coverage of Requirement IDs -> Code (Sidecar AST Symbol + inline // @req(...) & SQL -- @req(...))
-> Tests ([REQ-XX-NNN]).
Auto-detects inline comment requirement from project's A5/03-requirement-id-rules.md.
Generates a clean Markdown or JSON traceability matrix for Output Package (Mục C).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from human_edit_lock import extract_symbol_hashes

INLINE_REQ_RE = re.compile(r"@req\(([^)]+)\)")
TEST_REQ_RE = re.compile(r"\[(REQ-[A-Z0-9]+-\d+)\]")
CODE_EXTS = {".java", ".ts", ".tsx", ".js", ".jsx", ".sql"}


def detect_inline_policy(rules_doc_path: Optional[Path]) -> bool:
    """Auto-detect whether project's A5/03-requirement-id-rules.md mandates inline @req(...) annotations."""
    if not rules_doc_path or not Path(rules_doc_path).exists():
        return False
    text = Path(rules_doc_path).read_text(encoding="utf-8", errors="ignore")
    return bool(re.search(r"@req\(", text) and re.search(r"bắt buộc|mandatory|required", text, re.I))


def check_traceability(
    required_ids: List[str],
    code_files: Dict[str, str],
    test_files: Dict[str, str],
    sidecar: Optional[Dict[str, List[Dict[str, str]]]] = None,
    require_inline_comment: bool = False,
) -> Tuple[bool, List[Dict], List[str]]:
    """Return (passed, matrix_rows, errors)."""
    # 1. Scan inline @req(...) in code files (supports // @req(...) in Java/TS and -- @req(...) in SQL)
    inline_code_map: Dict[str, Set[str]] = {rid: set() for rid in required_ids}
    for rel, txt in code_files.items():
        for m in INLINE_REQ_RE.finditer(txt):
            for tok in m.group(1).split(","):
                rid = tok.strip()
                if rid in inline_code_map:
                    inline_code_map[rid].add(rel)

    # 2. Verify sidecar symbols actually exist via AST symbol extractor
    sidecar_code_map: Dict[str, Set[str]] = {rid: set() for rid in required_ids}
    errors: List[str] = []
    if sidecar:
        for rid, entries in sidecar.items():
            if rid not in sidecar_code_map:
                continue
            for entry in entries:
                f = entry["file"]
                sym = entry["symbol"]
                if f in code_files:
                    ext = Path(f).suffix.lower() or ".java"
                    syms = extract_symbol_hashes(code_files[f], ext=ext)
                    hier_syms = extract_symbol_hashes(code_files[f], ext=ext, hierarchical=True)
                    if sym in syms or sym in hier_syms or sym in code_files[f]:
                        sidecar_code_map[rid].add(f"{f}::{sym}")
                    else:
                        errors.append(f"SIDECAR_MISSING_SYMBOL: {rid} references missing symbol {f}::{sym}")
                else:
                    errors.append(f"SIDECAR_MISSING_FILE: {rid} references missing file {f}")

    # 3. Scan test files for [REQ-XX-NNN]
    test_map: Dict[str, Set[str]] = {rid: set() for rid in required_ids}
    for rel, txt in test_files.items():
        for m in TEST_REQ_RE.finditer(txt):
            rid = m.group(1)
            if rid in test_map:
                test_map[rid].add(rel)

    rows: List[Dict] = []
    for rid in required_ids:
        code_refs = sorted(inline_code_map[rid] | sidecar_code_map[rid])
        if require_inline_comment and not inline_code_map[rid]:
            errors.append(f"MISSING_INLINE_REQ: {rid} requires inline // @req({rid}) or -- @req({rid}) in code")
        if not code_refs:
            errors.append(f"UNMAPPED_CODE: {rid} has no mapped code symbol")
        test_refs = sorted(test_map[rid])
        if not test_refs:
            errors.append(f"UNMAPPED_TEST: {rid} has no test case tagged [{rid}]")
        status = "COVERED" if (code_refs and test_refs and (not require_inline_comment or inline_code_map[rid])) else "MISSING"
        rows.append({"req_id": rid, "code": code_refs, "tests": test_refs, "status": status})

    return (len(errors) == 0), rows, errors


def format_matrix_md(rows: List[Dict]) -> str:
    lines = [
        "| Requirement ID | Code (File / Symbol) | Test Case | Status |",
        "| --- | --- | --- | :---: |",
    ]
    for r in rows:
        c = ", ".join(f"`{x}`" for x in r["code"]) or "—"
        t = ", ".join(f"`{x}`" for x in r["tests"]) or "—"
        lines.append(f"| `{r['req_id']}` | {c} | {t} | **{r['status']}** |")
    return "\n".join(lines)


def _load_tree(root: Optional[Path]) -> Dict[str, str]:
    if not root or not Path(root).exists():
        return {}
    r = Path(root).resolve()
    files: Dict[str, str] = {}
    for p in sorted(r.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in CODE_EXTS:
            continue
        if any(part in ("node_modules", "target", "build", ".git", "dist") for part in p.parts):
            continue
        files[p.relative_to(r).as_posix()] = p.read_text(encoding="utf-8", errors="ignore")
    return files


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Verify 100% Requirement ID -> Code -> Test traceability")
    parser.add_argument("--meta", required=True, help="Path to 00-task-meta.json")
    parser.add_argument("--sidecar", default="", help="Path to traceability-sidecar.json")
    parser.add_argument("--source-root", default="", help="Production source root (Java/TS/SQL)")
    parser.add_argument("--test-root", default="", help="Test source root (JUnit/Vitest)")
    parser.add_argument("--rules-doc", default="", help="Path to A5/03-requirement-id-rules.md")
    parser.add_argument("--no-inline", action="store_true", help="Disable auto-detected inline @req() requirement")
    parser.add_argument("--format", choices=["md", "json"], default="md")
    args = parser.parse_args(argv)

    meta = json.loads(Path(args.meta).read_text(encoding="utf-8"))
    sidecar = json.loads(Path(args.sidecar).read_text(encoding="utf-8")) if args.sidecar and Path(args.sidecar).exists() else {}
    code_files = _load_tree(Path(args.source_root) if args.source_root else None)
    test_files = _load_tree(Path(args.test_root) if args.test_root else None)

    require_inline = False if args.no_inline else detect_inline_policy(Path(args.rules_doc) if args.rules_doc else None)
    ok, rows, errs = check_traceability(
        meta.get("requirement_ids", []),
        code_files,
        test_files,
        sidecar,
        require_inline_comment=require_inline,
    )

    if args.format == "json":
        print(json.dumps({"passed": ok, "require_inline": require_inline, "rows": rows, "errors": errs}, indent=2, ensure_ascii=False))
    else:
        print(format_matrix_md(rows))
        if not ok:
            for e in errs:
                print(f"[TRACE FAIL] {e}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
