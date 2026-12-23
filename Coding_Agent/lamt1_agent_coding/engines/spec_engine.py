"""LamT1_Agent_Coding Deterministic Delta-Spec & Artifact DAG Engine (LamT1SpecEngine).

Clean-room specification delta engine for brownfield enterprise systems:
1. Parses structured Delta-Spec markdown with ADDED / MODIFIED / REMOVED / RENAMED sections.
2. Validates against a baseline specification:
   - Folded near-miss header collision detection (catches case/whitespace typos).
   - Scenario-loss protection on MODIFIED requirements (blocks silently dropping legacy scenarios).
   - Target existence checks for REMOVED and RENAMED operations.
3. Applies deltas deterministically in order: RENAMED -> REMOVED -> MODIFIED -> ADDED.
4. Supports inverted verification for REMOVED requirements (confirms obsolete code/routes are gone).
5. Provides Kahn topological ArtifactGraph for pipeline dependency gating.
"""

from __future__ import annotations

import re
from collections import deque
from typing import Dict, List, Optional, Sequence, Set, Tuple

SECTION_RE = re.compile(r"^##\s+(ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\s*$", re.I)
REQ_HEADER_RE = re.compile(r"^###\s+(?:Requirement:\s*)?(.+?)\s*$", re.I)
SCENARIO_RE = re.compile(r"^####\s+Scenario:\s*(.+?)\s*$", re.I)
RENAME_FROM_RE = re.compile(r"^\s*-\s*FROM:\s*(?:`?###\s*(?:Requirement:\s*)?)?(.+?)`?\s*$", re.I)
RENAME_TO_RE = re.compile(r"^\s*-\s*TO:\s*(?:`?###\s*(?:Requirement:\s*)?)?(.+?)`?\s*$", re.I)


