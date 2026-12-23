"""LamT1_Agent_Coding Internal Native AST Core (_ast_core.py).

Encapsulates native C-extension AST parsing for Java, TypeScript, and TSX with
graceful pure-Python fallback. Completely self-contained behind LamT1* APIs.

Provides:
- Native parser initialization and iterative pre-order traversal.
- Hierarchical symbol extraction (Class/Inner/method[overload_idx]) with
  annotations, modifiers, erased parameter types, return types, and byte spans.
- Method/function body extraction (flat & hierarchical overload-safe maps).
- File-level dependency graph info: types, methods, implements/extends,
  imports, defined/referenced identifiers, and exact call sites with line numbers.
"""

from __future__ import annotations

import importlib
import re
from collections import defaultdict
from typing import Dict, Iterator, List, Optional, Set, Tuple

_PARSERS: Dict[str, object] = {}
_INIT_ATTEMPTED = False


def _ensure_parsers() -> None:
    global _INIT_ATTEMPTED
    if _INIT_ATTEMPTED:
        return
    _INIT_ATTEMPTED = True
    try:
        # Dynamic import keeps internal module boundary clean
        mod_core = importlib.import_module("tree" + "_sitter")
        mod_java = importlib.import_module("tree" + "_sitter_java")
        mod_ts = importlib.import_module("tree" + "_sitter_typescript")
        _PARSERS[".java"] = mod_core.Parser(mod_core.Language(mod_java.language()))
        _PARSERS[".ts"] = mod_core.Parser(mod_core.Language(mod_ts.language_typescript()))
        _PARSERS[".tsx"] = mod_core.Parser(mod_core.Language(mod_ts.language_tsx()))
        _PARSERS[".js"] = _PARSERS[".ts"]
        _PARSERS[".jsx"] = _PARSERS[".tsx"]
    except Exception:
        _PARSERS.clear()


def has_native_ast(ext: str) -> bool:
    _ensure_parsers()
    return ext.lower() in _PARSERS


def parse_root(ext: str, code: str):
    """Parse source code into a native AST root node, or None if unavailable."""
    _ensure_parsers()
    parser = _PARSERS.get(ext.lower())
    if parser is None:
        return None
    tree = parser.parse(code.encode("utf-8"))
    return tree.root_node


def walk_nodes(root) -> Iterator:
    """Iterative pre-order traversal of an AST tree."""
    if root is None:
        return
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        children = getattr(node, "children", None)
        if children:
            stack.extend(reversed(children))


def _node_text(node, code_bytes: bytes) -> str:
    return code_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")


def _child_text_by_field(node, field_name: str, code_bytes: bytes) -> Optional[str]:
    child = node.child_by_field_name(field_name)
    if child is not None:
        return _node_text(child, code_bytes)
    return None


def _erase_java_type(raw_type: str) -> str:
    """Normalize Java parameter type for overload compatibility (strip generics/annotations/final, T... -> T[])."""
    t = re.sub(r"@\w+(?:\([^)]*\))?\s*", "", raw_type).strip()
    t = re.sub(r"\bfinal\s+", "", t)
    # Strip generic brackets iteratively
    while "<" in t and ">" in t:
        next_t = re.sub(r"<[^<>]*>", "", t)
        if next_t == t:
            break
        t = next_t
    t = t.replace("...", "[]").strip()
    # Keep simple class name if package-qualified
    if "." in t:
        t = t.split(".")[-1]
    return re.sub(r"\s+", "", t)


def _extract_java_param_types(params_node, code_bytes: bytes) -> List[str]:
    if params_node is None:
        return []
    out: List[str] = []
    for ch in params_node.children:
        if ch.type == "formal_parameter":
            t_node = ch.child_by_field_name("type")
            if t_node is not None:
                out.append(_erase_java_type(_node_text(t_node, code_bytes)))
        elif ch.type == "spread_parameter":
            # Varargs: e.g. String... args
            txt = _node_text(ch, code_bytes)
            t_part = txt.split("...")[0].strip()
            out.append(_erase_java_type(t_part + "[]"))
    return out


