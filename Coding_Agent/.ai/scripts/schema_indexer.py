"""DDL Schema Indexer & Per-Table Slicer (0 Token Script).

Parses PostgreSQL DDL (docs/A4-database/01-current-schema.sql) into a per-table
JSON index so context_compiler.py injects ONLY the 2-5 tables referenced by a task
instead of dumping hundreds of tables into the prompt.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Set

CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-zA-Z_][a-zA-Z0-9_]*)\s*\((.*?)\);",
    re.IGNORECASE | re.DOTALL,
)
CREATE_INDEX_RE = re.compile(
    r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+[^;]+?\s+ON\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*[^;]*;",
    re.IGNORECASE | re.DOTALL,
)


def index_schema_sql(sql_path: Path) -> Dict[str, Dict]:
    sql = sql_path.read_text(encoding="utf-8")
    tables: Dict[str, Dict] = {}

    for m in CREATE_TABLE_RE.finditer(sql):
        tname = m.group(1).lower()
        ddl = m.group(0).strip()
        cols = []
        for line in m.group(2).splitlines():
            s = line.strip()
            if not s or s.startswith("--") or s.upper().startswith(("CONSTRAINT", "PRIMARY", "UNIQUE", "FOREIGN", "CHECK")):
                continue
            col_name = s.split()[0].strip('"')
            cols.append(col_name)
        tables[tname] = {"table": tname, "columns": cols, "ddl": ddl, "indexes": []}

    for m in CREATE_INDEX_RE.finditer(sql):
        tname = m.group(1).lower()
        if tname in tables:
            tables[tname]["indexes"].append(m.group(0).strip())

    return tables


def slice_tables_for_text(schema_index: Dict[str, Dict], task_text: str) -> str:
    """Return DDL only for tables whose names appear in the task spec / db changes."""
    lower_txt = task_text.lower()
    matched: Set[str] = {t for t in schema_index if re.search(rf"\b{re.escape(t)}\b", lower_txt)}
    if not matched:
        matched = set(schema_index.keys())
    blocks = []
    for t in sorted(matched):
        entry = schema_index[t]
        block = entry["ddl"]
        if entry["indexes"]:
            block += "\n" + "\n".join(entry["indexes"])
        blocks.append(block)
    return "\n\n".join(blocks)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Index PostgreSQL DDL by table")
    parser.add_argument("--sql", default="../Requirement/docs/A4-database/01-current-schema.sql")
    parser.add_argument("--out", default=".ai/workspace/schema-index.json")
    args = parser.parse_args(argv)

    idx = index_schema_sql(Path(args.sql).resolve())
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(idx, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Indexed {len(idx)} tables -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
