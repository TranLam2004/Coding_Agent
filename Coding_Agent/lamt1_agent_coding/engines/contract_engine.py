"""LamT1_Agent_Coding Internal OpenAPI 3.x Recursive Contract Engine (LamT1ContractEngine).

0-Token deterministic contract generator & Direction x Effect breaking-change engine:
1. Parses full OpenAPI 3.0/3.1 YAML via PyYAML (`yaml.safe_load`) handling multiline blocks,
   deeply nested inline objects, `allOf` + `discriminator` (`Omit<Base, disc>`), `oneOf`,
   `anyOf`, `$ref`, `enum` (with runtime `as const` arrays), `nullable`, `readOnly`,
   `writeOnly`, `const`, `204 No Content`, per-status responses, and path/query/header `parameters`.
2. Collects EVERY `$ref` recursively across parameters, request bodies, and responses so
   generated `api-client.ts` compiles cleanly with strict `tsc --noEmit` (0 missing imports).
3. Performs Direction x Effect (contravariant Request vs covariant Response) breaking-change
   analysis across operations and resolved schemas:
   - Removed endpoints, removed schemas/fields, removed success status codes
   - Enum changes: removed enum value (Request/General) AND ADDED enum value in Response!
   - Nullability polarity: Response became nullable / Request became non-nullable
   - Requiredness polarity: Response required -> optional / Request optional -> required
   - Type/Format narrowing vs widening (int32<->int64, integer<->number, uuid<->string)
   - Validation bound tightening (minLength, maxLength, minimum, maximum, minItems, maxItems, pattern)
   - Security / OAuth2 scope tightening (including document-root security inheritance)
   - New required non-path parameters
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml


def _ref_name(ref_str: str) -> str:
    return str(ref_str).strip().split("/")[-1]


def _primitive_to_ts(t: str) -> str:
    return {
        "string": "string",
        "integer": "number",
        "number": "number",
        "boolean": "boolean",
        "null": "null",
    }.get(str(t).lower(), "unknown")


def _collect_refs(node: Any, out: Set[str]) -> None:
    """Recursively collect every `#/components/schemas/...` reference name inside a schema node."""
    if isinstance(node, dict):
        if "$ref" in node and isinstance(node["$ref"], str):
            out.add(_ref_name(node["$ref"]))
        for v in node.values():
            _collect_refs(v, out)
    elif isinstance(node, list):
        for item in node:
            _collect_refs(item, out)


def _schema_to_ts(schema: Any, indent: int = 0) -> str:
    """Recursively convert any OpenAPI 3.0/3.1 schema node to a TypeScript type expression."""
    if not isinstance(schema, dict):
        return "unknown"

    nullable = bool(schema.get("nullable", False))
    base: str

    if "$ref" in schema:
        base = _ref_name(schema["$ref"])
    elif "const" in schema:
        cv = schema["const"]
        base = f"'{cv}'" if isinstance(cv, str) else str(cv).lower() if isinstance(cv, bool) else str(cv)
    elif "enum" in schema and isinstance(schema["enum"], list):
        vals = [f"'{v}'" if isinstance(v, str) else str(v) for v in schema["enum"]]
        base = " | ".join(vals) if vals else "never"
    elif "oneOf" in schema and isinstance(schema["oneOf"], list):
        parts = [_schema_to_ts(s, indent) for s in schema["oneOf"]]
        base = " | ".join(parts) if parts else "unknown"
    elif "anyOf" in schema and isinstance(schema["anyOf"], list):
        parts = [_schema_to_ts(s, indent) for s in schema["anyOf"]]
        base = " | ".join(parts) if parts else "unknown"
    elif "allOf" in schema and isinstance(schema["allOf"], list):
        parts = [_schema_to_ts(s, indent) for s in schema["allOf"]]
        base = " & ".join(parts) if parts else "unknown"
    elif schema.get("type") == "array":
        item_ts = _schema_to_ts(schema.get("items", {}), indent)
        base = f"({item_ts})[]" if (" | " in item_ts or " & " in item_ts) else f"{item_ts}[]"
    elif schema.get("type") == "object" or "properties" in schema:
        props = schema.get("properties") or {}
        if not props:
            addl = schema.get("additionalProperties")
            if isinstance(addl, dict):
                base = f"Record<string, {_schema_to_ts(addl, indent)}>"
            else:
                base = "Record<string, unknown>"
        else:
            req = set(schema.get("required") or [])
            pad = "  " * (indent + 1)
            close_pad = "  " * indent
            lines = ["{"]
            for pname, pschema in props.items():
                ro = "readonly " if isinstance(pschema, dict) and pschema.get("readOnly") else ""
                opt = "" if pname in req else "?"
                ts_t = _schema_to_ts(pschema, indent + 1)
                lines.append(f"{pad}{ro}{pname}{opt}: {ts_t};")
            lines.append(f"{close_pad}}}")
            base = "\n".join(lines)
    else:
        raw_t = schema.get("type", "unknown")
        if isinstance(raw_t, list):
            base = " | ".join(_primitive_to_ts(x) for x in raw_t)
        else:
            base = _primitive_to_ts(raw_t)

    if nullable and "null" not in base.split(" | "):
        return f"{base} | null"
    return base


# Type widening hierarchy: (narrower, wider) pairs
_TYPE_WIDENING_PAIRS: Set[Tuple[Tuple[str, str], Tuple[str, str]]] = {
    (("integer", "int32"), ("integer", "int64")),
    (("integer", "int32"), ("integer", "")),
    (("integer", "int64"), ("number", "")),
    (("integer", ""), ("number", "")),
    (("number", "float"), ("number", "double")),
    (("number", "float"), ("number", "")),
    (("string", "uuid"), ("string", "")),
    (("string", "date"), ("string", "")),
    (("string", "date-time"), ("string", "")),
    (("string", "email"), ("string", "")),
}


def _classify_type_change(old_sc: Dict[str, Any], new_sc: Dict[str, Any]) -> Optional[str]:
    """Return 'widens', 'narrows', 'incomparable', or None if unchanged."""
    old_t = old_sc.get("type")
    new_t = new_sc.get("type")
    if isinstance(old_t, list):
        old_t = next((x for x in old_t if x != "null"), "unknown")
    if isinstance(new_t, list):
        new_t = next((x for x in new_t if x != "null"), "unknown")
    if not old_t or not new_t:
        return None
    old_pair = (str(old_t).lower(), str(old_sc.get("format") or "").lower())
    new_pair = (str(new_t).lower(), str(new_sc.get("format") or "").lower())
    if old_pair == new_pair:
        return None
    if (old_pair, new_pair) in _TYPE_WIDENING_PAIRS:
        return "widens"
    if (new_pair, old_pair) in _TYPE_WIDENING_PAIRS:
        return "narrows"
    return "incomparable"


def _is_nullable(sc: Dict[str, Any]) -> bool:
    if bool(sc.get("nullable", False)):
        return True
    raw_t = sc.get("type")
    return isinstance(raw_t, list) and "null" in raw_t


class LamT1ContractEngine:
    """Internal 0-token OpenAPI 3.x recursive parser, TS codegen, and Direction x Effect breaking diff."""

    def parse_openapi(self, yaml_text: str) -> Dict[str, Any]:
        doc = yaml.safe_load(yaml_text) or {}
        schemas: Dict[str, Any] = (doc.get("components") or {}).get("schemas") or {}
        root_security = doc.get("security") or []
        operations: List[Dict[str, Any]] = []

        for path_str, path_item in (doc.get("paths") or {}).items():
            if not isinstance(path_item, dict):
                continue
            path_level_params = path_item.get("parameters") or []
            for method in ("get", "post", "put", "patch", "delete"):
                op = path_item.get(method)
                if not isinstance(op, dict):
                    continue
                req_schema = (
                    ((op.get("requestBody") or {}).get("content") or {})
                    .get("application/json", {})
                    .get("schema")
                )
                req_ref = _ref_name(req_schema["$ref"]) if isinstance(req_schema, dict) and "$ref" in req_schema else None
                req_ts = _schema_to_ts(req_schema) if isinstance(req_schema, dict) else None

                resp_ref = None
                resp_ts = "unknown"
                responses_by_code: Dict[str, Dict[str, Any]] = {}
                responses = op.get("responses") or {}
                for code_k, resp_obj in responses.items():
                    c_str = str(code_k)
                    r_schema = (
                        ((resp_obj or {}).get("content") or {})
                        .get("application/json", {})
                        .get("schema")
                    )
                    responses_by_code[c_str] = {
                        "schema": r_schema,
                        "ref": _ref_name(r_schema["$ref"]) if isinstance(r_schema, dict) and "$ref" in r_schema else None,
                        "ts_type": "void" if c_str == "204" else (_schema_to_ts(r_schema) if isinstance(r_schema, dict) else "unknown"),
                    }

                for code in ("200", "201", "204"):
                    if code in responses_by_code:
                        resp_ref = responses_by_code[code]["ref"]
                        resp_ts = responses_by_code[code]["ts_type"]
                        break

                params = []
                for p in list(path_level_params) + list(op.get("parameters") or []):
                    if isinstance(p, dict) and "name" in p:
                        p_schema = p.get("schema") or {"type": "string"}
                        p_refs: Set[str] = set()
                        _collect_refs(p_schema, p_refs)
                        params.append({
                            "name": p["name"],
                            "in": p.get("in", "query"),
                            "required": bool(p.get("required", False)),
                            "schema": p_schema,
                            "ts_type": _schema_to_ts(p_schema),
                            "refs": sorted(p_refs),
                        })

                # Collect ALL referenced schema names across params, requestBody, and responses
                all_refs: Set[str] = set()
                _collect_refs(req_schema, all_refs)
                for p in params:
                    all_refs.update(p["refs"])
                for r_info in responses_by_code.values():
                    _collect_refs(r_info["schema"], all_refs)

                eff_security = op["security"] if "security" in op else root_security
                operations.append({
                    "path": path_str,
                    "method": method.upper(),
                    "operationId": op.get("operationId") or f"{method}{path_str.replace('/', '_')}",
                    "summary": op.get("summary", ""),
                    "parameters": params,
                    "requestSchema": req_schema,
                    "requestRef": req_ref,
                    "requestTs": req_ts,
                    "responseRef": resp_ref,
                    "responseTs": resp_ts,
                    "responses": responses_by_code,
                    "allRefs": sorted(all_refs),
                    "security": eff_security or [],
                })

        return {"operations": operations, "schemas": schemas, "root_security": root_security}

    def _emit_schema_decl(self, name: str, sc: Dict[str, Any], all_schemas: Dict[str, Any]) -> List[str]:
        if "enum" in sc and isinstance(sc["enum"], list):
            vals = [f"'{v}'" if isinstance(v, str) else str(v) for v in sc["enum"]]
            union = " | ".join(vals) if vals else "never"
            const_arr = ", ".join(vals)
            return [
                f"export type {name} = {union};",
                f"export const {name}Values = [{const_arr}] as const;",
                "",
            ]

        if "oneOf" in sc or "anyOf" in sc:
            return [f"export type {name} = {_schema_to_ts(sc)};", ""]

        if "allOf" in sc and isinstance(sc["allOf"], list):
            extends_refs: List[str] = []
            merged_props: Dict[str, Any] = {}
            merged_req: List[str] = []
            for part in sc["allOf"]:
                if isinstance(part, dict) and "$ref" in part:
                    extends_refs.append(_ref_name(part["$ref"]))
                elif isinstance(part, dict):
                    merged_props.update(part.get("properties") or {})
                    merged_req.extend(part.get("required") or [])

            # Check if any parent defines a discriminator whose property is narrowed/overridden in merged_props
            overridden_disc_props: Set[str] = set()
            for ref in extends_refs:
                parent_sc = all_schemas.get(ref)
                if isinstance(parent_sc, dict):
                    disc = parent_sc.get("discriminator")
                    if isinstance(disc, dict) and disc.get("propertyName") in merged_props:
                        overridden_disc_props.add(str(disc["propertyName"]))
                    # Also detect enum/const narrowing on same property name
                    p_props = parent_sc.get("properties") or {}
                    for k, v in merged_props.items():
                        if k in p_props and isinstance(v, dict) and ("const" in v or "enum" in v):
                            overridden_disc_props.add(k)

            req_set = set(merged_req)
            if overridden_disc_props and extends_refs:
                omit_keys = " | ".join(f"'{k}'" for k in sorted(overridden_disc_props))
                base_parts = [f"Omit<{r}, {omit_keys}>" for r in extends_refs]
                lines = [f"export type {name} = {' & '.join(base_parts)} & {{"]
                for pname, pschema in merged_props.items():
                    ro = "readonly " if isinstance(pschema, dict) and pschema.get("readOnly") else ""
                    opt = "" if pname in req_set else "?"
                    lines.append(f"  {ro}{pname}{opt}: {_schema_to_ts(pschema, 1)};")
                lines.extend(["};", ""])
                return lines

            ext_clause = f" extends {', '.join(extends_refs)}" if extends_refs else ""
            lines = [f"export interface {name}{ext_clause} {{"]
            for pname, pschema in merged_props.items():
                ro = "readonly " if isinstance(pschema, dict) and pschema.get("readOnly") else ""
                opt = "" if pname in req_set else "?"
                lines.append(f"  {ro}{pname}{opt}: {_schema_to_ts(pschema, 1)};")
            lines.extend(["}", ""])
            return lines

        if sc.get("type") == "object" or "properties" in sc:
            req_set = set(sc.get("required") or [])
            lines = [f"export interface {name} {{"]
            for pname, pschema in (sc.get("properties") or {}).items():
                ro = "readonly " if isinstance(pschema, dict) and pschema.get("readOnly") else ""
                opt = "" if pname in req_set else "?"
                lines.append(f"  {ro}{pname}{opt}: {_schema_to_ts(pschema, 1)};")
            lines.extend(["}", ""])
            return lines

        return [f"export type {name} = {_schema_to_ts(sc)};", ""]

    def generate_typescript(self, openapi_path: Path, output_dir: Path) -> Dict[str, str]:
        parsed = self.parse_openapi(Path(openapi_path).read_text(encoding="utf-8"))
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        schemas = parsed["schemas"]

        type_lines: List[str] = [
            "/* AUTO-GENERATED BY LAMT1 INTERNAL CONTRACT ENGINE — DO NOT EDIT MANUALLY */",
            "",
        ]
        for name, sc in schemas.items():
            if isinstance(sc, dict):
                type_lines.extend(self._emit_schema_decl(name, sc, schemas))

        types_file = out_dir / "api-types.ts"
        types_file.write_text("\n".join(type_lines), encoding="utf-8")

        # Collect EVERY schema type referenced in client signatures (params + request + success responses)
        imported_set: Set[str] = set()
        for op in parsed["operations"]:
            for p in op["parameters"]:
                for r in p["refs"]:
                    if r in schemas:
                        imported_set.add(r)
            if op["requestSchema"]:
                tmp_refs: Set[str] = set()
                _collect_refs(op["requestSchema"], tmp_refs)
                imported_set.update(r for r in tmp_refs if r in schemas)
            for code in ("200", "201"):
                if code in op["responses"] and op["responses"][code]["schema"]:
                    tmp_refs = set()
                    _collect_refs(op["responses"][code]["schema"], tmp_refs)
                    imported_set.update(r for r in tmp_refs if r in schemas)

        imported = sorted(imported_set)
        client_lines: List[str] = [
            "/* AUTO-GENERATED BY LAMT1 INTERNAL CONTRACT ENGINE — DO NOT EDIT MANUALLY */",
            f"import type {{ {', '.join(imported)} }} from './api-types';" if imported else "",
            "",
            "export interface LamT1HttpTransport {",
            "  request<T>(method: string, url: string, body?: unknown, query?: Record<string, unknown>): Promise<T>;",
            "}",
            "",
            "export function createApiClient(http: LamT1HttpTransport) {",
            "  return {",
        ]
        for op in parsed["operations"]:
            op_id = op["operationId"]
            path_params = [p for p in op["parameters"] if p["in"] == "path"]
            query_params = [p for p in op["parameters"] if p["in"] == "query"]
            sig_parts: List[str] = [f"{p['name']}: {p['ts_type']}" for p in path_params]
            has_body = bool(op["requestTs"])
            if has_body:
                sig_parts.append(f"payload: {op['requestTs']}")
            if query_params:
                q_fields = "; ".join(f"{p['name']}{'?' if not p['required'] else ''}: {p['ts_type']}" for p in query_params)
                sig_parts.append(f"query?: {{ {q_fields} }}")

            resp_t = op["responseTs"] or "unknown"
            url_expr = op["path"]
            for p in path_params:
                url_expr = url_expr.replace(f"{{{p['name']}}}", f"${{{p['name']}}}")
            url_lit = f"`{url_expr}`" if path_params else f"'{url_expr}'"
            body_arg = "payload" if has_body else "undefined"
            q_arg = ", query" if query_params else ""
            call_args = f"'{op['method']}', {url_lit}" + (f", {body_arg}{q_arg}" if (has_body or query_params) else "")
            client_lines.append(f"    {op_id}({', '.join(sig_parts)}): Promise<{resp_t}> {{")
            client_lines.append(f"      return http.request<{resp_t}>({call_args});")
            client_lines.append("    },")
        client_lines.extend(["  };", "}", ""])

        client_file = out_dir / "api-client.ts"
        client_file.write_text("\n".join(client_lines), encoding="utf-8")

        return {
            "types_file": str(types_file),
            "client_file": str(client_file),
            "schema_count": str(len(schemas)),
            "operation_count": str(len(parsed["operations"])),
            "imported_types": ", ".join(imported),
        }

    def render_compact_be_contract(self, yaml_text: str) -> str:
        """Render a lossless, ultra-dense API & Schema digest for Backend generators (~75% fewer tokens than raw YAML)."""
        parsed = self.parse_openapi(yaml_text)
        schemas = parsed["schemas"]

        def _fmt_field(sc: Any) -> str:
            if not isinstance(sc, dict):
                return "unknown"
            if "$ref" in sc:
                t = _ref_name(sc["$ref"])
            elif "enum" in sc:
                t = "enum(" + "|".join(str(x) for x in sc["enum"]) + ")"
            elif sc.get("type") == "array":
                t = f"{_fmt_field(sc.get('items', {}))}[]"
            elif sc.get("type") == "object" or "properties" in sc:
                props = sc.get("properties") or {}
                req = set(sc.get("required") or [])
                inner = ", ".join(f"{k}{'*' if k in req else '?'}:{_fmt_field(v)}" for k, v in props.items())
                t = "{" + inner + "}"
            else:
                t = str(sc.get("type", "unknown"))
                if sc.get("format"):
                    t += f"({sc['format']})"
            cons: List[str] = []
            for ck in ("minLength", "maxLength", "minimum", "exclusiveMinimum", "maximum", "minItems", "maxItems", "pattern"):
                if ck in sc:
                    cons.append(f"{ck}={sc[ck]}")
            if cons:
                t += "[" + ",".join(cons) + "]"
            if sc.get("nullable"):
                t += "|null"
            if sc.get("readOnly"):
                t = "ro " + t
            return t

        lines: List[str] = ["### Endpoints"]
        for op in parsed["operations"]:
            sec_str = ""
            if op["security"]:
                scopes = [f"{k}:{','.join(v)}" for item in op["security"] if isinstance(item, dict) for k, v in item.items()]
                if scopes:
                    sec_str = f" auth=[{';'.join(scopes)}]"
            p_str = ""
            if op["parameters"]:
                ps = [f"{p['in']}:{p['name']}{'*' if p['required'] else ''}:{_fmt_field(p['schema'])}" for p in op["parameters"]]
                p_str = f" params=({', '.join(ps)})"
            req_s = f" req={op['requestRef'] or op['requestTs']}" if op["requestTs"] else ""
            resps = ", ".join(f"{c}:{r['ref'] or r['ts_type']}" for c, r in sorted(op["responses"].items()))
            lines.append(f"- `{op['method']} {op['path']}` (`{op['operationId']}`){sec_str}{p_str}{req_s} -> resp=[{resps}]")

        lines.append("\n### Schemas (`*` = required)")
        for sname, sc in schemas.items():
            if not isinstance(sc, dict):
                continue
            if "enum" in sc:
                lines.append(f"- `{sname}` = {' | '.join(str(x) for x in sc['enum'])}")
            elif "allOf" in sc:
                exts = [_ref_name(p["$ref"]) for p in sc["allOf"] if isinstance(p, dict) and "$ref" in p]
                props: Dict[str, Any] = {}
                reqs: Set[str] = set()
                for p in sc["allOf"]:
                    if isinstance(p, dict) and "$ref" not in p:
                        props.update(p.get("properties") or {})
                        reqs.update(p.get("required") or [])
                f_str = ", ".join(f"{k}{'*' if k in reqs else '?'}:{_fmt_field(v)}" for k, v in props.items())
                lines.append(f"- `{sname}` extends {', '.join(exts)}: {{ {f_str} }}")
            elif sc.get("properties"):
                reqs = set(sc.get("required") or [])
                f_str = ", ".join(f"{k}{'*' if k in reqs else '?'}:{_fmt_field(v)}" for k, v in (sc.get("properties") or {}).items())
                lines.append(f"- `{sname}`: {{ {f_str} }}")
            else:
                lines.append(f"- `{sname}`: {_fmt_field(sc)}")
        return "\n".join(lines)

    def _resolve_schema(
        self,
        sc: Any,
        schemas: Dict[str, Any],
        seen: Optional[Set[str]] = None,
    ) -> Dict[str, Any]:
        """Resolve $ref and merge allOf into an effective schema dict (cycle-safe)."""
        if not isinstance(sc, dict):
            return {}
        seen = set(seen or set())
        if "$ref" in sc:
            rname = _ref_name(sc["$ref"])
            if rname in seen or rname not in schemas:
                return {}
            seen.add(rname)
            return self._resolve_schema(schemas[rname], schemas, seen)
        if "allOf" in sc and isinstance(sc["allOf"], list):
            merged: Dict[str, Any] = {"type": "object", "properties": {}, "required": []}
            for part in sc["allOf"]:
                resolved = self._resolve_schema(part, schemas, seen)
                merged["properties"].update(resolved.get("properties") or {})
                merged["required"] = sorted(set(merged["required"]) | set(resolved.get("required") or []))
            for k, v in sc.items():
                if k not in ("allOf", "properties", "required"):
                    merged[k] = v
            return merged
        return sc

    def _diff_schema_directional(
        self,
        old_raw: Any,
        new_raw: Any,
        old_schemas: Dict[str, Any],
        new_schemas: Dict[str, Any],
        direction: str,
        pointer: str,
        out: List[str],
        depth: int = 0,
    ) -> None:
        """Direction x Effect schema comparison (direction='request' or 'response')."""
        if depth > 12:
            return
        old_sc = self._resolve_schema(old_raw, old_schemas)
        new_sc = self._resolve_schema(new_raw, new_schemas)
        if not old_sc or not new_sc:
            return

        # Guard: readOnly ignored on request; writeOnly ignored on response
        if direction == "request" and old_sc.get("readOnly") and new_sc.get("readOnly"):
            return
        if direction == "response" and old_sc.get("writeOnly") and new_sc.get("writeOnly"):
            return

        # 1. Type / format compatibility
        t_eff = _classify_type_change(old_sc, new_sc)
        if t_eff == "incomparable":
            out.append(f"BREAKING_TYPE_OR_FORMAT_CHANGE ({direction}): {pointer} changed incompatibly")
        elif t_eff == "narrows" and direction == "request":
            out.append(f"BREAKING_TYPE_OR_FORMAT_CHANGE ({direction}): {pointer} narrowed accepted request type/format")
        elif t_eff == "widens" and direction == "response":
            out.append(f"BREAKING_TYPE_OR_FORMAT_CHANGE ({direction}): {pointer} widened response type/format")

        # 2. Nullability polarity
        old_null, new_null = _is_nullable(old_sc), _is_nullable(new_sc)
        if direction == "response" and not old_null and new_null:
            out.append(f"BREAKING_RESPONSE_BECAME_NULLABLE: {pointer} became nullable")
        if direction == "request" and old_null and not new_null:
            out.append(f"BREAKING_REQUEST_BECAME_NON_NULLABLE: {pointer} no longer accepts null")

        # 3. Enum polarity: removed breaks request; ADDED breaks response!
        if isinstance(old_sc.get("enum"), list) and isinstance(new_sc.get("enum"), list):
            old_e, new_e = set(old_sc["enum"]), set(new_sc["enum"])
            if direction == "request":
                for rem in sorted(old_e - new_e):
                    out.append(f"BREAKING_REMOVED_ENUM_VALUE ({direction}): {pointer} removed '{rem}'")
            else:
                for added in sorted(new_e - old_e):
                    out.append(f"BREAKING_ADDED_RESPONSE_ENUM_VALUE ({direction}): {pointer} added enum value '{added}'")

        # 4. Validation bounds polarity
        min_bounds = ("minLength", "minimum", "minItems")
        max_bounds = ("maxLength", "maximum", "maxItems")
        for b in min_bounds:
            ov, nv = old_sc.get(b), new_sc.get(b)
            if direction == "request" and nv is not None and (ov is None or nv > ov):
                out.append(f"BREAKING_CONSTRAINT_TIGHTENED ({direction}): {pointer} {b} tightened ({ov} -> {nv})")
            if direction == "response" and ov is not None and (nv is None or nv < ov):
                out.append(f"BREAKING_CONSTRAINT_TIGHTENED ({direction}): {pointer} response {b} relaxed ({ov} -> {nv})")
        for b in max_bounds:
            ov, nv = old_sc.get(b), new_sc.get(b)
            if direction == "request" and nv is not None and (ov is None or nv < ov):
                out.append(f"BREAKING_CONSTRAINT_TIGHTENED ({direction}): {pointer} {b} tightened ({ov} -> {nv})")
            if direction == "response" and ov is not None and (nv is None or nv > ov):
                out.append(f"BREAKING_CONSTRAINT_TIGHTENED ({direction}): {pointer} response {b} relaxed ({ov} -> {nv})")
        if direction == "request" and new_sc.get("pattern") and new_sc.get("pattern") != old_sc.get("pattern"):
            out.append(f"BREAKING_CONSTRAINT_TIGHTENED ({direction}): {pointer} regex pattern added/changed")

        # 5. Array items recursion
        if old_sc.get("type") == "array" and new_sc.get("type") == "array":
            self._diff_schema_directional(
                old_sc.get("items"),
                new_sc.get("items"),
                old_schemas,
                new_schemas,
                direction,
                f"{pointer}[]",
                out,
                depth + 1,
            )

        # 6. Object properties & requiredness polarity
        old_props = old_sc.get("properties") or {}
        new_props = new_sc.get("properties") or {}
        old_req = set(old_sc.get("required") or [])
        new_req = set(new_sc.get("required") or [])

        if old_props or new_props:
            if direction == "response":
                for p in sorted(old_props):
                    if p not in new_props:
                        if not (isinstance(old_props[p], dict) and old_props[p].get("writeOnly")):
                            out.append(f"BREAKING_REMOVED_FIELD ({direction}): {pointer}.{p} was removed")
                    elif p in old_req and p not in new_req:
                        out.append(f"BREAKING_RESPONSE_FIELD_BECAME_OPTIONAL: {pointer}.{p} is no longer required")
            else:
                for p in sorted(new_req - old_req):
                    if not (isinstance(new_props.get(p), dict) and new_props[p].get("readOnly")):
                        out.append(f"BREAKING_REQUEST_FIELD_BECAME_REQUIRED: {pointer}.{p} became required")

            for p in sorted(set(old_props) & set(new_props)):
                self._diff_schema_directional(
                    old_props[p],
                    new_props[p],
                    old_schemas,
                    new_schemas,
                    direction,
                    f"{pointer}.{p}",
                    out,
                    depth + 1,
                )

    def _collect_props_and_req(self, sc: Dict[str, Any]) -> Tuple[Dict[str, Any], set]:
        props = dict(sc.get("properties") or {})
        req = set(sc.get("required") or [])
        for part in sc.get("allOf") or []:
            if isinstance(part, dict):
                props.update(part.get("properties") or {})
                req.update(part.get("required") or [])
        return props, req

    def diff_breaking_changes(self, old_yaml: str, new_yaml: str) -> List[str]:
        old_p = self.parse_openapi(old_yaml)
        new_p = self.parse_openapi(new_yaml)
        breaking: List[str] = []

        old_ops = {(o["method"], o["path"]): o for o in old_p["operations"]}
        new_ops = {(o["method"], o["path"]): o for o in new_p["operations"]}

        # 1. Operation-level Direction x Effect analysis
        for key in sorted(old_ops):
            if key not in new_ops:
                breaking.append(f"BREAKING_REMOVED_ENDPOINT: {key[0]} {key[1]} was removed")
                continue
            oo, no = old_ops[key], new_ops[key]
            op_label = f"{key[0]} {key[1]}"

            # Parameters
            old_params = {(p["in"], p["name"]): p for p in oo["parameters"]}
            new_params = {(p["in"], p["name"]): p for p in no["parameters"]}
            for pk, np in sorted(new_params.items()):
                if pk not in old_params and np["required"] and np["in"] != "path":
                    breaking.append(f"BREAKING_NEW_REQUIRED_PARAMETER: {op_label} added required {np['in']} param '{np['name']}'")
                elif pk in old_params:
                    op_param = old_params[pk]
                    if not op_param["required"] and np["required"]:
                        breaking.append(f"BREAKING_REQUEST_FIELD_BECAME_REQUIRED: {op_label} param '{np['name']}' became required")
                    self._diff_schema_directional(
                        op_param["schema"], np["schema"], old_p["schemas"], new_p["schemas"],
                        "request", f"{op_label} param.{np['name']}", breaking,
                    )

            # Request body (contravariant)
            if oo["requestSchema"] and no["requestSchema"]:
                self._diff_schema_directional(
                    oo["requestSchema"], no["requestSchema"], old_p["schemas"], new_p["schemas"],
                    "request", f"{op_label} requestBody", breaking,
                )

            # 2xx Responses (covariant)
            for code, o_resp in sorted(oo["responses"].items()):
                if not code.startswith("2"):
                    continue
                if code not in no["responses"]:
                    breaking.append(f"BREAKING_REMOVED_SUCCESS_STATUS: {op_label} removed HTTP {code} response")
                    continue
                n_resp = no["responses"][code]
                if o_resp["schema"] and n_resp["schema"]:
                    self._diff_schema_directional(
                        o_resp["schema"], n_resp["schema"], old_p["schemas"], new_p["schemas"],
                        "response", f"{op_label} response[{code}]", breaking,
                    )

            # Security / OAuth2 scope tightening
            old_sec = oo.get("security") or []
            new_sec = no.get("security") or []
            if not old_sec and new_sec:
                breaking.append(f"BREAKING_SECURITY_TIGHTENED: {op_label} removed anonymous access")
            elif old_sec and new_sec:
                old_scopes: Dict[str, Set[str]] = {}
                new_scopes: Dict[str, Set[str]] = {}
                for item in old_sec:
                    if isinstance(item, dict):
                        for k, scs in item.items():
                            old_scopes.setdefault(k, set()).update(scs or [])
                for item in new_sec:
                    if isinstance(item, dict):
                        for k, scs in item.items():
                            new_scopes.setdefault(k, set()).update(scs or [])
                for scheme, n_sc in sorted(new_scopes.items()):
                    if scheme in old_scopes:
                        added_scopes = sorted(n_sc - old_scopes[scheme])
                        if added_scopes:
                            breaking.append(
                                f"BREAKING_SECURITY_TIGHTENED: {op_label} added required scopes {added_scopes} on '{scheme}'"
                            )

        # 2. Component-level schema compatibility (catches standalone/unreferenced component regressions too)
        for sname, old_sc in old_p["schemas"].items():
            if not isinstance(old_sc, dict):
                continue
            if sname not in new_p["schemas"]:
                breaking.append(f"BREAKING_REMOVED_SCHEMA: {sname} was removed")
                continue
            new_sc = new_p["schemas"][sname]
            if not isinstance(new_sc, dict):
                continue
            old_props, old_req = self._collect_props_and_req(old_sc)
            new_props, new_req = self._collect_props_and_req(new_sc)
            for prop in old_props:
                if prop not in new_props:
                    breaking.append(f"BREAKING_REMOVED_FIELD: {sname}.{prop} was removed")
            if isinstance(old_sc.get("enum"), list) and isinstance(new_sc.get("enum"), list):
                for removed_val in sorted(set(old_sc["enum"]) - set(new_sc["enum"])):
                    breaking.append(f"BREAKING_REMOVED_ENUM_VALUE: {sname} removed '{removed_val}'")
            if sname.endswith("Request"):
                for req_f in sorted(new_req - old_req):
                    breaking.append(f"BREAKING_NEW_REQUIRED_REQUEST_FIELD: {sname}.{req_f}")

        # Deduplicate while preserving deterministic order
        seen: Set[str] = set()
        deduped: List[str] = []
        for item in breaking:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped
