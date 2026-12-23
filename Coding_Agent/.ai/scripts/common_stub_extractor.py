"""Hybrid Common API Stub Extractor (BE + FE, 0 Token Script).

- BE Common Stub: Extracts compact public class/method/annotation signatures from:
  1) .java sources or -sources.jar (preferred),
  2) fallback `javap -public` for compiled .jar bytecode,
  3) or existing curated public API markdown doc (compact signature extraction + @Deprecated guard).
- FE Shared Stub: Extracts exported TypeScript interfaces/props/functions from
  .d.ts / .ts files or compact curated FE shared components doc.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import zipfile
from pathlib import Path
from typing import List, Optional


JAVA_SIG_RE = re.compile(
    r"^\s*(?:@Deprecated\b.*|public\s+(?:abstract\s+|final\s+|static\s+)?(?:class|interface|enum|record|@interface)\s+\w+.*|public\s+[\w<>\[\], ?]+\s+\w+\s*\([^)]*\).*)$",
    re.MULTILINE,
)

TS_EXPORT_RE = re.compile(
    r"^\s*export\s+(?:interface|type|const|function)\s+\w+.*$",
    re.MULTILINE,
)


def extract_be_stub_from_java_text(text: str, source_name: str) -> str:
    sigs = [m.group(0).strip().rstrip("{").strip() for m in JAVA_SIG_RE.finditer(text)]
    if not sigs:
        return ""
    return f"### `{source_name}`\n```java\n" + "\n".join(sigs) + "\n```\n"


def extract_be_stub_from_jar(jar_path: Path) -> str:
    """Hybrid extraction: prefers .java inside -sources.jar, falls back to javap for .class bytecode."""
    sections: List[str] = []
    with zipfile.ZipFile(jar_path, "r") as zf:
        java_entries = [n for n in zf.namelist() if n.endswith(".java") and "/internal/" not in n]
        if java_entries:
            for name in sorted(java_entries):
                txt = zf.read(name).decode("utf-8", errors="ignore")
                sec = extract_be_stub_from_java_text(txt, name)
                if sec:
                    sections.append(sec)
            return "\n".join(sections)

        class_entries = [
            n[:-6].replace("/", ".")
            for n in zf.namelist()
            if n.endswith(".class") and "$" not in n and "/internal/" not in n
        ]
        if class_entries:
            try:
                out = subprocess.check_output(
                    ["javap", "-public", "-cp", str(jar_path), *class_entries[:50]],
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                return f"### Bytecode Stub (`{jar_path.name}` via `javap`)\n```java\n{out.strip()}\n```\n"
            except Exception:
                return f"<!-- javap unavailable; listed {len(class_entries)} public classes from {jar_path.name} -->\n"
    return ""


def _compact_markdown_api_doc(md_text: str) -> str:
    """Compress markdown API reference keeping headings, tables, code signatures & bullet specs while removing verbose prose."""
    out: List[str] = []
    in_code = False
    for raw in md_text.splitlines():
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
            out.append(raw)
            continue
        if in_code:
            # Skip purely decorative blank lines inside code examples
            if s:
                out.append(raw)
            continue
        if s.startswith(("#", "|", "-", "*")) or "@Deprecated" in s or "LegacyResponse" in s:
            out.append(raw)
    return "\n".join(out).strip()


def extract_be_stub(project_root: Path, jar_path: Optional[Path] = None, compact: bool = False) -> str:
    if jar_path and jar_path.exists():
        return extract_be_stub_from_jar(jar_path)
    doc_path = project_root / "docs" / "A3-common-framework" / "01-common-public-api.md"
    rel_path = project_root / "docs" / "A3-common-framework" / "03-version-and-release-notes.md"
    parts: List[str] = ["# Extracted BE Common API Stub (0-Token)\n"]
    if doc_path.exists():
        txt = doc_path.read_text(encoding="utf-8")
        parts.append(_compact_markdown_api_doc(txt) if compact else txt)
    if rel_path.exists():
        rtxt = rel_path.read_text(encoding="utf-8")
        parts.append("\n## Deprecated / Breaking Changes Guard\n" + (_compact_markdown_api_doc(rtxt) if compact else rtxt))
    return "\n".join(parts)


def extract_fe_stub(project_root: Path, ts_dir: Optional[Path] = None, compact: bool = False) -> str:
    parts: List[str] = ["# Extracted FE Shared Component Stub (0-Token)\n"]
    if ts_dir and ts_dir.exists():
        for tf in sorted(ts_dir.rglob("*.ts*")):
            txt = tf.read_text(encoding="utf-8", errors="ignore")
            exports = [m.group(0).strip() for m in TS_EXPORT_RE.finditer(txt)]
            if exports:
                parts.append(f"### `{tf.name}`\n```ts\n" + "\n".join(exports) + "\n```\n")
        return "\n".join(parts)
    doc_path = project_root / "docs" / "A3-common-framework" / "05-fe-shared-components.md"
    if doc_path.exists():
        txt = doc_path.read_text(encoding="utf-8")
        parts.append(_compact_markdown_api_doc(txt) if compact else txt)
    return "\n".join(parts)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Extract compact BE & FE Common Stubs")
    parser.add_argument("--project-root", default="../Requirement")
    parser.add_argument("--scope", choices=["be", "fe", "all"], default="all")
    parser.add_argument("--jar", default="", help="Optional path to Common .jar / -sources.jar")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--out-dir", default=".ai/workspace/stubs")
    args = parser.parse_args(argv)

    proj = Path(args.project_root).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.scope in ("be", "all"):
        be_stub = extract_be_stub(proj, Path(args.jar) if args.jar else None, compact=args.compact)
        (out_dir / "be-common-stub.md").write_text(be_stub, encoding="utf-8")
    if args.scope in ("fe", "all"):
        fe_stub = extract_fe_stub(proj, compact=args.compact)
        (out_dir / "fe-shared-stub.md").write_text(fe_stub, encoding="utf-8")
    print(f"Stubs extracted to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
