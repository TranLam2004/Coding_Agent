"""LamT1_Agent_Coding Internal Engineering Discipline & Protocol Engine (LamT1ProtocolEngine).

Encodes battle-tested LamT1 Engineering Protocols injected into JIT Context Packets per skill:
- LamT1 TDD Iron Law + Anti-Mock / Mutation Check + Condition-Based Waiting (Awaitility / waitFor).
- LamT1 5-Step Verification Gate Function + Floor Guard Compliance (no suppressions/skips/assert removal).
- LamT1 4-Phase Root-Cause Patch Protocol + 4-Layer Defense-in-Depth Validation.
- LamT1 Fresh-Context Adversarial Two-Stage Five-Axis Review + Doubt-Theater Breaker.
- LamT1 4-State Worker Report Contract (DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT) + Cannot Verify From Diff.
- LamT1 Red-Flag & Anti-Rationalization Matrix + Human-Owned Git Policy.
"""

from __future__ import annotations

from typing import Dict, List

LAMT1_IRON_LAWS: Dict[str, List[str]] = {
    "tdd": [
        "LAMT1 TDD IRON LAW: Write a failing unit test first (Red), implement minimal code to pass (Green), then refactor cleanly.",
        "Cover boundary values, optimistic locking conflicts (409), forbidden self-approval (403), and invalid state transitions (422).",
        "MUTATION CHECK & CONDITION-BASED WAITING: Assert real domain behavior with literal expectations (no mock-mirroring). NEVER use Thread.sleep() or setTimeout() in tests — use Awaitility.await() (BE) or waitFor() (FE).",
    ],
    "verify_gate": [
        "LAMT1 VERIFICATION GATE: NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE.",
        "  1. IDENTIFY exact verify command -> 2. RUN full command -> 3. READ exit code & failure count -> 4. VERIFY 0 errors -> 5. ONLY THEN claim done.",
        "LAMT1 FLOOR GUARD: NEVER add @SuppressWarnings, // NOSONAR, // CHECKSTYLE:OFF, @ts-ignore, eslint-disable, @Disabled, .skip(), or remove assertions to turn CI green.",
        "Keep every chunk <= 300 production LOC (hard cap 350 LOC, excluding auto-generated contract files).",
        "HUMAN-OWNED GIT: Never run git commit, git push, git merge, git rebase, or git worktree add. Leave clean working-tree changes + Mục C report for human review.",
    ],
    "root_cause_patch": [
        "LAMT1 4-PHASE ROOT-CAUSE PATCH PROTOCOL (NO FIXES WITHOUT ROOT CAUSE FIRST):",
        "  Phase 1 (Reproduce & Trace): Read full error & deepest 'Caused by:' line; trace bad value backward to its origin.",
        "  Phase 2 (Isolate + 4-Layer Defense): Pinpoint exact layer (Controller @Valid -> Service invariant -> DB constraint -> MDC log).",
        "  Phase 3 (Verify Lock): Confirm the fix does NOT alter any symbol in human-edits.lock.json unless explicitly instructed.",
        "  Phase 4 (Minimal Surgical Patch): Prefer hierarchical symbol replacement (Class/method[idx]) + indent-tolerant patch, then re-run inner verification (max 3–5 retries -> ESCALATED).",
    ],
    "two_stage_review": [
        "LAMT1 ADVERSARIAL TWO-STAGE FIVE-AXIS INDEPENDENT REVIEW PROTOCOL:",
        "  Fresh-Context Rule: Inspect ONLY ARTIFACT (diff/files) + CONTRACT (Spec/AC/Q&A) — DO NOT trust author claims without seeing direct evidence.",
        "  Stage 1 (Spec, Delta & Traceability): Verify 100% Acceptance Criteria, REMOVED requirements absence, and REQ-ID -> Code -> Test mapping BEFORE style comments. Flag cross-file unknowns explicitly as 'Cannot verify from diff'.",
        "  Stage 2 (Five-Axis Quality): Evaluate (1) Correctness, (2) Readability/Simplicity, (3) Architecture, (4) Security, (5) Performance.",
        "  Finding Precedence: contract_misread > actionable > trade_off > noise. Escalate on Doubt-Theater (2 consecutive review cycles with 0 actionable fixes).",
        "  Structural Remedies: Whenever flagging complexity/coupling, propose the concrete restructuring (not just 'too complex').",
    ],
    "worker_status": [
        "LAMT1 WORKER STATUS CONTRACT: End every execution report with explicit status: DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT (never silently drop unmet requirements).",
    ],
    "stop_and_ask": [
        "LAMT1 STOP-AND-ASK RULE: If any requirement, edge case, or business rule is ambiguous, STOP, save state.json = PAUSED_FOR_CONFIRMATION, and list under 'Cần xác nhận'.",
    ],
}

ANTI_RATIONALIZATION_TABLE = (
    "### LamT1 Red-Flag & Anti-Rationalization Matrix (Hard Blocks)\n"
    "| Shortcut / Red-Flag Thought | LamT1 Policy Enforcement |\n"
    "| --- | --- |\n"
    "| 'Should work now / looks correct' | FORBIDDEN — Run fresh verify_runner.py and cite exit code 0. |\n"
    "| 'Add @SuppressWarnings / @ts-ignore / .skip()' | FORBIDDEN — LamT1FloorGuard hard-rejects suppressions & test skips. |\n"
    "| 'Linter passed so build is fine' | FORBIDDEN — Linter != compiler != unit/IT tests. |\n"
    "| 'Small fix, skip re-running tests' | FORBIDDEN — Every patch requires fresh verification evidence. |\n"
    "| 'Edit shared/common module directly' | FORBIDDEN — Pre-Tool Hook blocks Common/Shared writes. |\n"
    "| 'Run git commit / git push for the dev' | FORBIDDEN — Human-Owned Git Policy blocks all git write commands. |\n"
    "| 'Guess the missing business rule' | FORBIDDEN — Pause via state.json and escalate to BA/Tech Lead. |"
)

SKILL_PROTOCOL_MAP: Dict[str, List[str]] = {
    "gate1-qa-analyzer": ["stop_and_ask", "worker_status"],
    "gate2-planner": ["stop_and_ask", "verify_gate", "worker_status"],
    "db-migration-generator": ["verify_gate", "stop_and_ask", "worker_status"],
    "backend-generator": ["tdd", "verify_gate", "stop_and_ask", "worker_status"],
    "frontend-generator": ["tdd", "verify_gate", "stop_and_ask", "worker_status"],
    "test-scenario-b1": ["stop_and_ask", "worker_status"],
    "test-data-generator": ["verify_gate", "worker_status"],
    "test-generator": ["tdd", "verify_gate", "worker_status"],
    "conflict-resolver": ["root_cause_patch", "verify_gate", "worker_status"],
    "patch-fixer": ["root_cause_patch", "verify_gate", "worker_status"],
    "two-stage-reviewer": ["two_stage_review", "worker_status"],
}


class LamT1ProtocolEngine:
    """Renders skill-scoped LamT1 Engineering Discipline blocks for JIT Context Packets."""

    def render_protocol_block(self, skill_id: str) -> str:
        keys = SKILL_PROTOCOL_MAP.get(skill_id, ["verify_gate"])
        sections: List[str] = ["## LamT1_Agent_Coding Internal Engineering Protocols"]
        for k in keys:
            for line in LAMT1_IRON_LAWS.get(k, []):
                sections.append(f"- {line}" if not line.startswith("  ") else line)
        sections.append("")
        sections.append(ANTI_RATIONALIZATION_TABLE)
        return "\n".join(sections)
