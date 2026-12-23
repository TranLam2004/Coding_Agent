"""LamT1_Agent_Coding Internal Static Anti-Pattern Scanner (LamT1StaticScanner).

Production-grade declarative AST + relational rule scanner for Java (Spring Boot) & TypeScript/React:
- Supports `files` and `ignores` glob path scoping (e.g. Clean Architecture layer guards).
- Supports native C-extension AST composite & relational checks (immune to line breaks, comments, formatting):
  * Java: multi-line @Autowired field injection, comment-only empty catch, @Entity + @Data (AP-BE-02),
    Controller returning *Entity (AP-BE-03), float/double currency fields (AP-BE-03),
    @Transactional on private method, mutable non-final singleton fields, @GeoAuditLog self-invocation /
    ApplicationContext injection (KI-01), @Query(nativeQuery=true) missing deleted_at IS NULL (KI-02).
  * TypeScript/TSX: explicit `any`, context-aware console.* (allows console.error inside catch_clause),
    JSX numeric `.length && <Comp/>` short-circuit bug, `await` directly inside `Promise.all([...])`,
    nested interactive links (`<a>`/`<Link>`), and hardcoded JSX UI text (AP-FE-02 i18n enforcement).
- Supports multi-line & single-line regex rules loaded from YAML (`PyYAML` with fallback).
"""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from lamt1_agent_coding.engines._ast_core import parse_root, walk_nodes

MONEY_FIELD_RE = re.compile(r"(?:amount|price|total|cost|balance|fee|tax|salary|subtotal|discount)", re.I)
VIETNAMESE_DIACRITIC_RE = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)


def _load_rules_yaml(yaml_text: str) -> List[Dict[str, Any]]:
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(yaml_text) or {}
        if isinstance(data, dict) and isinstance(data.get("rules"), list):
            return data["rules"]
    except Exception:
        pass

    rules: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    for raw_line in yaml_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or stripped == "rules:":
            continue
        if stripped.startswith("- id:"):
            if current:
                rules.append(current)
            current = {"id": stripped.split(":", 1)[1].strip().strip("\"'")}
            continue
        if current is not None and ":" in stripped:
            key, val = stripped.split(":", 1)
            key, val = key.strip(), val.strip()
            if val.startswith("[") and val.endswith("]"):
                current[key] = [x.strip().strip("\"'") for x in val[1:-1].split(",") if x.strip()]
            elif val.lower() in ("true", "false"):
                current[key] = val.lower() == "true"
            else:
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                    val = val[1:-1]
                current[key] = val
    if current:
        rules.append(current)
    return rules


