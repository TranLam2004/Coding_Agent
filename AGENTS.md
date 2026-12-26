# LamT1_Agent_Coding (V2.1) — Antigravity Workspace Router

This workspace runs **`LamT1_Agent_Coding` (V2.1)** in **Antigravity Native Interactive Mode (Mode A)**.
All 12 canonical skills are mounted automatically from `Coding_Agent/.ai/skills/` via `.agents/skills.json`, and safety rules are enforced by `.agents/hooks.json` (`lamt1-pre-tool-guard`).

## Command-to-Skill Routing Table

When the user invokes any command below (or asks in natural Vietnamese such as `"chạy /qa cho SCR-GRN-001"`), route directly to the mapped skill/script:

| Command | Alias / Trigger | Mapped Skill / Script | Phase / Notes |
| --- | --- | --- | --- |
| `/qa <TASK>` | — | `gate1-qa-analyzer` (`Coding_Agent/.ai/skills/gate1-qa-analyzer/SKILL.md`) | Gate 1: Delta-Spec & Socratic gap Q&A |
| `/plan <TASK>` | `/gate2-plan <TASK>` | `gate2-planner` (`Coding_Agent/.ai/skills/gate2-planner/SKILL.md`) | Gate 2: Chunked plan (`<= 300` LOC). Use `/gate2-plan` if `/plan` triggers Antigravity's built-in Plan Mode |
| `/gen-db <TASK>` | — | `db-migration-generator` (`Coding_Agent/.ai/skills/db-migration-generator/SKILL.md`) | Wave 1: SQL migration + 0-token OpenAPI TS Client codegen via CLI |
| `/gen-be <TASK>` | — | `backend-generator` (`Coding_Agent/.ai/skills/backend-generator/SKILL.md`) | Wave 2: Backend implementation (strict chunk scope) |
| `/gen-fe <TASK>` | — | `frontend-generator` (`Coding_Agent/.ai/skills/frontend-generator/SKILL.md`) | Wave 2: Frontend implementation (strict chunk scope) |
| `/review <TASK>` | — | `two-stage-reviewer` (`Coding_Agent/.ai/skills/two-stage-reviewer/SKILL.md`) | Wave 3: Independent spec & code quality review |
| `/patch <TASK>` | — | `patch-fixer` (`Coding_Agent/.ai/skills/patch-fixer/SKILL.md`) | Fast-Path targeted bug fix / review patch |
| `/gen-scenario <TASK>` | — | `test-scenario-b1` (`Coding_Agent/.ai/skills/test-scenario-b1/SKILL.md`) | QA Wave 1: B1 test scenarios (Human approval gate) |
| `/gen-fixture <TASK>` | — | `test-data-generator` (`Coding_Agent/.ai/skills/test-data-generator/SKILL.md`) | QA Wave 1: Test fixtures & seed data |
| `/gen-test <TASK>` | — | `test-generator` (`Coding_Agent/.ai/skills/test-generator/SKILL.md`) | QA Wave 3: Unit/Integration/E2E tests |
| `/verify-trace <TASK>` | — | `Coding_Agent/.ai/scripts/req_trace_checker.py` | QA Wave 3: Requirement-to-test traceability check |
| `/verify-e2e <TASK>` | — | `e2e-browser-verifier` (`Coding_Agent/.ai/skills/e2e-browser-verifier/SKILL.md`) | QA Wave 3: Real-browser Playwright E2E verification (`localhost` allowlist, headless default) |
| `/verify <TASK>` | — | `Coding_Agent/.ai/scripts/verify_runner.py` + `permission_guard.py --mode post` | Wave 3: Build/test/lint/scope/lock verification |
| `/resume <TASK>` | — | `python -B -m lamt1_agent_coding.cli --mode prompt-pack resume --task <TASK>` | Resume task paused at a Human Gate |
| `/dev-full <TASK>` | — | Orchestrates `/qa` -> `/plan` -> `/gen-db` -> `/gen-be` + `/gen-fe` -> `/review` + `/verify` | Pauses at mandatory Human Gates |
| `/qa-full <TASK>` | — | Orchestrates `/gen-scenario` (pause at B1 Gate) -> `/gen-fixture` -> `/gen-test` -> `/verify-trace` | QA pipeline orchestration |
| `/run-task <TASK>` | — | Full end-to-end orchestration (`/dev-full` + `/qa-full`) | Pauses at mandatory Human Gates |
| *(conflict resolution)* | merge/spec conflicts | `conflict-resolver` (`Coding_Agent/.ai/skills/conflict-resolver/SKILL.md`) | Resolve conflicts without violating human edits |

## 5-Step Antigravity Execution Protocol

For every command invoked on a `<TASK-ID>`:

1. **Activate Skill:** Read and follow the mapped `Coding_Agent/.ai/skills/<skill-id>/SKILL.md` (and only linked `references/*.md` when needed).
2. **Compile Context & Run CLI Prep:** From `Coding_Agent/` (always using `python -B`):
   - Preferred: `python -B -m lamt1_agent_coding.cli --mode prompt-pack <cmd> --task <TASK-ID>` (updates `state.json`, builds manifest, runs 0-token OpenAPI TS codegen in `gen-db`, and compiles the Scoped JIT Context Packet).
   - Direct packet compile: `python -B .ai/scripts/context_compiler.py --skill <skill-id> --task <TASK-ID> [--chunk <id>]`.
3. **Zero Context Bleed:** Read ONLY the compiled JIT Context Packet (`Coding_Agent/.ai/workspace/<TASK-ID>/context-packets/<skill-id>.md`) and strictly obey `blocked_docs`. Do not load unrelated project guidelines or source files.
4. **Execute & Honor Human Gates:** Generate the requested artifacts, SQL, backend/frontend code, or tests in the target workspace/repository. **STOP immediately and wait for human confirmation** when reaching:
   - `PAUSED_FOR_CONFIRMATION` (Gate 1 open questions)
   - `AWAITING_PLAN_APPROVAL` (Gate 2 implementation plan)
   - `AWAITING_B1_APPROVAL` (QA B1 test scenarios)
5. **Verify & Report:** Run `verify_runner.py` + `permission_guard.py --mode post` (and `req_trace_checker.py` in Wave 3) and finish every step with one of the 4-State Worker Status values: `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`.

## Non-Negotiable Workspace Guardrails

- **Human-Owned Git:** NEVER run `git commit`, `git push`, `git merge` (except `merge-base`), `git rebase`, `git cherry-pick`, `git reset --hard`, `git worktree add`, `git checkout -b`, or `git branch -d/-D`. Read-only git commands (`status`, `diff`, `log`, `show`, `rev-parse`, `merge-base`) are allowed.
- **Immutable Files & Zero Pollution:**
  - NEVER modify `Thiet_Ket_Ai_Agent/Requirement .md`.
  - NEVER create `.ai/` inside `Requirement/`.
  - NEVER modify `backend/geo-common/**`, `frontend/src/shared/**`, `.github/**`, `.env*`, or keystore/secret files (`*.p12`, `*.pfx`, `*.jks`, `*.pem`, `*.key`).
  - Keep `Coding_Agent/` clean of stray `__pycache__/` and temporary files; honor AST Human-Edit Locks.
- **Clean Bytecode:** Always execute Python commands with `python -B`.
- **White-Label Convention:** Use `LamT1*` naming for framework artifacts and tooling.