def _fold(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _parse_requirements_block(md_text: str) -> Dict[str, Dict]:
    """Parse baseline spec markdown into {req_title: {'title', 'body', 'scenarios': [names]}}."""
    reqs: Dict[str, Dict] = {}
    cur_title: Optional[str] = None
    cur_lines: List[str] = []
    cur_scenarios: List[str] = []

    def _flush() -> None:
        if cur_title is not None:
            reqs[cur_title] = {
                "title": cur_title,
                "folded": _fold(cur_title),
                "body": "\n".join(cur_lines).strip(),
                "scenarios": list(cur_scenarios),
            }

    for line in md_text.splitlines():
        m_req = REQ_HEADER_RE.match(line)
        if m_req:
            _flush()
            cur_title = m_req.group(1).strip()
            cur_lines = [line]
            cur_scenarios = []
            continue
        if cur_title is not None:
            cur_lines.append(line)
            m_sc = SCENARIO_RE.match(line)
            if m_sc:
                cur_scenarios.append(m_sc.group(1).strip())
    _flush()
    return reqs


class LamT1SpecEngine:
    """Deterministic brownfield Delta-Spec validator, merger, and inverted verifier."""

    def parse_delta_spec(self, delta_md: str) -> Dict:
        sections: Dict[str, List[str]] = {"ADDED": [], "MODIFIED": [], "REMOVED": [], "RENAMED": []}
        current_op: Optional[str] = None
        for line in delta_md.splitlines():
            m = SECTION_RE.match(line.strip())
            if m:
                current_op = m.group(1).upper()
                continue
            if current_op:
                sections[current_op].append(line)

        added = _parse_requirements_block("\n".join(sections["ADDED"]))
        modified = _parse_requirements_block("\n".join(sections["MODIFIED"]))
        removed = _parse_requirements_block("\n".join(sections["REMOVED"]))

        renames: List[Dict[str, str]] = []
        pending_from: Optional[str] = None
        for ln in sections["RENAMED"]:
            mf = RENAME_FROM_RE.match(ln)
            if mf:
                pending_from = mf.group(1).strip()
                continue
            mt = RENAME_TO_RE.match(ln)
            if mt and pending_from:
                renames.append({"from": pending_from, "to": mt.group(1).strip()})
                pending_from = None

        return {
            "added": added,
            "modified": modified,
            "removed": removed,
            "renamed": renames,
        }

    def validate_delta_spec(
        self,
        delta_md: str,
        base_spec_md: Optional[str] = None,
        allow_scenario_removal: bool = False,
    ) -> Dict:
        parsed = self.parse_delta_spec(delta_md)
        issues: List[Dict] = []

        total_ops = (
            len(parsed["added"])
            + len(parsed["modified"])
            + len(parsed["removed"])
            + len(parsed["renamed"])
        )
        if total_ops == 0:
            issues.append({
                "code": "DELTA_EMPTY",
                "severity": "error",
                "message": "Delta-Spec contains no ADDED, MODIFIED, REMOVED, or RENAMED requirements.",
            })

        # Near-miss collision check within ADDED/MODIFIED/REMOVED
        seen_folded: Dict[str, Tuple[str, str]] = {}
        for op_name in ("added", "modified", "removed"):
            for title, entry in parsed[op_name].items():
                f = entry["folded"]
                if f in seen_folded:
                    prev_op, prev_title = seen_folded[f]
                    issues.append({
                        "code": "DELTA_COLLISION",
                        "severity": "error",
                        "message": f"Requirement '{title}' in {op_name.upper()} collides with '{prev_title}' in {prev_op.upper()}.",
                    })
                else:
                    seen_folded[f] = (op_name, title)

        if base_spec_md is not None:
            base = _parse_requirements_block(base_spec_md)
            base_by_fold = {v["folded"]: k for k, v in base.items()}

            # Validate RENAMED
            renamed_from_folded: Set[str] = set()
            renamed_to_folded: Dict[str, str] = {}
            for r in parsed["renamed"]:
                ff, ft = _fold(r["from"]), _fold(r["to"])
                if ff not in base_by_fold:
                    issues.append({
                        "code": "RENAMED_SOURCE_MISSING",
                        "severity": "error",
                        "message": f"RENAMED source '{r['from']}' does not exist in baseline spec.",
                    })
                if ft in base_by_fold and ft != ff:
                    issues.append({
                        "code": "RENAMED_TARGET_EXISTS",
                        "severity": "error",
                        "message": f"RENAMED target '{r['to']}' already exists in baseline spec.",
                    })
                renamed_from_folded.add(ff)
                renamed_to_folded[ft] = base_by_fold.get(ff, r["from"])

            # Validate ADDED does not collide with baseline
            for title, entry in parsed["added"].items():
                if entry["folded"] in base_by_fold and entry["folded"] not in renamed_from_folded:
                    issues.append({
                        "code": "ADDED_ALREADY_EXISTS",
                        "severity": "error",
                        "message": f"ADDED requirement '{title}' already exists in baseline as '{base_by_fold[entry['folded']]}'. Use MODIFIED.",
                    })

            # Validate REMOVED exists in baseline
            for title, entry in parsed["removed"].items():
                if entry["folded"] not in base_by_fold:
                    issues.append({
                        "code": "REMOVED_NOT_FOUND",
                        "severity": "error",
                        "message": f"REMOVED requirement '{title}' not found in baseline spec.",
                    })

            # Validate MODIFIED exists AND does not silently drop baseline scenarios
            for title, entry in parsed["modified"].items():
                f = entry["folded"]
                base_key = base_by_fold.get(f) or renamed_to_folded.get(f)
                if not base_key:
                    issues.append({
                        "code": "MODIFIED_NOT_FOUND",
                        "severity": "error",
                        "message": f"MODIFIED requirement '{title}' not found in baseline spec (check for typo/near-miss).",
                    })
                    continue
                if not allow_scenario_removal:
                    base_scenarios = {_fold(s): s for s in base[base_key]["scenarios"]}
                    new_scenarios = {_fold(s) for s in entry["scenarios"]}
                    for sf, orig_name in base_scenarios.items():
                        if sf not in new_scenarios:
                            issues.append({
                                "code": "SCENARIO_LOSS_DETECTED",
                                "severity": "error",
                                "message": f"MODIFIED requirement '{title}' dropped baseline scenario '{orig_name}'. Preserve it or explicitly remove.",
                            })

        errors = [x for x in issues if x["severity"] == "error"]
        return {
            "tool": "lamt1-spec-engine",
            "passed": len(errors) == 0,
            "error_count": len(errors),
            "counts": {
                "added": len(parsed["added"]),
                "modified": len(parsed["modified"]),
                "removed": len(parsed["removed"]),
                "renamed": len(parsed["renamed"]),
            },
            "issues": issues,
        }

    def apply_delta_spec(self, base_spec_md: str, delta_md: str) -> Tuple[str, List[str]]:
        """Apply delta deterministically in order: RENAMED -> REMOVED -> MODIFIED -> ADDED."""
        validation = self.validate_delta_spec(delta_md, base_spec_md)
        if not validation["passed"]:
            return base_spec_md, [i["message"] for i in validation["issues"]]

        base = _parse_requirements_block(base_spec_md)
        parsed = self.parse_delta_spec(delta_md)
        ordered: List[Tuple[str, str]] = [(k, v["body"]) for k, v in base.items()]

        # 1. RENAMED
        for r in parsed["renamed"]:
            ff = _fold(r["from"])
            new_ordered = []
            for k, body in ordered:
                if _fold(k) == ff:
                    new_body = REQ_HEADER_RE.sub(f"### Requirement: {r['to']}", body, count=1)
                    new_ordered.append((r["to"], new_body))
                else:
                    new_ordered.append((k, body))
            ordered = new_ordered

        # 2. REMOVED
        rem_folds = {v["folded"] for v in parsed["removed"].values()}
        ordered = [(k, b) for k, b in ordered if _fold(k) not in rem_folds]

        # 3. MODIFIED
        mod_by_fold = {v["folded"]: (k, v["body"]) for k, v in parsed["modified"].items()}
        ordered = [mod_by_fold[_fold(k)] if _fold(k) in mod_by_fold else (k, b) for k, b in ordered]

        # 4. ADDED
        for k, v in parsed["added"].items():
            ordered.append((k, v["body"]))

        merged = "\n\n".join(body for _, body in ordered) + "\n"
        return merged, []

    def verify_removed_requirements(
        self,
        removed_patterns: Sequence[str],
        code_files: Dict[str, str],
    ) -> Dict:
        """Inverted verification: confirm REMOVED routes/symbols/rules are absent from production code."""
        lingering: List[Dict] = []
        for pat in removed_patterns:
            rx = re.compile(re.escape(pat))
            for rel, txt in sorted(code_files.items()):
                for idx, line in enumerate(txt.splitlines(), 1):
                    if rx.search(line):
                        lingering.append({"file": rel, "line": idx, "removed_token": pat})
        return {
            "tool": "lamt1-spec-inverted-verify",
            "passed": len(lingering) == 0,
            "lingering_count": len(lingering),
            "lingering": lingering,
        }


class LamT1ArtifactGraph:
    """Deterministic Kahn topological DAG for LamT1 pipeline artifacts."""

    def __init__(self, deps: Dict[str, List[str]]) -> None:
        self.declaration_order = list(deps.keys())
        self.deps: Dict[str, List[str]] = {k: list(v) for k, v in deps.items()}

    def get_build_order(self) -> List[str]:
        in_degree: Dict[str, int] = {n: 0 for n in self.declaration_order}
        children: Dict[str, List[str]] = {n: [] for n in self.declaration_order}
        for node, reqs in self.deps.items():
            for dep in reqs:
                if dep not in in_degree:
                    raise ValueError(f"Unknown artifact dependency '{dep}' for '{node}'")
                children[dep].append(node)
                in_degree[node] += 1

        order_idx = {n: i for i, n in enumerate(self.declaration_order)}
        ready = sorted([n for n, d in in_degree.items() if d == 0], key=lambda x: order_idx[x])
        q = deque(ready)
        result: List[str] = []

        while q:
            cur = q.popleft()
            result.append(cur)
            newly_ready: List[str] = []
            for ch in children[cur]:
                in_degree[ch] -= 1
                if in_degree[ch] == 0:
                    newly_ready.append(ch)
            if newly_ready:
                merged = sorted(list(q) + newly_ready, key=lambda x: order_idx[x])
                q = deque(merged)

        if len(result) != len(self.declaration_order):
            raise ValueError("Cycle detected in LamT1ArtifactGraph")
        return result

    def get_next_artifacts(self, completed: Set[str]) -> List[str]:
        return [
            n for n in self.declaration_order
            if n not in completed and all(d in completed for d in self.deps.get(n, []))
        ]

    def get_blocked(self, completed: Set[str]) -> Dict[str, List[str]]:
        blocked: Dict[str, List[str]] = {}
        for n in self.declaration_order:
            if n in completed:
                continue
            missing = [d for d in self.deps.get(n, []) if d not in completed]
            if missing:
                blocked[n] = missing
        return blocked