def _match_path_globs(rel_path: str, globs: Sequence[str]) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("./")
    for g in globs:
        gn = g.replace("\\", "/").lstrip("./")
        if fnmatch.fnmatch(norm, gn):
            return True
        if gn.startswith("**/") and fnmatch.fnmatch(norm, gn[3:]):
            return True
        # Match directory segment anywhere e.g. **/controller/**
        if "**" in gn:
            rx = re.escape(gn).replace(r"\*\*/", "(?:.*/)?").replace(r"/\*\*", "(?:/.*)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
            if re.fullmatch(rx, norm):
                return True
    return False


def _node_txt(node, code_bytes: bytes) -> str:
    return code_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")


def _has_ancestor(node, types: Set[str]) -> bool:
    cur = getattr(node, "parent", None)
    while cur is not None:
        if cur.type in types:
            return True
        cur = getattr(cur, "parent", None)
    return False


def _enclosing_class_annotations(node, code_bytes: bytes) -> str:
    cur = getattr(node, "parent", None)
    while cur is not None:
        if cur.type == "class_declaration":
            mods = [c for c in cur.children if c.type == "modifiers"]
            return " ".join(_node_txt(m, code_bytes) for m in mods)
        cur = getattr(cur, "parent", None)
    return ""


def _jsx_tag_name(jsx_el_node, code_bytes: bytes) -> str:
    for ch in jsx_el_node.children:
        if ch.type in ("jsx_opening_element", "jsx_self_closing_element"):
            nm = ch.child_by_field_name("name")
            if nm is not None:
                return _node_txt(nm, code_bytes)
    return ""


def _run_ast_check(ast_check: str, ext: str, content: str) -> List[int]:
    """Run native AST relational/structural checks, returning 1-based line numbers of violations."""
    root = parse_root(ext, content)
    if root is None:
        return []
    code_bytes = content.encode("utf-8")
    lines: List[int] = []

    if ast_check == "java_audit_self_invocation":
        for node in walk_nodes(root):
            if node.type != "class_declaration":
                continue
            cls_mods = " ".join(_node_txt(c, code_bytes) for c in node.children if c.type == "modifiers")
            # 1. Injecting ApplicationContext in @Service to hack around AOP proxy
            if "@Service" in cls_mods:
                for sub in walk_nodes(node):
                    if sub.type == "field_declaration" and "ApplicationContext" in _node_txt(sub, code_bytes):
                        lines.append(sub.start_point[0] + 1)
            # 2. Collect @GeoAuditLog methods in this class
            audited_methods: Set[str] = set()
            for sub in walk_nodes(node):
                if sub.type == "method_declaration":
                    m_mods = " ".join(_node_txt(c, code_bytes) for c in sub.children if c.type == "modifiers")
                    if "@GeoAuditLog" in m_mods:
                        nm = sub.child_by_field_name("name")
                        if nm is not None:
                            audited_methods.add(_node_txt(nm, code_bytes))
            if audited_methods:
                for sub in walk_nodes(node):
                    if sub.type == "method_invocation":
                        nm = sub.child_by_field_name("name")
                        obj = sub.child_by_field_name("object")
                        if nm is not None and _node_txt(nm, code_bytes) in audited_methods:
                            obj_txt = _node_txt(obj, code_bytes) if obj is not None else ""
                            if obj is None or obj_txt == "this":
                                lines.append(sub.start_point[0] + 1)
        return lines

    for node in walk_nodes(root):
        ntype = node.type
        if ast_check == "java_field_autowired" and ntype == "field_declaration":
            txt = _node_txt(node, code_bytes)
            if "@Autowired" in txt:
                lines.append(node.start_point[0] + 1)

        elif ast_check == "java_empty_catch" and ntype == "catch_clause":
            body = node.child_by_field_name("body")
            if body is not None:
                stmts = [
                    c for c in body.children
                    if c.is_named and c.type not in ("line_comment", "block_comment")
                ]
                if not stmts:
                    lines.append(node.start_point[0] + 1)

        elif ast_check == "java_lombok_data_on_entity" and ntype == "class_declaration":
            mods = " ".join(_node_txt(c, code_bytes) for c in node.children if c.type == "modifiers")
            if re.search(r"@Entity\b", mods) and re.search(r"@Data\b", mods):
                lines.append(node.start_point[0] + 1)

        elif ast_check == "java_controller_returns_entity" and ntype == "method_declaration":
            cls_anns = _enclosing_class_annotations(node, code_bytes)
            if "@RestController" in cls_anns or "@Controller" in cls_anns:
                ret = node.child_by_field_name("type")
                if ret is not None and re.search(r"\b[A-Z]\w*Entity\b", _node_txt(ret, code_bytes)):
                    lines.append(node.start_point[0] + 1)

        elif ast_check == "java_float_money_field" and ntype == "field_declaration":
            t_node = node.child_by_field_name("type")
            if t_node is not None and _node_txt(t_node, code_bytes).strip() in ("double", "Double", "float", "Float"):
                txt = _node_txt(node, code_bytes)
                if MONEY_FIELD_RE.search(txt):
                    lines.append(node.start_point[0] + 1)

        elif ast_check == "java_private_transactional" and ntype == "method_declaration":
            mods = " ".join(_node_txt(c, code_bytes) for c in node.children if c.type == "modifiers")
            if "@Transactional" in mods and re.search(r"\bprivate\b", mods):
                lines.append(node.start_point[0] + 1)

        elif ast_check == "java_mutable_singleton_field" and ntype == "field_declaration":
            cls_anns = _enclosing_class_annotations(node, code_bytes)
            if any(a in cls_anns for a in ("@Service", "@RestController", "@Controller", "@Component")):
                mods = " ".join(_node_txt(c, code_bytes) for c in node.children if c.type == "modifiers")
                t_node = node.child_by_field_name("type")
                if t_node is not None and not re.search(r"\bfinal\b", mods) and not re.search(r"\bstatic\b", mods):
                    t_txt = _node_txt(t_node, code_bytes)
                    if re.search(r"\b(?:SimpleDateFormat|DateFormat|HashMap|ArrayList|HashSet)\b", t_txt):
                        lines.append(node.start_point[0] + 1)

        elif ast_check == "java_native_query_missing_soft_delete" and ntype == "annotation":
            txt = _node_txt(node, code_bytes)
            if txt.startswith("@Query") and re.search(r"nativeQuery\s*=\s*true", txt):
                if not re.search(r"deleted_at\s+IS\s+NULL", txt, re.I):
                    lines.append(node.start_point[0] + 1)

        elif ast_check == "ts_any_type" and ntype == "predefined_type":
            if _node_txt(node, code_bytes).strip() == "any":
                lines.append(node.start_point[0] + 1)

        elif ast_check == "ts_console_outside_catch" and ntype == "call_expression":
            fn = node.child_by_field_name("function")
            if fn is not None:
                fn_txt = _node_txt(fn, code_bytes).strip()
                if fn_txt in ("console.log", "console.debug", "console.warn"):
                    lines.append(node.start_point[0] + 1)
                elif fn_txt == "console.error" and not _has_ancestor(node, {"catch_clause"}):
                    lines.append(node.start_point[0] + 1)

        elif ast_check == "tsx_jsx_numeric_short_circuit" and ntype == "jsx_expression":
            if not _has_ancestor(node, {"jsx_attribute"}):
                for ch in node.children:
                    if ch.type == "binary_expression":
                        txt = _node_txt(ch, code_bytes)
                        if "&&" in txt:
                            lhs = txt.split("&&", 1)[0].strip()
                            if re.search(r"\.(?:length|size|count)\b$", lhs):
                                lines.append(node.start_point[0] + 1)

        elif ast_check == "ts_await_in_promise_all" and ntype == "call_expression":
            fn = node.child_by_field_name("function")
            if fn is not None and _node_txt(fn, code_bytes).strip() == "Promise.all":
                args = node.child_by_field_name("arguments")
                if args is not None:
                    # Walk stopping at nested async/arrow function boundaries (`stopBy`)
                    stack = list(args.children)
                    while stack:
                        cur = stack.pop()
                        if cur.type in ("arrow_function", "function_expression", "function_declaration"):
                            continue
                        if cur.type == "await_expression":
                            lines.append(cur.start_point[0] + 1)
                            continue
                        stack.extend(cur.children)

        elif ast_check == "tsx_nested_links" and ntype == "jsx_element":
            tag = _jsx_tag_name(node, code_bytes)
            if tag in ("a", "Link"):
                # Check if any ancestor is also <a> or <Link>
                cur = getattr(node, "parent", None)
                while cur is not None:
                    if cur.type == "jsx_element" and _jsx_tag_name(cur, code_bytes) in ("a", "Link"):
                        lines.append(node.start_point[0] + 1)
                        break
                    cur = getattr(cur, "parent", None)

        elif ast_check == "tsx_hardcoded_jsx_text" and ntype == "jsx_text":
            txt = _node_txt(node, code_bytes).strip()
            if not txt:
                continue
            # Flag Vietnamese UI literals or multi-word visible UI labels (ignore punctuation/numbers/icons)
            if VIETNAMESE_DIACRITIC_RE.search(txt) or (len(txt.split()) >= 2 and re.search(r"[A-Za-z]{3,}", txt)):
                lines.append(node.start_point[0] + 1)

    return lines


class LamT1StaticScanner:
    """Declarative AST + relational + glob-scoped rule scanner for GEO-ERP A1-A3 anti-patterns."""

    def __init__(self, rules_path: Path) -> None:
        self.rules_path = Path(rules_path)
        self.rules = _load_rules_yaml(self.rules_path.read_text(encoding="utf-8"))

    def scan_text(self, rel_path: str, content: str) -> List[Dict[str, Any]]:
        ext = Path(rel_path).suffix.lower()
        violations: List[Dict[str, Any]] = []
        seen: Set[Tuple[str, int, str]] = set()
        lines = content.splitlines()
        norm_rel = rel_path.replace("\\", "/")

        def _add(line_no: int, rule: Dict[str, Any]) -> None:
            key = (norm_rel, line_no, rule["id"])
            if key in seen:
                return
            seen.add(key)
            violations.append({
                "file": norm_rel,
                "line": line_no,
                "rule_id": rule["id"],
                "severity": rule.get("severity", "error"),
                "message": rule.get("message", "Anti-pattern violation"),
                "fix_hint": rule.get("fix_hint", ""),
            })

        for rule in self.rules:
            exts = rule.get("extensions", [])
            if exts and ext not in exts:
                continue
            files_globs = rule.get("files")
            if files_globs and not _match_path_globs(norm_rel, files_globs):
                continue
            ignores_globs = rule.get("ignores")
            if ignores_globs and _match_path_globs(norm_rel, ignores_globs):
                continue

            # 1. Native AST relational/structural check
            ast_check = rule.get("ast_check")
            if ast_check:
                ast_lines = _run_ast_check(str(ast_check), ext, content)
                if ast_lines:
                    for ln in ast_lines:
                        _add(ln, rule)
                    continue
                # If rule is AST-only (no fallback regex), move on
                if not rule.get("regex"):
                    continue

            # 2. Multi-line or single-line regex rule
            pattern = rule.get("regex", "")
            if not pattern:
                continue
            if rule.get("multiline"):
                compiled = re.compile(pattern, re.MULTILINE | re.DOTALL)
                for m in compiled.finditer(content):
                    line_no = content.count("\n", 0, m.start()) + 1
                    _add(line_no, rule)
            else:
                compiled = re.compile(pattern)
                for idx, line_text in enumerate(lines, 1):
                    if not rule.get("match_comments") and line_text.strip().startswith(("//", "*")):
                        continue
                    if compiled.search(line_text):
                        _add(idx, rule)

        return sorted(violations, key=lambda v: (v["file"], v["line"], v["rule_id"]))

    def scan_directory(self, root_dir: Path, include_files: Optional[Sequence[str]] = None) -> Dict[str, Any]:
        root = Path(root_dir).resolve()
        all_violations: List[Dict[str, Any]] = []
        scanned = 0
        allowed = {f.replace("\\", "/") for f in include_files} if include_files else None

        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".java", ".ts", ".tsx", ".js", ".jsx"):
                continue
            if any(part in ("node_modules", "target", "build", ".git", "dist") for part in p.parts):
                continue
            rel = p.relative_to(root).as_posix()
            if allowed is not None and rel not in allowed:
                continue
            scanned += 1
            all_violations.extend(self.scan_text(rel, p.read_text(encoding="utf-8", errors="ignore")))

        errors = [v for v in all_violations if v["severity"] == "error"]
        return {
            "tool": "lamt1-static-scanner",
            "scanned_files": scanned,
            "count": len(all_violations),
            "error_count": len(errors),
            "passed": len(errors) == 0,
            "violations": all_violations,
        }
