"""LamT1_Agent_Coding Diff-Scoped Floor Guard & Quality Ratchet Engine (LamT1FloorGuard).

Prevents coding agents from taking the "cheapest road to green" on brownfield repos:
- LAMT1-FG-001 (error): Added static-analysis / compiler suppressions (@SuppressWarnings,
  // NOSONAR, // CHECKSTYLE:OFF, @ts-ignore, @ts-expect-error, eslint-disable, istanbul ignore).
- LAMT1-FG-002 (error): Added test skips/disables (@Disabled, @Ignore, it.skip, test.skip, xit, xdescribe).
- LAMT1-FG-003 (error): Added stub placeholders (UnsupportedOperationException, NotImplementedError, TODO implement).
- LAMT1-FG-004 (error): Added flaky sleep-based waiting (Thread.sleep / setTimeout) inside test files.
- LAMT1-FG-005 (error): Deleted test files or net reduction in test assertions (assert*, verify(, expect().
- LAMT1-FG-006 (error): Coverage / quality threshold ratchet lowered in pom.xml / vitest.config / jest.config.

Security invariant: NEVER echoes raw source line text in violation reports (prevents secret leakage).
Git invariant: Strictly read-only git inspection (Human-Owned Git compliant).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SUPPRESSION_RES: List[Tuple[str, re.Pattern]] = [
    ("java-suppress-warnings", re.compile(r"@SuppressWarnings\b")),
    ("nosonar", re.compile(r"//\s*NOSONAR\b|/\*\s*NOSONAR\b", re.I)),
    ("checkstyle-off", re.compile(r"//\s*CHECKSTYLE:OFF\b", re.I)),
    ("ts-ignore", re.compile(r"@ts-ignore\b|@ts-expect-error\b|@ts-nocheck\b")),
    ("eslint-disable", re.compile(r"eslint-disable(?:-next-line|-line)?\b")),
    ("coverage-ignore", re.compile(r"(?:istanbul|c8|v8)\s+ignore\b", re.I)),
    ("lamt1-ignore-no-reason", re.compile(r"lamt1-(?:sql-)?ignore\b(?!.*--\s*\S+)", re.I)),
]

TEST_SKIP_RES: List[Tuple[str, re.Pattern]] = [
    ("junit-disabled", re.compile(r"@(?:Disabled|Ignore)\b")),
    ("js-test-skip", re.compile(r"\b(?:it|test|describe)\.skip\s*\(|\bx(?:it|test|describe)\s*\(")),
]

STUB_RES: List[Tuple[str, re.Pattern]] = [
    ("unsupported-op", re.compile(r"throw\s+new\s+UnsupportedOperationException\b")),
    ("todo-impl", re.compile(r"(?://|/\*)\s*(?:TODO|FIXME)\s*[:\-]?\s*implement\b", re.I)),
]

FLAKY_SLEEP_RE = re.compile(r"\b(?:Thread\.sleep|setTimeout)\s*\(")

ASSERTION_RE = re.compile(
    r"\b(?:assert[A-Z]\w*|assertThat|verify|expect|mockMvc\.perform|shouldThrow|assertThrows)\s*\("
)

TEST_FILE_RE = re.compile(
    r"(?:src/test/|__tests__/|(?:Test|Tests|IT)\.java$|\.(?:test|spec)\.(?:ts|tsx|js|jsx)$)",
    re.I,
)

THRESHOLD_FILE_RE = re.compile(
    r"(?:pom\.xml|build\.gradle(?:\.kts)?|vitest\.config\.\w+|jest\.config\.\w+|package\.json)$",
    re.I,
)

# Matches XML <minimum>0.80</minimum> or JS/TS lines: 80 / branches: 80 / statements: 80
THRESHOLD_EXTRACT_RES: List[Tuple[str, re.Pattern]] = [
    ("jacoco-minimum", re.compile(r"<minimum>\s*(\d+(?:\.\d+)?)\s*</minimum>", re.I)),
    ("coverage-lines", re.compile(r"\b(lines|branches|functions|statements)\s*:\s*(\d+(?:\.\d+)?)\b", re.I)),
]


def _is_test_file(path: str) -> bool:
    return bool(TEST_FILE_RE.search(path.replace("\\", "/")))


def _is_threshold_file(path: str) -> bool:
    return bool(THRESHOLD_FILE_RE.search(path.replace("\\", "/")))


def _extract_thresholds(line: str) -> List[Tuple[str, float]]:
    found: List[Tuple[str, float]] = []
    for key, pat in THRESHOLD_EXTRACT_RES:
        for m in pat.finditer(line):
            if len(m.groups()) == 2:
                found.append((f"{key}:{m.group(1).lower()}", float(m.group(2))))
            else:
                found.append((key, float(m.group(1))))
    return found


class LamT1FloorGuard:
    """Diff-scoped guardrail preventing suppressions, test weakening, stubs, and threshold regression."""

    def scan_diff(
        self,
        diff_text: str,
        untracked_files: Optional[Dict[str, str]] = None,
    ) -> Dict:
        violations: List[Dict] = []
        current_file = ""
        current_new_line = 0
        is_deleted_file = False

        # Per-file tracking for assertion weakening & threshold ratchets
        test_assert_added: Dict[str, int] = {}
        test_assert_removed: Dict[str, int] = {}
        thresh_removed: Dict[Tuple[str, str], List[float]] = {}
        thresh_added: Dict[Tuple[str, str], List[float]] = {}

        def _add_violation(file_path: str, line_no: int, rule_id: str, message: str) -> None:
            violations.append({
                "file": file_path,
                "line": line_no,
                "rule_id": rule_id,
                "severity": "error",
                "message": message,
            })

        lines = diff_text.splitlines()
        i = 0
        while i < len(lines):
            ln = lines[i]
            if ln.startswith("diff --git "):
                parts = ln.split(" b/", 1)
                current_file = parts[1].strip() if len(parts) == 2 else ""
                is_deleted_file = False
                current_new_line = 0
                i += 1
                continue

            if ln.startswith("--- a/"):
                old_path = ln[6:].strip()
                if i + 1 < len(lines) and lines[i + 1].strip() == "+++ /dev/null":
                    is_deleted_file = True
                    if _is_test_file(old_path):
                        _add_violation(
                            old_path,
                            1,
                            "LAMT1-FG-005",
                            "Deleting an existing test file is blocked by Floor Guard.",
                        )
                i += 1
                continue

            if ln.startswith("+++ b/"):
                current_file = ln[6:].strip()
                i += 1
                continue

            if ln.startswith("@@ "):
                m = re.search(r"\+(\d+)", ln)
                current_new_line = int(m.group(1)) if m else 1
                i += 1
                continue

            if is_deleted_file or not current_file:
                i += 1
                continue

            if ln.startswith("+") and not ln.startswith("+++"):
                content = ln[1:]
                self._check_added_line(current_file, current_new_line, content, _add_violation)
                if _is_test_file(current_file) and ASSERTION_RE.search(content):
                    test_assert_added[current_file] = test_assert_added.get(current_file, 0) + 1
                if _is_threshold_file(current_file):
                    for k, val in _extract_thresholds(content):
                        thresh_added.setdefault((current_file, k), []).append(val)
                current_new_line += 1
            elif ln.startswith("-") and not ln.startswith("---"):
                content = ln[1:]
                if _is_test_file(current_file) and ASSERTION_RE.search(content):
                    test_assert_removed[current_file] = test_assert_removed.get(current_file, 0) + 1
                if _is_threshold_file(current_file):
                    for k, val in _extract_thresholds(content):
                        thresh_removed.setdefault((current_file, k), []).append(val)
            else:
                if ln.startswith(" "):
                    current_new_line += 1
            i += 1

        # Evaluate net assertion reduction in modified test files
        for tf, rem_cnt in test_assert_removed.items():
            add_cnt = test_assert_added.get(tf, 0)
            if rem_cnt > add_cnt:
                _add_violation(
                    tf,
                    1,
                    "LAMT1-FG-005",
                    f"Net test assertion weakening detected (removed {rem_cnt}, added {add_cnt}).",
                )

        # Evaluate threshold ratchet regressions (direction: minimum lowered)
        for (fpath, tkey), old_vals in thresh_removed.items():
            new_vals = thresh_added.get((fpath, tkey), [])
            if new_vals and min(new_vals) < max(old_vals):
                _add_violation(
                    fpath,
                    1,
                    "LAMT1-FG-006",
                    f"Quality threshold '{tkey}' was lowered from {max(old_vals)} to {min(new_vals)}.",
                )

        # Also scan untracked new files
        for rel, body in (untracked_files or {}).items():
            norm = rel.replace("\\", "/")
            for lno, content in enumerate(body.splitlines(), 1):
                self._check_added_line(norm, lno, content, _add_violation)

        return {
            "tool": "lamt1-floor-guard",
            "count": len(violations),
            "error_count": len(violations),
            "passed": len(violations) == 0,
            "exit_code": 0 if not violations else 1,
            "violations": violations,
        }

    def _check_added_line(self, file_path: str, line_no: int, content: str, add_fn) -> None:
        for tag, pat in SUPPRESSION_RES:
            if pat.search(content):
                add_fn(
                    file_path,
                    line_no,
                    "LAMT1-FG-001",
                    f"Added lint/compiler suppression ({tag}) is blocked by Floor Guard.",
                )
        for tag, pat in TEST_SKIP_RES:
            if pat.search(content):
                add_fn(
                    file_path,
                    line_no,
                    "LAMT1-FG-002",
                    f"Added skipped/disabled test marker ({tag}) is blocked by Floor Guard.",
                )
        for tag, pat in STUB_RES:
            if pat.search(content):
                add_fn(
                    file_path,
                    line_no,
                    "LAMT1-FG-003",
                    f"Added unimplemented stub placeholder ({tag}) is blocked by Floor Guard.",
                )
        if _is_test_file(file_path) and FLAKY_SLEEP_RE.search(content):
            add_fn(
                file_path,
                line_no,
                "LAMT1-FG-004",
                "Flaky sleep/setTimeout waiting in test file; use condition-based polling (Awaitility / waitFor).",
            )

    def scan_git_repo(self, repo_dir: Path, base_ref: str = "HEAD") -> Dict:
        """Run Floor Guard against a live git repo using strictly read-only git commands."""
        try:
            diff_proc = subprocess.run(
                ["git", "diff", "--unified=0", base_ref],
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            if diff_proc.returncode != 0:
                return {
                    "tool": "lamt1-floor-guard",
                    "count": 1,
                    "error_count": 1,
                    "passed": False,
                    "exit_code": 2,
                    "violations": [{
                        "file": str(repo_dir),
                        "line": 0,
                        "rule_id": "LAMT1-FG-ERR",
                        "severity": "error",
                        "message": f"git diff failed (never fail-open): {diff_proc.stderr.strip()[:200]}",
                    }],
                }
            untracked_proc = subprocess.run(
                ["git", "ls-files", "--others", "--exclude-standard"],
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            untracked: Dict[str, str] = {}
            for rel in untracked_proc.stdout.splitlines():
                rel = rel.strip()
                if not rel:
                    continue
                p = Path(repo_dir) / rel
                if p.is_file() and p.suffix.lower() in (".java", ".ts", ".tsx", ".js", ".jsx", ".sql", ".xml"):
                    untracked[rel] = p.read_text(encoding="utf-8", errors="ignore")
            return self.scan_diff(diff_proc.stdout, untracked_files=untracked)
        except Exception as exc:
            return {
                "tool": "lamt1-floor-guard",
                "count": 1,
                "error_count": 1,
                "passed": False,
                "exit_code": 2,
                "violations": [{
                    "file": str(repo_dir),
                    "line": 0,
                    "rule_id": "LAMT1-FG-ERR",
                    "severity": "error",
                    "message": f"Floor Guard execution error (never fail-open): {exc}",
                }],
            }