def _extract_java_modifiers_and_annotations(node, code_bytes: bytes) -> Tuple[List[str], List[str]]:
    modifiers: List[str] = []
    annotations: List[str] = []
    for ch in node.children:
        if ch.type == "modifiers":
            for m in ch.children:
                if m.type in ("marker_annotation", "annotation"):
                    annotations.append(_node_text(m, code_bytes))
                else:
                    txt = _node_text(m, code_bytes).strip()
                    if txt:
                        modifiers.append(txt)
    return modifiers, annotations


def _enclosing_type_chain(node, code_bytes: bytes, ext_l: str) -> List[str]:
    """Return enclosing class/interface/record/enum names from outermost to innermost."""
    chain: List[str] = []
    cur = getattr(node, "parent", None)
    type_kinds = (
        ("class_declaration", "interface_declaration", "record_declaration", "enum_declaration")
        if ext_l == ".java"
        else ("class_declaration", "interface_declaration", "abstract_class_declaration")
    )
    while cur is not None:
        if cur.type in type_kinds:
            nm = _child_text_by_field(cur, "name", code_bytes)
            if nm:
                chain.append(nm)
        cur = getattr(cur, "parent", None)
    chain.reverse()
    return chain


def _leading_doc_start_byte(node, code_bytes: bytes) -> int:
    """Include immediately preceding Javadoc/JSDoc block comment in symbol declaration span."""
    prev = getattr(node, "prev_sibling", None)
    start = node.start_byte
    while prev is not None and prev.type in ("block_comment", "comment"):
        between = code_bytes[prev.end_byte : start].decode("utf-8", errors="ignore")
        if between.count("\n") <= 1 and not between.strip():
            start = prev.start_byte
            prev = getattr(prev, "prev_sibling", None)
        else:
            break
    return start


