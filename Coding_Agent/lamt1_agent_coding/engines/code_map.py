"""LamT1_Agent_Coding Internal Code Map, Impact Graph & Hierarchical Symbol Engine (LamT1CodeMapEngine).

Production-grade structural code intelligence for Java (Spring Boot) and TypeScript/React:
1. Native C-extension AST parsing (_ast_core) extracting hierarchical symbols
   (`Class/method`, `Class/method[idx]` for overloads), annotations, `implements`/`extends`,
   imports, references, and exact call sites with line numbers.
2. Persistent SQLite mtime cache (auto-recreates on corruption) avoiding re-parsing unchanged files.
3. Java/TS Interface Polymorphic Dispatch (`Controller -> Interface -> Impl`) with arity/erased
   signature compatibility + overload-aware reverse blast-radius (`impact_subgraph` with `via_locations`).
4. Tuned Weighted Personalized PageRank (50x focus-file multiplier, 10x mentioned/multi-word idents,
   0.1x private/ubiquitous idents) + compressed AST Skeleton rendering (`⋮` elisions) + binary-search
   token budget fitting.
5. Pure-Python Louvain Modularity Community Detection with hub-percentile suppression & bridge detection.
6. Clean-room Hierarchical Symbol Editor (`get_symbols_overview`, `find_symbol`,
   `find_referencing_symbols`, `replace_symbol_body`, `insert_before_symbol`, `insert_after_symbol`,
   `safe_delete_symbol`) + `LamT1RelativeIndenter` for indentation-drift tolerant patching.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from lamt1_agent_coding.engines._ast_core import (
    extract_file_graph_info_ast,
    extract_hierarchical_symbols_ast,
    extract_method_bodies_ast,
    parse_root,
    walk_nodes,
)

# Builtin & Spring/JPA/React framework symbols excluded from PageRank & God-Node noise
_BUILTIN_NOISE_IDENTS = frozenset({
    "String", "Integer", "Long", "Double", "Float", "Boolean", "Object", "Void",
    "List", "Map", "Set", "Optional", "UUID", "BigDecimal", "LocalDate", "Instant",
    "Exception", "RuntimeException", "Override", "SuppressWarnings",
    "ResponseEntity", "Pageable", "Page", "Logger", "Collectors", "Objects",
    "Promise", "Record", "Array", "Partial", "Required", "Omit", "Pick", "Readonly",
    "React", "FC", "ReactNode", "AxiosResponse", "Error", "Date", "Number", "Unknown", "Any",
})

JAVA_TYPE_RE = re.compile(
    r"^\s*(?:public\s+)?(?:abstract\s+|final\s+)?(class|interface|record|enum)\s+([A-Z]\w*)",
    re.MULTILINE,
)
JAVA_METHOD_RE = re.compile(
    r"^\s*(?:public|protected)\s+(?:static\s+|final\s+)?([\w<>\[\], ?]+)\s+([a-z_]\w*)\s*\(([^;{)]*)\)",
    re.MULTILINE,
)
JAVA_IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+);", re.MULTILINE)
TS_EXPORT_RE = re.compile(
    r"^\s*export\s+(?:default\s+)?(?:async\s+)?(interface|type|class|function|const|enum)\s+([A-Za-z_]\w*)",
    re.MULTILINE,
)
TS_IMPORT_RE = re.compile(r"""^\s*import\s+.*?\s+from\s+['"]([^'"]+)['"]""", re.MULTILINE)

SUPPORTED_EXTS = {".java", ".ts", ".tsx"}
_CACHE_SCHEMA_VER = "lamt1-codemap-v2"


def _is_meaningful_ident(ident: str) -> bool:
    """Detect camelCase or snake_case domain identifiers (>= 8 chars) worthy of 10x PageRank boost."""
    if len(ident) < 8:
        return False
    has_snake = "_" in ident and not ident.startswith("_")
    has_camel = any(c.isupper() for c in ident[1:]) and any(c.islower() for c in ident)
    return has_snake or has_camel


class _MtimeTagCache:
    """Lightweight SQLite file-symbol cache keyed by (rel_path, mtime_ns, size) with self-healing."""

    def __init__(self, db_path: Optional[Path]) -> None:
        self.db_path = Path(db_path) if db_path else None
        self._conn: Optional[sqlite3.Connection] = None
        if self.db_path:
            self._open()

    def _open(self) -> None:
        assert self.db_path is not None
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS file_tags ("
                "rel TEXT PRIMARY KEY, mtime_ns INTEGER, size INTEGER, ver TEXT, payload TEXT)"
            )
            self._conn.commit()
        except Exception:
            try:
                if self.db_path.exists():
                    self.db_path.unlink()
                self._conn = sqlite3.connect(str(self.db_path))
                self._conn.execute(
                    "CREATE TABLE IF NOT EXISTS file_tags ("
                    "rel TEXT PRIMARY KEY, mtime_ns INTEGER, size INTEGER, ver TEXT, payload TEXT)"
                )
                self._conn.commit()
            except Exception:
                self._conn = None

    def get(self, rel: str, mtime_ns: int, size: int) -> Optional[Dict]:
        if self._conn is None:
            return None
        try:
            row = self._conn.execute(
                "SELECT mtime_ns, size, ver, payload FROM file_tags WHERE rel = ?", (rel,)
            ).fetchone()
            if row and row[0] == mtime_ns and row[1] == size and row[2] == _CACHE_SCHEMA_VER:
                return json.loads(row[3])
        except Exception:
            return None
        return None

    def put(self, rel: str, mtime_ns: int, size: int, data: Dict) -> None:
        if self._conn is None:
            return
        try:
            self._conn.execute(
                "REPLACE INTO file_tags (rel, mtime_ns, size, ver, payload) VALUES (?, ?, ?, ?, ?)",
                (rel, mtime_ns, size, _CACHE_SCHEMA_VER, json.dumps(data)),
            )
            self._conn.commit()
        except Exception:
            pass

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None


class LamT1RelativeIndenter:
    """Indentation-drift tolerant patch matcher for deeply nested Java classes & React JSX."""

    def make_relative(self, text: str) -> str:
        lines = text.splitlines()
        out: List[str] = []
        prev_indent = 0
        for ln in lines:
            if not ln.strip():
                out.append("")
                continue
            cur_indent = len(ln) - len(ln.lstrip(" "))
            delta = cur_indent - prev_indent
            out.append(f"{delta:+d}|{ln.lstrip(' ')}")
            prev_indent = cur_indent
        return "\n".join(out)

    def apply_patch_indent_tolerant(self, source_code: str, search_block: str, replace_block: str) -> Optional[str]:
        """Try exact replacement first; fall back to indent-normalized matching preserving target indentation."""
        if search_block in source_code:
            return source_code.replace(search_block, replace_block, 1)

        src_lines = source_code.splitlines()
        srch_lines = [l for l in search_block.splitlines()]
        if not srch_lines:
            return None

        srch_stripped = [l.strip() for l in srch_lines]
        n = len(srch_lines)

        for i in range(0, len(src_lines) - n + 1):
            window = src_lines[i : i + n]
            if [l.strip() for l in window] == srch_stripped:
                # Measure base indentation delta between target window and search_block
                first_non_empty_idx = next((idx for idx, l in enumerate(window) if l.strip()), 0)
                target_indent = len(window[first_non_empty_idx]) - len(window[first_non_empty_idx].lstrip(" \t"))
                srch_indent = len(srch_lines[first_non_empty_idx]) - len(srch_lines[first_non_empty_idx].lstrip(" \t"))
                delta = target_indent - srch_indent

                reindented: List[str] = []
                for rl in replace_block.splitlines():
                    if not rl.strip():
                        reindented.append("")
                    else:
                        cur = len(rl) - len(rl.lstrip(" "))
                        new_ind = max(0, cur + delta)
                        reindented.append((" " * new_ind) + rl.lstrip(" "))

                new_lines = src_lines[:i] + reindented + src_lines[i + n :]
                trailing = "\n" if source_code.endswith("\n") else ""
                return "\n".join(new_lines) + trailing
        return None


def _louvain_partition(nodes: List[str], adj: Dict[str, Dict[str, float]]) -> Tuple[Dict[str, int], float]:
    """Deterministic pure-Python Louvain modularity community detection (zero external deps)."""
    if not nodes:
        return {}, 0.0
    m = sum(sum(nbs.values()) for nbs in adj.values()) / 2.0
    if m <= 0.0:
        return {u: i for i, u in enumerate(sorted(nodes))}, 0.0

    k = {u: sum(adj.get(u, {}).values()) for u in nodes}
    comm = {u: i for i, u in enumerate(sorted(nodes))}
    tot_weight: Dict[int, float] = {comm[u]: k[u] for u in nodes}

    # Phase 1: Greedy local modularity maximization (deterministic node order)
    for _ in range(20):
        moved = False
        for u in sorted(nodes):
            cu = comm[u]
            ku = k[u]
            tot_weight[cu] -= ku

            nb_comm_weights: Dict[int, float] = defaultdict(float)
            for v, w in adj.get(u, {}).items():
                if v != u:
                    nb_comm_weights[comm[v]] += w

            best_c = cu
            best_gain = 0.0
            for c_cand in sorted(nb_comm_weights.keys()):
                ki_in = nb_comm_weights[c_cand]
                gain = ki_in - (tot_weight[c_cand] * ku) / (2.0 * m)
                if gain > best_gain + 1e-12:
                    best_gain = gain
                    best_c = c_cand

            comm[u] = best_c
            tot_weight[best_c] += ku
            if best_c != cu:
                moved = True
        if not moved:
            break

    # Compute modularity Q
    q = 0.0
    for u in nodes:
        for v, w in adj.get(u, {}).items():
            if comm[u] == comm[v]:
                q += w - (k[u] * k[v]) / (2.0 * m)
    q /= 2.0 * m
    return comm, round(q, 4)


class LamT1CodeMapEngine:
    """Internal repository symbol map, Java interface dispatch, Louvain arch analyzer & surgical symbol editor."""

    def extract_file_symbols(self, file_path: Path) -> Dict:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        ext = file_path.suffix.lower()

        ast_info = extract_file_graph_info_ast(ext, text)
        if ast_info is not None:
            ast_info["stem"] = file_path.stem
            return ast_info

        # Fallback structural regex parser
        types: List[str] = []
        methods: List[str] = []
        imports: List[str] = []
        defined: Set[str] = set()

        if ext == ".java":
            for kind, name in JAVA_TYPE_RE.findall(text):
                types.append(f"{kind} {name}")
                defined.add(name)
            for ret, name, params in JAVA_METHOD_RE.findall(text):
                if name not in ("if", "for", "while", "switch", "catch"):
                    clean_p = re.sub(r"\s+", " ", params.strip())
                    methods.append(f"{ret.strip()} {name}({clean_p})")
                    defined.add(name)
            imports = JAVA_IMPORT_RE.findall(text)
        elif ext in (".ts", ".tsx"):
            for kind, name in TS_EXPORT_RE.findall(text):
                types.append(f"export {kind} {name}")
                defined.add(name)
            imports = TS_IMPORT_RE.findall(text)

        return {
            "types": types,
            "methods": methods,
            "imports": imports,
            "defined": sorted(defined),
            "referenced": [],
            "implements": {},
            "call_sites": [],
            "symbols": [],
            "stem": file_path.stem,
            "ast_engine": "fallback",
        }

    def index_repository(self, root_dir: Path, cache_path: Optional[Path] = None) -> Dict:
        root = Path(root_dir).resolve()
        cache = _MtimeTagCache(cache_path)
        files: Dict[str, Dict] = {}
        stem_to_files: Dict[str, List[str]] = defaultdict(list)
        type_to_files: Dict[str, List[str]] = defaultdict(list)
        ident_to_definers: Dict[str, Set[str]] = defaultdict(set)
        cache_hits = 0

        try:
            for p in sorted(root.rglob("*")):
                if not p.is_file() or p.suffix.lower() not in SUPPORTED_EXTS:
                    continue
                if any(part in ("node_modules", "target", "build", ".git", "dist") for part in p.parts):
                    continue
                rel = p.relative_to(root).as_posix()
                st = p.stat()
                cached = cache.get(rel, st.st_mtime_ns, st.st_size)
                if cached is not None:
                    info = cached
                    cache_hits += 1
                else:
                    info = self.extract_file_symbols(p)
                    cache.put(rel, st.st_mtime_ns, st.st_size, info)
                files[rel] = info
                stem_to_files[info["stem"]].append(rel)
                for sym in info.get("defined", []):
                    ident_to_definers[sym].add(rel)
                for s in info.get("symbols", []):
                    if s.get("kind") in ("class", "interface", "record", "enum"):
                        type_to_files[s["name"]].append(rel)
        finally:
            cache.close()

        weighted_edges: Dict[str, Dict[str, float]] = {rel: defaultdict(float) for rel in files}
        reverse_edges: Dict[str, Set[str]] = {rel: set() for rel in files}
        interface_dispatches: List[Dict] = []

        # Build interface -> implementer lookup (Java & TS polymorphic dispatch!)
        interface_to_impls: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
        for rel, info in files.items():
            for impl_cls, supers in (info.get("implements") or {}).items():
                for sup in supers:
                    interface_to_impls[sup].append((rel, impl_cls))

        for rel, info in files.items():
            # 1. Explicit imports (weight +2.0)
            for imp in info["imports"]:
                target_stem = imp.split(".")[-1].split("/")[-1]
                for candidate in stem_to_files.get(target_stem, []):
                    if candidate != rel:
                        weighted_edges[rel][candidate] += 2.0
                        reverse_edges[candidate].add(rel)

            # 2. AST symbol references with meaningful-ident & ubiquitous damping
            ref_counts = Counter(info.get("referenced", []))
            for ident, cnt in ref_counts.items():
                if ident in _BUILTIN_NOISE_IDENTS:
                    continue
                definers = ident_to_definers.get(ident)
                if not definers:
                    continue
                mult = 1.0
                if ident.startswith("_") or len(definers) > 5:
                    mult = 0.1
                elif _is_meaningful_ident(ident):
                    mult = 2.0
                w = (math.sqrt(cnt) * mult) / len(definers)
                for target in definers:
                    if target != rel:
                        weighted_edges[rel][target] += w
                        reverse_edges[target].add(rel)

            # 3. Java/TS Interface Polymorphic Dispatch edges: Interface -> Impl (bidirectional impact)
            for s in info.get("symbols", []):
                if s.get("kind") == "interface":
                    iface_name = s["name"]
                    iface_methods = {
                        (m["name"], len(m.get("param_types") or []))
                        for m in info.get("symbols", [])
                        if m.get("parent_type") == iface_name and m.get("kind") == "method"
                    }
                    for impl_rel, impl_cls in interface_to_impls.get(iface_name, []):
                        if impl_rel == rel:
                            continue
                        impl_syms = files[impl_rel].get("symbols", [])
                        impl_methods = {
                            (m["name"], len(m.get("param_types") or []))
                            for m in impl_syms
                            if m.get("parent_type") == impl_cls and m.get("kind") == "method"
                        }
                        matched_methods = sorted(iface_methods & impl_methods)
                        confidence = 0.85 if matched_methods else 0.70
                        weighted_edges[rel][impl_rel] += 1.5 * confidence
                        reverse_edges[impl_rel].add(rel)
                        interface_dispatches.append({
                            "interface_file": rel,
                            "interface_type": iface_name,
                            "impl_file": impl_rel,
                            "impl_type": impl_cls,
                            "matched_methods": [f"{m}/{arity}" for m, arity in matched_methods],
                            "confidence": confidence,
                        })

        return {
            "root": str(root),
            "files": files,
            "edges": {k: sorted(v.keys()) for k, v in weighted_edges.items()},
            "weighted_edges": {k: dict(v) for k, v in weighted_edges.items()},
            "reverse_edges": {k: sorted(v) for k, v in reverse_edges.items()},
            "interface_dispatches": interface_dispatches,
            "cache_hits": cache_hits,
        }

    def rank_files(
        self,
        index: Dict,
        focus_files: Optional[Sequence[str]] = None,
        mentioned_idents: Optional[Sequence[str]] = None,
        damping: float = 0.85,
        iterations: int = 25,
    ) -> List[Tuple[str, float]]:
        """Weighted Personalized PageRank with 50x focus-file out-edge boost & 10x mentioned-ident boost."""
        nodes = list(index["files"].keys())
        n = len(nodes)
        if n == 0:
            return []

        focus_set = {f.replace("\\", "/") for f in (focus_files or []) if f.replace("\\", "/") in index["files"]}
        ident_set = set(mentioned_idents or [])

        raw_pers: Dict[str, float] = {}
        for u in nodes:
            score = 0.0
            if u in focus_set:
                score += 10.0
            if ident_set:
                defined = set(index["files"][u].get("defined", []))
                if defined & ident_set:
                    score += 10.0
            raw_pers[u] = score

        total_pers = sum(raw_pers.values())
        personalization = {u: raw_pers[u] / total_pers for u in nodes} if total_pers > 0 else {u: 1.0 / n for u in nodes}

        ranks = {u: 1.0 / n for u in nodes}
        w_edges = index.get("weighted_edges", {})

        for _ in range(iterations):
            new_ranks = {u: (1.0 - damping) * personalization[u] for u in nodes}
            dangling_sum = sum(ranks[u] for u in nodes if not w_edges.get(u))
            for u in nodes:
                new_ranks[u] += damping * dangling_sum * personalization[u]
            for u in nodes:
                outs = w_edges.get(u, {})
                if not outs:
                    continue
                # 50x multiplier for edges originating from active focus files
                edge_boost = 50.0 if u in focus_set else 1.0
                adj_weights = {}
                for v, w in outs.items():
                    v_boost = 10.0 if (ident_set and (set(index["files"][v].get("defined", [])) & ident_set)) else 1.0
                    adj_weights[v] = w * edge_boost * v_boost
                total_w = sum(adj_weights.values())
                if total_w > 0:
                    for v, aw in adj_weights.items():
                        new_ranks[v] += damping * ranks[u] * (aw / total_w)
            ranks = new_ranks

        return sorted(ranks.items(), key=lambda kv: (-kv[1], kv[0]))

    def impact_subgraph(
        self,
        root_dir: Path,
        seed_files: Sequence[str],
        hops: int = 2,
        target_symbol: Optional[str] = None,
        target_arity: Optional[int] = None,
    ) -> Dict:
        """Return impacted files within `hops` (traversing Java/TS interface dispatches) + exact call-site `via_locations`."""
        index = self.index_repository(root_dir)
        seeds = [s.replace("\\", "/") for s in seed_files if s.replace("\\", "/") in index["files"]]
        visited: Dict[str, int] = {s: 0 for s in seeds}
        q = deque((s, 0) for s in seeds)

        while q:
            cur, dist = q.popleft()
            if dist >= hops:
                continue
            neighbors = set(index["edges"].get(cur, [])) | set(index["reverse_edges"].get(cur, []))
            for nb in sorted(neighbors):
                if nb not in visited:
                    visited[nb] = dist + 1
                    q.append((nb, dist + 1))

        # Collect exact call sites (`via_locations`) for impacted callers (overload-arity filtered when specified)
        via_locations: List[Dict] = []
        target_syms: Set[str] = set()
        if target_symbol:
            target_syms.add(target_symbol.split("/")[-1].split("[")[0])
        else:
            for s in seeds:
                target_syms.update(index["files"][s].get("defined", []))

        for rel in sorted(visited.keys()):
            if rel in seeds:
                continue
            for cs in index["files"][rel].get("call_sites", []):
                if cs["callee"] not in target_syms:
                    continue
                if target_arity is not None and cs.get("arg_count") != target_arity:
                    continue
                via_locations.append({
                    "file": rel,
                    "caller": cs["caller"],
                    "callee": cs["callee"],
                    "arg_count": cs["arg_count"],
                    "line": cs["line"],
                })

        return {
            "seeds": seeds,
            "hops": hops,
            "impacted_files": sorted(visited.keys()),
            "distances": visited,
            "via_locations": via_locations,
            "interface_dispatches": index.get("interface_dispatches", []),
        }

    def _render_file_skeleton(self, rel: str, info: Dict, score: float) -> List[str]:
        """Render compressed AST Skeleton (`⋮` elisions preserving enclosing class/method hierarchy & annotations)."""
        lines = [f"## `{rel}` (rank={score:.3f}, parser={info.get('ast_engine', 'native')})"]
        syms = info.get("symbols") or []
        if syms:
            top_types = [s for s in syms if s["kind"] in ("class", "interface", "record", "enum", "type_alias")]
            methods_by_parent: Dict[Optional[str], List[Dict]] = defaultdict(list)
            for s in syms:
                if s["kind"] in ("method", "constructor", "function", "arrow_function"):
                    methods_by_parent[s.get("parent_type")].append(s)

            for t in top_types[:10]:
                anns = " ".join(t.get("annotations") or [])
                prefix = f"{anns} " if anns else ""
                lines.append(f"  {prefix}{t['signature']} {{")
                children = methods_by_parent.get(t["name"], [])
                for m in children[:15]:
                    m_anns = " ".join(m.get("annotations") or [])
                    mp = f"{m_anns} " if m_anns else ""
                    lines.append(f"    {mp}{m['signature']}  ⋮ L{m['start_line']}-{m['end_line']}")
                lines.append("  }")
            # Top-level functions / arrow functions (TS/React)
            for fn in methods_by_parent.get(None, [])[:15]:
                lines.append(f"  {fn['signature']}  ⋮ L{fn['start_line']}-{fn['end_line']}")
        else:
            for t in info["types"][:10]:
                lines.append(f"  - {t}")
            for m in info["methods"][:15]:
                lines.append(f"    - {m}")
        lines.append("")
        return lines

    def _render_top_k(self, index: Dict, ranked: List[Tuple[str, float]], k: int) -> str:
        lines: List[str] = ["# LamT1 Internal Code Map (Ranked Skeleton Signatures)", ""]
        for rel, score in ranked[:k]:
            lines.extend(self._render_file_skeleton(rel, index["files"][rel], score))
        return "\n".join(lines).strip() + "\n"

    def build_repo_map(
        self,
        root_dir: Path,
        focus_files: Optional[Sequence[str]] = None,
        mentioned_idents: Optional[Sequence[str]] = None,
        max_chars: int = 4000,
        cache_path: Optional[Path] = None,
    ) -> str:
        """Render the highest-ranked AST skeleton map fitting within max_chars using binary search."""
        index = self.index_repository(root_dir, cache_path=cache_path)
        ranked = self.rank_files(index, focus_files=focus_files, mentioned_idents=mentioned_idents)
        if not ranked:
            return "# LamT1 Internal Code Map (Ranked Skeleton Signatures)\n\n(No Java/TypeScript files found)\n"

        lo, hi, best = 1, len(ranked), ""
        while lo <= hi:
            mid = (lo + hi) // 2
            candidate = self._render_top_k(index, ranked, mid)
            if len(candidate) <= max_chars:
                best = candidate
                lo = mid + 1
            else:
                hi = mid - 1
        return best or self._render_top_k(index, ranked, 1)[:max_chars]

    def analyze_architecture(
        self,
        root_dir: Path,
        top_god_nodes: int = 5,
        exclude_hubs_percentile: float = 0.95,
    ) -> Dict:
        """Identify God Nodes, Louvain Domain Communities (with hub suppression), and cross-community Bridges."""
        index = self.index_repository(root_dir)
        files = sorted(index["files"].keys())
        rev = index["reverse_edges"]
        edges = index["edges"]
        w_edges = index["weighted_edges"]

        god_nodes = sorted(
            [{"file": f, "in_degree": len(rev.get(f, [])), "out_degree": len(edges.get(f, []))} for f in files],
            key=lambda x: (-x["in_degree"], x["file"]),
        )[:top_god_nodes]

        # Build undirected weighted graph for Louvain
        undirected: Dict[str, Dict[str, float]] = {f: defaultdict(float) for f in files}
        for u, outs in w_edges.items():
            for v, w in outs.items():
                if u != v:
                    undirected[u][v] += w
                    undirected[v][u] += w

        # Suppress extreme hub nodes during clustering on larger graphs (>6 files) then reattach via majority vote
        suppressed_hubs: Set[str] = set()
        if len(files) >= 8:
            in_degs = sorted(len(rev.get(f, [])) for f in files)
            cutoff_idx = min(len(in_degs) - 1, int(len(in_degs) * exclude_hubs_percentile))
            hub_thresh = max(in_degs[cutoff_idx], 3)
            suppressed_hubs = {f for f in files if len(rev.get(f, [])) >= hub_thresh}

        cluster_nodes = [f for f in files if f not in suppressed_hubs]
        cluster_adj = {
            u: {v: w for v, w in undirected[u].items() if v not in suppressed_hubs}
            for u in cluster_nodes
        }
        comm_map, modularity = _louvain_partition(cluster_nodes, cluster_adj)

        # Reattach suppressed hubs to the community with highest total incident weight
        next_cid = (max(comm_map.values()) + 1) if comm_map else 0
        for h in sorted(suppressed_hubs):
            votes: Dict[int, float] = defaultdict(float)
            for nb, w in undirected[h].items():
                if nb in comm_map:
                    votes[comm_map[nb]] += w
            if votes:
                comm_map[h] = max(votes.items(), key=lambda kv: (kv[1], -kv[0]))[0]
            else:
                comm_map[h] = next_cid
                next_cid += 1

        grouped: Dict[int, List[str]] = defaultdict(list)
        for f, cid in comm_map.items():
            grouped[cid].append(f)
        communities = sorted([sorted(members) for members in grouped.values()], key=lambda c: (-len(c), c[0]))

        # Cross-community bridge edges
        bridges: List[Dict] = []
        for u, outs in w_edges.items():
            for v, w in outs.items():
                if comm_map.get(u) != comm_map.get(v):
                    bridges.append({"from": u, "to": v, "weight": round(w, 2)})

        return {
            "total_files": len(files),
            "god_nodes": god_nodes,
            "communities_count": len(communities),
            "communities": communities,
            "modularity": modularity,
            "bridges": bridges,
            "interface_dispatches": index.get("interface_dispatches", []),
        }

    # ---------------- CLEAN-ROOM HIERARCHICAL SYMBOL EDITOR API ----------------

    def get_symbols_overview(self, file_path: Path, depth: int = 1) -> List[Dict]:
        """Return compact hierarchical symbol overview without method bodies (Java default depth=1)."""
        p = Path(file_path)
        code = p.read_text(encoding="utf-8")
        syms = extract_hierarchical_symbols_ast(p.suffix.lower(), code) or []
        out: List[Dict] = []
        for s in syms:
            nesting = s["qualified_name"].count("/")
            if nesting <= depth:
                out.append({
                    "name": s["name"],
                    "path": s["overload_path"],
                    "kind": s["kind"],
                    "signature": s["signature"],
                    "annotations": s["annotations"],
                    "start_line": s["start_line"],
                    "end_line": s["end_line"],
                })
        return out

    def _resolve_symbol_record(self, file_path: Path, symbol_path: str) -> Optional[Tuple[Dict, str, bytes]]:
        p = Path(file_path)
        code = p.read_text(encoding="utf-8")
        code_bytes = code.encode("utf-8")
        syms = extract_hierarchical_symbols_ast(p.suffix.lower(), code)
        if not syms:
            return None

        target = symbol_path.lstrip("/")
        # 1. Exact overload_path match (e.g. PurchaseOrderServiceImpl/approve[1])
        for s in syms:
            if s["overload_path"] == target:
                return s, code, code_bytes
        # 2. Exact qualified_name match (e.g. PurchaseOrderServiceImpl/approve)
        for s in syms:
            if s["qualified_name"] == target:
                return s, code, code_bytes
        # 3. Suffix match on qualified_name / overload_path (e.g. Inner/run)
        for s in syms:
            if s["overload_path"].endswith("/" + target) or s["qualified_name"].endswith("/" + target):
                return s, code, code_bytes
        # 4. Flat name match (prefers callables for backward compatibility)
        callables = [s for s in syms if s["name"] == target and s["kind"] in ("method", "constructor", "function", "arrow_function")]
        if callables:
            return callables[0], code, code_bytes
        for s in syms:
            if s["name"] == target:
                return s, code, code_bytes
        return None

    def find_symbol(self, file_path: Path, symbol_name: str) -> Optional[Dict]:
        """Locate a single symbol via hierarchical path (`Class/method[idx]`) or flat name."""
        found = self._resolve_symbol_record(file_path, symbol_name)
        if found is None:
            return None
        s, _, _ = found
        return {
            "file": str(file_path),
            "symbol": s["name"],
            "path": s["overload_path"],
            "kind": s["kind"],
            "signature": s["signature"],
            "line": s["start_line"],
            "end_line": s["end_line"],
            "body": s["body"],
        }

    def find_referencing_symbols(self, root_dir: Path, symbol_name: str, context_lines: int = 1) -> List[Dict]:
        """Find cross-file AST call sites & type references to `symbol_name` with surrounding snippets."""
        target = symbol_name.split("/")[-1].split("[")[0]
        index = self.index_repository(root_dir)
        root = Path(root_dir).resolve()
        refs: List[Dict] = []

        for rel, info in sorted(index["files"].items()):
            lines_cache: Optional[List[str]] = None
            for cs in info.get("call_sites", []):
                if cs["callee"] == target:
                    if lines_cache is None:
                        lines_cache = (root / rel).read_text(encoding="utf-8", errors="ignore").splitlines()
                    ln = cs["line"]
                    lo = max(0, ln - 1 - context_lines)
                    hi = min(len(lines_cache), ln + context_lines)
                    refs.append({
                        "file": rel,
                        "caller_symbol": cs["caller"],
                        "line": ln,
                        "arg_count": cs["arg_count"],
                        "snippet": "\n".join(lines_cache[lo:hi]),
                    })
        return refs

    def replace_symbol_body(self, file_path: Path, symbol_name: str, new_body: str) -> bool:
        """Surgical AST symbol replacement supporting flat & hierarchical `Class/method[idx]` paths."""
        found = self._resolve_symbol_record(file_path, symbol_name)
        if found is None:
            return False
        s, _, code_bytes = found
        updated = code_bytes[: s["start_byte"]] + new_body.encode("utf-8") + code_bytes[s["end_byte"] :]
        Path(file_path).write_text(updated.decode("utf-8"), encoding="utf-8")
        return True

    def insert_before_symbol(self, file_path: Path, symbol_name: str, code_snippet: str) -> bool:
        """Insert a method/statement cleanly before the target symbol (including leading Javadoc/annotations)."""
        found = self._resolve_symbol_record(file_path, symbol_name)
        if found is None:
            return False
        s, _, code_bytes = found
        insert_pos = s["decl_start_byte"]
        # Preserve indentation of target line
        line_start = code_bytes.rfind(b"\n", 0, insert_pos) + 1
        indent = code_bytes[line_start:insert_pos]
        if not indent.strip():
            insert_pos = line_start
        snippet_bytes = (code_snippet.rstrip("\n") + "\n\n").encode("utf-8")
        updated = code_bytes[:insert_pos] + snippet_bytes + code_bytes[insert_pos:]
        Path(file_path).write_text(updated.decode("utf-8"), encoding="utf-8")
        return True

    def insert_after_symbol(self, file_path: Path, symbol_name: str, code_snippet: str) -> bool:
        """Insert a new method/function cleanly right after the target symbol."""
        found = self._resolve_symbol_record(file_path, symbol_name)
        if found is None:
            return False
        s, _, code_bytes = found
        insert_pos = s["decl_end_byte"]
        snippet_bytes = ("\n\n" + code_snippet.strip("\n")).encode("utf-8")
        updated = code_bytes[:insert_pos] + snippet_bytes + code_bytes[insert_pos:]
        Path(file_path).write_text(updated.decode("utf-8"), encoding="utf-8")
        return True

    def safe_delete_symbol(
        self,
        root_dir: Path,
        file_path: Path,
        symbol_name: str,
        force: bool = False,
    ) -> Dict:
        """Delete a symbol ONLY if zero referencing call sites remain across `root_dir` (unless force=True)."""
        found = self._resolve_symbol_record(file_path, symbol_name)
        if found is None:
            return {"deleted": False, "reason": f"Symbol '{symbol_name}' not found."}
        s, _, code_bytes = found
        refs = self.find_referencing_symbols(root_dir, s["name"])
        target_rel = Path(file_path).resolve().relative_to(Path(root_dir).resolve()).as_posix()
        external_refs = [
            r for r in refs
            if not (r["file"] == target_rel and r["caller_symbol"] == s["qualified_name"])
        ]
        if external_refs and not force:
            return {
                "deleted": False,
                "blocked_by_references": len(external_refs),
                "references": external_refs,
                "reason": f"Blocked safe delete: {len(external_refs)} active references to '{s['name']}' remain.",
            }
        updated = code_bytes[: s["decl_start_byte"]] + code_bytes[s["decl_end_byte"] :]
        Path(file_path).write_text(updated.decode("utf-8"), encoding="utf-8")
        return {"deleted": True, "symbol": s["overload_path"]}


_JPA_TABLE_RE = re.compile(r'@Table\s*\([^)]*name\s*=\s*"([^"]+)"', re.S)
_JPA_ENTITY_CLASS_RE = re.compile(r"@Entity\b[\s\S]{0,400}?class\s+([A-Z]\w*)")
_DDL_CREATE_TABLE_RE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"]+)\s*\(([\s\S]*?)\)\s*;", re.I)
_DDL_INLINE_REF_RE = re.compile(r"\bREFERENCES\s+([\w.\"]+)", re.I)
_DDL_ALTER_FK_RE = re.compile(r"ALTER\s+TABLE\s+([\w.\"]+)\s+ADD\s+[^;]*\bREFERENCES\s+([\w.\"]+)", re.I | re.S)


def _camel_to_snake(name: str) -> str:
    base = re.sub(r"Entity$", "", name)
    return re.sub(r"(?<!^)(?=[A-Z])", "_", base).lower()


class LamT1SchemaGraph:
    """Bridges Java JPA @Entity/@Table classes with PostgreSQL DDL tables & Foreign Key dependents."""

    def build_graph(self, java_root: Optional[Path] = None, sql_paths: Optional[Sequence[Path]] = None) -> Dict:
        entity_to_table: Dict[str, str] = {}
        table_to_entities: Dict[str, List[str]] = defaultdict(list)
        table_fk_edges: Dict[str, Set[str]] = defaultdict(set)  # child_table -> {parent_table}
        table_reverse_fk: Dict[str, Set[str]] = defaultdict(set)  # parent_table -> {child_table}

        if java_root and Path(java_root).exists():
            root = Path(java_root).resolve()
            for p in sorted(root.rglob("*.java")):
                if any(part in ("target", "build", ".git") for part in p.parts):
                    continue
                txt = p.read_text(encoding="utf-8", errors="ignore")
                if "@Entity" not in txt:
                    continue
                m_cls = _JPA_ENTITY_CLASS_RE.search(txt)
                if not m_cls:
                    continue
                cls_name = m_cls.group(1)
                m_tbl = _JPA_TABLE_RE.search(txt)
                tname = m_tbl.group(1).strip().lower() if m_tbl else _camel_to_snake(cls_name)
                rel = p.relative_to(root).as_posix()
                entity_to_table[f"{rel}::{cls_name}"] = tname
                table_to_entities[tname].append(f"{rel}::{cls_name}")

        for sp in (sql_paths or []):
            p = Path(sp)
            if not p.exists():
                continue
            sql_files = [p] if p.is_file() else sorted(p.rglob("*.sql"))
            for sf in sql_files:
                sql_txt = sf.read_text(encoding="utf-8", errors="ignore")
                for m in _DDL_CREATE_TABLE_RE.finditer(sql_txt):
                    tname = m.group(1).strip('"').split(".")[-1].lower()
                    table_fk_edges.setdefault(tname, set())
                    for rm in _DDL_INLINE_REF_RE.finditer(m.group(2)):
                        parent = rm.group(1).strip('"').split(".")[-1].lower()
                        if parent != tname:
                            table_fk_edges[tname].add(parent)
                            table_reverse_fk[parent].add(tname)
                for m in _DDL_ALTER_FK_RE.finditer(sql_txt):
                    child = m.group(1).strip('"').split(".")[-1].lower()
                    parent = m.group(2).strip('"').split(".")[-1].lower()
                    if parent != child:
                        table_fk_edges[child].add(parent)
                        table_reverse_fk[parent].add(child)

        return {
            "entity_to_table": entity_to_table,
            "table_to_entities": {k: sorted(v) for k, v in table_to_entities.items()},
            "table_fk_edges": {k: sorted(v) for k, v in table_fk_edges.items()},
            "table_reverse_fk": {k: sorted(v) for k, v in table_reverse_fk.items()},
        }

    def impacted_entities_for_table(self, graph: Dict, table_name: str, hops: int = 2) -> Dict:
        """Given a modified DB table, find all impacted FK-connected tables and mapped JPA @Entity classes."""
        seed = table_name.strip().lower()
        visited: Dict[str, int] = {seed: 0}
        q = deque([(seed, 0)])
        while q:
            cur, dist = q.popleft()
            if dist >= hops:
                continue
            nbs = set(graph["table_fk_edges"].get(cur, [])) | set(graph["table_reverse_fk"].get(cur, []))
            for nb in sorted(nbs):
                if nb not in visited:
                    visited[nb] = dist + 1
                    q.append((nb, dist + 1))

        impacted_entities: List[str] = []
        for tbl in sorted(visited.keys()):
            impacted_entities.extend(graph["table_to_entities"].get(tbl, []))
        return {
            "seed_table": seed,
            "impacted_tables": sorted(visited.keys()),
            "impacted_entities": sorted(set(impacted_entities)),
        }
