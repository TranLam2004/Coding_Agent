"""Antigravity PreToolUse Safety Hook for LamT1_Agent_Coding.

Enforces workspace permission guardrails before tool execution:
- Blocks writes/edits to immutable docs, Requirement/.ai, forbidden shared paths, .env*, and keystores.
- Delegates run_command checks to Coding_Agent/.ai/scripts/permission_guard.py.
Outputs a single-line camelCase JSON decision to stdout for strict protojson parsing.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = WORKSPACE_ROOT / "Coding_Agent" / ".ai" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from permission_guard import DEFAULT_FORBIDDEN_PATHS, check_pre_tool_shell  # noqa: E402

FILE_WRITE_TOOLS = {
    "write_file",
    "edit_file",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
}

FORBIDDEN_DIR_SEGMENTS = (
    "backend/geo-common/",
    "frontend/src/shared/",
    ".github/",
)

FORBIDDEN_EXTENSIONS = (".p12", ".pfx", ".jks", ".pem", ".key")


def _emit(decision: str, reason: str = "") -> None:
    payload: dict[str, str] = {"decision": decision}
    if reason:
        payload["reason"] = reason
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _normalize_slash(path_str: str) -> str:
    return path_str.replace("\\", "/")


def _check_file_target(raw_path: str) -> str:
    if not raw_path.strip():
        return ""

    norm_abs = _normalize_slash(raw_path)
    norm_abs_lower = norm_abs.lower()
    rel_lower = ""

    try:
        resolved = Path(raw_path).resolve()
        ws_resolved = WORKSPACE_ROOT.resolve()
        rel_path = resolved.relative_to(ws_resolved)
        rel_lower = _normalize_slash(str(rel_path)).lower()
        norm_abs_lower = _normalize_slash(str(resolved)).lower()
    except (ValueError, OSError):
        ws_lower = _normalize_slash(str(WORKSPACE_ROOT)).lower().rstrip("/") + "/"
        if norm_abs_lower.startswith(ws_lower):
            rel_lower = norm_abs_lower[len(ws_lower):]

    if rel_lower == "thiet_ket_ai_agent/requirement .md" or norm_abs_lower.endswith("/thiet_ket_ai_agent/requirement .md"):
        return "PRE_TOOL_BLOCKED_IMMUTABLE: 'Thiet_Ket_Ai_Agent/Requirement .md' is immutable and cannot be modified."

    if rel_lower == "requirement/.ai" or rel_lower.startswith("requirement/.ai/") or "/requirement/.ai/" in norm_abs_lower or norm_abs_lower.endswith("/requirement/.ai"):
        return "PRE_TOOL_BLOCKED_POLLUTION: Creating or editing files inside 'Requirement/.ai' is forbidden."

    for seg in FORBIDDEN_DIR_SEGMENTS:
        if rel_lower.startswith(seg) or f"/{seg}" in norm_abs_lower or rel_lower == seg.rstrip("/"):
            return f"PRE_TOOL_BLOCKED_FORBIDDEN_PATH: '{raw_path}' matches protected path '{seg}' (policy count={len(DEFAULT_FORBIDDEN_PATHS)})."

    basename = norm_abs_lower.rsplit("/", 1)[-1]
    if basename.startswith(".env"):
        return f"PRE_TOOL_BLOCKED_SECRET: '{raw_path}' matches forbidden '.env*' pattern."

    if any(basename.endswith(ext) for ext in FORBIDDEN_EXTENSIONS):
        return f"PRE_TOOL_BLOCKED_SECRET: '{raw_path}' matches forbidden keystore/key extension."

    return ""


def main() -> int:
    try:
        raw_stdin = sys.stdin.read()
    except Exception:
        _emit("allow")
        return 0

    if not raw_stdin or not raw_stdin.strip():
        _emit("allow")
        return 0

    try:
        payload = json.loads(raw_stdin)
    except Exception:
        _emit("allow")
        return 0

    if not isinstance(payload, dict):
        _emit("allow")
        return 0

    tool_call = payload.get("toolCall") or {}
    if not isinstance(tool_call, dict):
        _emit("allow")
        return 0

    tool_name = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}
    if not isinstance(args, dict):
        _emit("allow")
        return 0

    if tool_name in FILE_WRITE_TOOLS:
        raw_path = str(args.get("Path") or args.get("TargetFile") or args.get("path") or "")
        reason = _check_file_target(raw_path)
        if reason:
            _emit("deny", reason)
            return 0
        _emit("allow")
        return 0

    if tool_name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        errors = check_pre_tool_shell(cmd)
        if errors:
            _emit("deny", "; ".join(errors))
            return 0
        _emit("allow")
        return 0

    _emit("allow")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