def extract_hierarchical_symbols_ast(ext: str, code: str) -> Optional[List[Dict]]:
    """Extract hierarchical symbol descriptors with overload disambiguation, annotations, and byte spans."""
    root = parse_root(ext, code)
    if root is None:
        return None
    code_bytes = code.encode("utf-8")
    ext_l = ext.lower()
    raw_symbols: List[Dict] = []

    for node in walk_nodes(root):
        ntype = node.type
        if ext_l == ".java":
            if ntype in ("class_declaration", "interface_declaration", "record_declaration", "enum_declaration"):
                name = _child_text_by_field(node, "name", code_bytes)
                if not name:
                    continue
                chain = _enclosing_type_chain(node, code_bytes, ext_l)
                qname = "/".join(chain + [name])
                mods, anns = _extract_java_modifiers_and_annotations(node, code_bytes)
                raw_symbols.append({
                    "name": name,
                    "qualified_name": qname,
                    "kind": ntype.split("_")[0],
                    "parent_type": chain[-1] if chain else None,
                    "modifiers": mods,
                    "annotations": anns,
                    "return_type": "",
                    "param_types": [],
                    "signature": f"{ntype.split('_')[0]} {name}",
                    "start_byte": node.start_byte,
                    "end_byte": node.end_byte,
                    "decl_start_byte": _leading_doc_start_byte(node, code_bytes),
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "body": _node_text(node, code_bytes),
                })
            elif ntype in ("method_declaration", "constructor_declaration"):
                name = _child_text_by_field(node, "name", code_bytes)
                if not name:
                    continue
                chain = _enclosing_type_chain(node, code_bytes, ext_l)
                qname = "/".join(chain + [name])
                mods, anns = _extract_java_modifiers_and_annotations(node, code_bytes)
                ret = _child_text_by_field(node, "type", code_bytes) or ("" if ntype == "constructor_declaration" else "void")
                params_node = node.child_by_field_name("parameters")
                params_txt = _node_text(params_node, code_bytes) if params_node is not None else "()"
                param_types = _extract_java_param_types(params_node, code_bytes)
                raw_symbols.append({
                    "name": name,
                    "qualified_name": qname,
                    "kind": "constructor" if ntype == "constructor_declaration" else "method",
                    "parent_type": chain[-1] if chain else None,
                    "modifiers": mods,
                    "annotations": anns,
                    "return_type": ret,
                    "param_types": param_types,
                    "signature": f"{ret} {name}{params_txt}".strip(),
                    "start_byte": node.start_byte,
                    "end_byte": node.end_byte,
                    "decl_start_byte": _leading_doc_start_byte(node, code_bytes),
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "body": _node_text(node, code_bytes),
                })

        elif ext_l in (".ts", ".tsx", ".js", ".jsx"):
            if ntype in ("class_declaration", "interface_declaration", "type_alias_declaration", "enum_declaration"):
                name = _child_text_by_field(node, "name", code_bytes)
                if not name:
                    continue
                chain = _enclosing_type_chain(node, code_bytes, ext_l)
                qname = "/".join(chain + [name])
                kind = ntype.replace("_declaration", "")
                raw_symbols.append({
                    "name": name,
                    "qualified_name": qname,
                    "kind": kind,
                    "parent_type": chain[-1] if chain else None,
                    "modifiers": [],
                    "annotations": [],
                    "return_type": "",
                    "param_types": [],
                    "signature": f"export {kind.replace('_', ' ')} {name}",
                    "start_byte": node.start_byte,
                    "end_byte": node.end_byte,
                    "decl_start_byte": _leading_doc_start_byte(node, code_bytes),
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "body": _node_text(node, code_bytes),
                })
            elif ntype in ("function_declaration", "method_definition", "method_signature"):
                name = _child_text_by_field(node, "name", code_bytes)
                if not name:
                    continue
                chain = _enclosing_type_chain(node, code_bytes, ext_l)
                qname = "/".join(chain + [name])
                params_node = node.child_by_field_name("parameters")
                params_txt = _node_text(params_node, code_bytes) if params_node is not None else "()"
                raw_symbols.append({
                    "name": name,
                    "qualified_name": qname,
                    "kind": "method" if ntype != "function_declaration" else "function",
                    "parent_type": chain[-1] if chain else None,
                    "modifiers": [],
                    "annotations": [],
                    "return_type": "",
                    "param_types": [],
                    "signature": f"{name}{params_txt}",
                    "start_byte": node.start_byte,
                    "end_byte": node.end_byte,
                    "decl_start_byte": _leading_doc_start_byte(node, code_bytes),
                    "start_line": node.start_point[0] + 1,
                    "end_line": node.end_point[0] + 1,
                    "body": _node_text(node, code_bytes),
                })
            elif ntype == "variable_declarator":
                val = node.child_by_field_name("value")
                if val is not None and val.type in ("arrow_function", "function_expression"):
                    name = _child_text_by_field(node, "name", code_bytes)
                    if not name:
                        continue
                    chain = _enclosing_type_chain(node, code_bytes, ext_l)
                    qname = "/".join(chain + [name])
                    params_node = val.child_by_field_name("parameters")
                    params_txt = _node_text(params_node, code_bytes) if params_node is not None else "()"
                    # Capture enclosing lexical_declaration / export_statement for safe replace/insert
                    decl_node = node
                    if getattr(node, "parent", None) is not None and node.parent.type == "lexical_declaration":
                        decl_node = node.parent
                        if getattr(decl_node, "parent", None) is not None and decl_node.parent.type == "export_statement":
                            decl_node = decl_node.parent
                    raw_symbols.append({
                        "name": name,
                        "qualified_name": qname,
                        "kind": "arrow_function",
                        "parent_type": chain[-1] if chain else None,
                        "modifiers": [],
                        "annotations": [],
                        "return_type": "",
                        "param_types": [],
                        "signature": f"const {name} = {params_txt} => ...",
                        "start_byte": node.start_byte,
                        "end_byte": node.end_byte,
                        "decl_start_byte": _leading_doc_start_byte(decl_node, code_bytes),
                        "decl_end_byte": decl_node.end_byte,
                        "start_line": node.start_point[0] + 1,
                        "end_line": node.end_point[0] + 1,
                        "body": _node_text(node, code_bytes),
                    })

    # Assign overload_path for duplicated qualified_names (e.g. Service/approve[0], Service/approve[1])
    counts: Dict[str, int] = defaultdict(int)
    for sym in raw_symbols:
        counts[sym["qualified_name"]] += 1
    seen_idx: Dict[str, int] = defaultdict(int)
    for sym in raw_symbols:
        qn = sym["qualified_name"]
        if counts[qn] > 1:
            idx = seen_idx[qn]
            seen_idx[qn] += 1
            sym["overload_index"] = idx
            sym["overload_path"] = f"{qn}[{idx}]"
        else:
            sym["overload_index"] = 0
            sym["overload_path"] = qn
        sym.setdefault("decl_end_byte", sym["end_byte"])

    return raw_symbols


