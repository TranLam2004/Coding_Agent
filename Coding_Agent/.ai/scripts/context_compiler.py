"""JIT Scoped Context Compiler + Enterprise Secret/PII Guard + StackManifest (0 Token Script).

Compiles an isolated context packet JUST-IN-TIME right before invoking a single skill:
- Reads .ai/registry.json (keeps project docs 100% clean, zero AI metadata pollution).
- Enforces Zero Context Bleed (never includes blocked_docs) AND domain-scoped section slicing
  (strips Frontend sections from mixed docs for BE skills and Backend sections for FE skills).
- Slices DDL via schema_indexer.py (only relevant tables).
- Uses common_stub_extractor.py compact stubs for A3 BE/FE Common docs.
- Slices 04-gate2-implementation-plan.json to ONLY the active chunk_id / skill domain.
- Compacts OpenAPI YAML to lossless BE API Contract Digest (~75% reduction) for BE and
  injects Wave 1 generated TypeScript types/client + endpoint index for FE.
- Compacts business glossary JSON to concise TSV filtered by task relevance.
- Injects version-pinned StackManifest (from pom.xml/package.json when repo_root mounted) & LamT1CodeMapEngine skeleton.
- Scrubs Secrets / API keys / JWTs / Passwords / Encoded creds via LamT1SecretGuard (Shannon entropy + multi-pass decode).
- Detects & embeds Wireframe image attachment paths (PNG/JPG/SVG/PDF) for multimodal FE/Gate 1 skills.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from common_stub_extractor import extract_be_stub, extract_fe_stub
from manifest_builder import resolve_task_dir
from schema_indexer import index_schema_sql, slice_tables_for_text

_AGENT_ROOT = Path(__file__).resolve().parents[2]
if str(_AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(_AGENT_ROOT))

WIREFRAME_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".pdf"}

SKILL_DOMAIN_MAP = {
    "db-migration-generator": "database",
    "backend-generator": "backend",
    "frontend-generator": "frontend",
    "test-generator": "testing",
}

_FE_ONLY_HEADING_RE = re.compile(r"\b(?:frontend|react|eslint|prettier|vitest|fe\s+stack|client\s+state)\b", re.I)
_BE_ONLY_HEADING_RE = re.compile(r"\b(?:backend|java|spring|maven|checkstyle|archunit|flyway|postgresql|be\s+stack|sonar)\b", re.I)


def scrub_secrets(text: str, rel_path: str = "", include_pii: bool = False) -> Tuple[str, int]:
    """Redact secrets/credentials before sending text to an LLM via LamT1SecretGuard."""
    from lamt1_agent_coding.engines.secret_guard import LamT1SecretGuard

    return LamT1SecretGuard().scrub_text(text, rel_path=rel_path, include_pii=include_pii)


def extract_stack_manifest(repo_root: Optional[Path]) -> Optional[Dict[str, str]]:
    """Version-pin JDK, Spring Boot, React, TypeScript from real pom.xml & package.json."""
    if not repo_root or not Path(repo_root).exists():
        return None
    root = Path(repo_root).resolve()
    pinned: Dict[str, str] = {}

    for pom in sorted(root.rglob("pom.xml"))[:3]:
        if any(p in ("target", "node_modules", ".git") for p in pom.parts):
            continue
        txt = pom.read_text(encoding="utf-8", errors="ignore")
        m_sb = re.search(r"<artifactId>spring-boot-starter-parent</artifactId>\s*<version>([^<]+)</version>", txt, re.S)
        if m_sb:
            pinned["spring_boot"] = m_sb.group(1).strip()
        m_jdk = re.search(r"<java\.version>([^<]+)</java\.version>", txt)
        if m_jdk:
            pinned["java"] = m_jdk.group(1).strip()
        if "jakarta.persistence" in txt or (pinned.get("spring_boot", "").startswith("3.")):
            pinned["jakarta_namespace"] = "jakarta.*"

    for pkg in sorted(root.rglob("package.json"))[:3]:
        if any(p in ("node_modules", "dist", "build", ".git") for p in pkg.parts):
            continue
        try:
            data = json.loads(pkg.read_text(encoding="utf-8", errors="ignore"))
            deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})}
            for k in ("react", "typescript", "@tanstack/react-query", "antd", "zod", "vitest"):
                if k in deps and k not in pinned:
                    pinned[k] = str(deps[k])
        except Exception:
            continue

    return pinned or None


def _slice_plan_json(raw_json: str, skill_id: str, chunk_id: Optional[str]) -> str:
    """Keep ONLY the active chunk (or skill-relevant chunks) + top-level plan guardrails."""
    try:
        plan = json.loads(raw_json)
    except Exception:
        return raw_json
    chunks = plan.get("chunks")
    if not isinstance(chunks, list) or not chunks:
        return raw_json

    selected = chunks
    if chunk_id:
        exact = [c for c in chunks if c.get("chunk_id") == chunk_id or c.get("id") == chunk_id]
        if exact:
            selected = exact
    elif skill_id in SKILL_DOMAIN_MAP:
        dom = SKILL_DOMAIN_MAP[skill_id]
        matched = [
            c for c in chunks
            if str(c.get("domain", "")).lower() in (dom, "fullstack-low-risk")
        ]
        if matched:
            selected = matched

    compact_plan = {
        "task_id": plan.get("task_id"),
        "risk_level": plan.get("risk_level"),
        "max_loc_per_chunk": plan.get("max_loc_per_chunk", 300),
        "forbidden_paths": plan.get("forbidden_paths", []),
        "chunks": selected,
    }
    return json.dumps(compact_plan, separators=(",", ":"), ensure_ascii=False)


def _slice_markdown_for_domain(text: str, domain: Optional[str]) -> str:
    """Remove opposite-domain `##` sections from mixed BE+FE documents (zero cross-domain token bleed)."""
    if domain not in ("backend", "frontend"):
        return text
    out: List[str] = []
    skip_section = False
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith("## "):
            heading = s[3:]
            if domain == "backend":
                skip_section = bool(_FE_ONLY_HEADING_RE.search(heading)) and not bool(_BE_ONLY_HEADING_RE.search(heading))
            else:
                skip_section = bool(_BE_ONLY_HEADING_RE.search(heading)) and not bool(_FE_ONLY_HEADING_RE.search(heading))
        if not skip_section:
            out.append(raw)
    return "\n".join(out)


def _compact_markdown_doc(text: str, strip_non_code_prose: bool = False) -> str:
    """Compress markdown spacing while preserving 100% of headings, rules, tables & code blocks."""
    lines = [ln.rstrip() for ln in text.splitlines()]
    out: List[str] = []
    in_code = False
    blank_run = 0
    for ln in lines:
        s = ln.strip()
        if s.startswith("```"):
            in_code = not in_code
            out.append(ln)
            blank_run = 0
            continue
        if in_code:
            if s:
                out.append(ln)
            continue
        if s == "---" or s.startswith("> **Owner:**"):
            continue
        if strip_non_code_prose and s and not s.startswith(("#", "|", "-", "*")):
            continue
        if not s:
            blank_run += 1
            if blank_run <= 1 and not strip_non_code_prose:
                out.append("")
        else:
            blank_run = 0
            out.append(ln)
    return "\n".join(out).strip()


def _compact_glossary_json(raw_json: str, task_text: str) -> str:
    """Compress 02-business-glossary.json to concise 1-line-per-term mapping filtered by task relevance."""
    try:
        data = json.loads(raw_json)
        terms = data.get("terms")
        if not isinstance(terms, list):
            return raw_json
        low_task = task_text.lower()
        matched = [
            t for t in terms
            if any(
                str(v).lower() in low_task
                for k, v in t.items()
                if isinstance(v, str) and len(v) >= 3 and k in ("business_term_en", "code_entity", "code_field", "code_enum", "db_table", "db_column", "fe_feature")
            )
        ]
        selected = matched or terms
        lines = ["| Term | Code | DB | Notes |", "| --- | --- | --- | --- |"]
        for t in selected:
            term = t.get("business_term_en") or t.get("business_term_vi", "")
            code = t.get("code_entity") or t.get("code_field") or t.get("code_enum") or t.get("fe_feature", "")
            db = t.get("db_table") or t.get("db_column", "")
            note = t.get("format") or t.get("data_type") or t.get("ref_table") or (", ".join(t["values"]) if isinstance(t.get("values"), list) else t.get("api_path", ""))
            lines.append(f"| {term} | `{code}` | `{db}` | {note} |")
        return "\n".join(lines)
    except Exception:
        return raw_json


def _summarize_openapi_endpoints(yaml_text: str) -> str:
    """Compact endpoint summary for FE when generated api-types.ts + api-client.ts are already attached."""
    try:
        from lamt1_agent_coding.engines.contract_engine import LamT1ContractEngine

        parsed = LamT1ContractEngine().parse_openapi(yaml_text)
        lines = ["| Method | Path | OperationId | Request | Response |", "| :---: | --- | --- | --- | --- |"]
        for op in parsed["operations"]:
            lines.append(
                f"| `{op['method']}` | `{op['path']}` | `{op['operationId']}` | `{op.get('requestRef') or '—'}` | `{op.get('responseRef') or op.get('responseTs')}` |"
            )
        return "\n".join(lines)
    except Exception:
        return yaml_text


def _render_compact_be_openapi(yaml_text: str) -> str:
    try:
        from lamt1_agent_coding.engines.contract_engine import LamT1ContractEngine

        return LamT1ContractEngine().render_compact_be_contract(yaml_text)
    except Exception:
        return yaml_text


def compile_jit_packet(
    agent_root: Path,
    skill_id: str,
    task_id: str,
    include_optional: bool = False,
    chunk_id: Optional[str] = None,
    project_root: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    compact_mode: bool = True,
    include_references: Optional[List[str]] = None,
    include_all_references: bool = False,
    record_telemetry: bool = False,
) -> Dict:
    if str(agent_root.resolve()) not in sys.path:
        sys.path.insert(0, str(agent_root.resolve()))
    from lamt1_agent_coding.engines.code_map import LamT1CodeMapEngine
    from lamt1_agent_coding.engines.protocol_engine import LamT1ProtocolEngine

    registry = json.loads((agent_root / ".ai" / "registry.json").read_text(encoding="utf-8"))
    if skill_id not in registry["skills"]:
        raise ValueError(f"Unknown canonical skill_id: {skill_id}")

    skill_cfg = registry["skills"][skill_id]
    domain = SKILL_DOMAIN_MAP.get(skill_id)
    proj_root = (project_root or (agent_root / registry["project_root_rel"])).resolve()
    task_dir = resolve_task_dir(proj_root, task_id)
    ws_dir = agent_root / ".ai" / "workspace" / task_id
    gen_dir = ws_dir / "generated"
    has_generated_ts = (gen_dir / "api-types.ts").exists() and (gen_dir / "api-client.ts").exists()

    # Read task inputs first (used for DDL slicing, glossary filtering, focus files, and wireframes)
    task_sections: List[str] = []
    combined_task_text = ""
    included_files: List[str] = []
    focus_files: List[str] = []

    for fname in skill_cfg.get("task_inputs", []):
        tp = task_dir / fname
        if not tp.exists():
            continue
        raw = tp.read_text(encoding="utf-8")
        combined_task_text += "\n" + raw
        included_files.append(f"tasks/{task_dir.name}/{fname}")

        if fname == "04-gate2-implementation-plan.json":
            sliced_plan = _slice_plan_json(raw, skill_id, chunk_id) if compact_mode else raw
            try:
                for ch in json.loads(sliced_plan).get("chunks", []):
                    focus_files.extend(ch.get("allowed_files", []))
            except Exception:
                pass
            task_sections.append(f"## Task Input (Sliced Plan): `{fname}`\n```json\n{sliced_plan}\n```")
        elif fname == "05-api-spec-openapi.yaml" and skill_id == "frontend-generator" and has_generated_ts and compact_mode:
            summary_md = _summarize_openapi_endpoints(raw)
            task_sections.append(f"## Task Input (Endpoint Index — Full Types Attached Below): `{fname}`\n{summary_md}")
        elif fname == "05-api-spec-openapi.yaml" and skill_id == "backend-generator" and compact_mode:
            be_digest = _render_compact_be_openapi(raw)
            task_sections.append(f"## Task Input (Compact BE OpenAPI Contract): `{fname}`\n{be_digest}")
        else:
            body = _compact_markdown_doc(raw) if compact_mode and fname.endswith(".md") else raw
            task_sections.append(f"## Task Input: `{fname}`\n{body}")

    # Inject Wave 1 Generated TypeScript Contract directly into FE packet (0-token contract alignment)
    if skill_id == "frontend-generator" and has_generated_ts:
        types_txt = (gen_dir / "api-types.ts").read_text(encoding="utf-8")
        client_txt = (gen_dir / "api-client.ts").read_text(encoding="utf-8")
        task_sections.append(
            f"## Wave 1 Generated TS Contract (0-Token — DO NOT HAND-WRITE DTOs)\n"
            f"```ts\n{types_txt.strip()}\n\n{client_txt.strip()}\n```"
        )

    # Collect allowed project docs strictly from registry.json
    doc_list = list(skill_cfg.get("docs", []))
    if include_optional:
        doc_list.extend(skill_cfg.get("optional_docs", []))

    blocked = set(skill_cfg.get("blocked_docs", []))
    doc_sections: List[str] = []
    be_stub_injected = False
    is_coder = skill_id in ("backend-generator", "frontend-generator", "db-migration-generator")

    for rel in doc_list:
        assert rel not in blocked, f"Registry violation: {rel} is blocked for {skill_id}"
        dp = proj_root / rel
        if not dp.exists():
            continue
        included_files.append(rel)

        if rel.endswith("01-current-schema.sql"):
            idx = index_schema_sql(dp)
            sliced = slice_tables_for_text(idx, combined_task_text)
            doc_sections.append(f"## Project Doc (Sliced DDL): `{rel}`\n```sql\n{sliced}\n```")
        elif rel.endswith("01-common-public-api.md") and compact_mode:
            stub_md = extract_be_stub(proj_root, compact=True)
            doc_sections.append(f"## Project Doc (Compact BE Common Stub): `{rel}`\n{stub_md}")
            be_stub_injected = True
        elif rel.endswith("03-version-and-release-notes.md") and be_stub_injected and compact_mode:
            continue
        elif rel.endswith("05-fe-shared-components.md") and compact_mode:
            stub_md = extract_fe_stub(proj_root, compact=True)
            doc_sections.append(f"## Project Doc (Compact FE Shared Stub): `{rel}`\n{stub_md}")
        elif rel.endswith("02-business-glossary.json") and compact_mode:
            glos_md = _compact_glossary_json(dp.read_text(encoding="utf-8"), combined_task_text)
            doc_sections.append(f"## Project Doc (Scoped Glossary): `{rel}`\n{glos_md}")
        elif rel.startswith("governance/") and is_coder and compact_mode:
            raw_doc = dp.read_text(encoding="utf-8")
            body = _compact_markdown_doc(raw_doc, strip_non_code_prose=True)
            doc_sections.append(f"## Governance Digest: `{rel}`\n{body}")
        else:
            raw_doc = dp.read_text(encoding="utf-8")
            if compact_mode and rel.endswith(".md"):
                raw_doc = _slice_markdown_for_domain(raw_doc, domain)
                strip_prose = "golden-sample-customer/" in rel or rel.endswith("02-usage-guide-and-samples.md")
                body = _compact_markdown_doc(raw_doc, strip_non_code_prose=strip_prose)
            else:
                body = raw_doc
            doc_sections.append(f"## Project Doc: `{rel}`\n{body}")

    # Discover multimodal wireframe attachments if present in task_dir
    wireframe_files = [
        str(f) for f in sorted(task_dir.rglob("*")) if f.is_file() and f.suffix.lower() in WIREFRAME_EXTS
    ]

    protocol_section = LamT1ProtocolEngine().render_protocol_block(skill_id)
    extra_sections: List[str] = [protocol_section]

    stack_manifest = extract_stack_manifest(Path(repo_root)) if repo_root else None
    if stack_manifest:
        extra_sections.append(
            "## Pinned StackManifest (Extracted from pom.xml / package.json)\n```json\n"
            + json.dumps(stack_manifest, indent=2)
            + "\n```"
        )

    if wireframe_files and skill_id in ("gate1-qa-analyzer", "frontend-generator", "gate2-planner"):
        wf_lines = "\n".join(f"- `{wf}`" for wf in wireframe_files)
        extra_sections.append(f"## Multimodal Wireframe Attachments\n{wf_lines}")

    if repo_root and Path(repo_root).exists():
        from lamt1_agent_coding.engines.code_map import LamT1SchemaGraph

        cache_db = agent_root / ".ai" / "workspace" / ".cache" / "codemap.sqlite"
        cm = LamT1CodeMapEngine()
        code_map_md = cm.build_repo_map(
            Path(repo_root),
            focus_files=focus_files or None,
            max_chars=3000,
            cache_path=cache_db,
        )
        extra_sections.append(code_map_md)
        if skill_id == "gate2-planner" and focus_files:
            impact = cm.impact_subgraph(Path(repo_root), focus_files, hops=2)
            if impact["impacted_files"]:
                extra_sections.append(
                    "## LamT1 Blast-Radius Impact Subgraph (2-Hop + Interface Dispatch)\n```json\n"
                    + json.dumps(
                        {
                            "impacted_files": impact["impacted_files"][:30],
                            "via_locations": impact["via_locations"][:20],
                        },
                        indent=2,
                    )
                    + "\n```"
                )
        if skill_id in ("gate2-planner", "db-migration-generator"):
            schema_sql = proj_root / "docs" / "A4-database" / "01-current-schema.sql"
            sg = LamT1SchemaGraph().build_graph(
                java_root=Path(repo_root),
                sql_paths=[p for p in (schema_sql, Path(repo_root)) if p.exists()],
            )
            if sg["entity_to_table"] or sg["table_fk_edges"]:
                extra_sections.append(
                    "## LamT1 Entity <-> PostgreSQL Schema Graph\n```json\n"
                    + json.dumps(sg, indent=2)
                    + "\n```"
                )

    # Discover Tier-3 On-Demand References (index always listed; bodies loaded ONLY on explicit request)
    skill_md_path = agent_root / skill_cfg["skill_file"]
    local_refs_dir = skill_md_path.parent / "references"
    available_refs: List[str] = (
        sorted(p.name for p in local_refs_dir.glob("*.md") if p.is_file())
        if local_refs_dir.exists()
        else []
    )
    loaded_refs: List[str] = []
    req_refs = available_refs if include_all_references else list(include_references or [])
    for ref_item in req_refs:
        ref_clean = ref_item.strip().replace("\\", "/")
        candidates = [local_refs_dir / ref_clean, skill_md_path.parent / ref_clean, skill_md_path.parent.parent / ref_clean]
        found_ref = next((c for c in candidates if c.is_file()), None)
        if found_ref is not None:
            ref_txt = found_ref.read_text(encoding="utf-8")
            extra_sections.append(f"## Tier-3 On-Demand Reference: `{found_ref.name}`\n{ref_txt}")
            loaded_refs.append(found_ref.name)

    refs_header = f"- **On-Demand References:** `{', '.join(available_refs) or 'none'}`"
    if loaded_refs:
        refs_header += f" (loaded: `{', '.join(loaded_refs)}`)"

    packet_md = (
        f"# JIT Scoped Context Packet\n"
        f"- **Skill:** `{skill_id}` (model_tier: `{skill_cfg.get('model_tier', 'pro')}`)\n"
        f"- **Task:** `{task_id}` | **Chunk:** `{chunk_id or 'all'}`\n"
        f"- **Blocked Docs (Zero Bleed):** `{', '.join(sorted(blocked))}`\n"
        f"{refs_header}\n\n"
        + "\n\n---\n\n".join(extra_sections + doc_sections + task_sections)
    )

    scrubbed_md, redaction_count = scrub_secrets(packet_md)

    out_dir = ws_dir / "context-packets"
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"-{chunk_id}" if chunk_id else ""
    out_file = out_dir / f"{skill_id}{suffix}.md"
    out_file.write_text(scrubbed_md, encoding="utf-8")

    if record_telemetry:
        try:
            from lamt1_agent_coding.engines.token_monitor import LamT1TokenMonitor

            skill_chars = len(skill_md_path.read_text(encoding="utf-8")) if skill_md_path.exists() else 0
            LamT1TokenMonitor(agent_root, project_root=proj_root).record_event(
                task_id=task_id,
                skill_id=skill_id,
                mode="context-compile",
                model_tier=skill_cfg.get("model_tier", "pro"),
                chunk_id=chunk_id,
                skill_chars=skill_chars,
                packet_chars=len(scrubbed_md),
                measurement="estimated",
                status="PACKET_COMPILED",
                source="context-compiler",
            )
        except Exception:
            pass

    return {
        "skill_id": skill_id,
        "task_id": task_id,
        "chunk_id": chunk_id,
        "packet_path": str(out_file),
        "included_files": included_files,
        "blocked_docs": sorted(blocked),
        "available_references": available_refs,
        "loaded_references": loaded_refs,
        "wireframe_attachments": wireframe_files,
        "stack_manifest": stack_manifest,
        "secrets_redacted": redaction_count,
        "char_count": len(scrubbed_md),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Compile JIT Scoped Context Packet for a skill")
    parser.add_argument("--skill", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--chunk", default=None)
    parser.add_argument("--optional", action="store_true")
    parser.add_argument("--ref", action="append", dest="refs", default=[], help="Load a Tier-3 reference file on-demand")
    parser.add_argument("--all-refs", action="store_true", help="Load all local Tier-3 references for this skill")
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--agent-root", default=".")
    args = parser.parse_args(argv)

    res = compile_jit_packet(
        Path(args.agent_root).resolve(),
        args.skill,
        args.task,
        include_optional=args.optional,
        chunk_id=args.chunk,
        repo_root=Path(args.repo_root).resolve() if args.repo_root else None,
        include_references=args.refs or None,
        include_all_references=args.all_refs,
        record_telemetry=True,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
