"""Canonical Registry & Skill Linter (0 Token CI Check).

Validates:
1. .ai/registry.json schema and exact 11 canonical skills.
2. Every referenced project document exists under project_root_rel (e.g. ../Requirement).
3. Zero overlap between allowed docs and blocked_docs per skill (Zero Context Bleed).
4. Optional (--check-skills): Every SKILL.md exists, has matching name frontmatter, and <= max_skill_lines.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List

_REF_LINK_RE = re.compile(r"((?:\.\./[a-z0-9-]+/)?[a-z0-9-]+/references/[a-z0-9-]+\.md|(?:\.\./[a-z0-9-]+/)?references/[a-z0-9-]+\.md)")

REQUIRED_SKILLS = {
    "gate1-qa-analyzer",
    "gate2-planner",
    "db-migration-generator",
    "backend-generator",
    "frontend-generator",
    "test-scenario-b1",
    "test-data-generator",
    "test-generator",
    "conflict-resolver",
    "patch-fixer",
    "two-stage-reviewer",
    "e2e-browser-verifier",
}


REQUIRED_FRONTMATTER_KEYS = (
    "name:",
    "registry_key:",
    "command:",
    "phase:",
    "model_tier:",
    "version:",
    "last_updated:",
    "owner:",
    "project_agnostic:",
    "git_policy:",
    "description:",
)

REQUIRED_SKILL_SECTIONS = (
    "## 1. Mission, Trigger & Hard Boundaries",
    "## 2. Inputs & Context Contract",
    "## 3. Execution Workflow",
    "## 4. Core Playbook & Technical Standards",
    "## 5. Do vs Don't Guardrails",
    "## 6. Output Contract & Verification Gate",
    "## 7. Anti-Rationalization (Red Flags)",
    "## 8. Companion References & Change Log",
)


def lint_registry(registry_path: Path, check_skills: bool = False, check_scripts: bool = False) -> List[str]:
    errors: List[str] = []
    if not registry_path.exists():
        return [f"Registry not found: {registry_path}"]

    data = json.loads(registry_path.read_text(encoding="utf-8"))
    agent_root = registry_path.parent.parent  # Coding_Agent/
    project_root = (agent_root / data.get("project_root_rel", "../Requirement")).resolve()
    max_lines = int(data.get("max_skill_lines", 350))

    skills = data.get("skills", {})
    found_skills = set(skills.keys())
    missing = REQUIRED_SKILLS - found_skills
    extra = found_skills - REQUIRED_SKILLS
    if missing:
        errors.append(f"Missing canonical skills in registry.json: {sorted(missing)}")
    if extra:
        errors.append(f"Unknown extra skills in registry.json: {sorted(extra)}")

    for skill_id, cfg in skills.items():
        docs = cfg.get("docs", [])
        opt_docs = cfg.get("optional_docs", [])
        blocked = set(cfg.get("blocked_docs", []))

        # Check zero overlap between allowed and blocked
        overlap = (set(docs) | set(opt_docs)) & blocked
        if overlap:
            errors.append(f"[{skill_id}] Doc in both allowed and blocked_docs: {sorted(overlap)}")

        # Verify every doc exists in project_root
        for rel in docs + opt_docs:
            target = project_root / rel
            if not target.exists():
                errors.append(f"[{skill_id}] Missing project doc: {rel} (looked at {target})")

        if check_skills:
            sf = agent_root / cfg.get("skill_file", "")
            if not sf.exists():
                errors.append(f"[{skill_id}] Missing SKILL.md: {sf}")
            else:
                lines = sf.read_text(encoding="utf-8").splitlines()
                if len(lines) > max_lines:
                    errors.append(f"[{skill_id}] SKILL.md exceeds {max_lines} lines ({len(lines)} lines)")
                content = "\n".join(lines)
                if f"name: {skill_id}" not in content:
                    errors.append(f"[{skill_id}] SKILL.md frontmatter missing 'name: {skill_id}'")
                for req_key in REQUIRED_FRONTMATTER_KEYS:
                    if req_key not in content:
                        errors.append(f"[{skill_id}] SKILL.md frontmatter missing '{req_key}'")
                if "project_agnostic: true" not in content:
                    errors.append(f"[{skill_id}] SKILL.md frontmatter must set 'project_agnostic: true'")
                if "git_policy: human-owned" not in content:
                    errors.append(f"[{skill_id}] SKILL.md frontmatter must set 'git_policy: human-owned'")
                expected_cmd = cfg.get("command")
                if expected_cmd and f"command: {expected_cmd}" not in content:
                    errors.append(f"[{skill_id}] SKILL.md frontmatter missing matching 'command: {expected_cmd}'")
                last_pos = -1
                for heading in REQUIRED_SKILL_SECTIONS:
                    pos = content.find(heading)
                    if pos == -1:
                        errors.append(f"[{skill_id}] SKILL.md missing canonical section '{heading}'")
                    elif pos <= last_pos:
                        errors.append(f"[{skill_id}] SKILL.md section out of order: '{heading}'")
                    else:
                        last_pos = pos
                # Verify all Tier-3 references/*.md links resolve and have substantive depth (>=20 lines)
                seen_refs = set()
                for ref_rel in _REF_LINK_RE.findall(content):
                    if ref_rel in seen_refs:
                        continue
                    seen_refs.add(ref_rel)
                    if ref_rel.startswith("../") or ref_rel.startswith("references/"):
                        ref_path = (sf.parent / ref_rel).resolve()
                    else:
                        ref_path = (sf.parent.parent / ref_rel).resolve()
                    if not ref_path.exists():
                        errors.append(f"[{skill_id}] Broken Tier-3 reference link: {ref_rel} (looked at {ref_path})")
                    else:
                        ref_lines = len(ref_path.read_text(encoding="utf-8").splitlines())
                        if ref_lines < 20:
                            errors.append(f"[{skill_id}] Tier-3 reference too short ({ref_lines} lines < 20): {ref_rel}")

    if check_scripts:
        for script_name in data.get("canonical_scripts", []):
            sp = agent_root / ".ai" / "scripts" / script_name
            if not sp.exists():
                errors.append(f"Missing canonical script: {sp}")

    return errors


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint .ai/registry.json and SKILL.md files")
    parser.add_argument("--registry", default=".ai/registry.json", help="Path to registry.json")
    parser.add_argument("--check-skills", action="store_true", help="Also verify all 11 SKILL.md files")
    parser.add_argument("--check-scripts", action="store_true", help="Also verify all 12 canonical scripts")
    args = parser.parse_args(argv)

    errors = lint_registry(Path(args.registry).resolve(), check_skills=args.check_skills, check_scripts=args.check_scripts)
    if errors:
        print("DOC LINTER FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("DOC LINTER PASS: registry.json valid, 11 canonical skills & all project doc paths verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