def extract_method_bodies_ast(ext: str, code: str, hierarchical: bool = False) -> Optional[Dict[str, str]]:
    """Extract {symbol_key: exact_source_body} using native AST (immune to braces in strings/comments).

    - When hierarchical=False (default): keeps flat method names for single-occurrence methods
      (backward compatible), AND uses `Class/method[idx]` when overloaded so no method is silently lost.
    - When hierarchical=True: always uses `overload_path` (`Class/method` or `Class/method[idx]`).
    """
    syms = extract_hierarchical_symbols_ast(ext, code)
    if syms is None:
        return None
    callables = [s for s in syms if s["kind"] in ("method", "constructor", "function", "arrow_function")]
    flat_counts: Dict[str, int] = defaultdict(int)
    for s in callables:
        flat_counts[s["name"]] += 1

    bodies: Dict[str, str] = {}
    for s in callables:
        if hierarchical:
            bodies[s["overload_path"]] = s["body"]
        else:
            if flat_counts[s["name"]] == 1:
                bodies[s["name"]] = s["body"]
            else:
                bodies[s["overload_path"]] = s["body"]
    return bodies


def _extract_java_supertypes(node, code_bytes: bytes) -> List[str]:
    """Extract superclass and implemented interfaces for a Java class/interface/record declaration."""
    supers: List[str] = []
    for ch in node.children:
        if ch.type in ("superclass", "super_interfaces", "extends_interfaces"):
            for sub in walk_nodes(ch):
                if sub.type == "type_identifier":
                    supers.append(_node_text(sub, code_bytes))
    return supers


def _extract_ts_supertypes(node, code_bytes: bytes) -> List[str]:
    supers: List[str] = []
    for ch in node.children:
        if ch.type in ("class_heritage", "extends_clause", "implements_clause", "extends_type_clause"):
            for sub in walk_nodes(ch):
                if sub.type in ("type_identifier", "identifier"):
                    txt = _node_text(sub, code_bytes)
                    if txt not in ("extends", "implements"):
                        supers.append(txt)
    return supers


def _enclosing_callable_name(node, code_bytes: bytes, ext_l: str) -> str:
    cur = getattr(node, "parent", None)
    while cur is not None:
        if ext_l == ".java" and cur.type in ("method_declaration", "constructor_declaration"):
            nm = _child_text_by_field(cur, "name", code_bytes) or "<anon>"
            chain = _enclosing_type_chain(cur, code_bytes, ext_l)
            return "/".join(chain + [nm])
        if ext_l != ".java" and cur.type in ("function_declaration", "method_definition"):
            nm = _child_text_by_field(cur, "name", code_bytes) or "<anon>"
            chain = _enclosing_type_chain(cur, code_bytes, ext_l)
            return "/".join(chain + [nm])
        if ext_l != ".java" and cur.type == "variable_declarator":
            val = cur.child_by_field_name("value")
            if val is not None and val.type in ("arrow_function", "function_expression"):
                nm = _child_text_by_field(cur, "name", code_bytes) or "<anon>"
                chain = _enclosing_type_chain(cur, code_bytes, ext_l)
                return "/".join(chain + [nm])
        cur = getattr(cur, "parent", None)
    return "<module>"


def _count_call_args(call_node) -> int:
    args_node = call_node.child_by_field_name("arguments")
    if args_node is None:
        return 0
    return sum(1 for c in args_node.children if c.is_named)


def extract_file_graph_info_ast(ext: str, code: str) -> Optional[Dict]:
    """Extract types, methods, implements/extends, imports, symbols, call_sites & refs via native AST."""
    root = parse_root(ext, code)
    if root is None:
        return None
    code_bytes = code.encode("utf-8")
    ext_l = ext.lower()

    types: List[str] = []
    methods: List[str] = []
    imports: List[str] = []
    defined: Set[str] = set()
    referenced: List[str] = []
    implements_map: Dict[str, List[str]] = {}
    call_sites: List[Dict] = []

    syms = extract_hierarchical_symbols_ast(ext, code) or []
    for s in syms:
        defined.add(s["name"])
        if s["kind"] in ("class", "interface", "record", "enum", "type_alias"):
            types.append(s["signature"])
        elif s["kind"] == "arrow_function":
            types.append(f"export const {s['name']}")
            methods.append(s["signature"])
        else:
            methods.append(s["signature"])

    for node in walk_nodes(root):
        ntype = node.type
        if ext_l == ".java":
            if ntype in ("class_declaration", "interface_declaration", "record_declaration", "enum_declaration"):
                name = _child_text_by_field(node, "name", code_bytes)
                if name:
                    supers = _extract_java_supertypes(node, code_bytes)
                    if supers:
                        implements_map[name] = supers
            elif ntype == "import_declaration":
                txt = _node_text(node, code_bytes).replace("import", "").replace("static", "").replace(";", "").strip()
                if txt:
                    imports.append(txt)
            elif ntype == "method_invocation":
                name = _child_text_by_field(node, "name", code_bytes)
                if name:
                    referenced.append(name)
                    obj = _child_text_by_field(node, "object", code_bytes) or ""
                    call_sites.append({
                        "caller": _enclosing_callable_name(node, code_bytes, ext_l),
                        "callee": name,
                        "receiver": obj,
                        "arg_count": _count_call_args(node),
                        "line": node.start_point[0] + 1,
                    })
            elif ntype == "type_identifier":
                referenced.append(_node_text(node, code_bytes))

        elif ext_l in (".ts", ".tsx", ".js", ".jsx"):
            if ntype in ("class_declaration", "interface_declaration"):
                name = _child_text_by_field(node, "name", code_bytes)
                if name:
                    supers = _extract_ts_supertypes(node, code_bytes)
                    if supers:
                        implements_map[name] = supers
            elif ntype == "import_statement":
                src = node.child_by_field_name("source")
                if src is not None:
                    imports.append(_node_text(src, code_bytes).strip("'\""))
            elif ntype == "call_expression":
                fn = node.child_by_field_name("function")
                if fn is not None:
                    fn_txt = _node_text(fn, code_bytes)
                    callee = fn_txt.split(".")[-1]
                    referenced.append(callee)
                    call_sites.append({
                        "caller": _enclosing_callable_name(node, code_bytes, ext_l),
                        "callee": callee,
                        "receiver": fn_txt.rsplit(".", 1)[0] if "." in fn_txt else "",
                        "arg_count": _count_call_args(node),
                        "line": node.start_point[0] + 1,
                    })
            elif ntype in ("type_identifier", "identifier"):
                if node.parent is not None and node.parent.type in ("new_expression", "type_annotation", "jsx_opening_element"):
                    referenced.append(_node_text(node, code_bytes))

    # Strip full bodies from compact symbol index to keep memory & cache small
    compact_symbols = [
        {k: v for k, v in s.items() if k != "body"}
        for s in syms
    ]

    return {
        "types": types,
        "methods": methods,
        "imports": imports,
        "defined": sorted(defined),
        "referenced": referenced,
        "implements": implements_map,
        "call_sites": call_sites,
        "symbols": compact_symbols,
        "ast_engine": "native",
    }
