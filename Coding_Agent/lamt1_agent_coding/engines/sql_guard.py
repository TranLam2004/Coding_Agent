"""LamT1_Agent_Coding Internal PostgreSQL Zero-Downtime Migration Guard (LamT1SqlGuardEngine).

Enforces 27 production PostgreSQL + Flyway + GEO-ERP safety rules (0 LLM tokens):
Core Zero-Downtime Rules (001-020):
- LAMT1-SQL-001 (error): Flyway filename V<YYYYMMDDHHMM>__<snake_case>.sql
- LAMT1-SQL-002 (error): Destructive DROP TABLE / DROP COLUMN / TRUNCATE blocked unless `-- lamt1-allow-destructive`
- LAMT1-SQL-003 (error): ALTER TABLE ADD COLUMN ... NOT NULL requires DEFAULT
- LAMT1-SQL-004 (error): CREATE TABLE requires PRIMARY KEY
- LAMT1-SQL-005 (warning): CREATE TABLE should include audit columns (created_at, updated_at)
- LAMT1-SQL-006 (warning): CREATE INDEX on existing table requires CONCURRENTLY
- LAMT1-SQL-007 (warning): DROP INDEX on existing table requires CONCURRENTLY
- LAMT1-SQL-008 (error): ALTER TABLE ADD CONSTRAINT FOREIGN KEY on existing table requires NOT VALID
- LAMT1-SQL-009 (error): ALTER TABLE ALTER COLUMN TYPE rewrites table under ACCESS EXCLUSIVE lock
- LAMT1-SQL-010 (warning): CHAR(n)/CHARACTER(n) discouraged in PostgreSQL (prefer VARCHAR/TEXT)
- LAMT1-SQL-011 (warning): TIMESTAMP without TIME ZONE discouraged (prefer TIMESTAMPTZ)
- LAMT1-SQL-012 (error): RENAME TABLE / RENAME COLUMN breaks rolling deploys unless `-- lamt1-allow-destructive`
- LAMT1-SQL-013 (error): Flyway Transaction-State Tracker: CONCURRENTLY DDL crashes inside a transaction block
- LAMT1-SQL-014 (warn/err): Require non-zero SET lock_timeout & SET statement_timeout (0/disabled is ALWAYS error)
- LAMT1-SQL-015 (error): ADD CONSTRAINT CHECK requires NOT VALID; NOT VALID + VALIDATE in same tx is forbidden
- LAMT1-SQL-016 (error): ALTER COLUMN SET NOT NULL on existing table requires prior validated CHECK (col IS NOT NULL)
- LAMT1-SQL-017 (error): Volatile DEFAULT (gen_random_uuid/random), SERIAL, or GENERATED STORED on ALTER TABLE rewrites table
- LAMT1-SQL-018 (error): ADD UNIQUE / PRIMARY KEY on existing table requires USING INDEX
- LAMT1-SQL-019 (error): PostgreSQL identifier length exceeds 63 UTF-8 bytes (silent truncation risk)
- LAMT1-SQL-020 (error): DROP NOT NULL breaks rolling JPA deploys; TRUNCATE CASCADE wipes FK tables
- LAMT1-SQL-IGN (error): Unknown or unused `-- lamt1-sql-ignore <RULE_ID> -- <reason>` directive

Project DBA Convention Rules (DB-01..07):
- LAMT1-SQL-DB-01 (warn/err): Mandatory `-- ROLLBACK PLAN:` comment block (error in strict_profile)
- LAMT1-SQL-DB-02 (warn/err): Full 6 audit + soft-delete columns (version, created_at/by, updated_at/by, deleted_at)
- LAMT1-SQL-DB-03 (error): Forbidden FLOAT / REAL / DOUBLE PRECISION (use NUMERIC(18,2))
- LAMT1-SQL-DB-04 (error): Forbidden CREATE TYPE ... AS ENUM (use VARCHAR(30) + CHECK)
- LAMT1-SQL-DB-05 (error): Explicit idx_*/uq_* index naming; unique index on soft-delete table needs WHERE deleted_at IS NULL
- LAMT1-SQL-DB-06 (warn/err): Foreign key columns should have a matching index
- LAMT1-SQL-DB-07 (error): Forbidden INSERT INTO dummy/test data in production migration unless `-- lamt1-allow-seed-data`
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

FLYWAY_NAME_RE = re.compile(r"^V\d{12}__[a-z0-9_]+\.sql$")
DROP_STMT_RE = re.compile(r"\b(DROP\s+TABLE|DROP\s+COLUMN|TRUNCATE\s+TABLE|TRUNCATE\s+(?!TABLE\b)\S+)\b", re.I)
TRUNCATE_CASCADE_RE = re.compile(r"\bTRUNCATE\b[^;]*\bCASCADE\b", re.I | re.S)
ADD_NOT_NULL_RE = re.compile(r"ALTER\s+TABLE\s+([\w.\"]+)\s+ADD\s+(?:COLUMN\s+)?([\w\"]+)[^;]*\bNOT\s+NULL\b", re.I | re.S)
CREATE_INDEX_RE = re.compile(
    r"CREATE\s+(UNIQUE\s+)?INDEX\s+(CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?(?:([\w.\"]+)\s+)?ON\s+([\w.\"]+)\s*\(([^)]*)\)([^;]*);",
    re.I | re.S,
)
DROP_INDEX_RE = re.compile(r"DROP\s+INDEX\s+(CONCURRENTLY\s+)?(?:IF\s+EXISTS\s+)?([\w.\"]+)", re.I)
CONCURRENT_DDL_RE = re.compile(
    r"\b(?:CREATE\s+(?:UNIQUE\s+)?INDEX\s+CONCURRENTLY|DROP\s+INDEX\s+CONCURRENTLY|REINDEX\s+(?:INDEX|TABLE|SCHEMA|DATABASE)\s+CONCURRENTLY|DETACH\s+PARTITION\s+\S+\s+CONCURRENTLY)\b",
    re.I,
)
CREATE_TABLE_RE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"]+)\s*\(([\s\S]*?)\)\s*;", re.I)
ADD_FK_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+ADD\s+(?:CONSTRAINT\s+([\w\"]+)\s+)?FOREIGN\s+KEY\s*\(([^)]+)\)[^;]*;",
    re.I | re.S,
)
ADD_CHECK_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+ADD\s+(?:CONSTRAINT\s+([\w\"]+)\s+)?CHECK\s*\(([\s\S]*?)\)([^;]*);",
    re.I,
)
VALIDATE_CONSTRAINT_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+VALIDATE\s+CONSTRAINT\s+([\w\"]+)\s*;",
    re.I,
)
ALTER_COL_TYPE_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+ALTER\s+(?:COLUMN\s+)?([\w\"]+)\s+(?:SET\s+DATA\s+)?TYPE\b",
    re.I,
)
SET_NOT_NULL_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+ALTER\s+(?:COLUMN\s+)?([\w\"]+)\s+SET\s+NOT\s+NULL\b",
    re.I,
)
DROP_NOT_NULL_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+ALTER\s+(?:COLUMN\s+)?([\w\"]+)\s+DROP\s+NOT\s+NULL\b",
    re.I,
)
ADD_COL_STMT_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+ADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?([\w\"]+)\s+([^;]+);",
    re.I | re.S,
)
VOLATILE_DEFAULT_RE = re.compile(
    r"\bDEFAULT\s+(?:[\w.]+\.)?(?:gen_random_uuid|uuid_generate_v\d+|random|clock_timestamp|timeofday|txid_current|nextval)\s*\(",
    re.I,
)
SERIAL_TYPE_RE = re.compile(r"\b(?:SMALLSERIAL|SERIAL|BIGSERIAL)\b", re.I)
GENERATED_STORED_RE = re.compile(r"\bGENERATED\s+ALWAYS\s+AS\s*\([^)]+\)\s+STORED\b", re.I)
ADD_UNIQUE_PK_RE = re.compile(
    r"ALTER\s+TABLE\s+([\w.\"]+)\s+ADD\s+(?:CONSTRAINT\s+([\w\"]+)\s+)?(UNIQUE|PRIMARY\s+KEY)\b([^;]*);",
    re.I | re.S,
)
CHAR_FIELD_RE = re.compile(r"\b(?:CHAR|CHARACTER)\s*\(\s*\d+\s*\)", re.I)
NAIVE_TIMESTAMP_RE = re.compile(r"\bTIMESTAMP\b(?!\s+WITH\s+TIME\s+ZONE|\s*\(\d+\)\s+WITH\s+TIME\s+ZONE)", re.I)
RENAME_DDL_RE = re.compile(r"ALTER\s+TABLE\s+\S+\s+RENAME\s+(?:TO|COLUMN)\b", re.I)
FLOAT_TYPE_RE = re.compile(r"\b(?:DOUBLE\s+PRECISION|FLOAT4|FLOAT8|FLOAT|REAL)\b", re.I)
CREATE_ENUM_RE = re.compile(r"CREATE\s+TYPE\s+[\w.\"]+\s+AS\s+ENUM\b", re.I)
INSERT_INTO_RE = re.compile(r"\bINSERT\s+INTO\b", re.I)
LOCK_TIMEOUT_RE = re.compile(r"SET\s+(?:LOCAL\s+)?lock_timeout\s*(?:=|TO)\s*['\"]?([^'\";\s]+)['\"]?", re.I)
STMT_TIMEOUT_RE = re.compile(r"SET\s+(?:LOCAL\s+)?statement_timeout\s*(?:=|TO)\s*['\"]?([^'\";\s]+)['\"]?", re.I)
IGNORE_DIRECTIVE_RE = re.compile(r"--\s*lamt1-sql-ignore\s+([A-Z0-9_-]+)(?:\s*--\s*(.+))?", re.I)
EXISTING_DDL_RE = re.compile(r"\b(?:ALTER\s+TABLE|DROP\s+TABLE|DROP\s+INDEX|TRUNCATE)\s+([\w.\"]+)", re.I)

VALID_RULE_IDS = {
    f"LAMT1-SQL-{i:03d}" for i in range(1, 21)
} | {
    f"LAMT1-SQL-DB-{i:02d}" for i in range(1, 8)
}

GEO_AUDIT_COLS = ("version", "created_at", "created_by", "updated_at", "updated_by", "deleted_at")


def _norm_ident(raw: str) -> str:
    return raw.strip().strip('"').split(".")[-1].lower()


def _strip_sql_comments(sql_text: str) -> str:
    no_block = re.sub(r"/\*[\s\S]*?\*/", "", sql_text)
    return re.sub(r"--[^\n]*", "", no_block)


def _is_zero_timeout(val: str) -> bool:
    return bool(re.fullmatch(r"0+(?:ms|s|min|h|d)?", val.strip(), re.I))


def _check_ident_len(ident: str, filename: str, violations: List[Dict]) -> None:
    clean = ident.strip().strip('"').split(".")[-1]
    byte_len = len(clean.encode("utf-8"))
    if byte_len > 63:
        violations.append({
            "file": filename,
            "rule_id": "LAMT1-SQL-019",
            "severity": "error",
            "lock_mode": "METADATA",
            "message": f"PostgreSQL identifier '{clean}' is {byte_len} bytes (> 63 byte limit; silent truncation risk).",
        })


class LamT1SqlGuardEngine:
    """Deterministic PostgreSQL zero-downtime + Flyway + GEO-ERP migration validator (27 rules)."""

    def lint_migration(
        self,
        filename: str,
        sql_text: str,
        assume_in_transaction: bool = True,
        strict_profile: bool = False,
    ) -> Dict:
        raw_violations: List[Dict] = []
        allow_destructive = "-- lamt1-allow-destructive" in sql_text.lower()
        allow_seed_data = "-- lamt1-allow-seed-data" in sql_text.lower()
        clean_sql = _strip_sql_comments(sql_text)

        # Parse ignore directives: -- lamt1-sql-ignore <RULE_ID> -- <reason>
        declared_ignores: Dict[str, bool] = {}
        for im in IGNORE_DIRECTIVE_RE.finditer(sql_text):
            rid = im.group(1).upper()
            reason = (im.group(2) or "").strip()
            if rid not in VALID_RULE_IDS:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-IGN",
                    "severity": "error",
                    "lock_mode": "NONE",
                    "message": f"Unknown rule ID '{rid}' in '-- lamt1-sql-ignore' directive.",
                })
            elif not reason:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-IGN",
                    "severity": "error",
                    "lock_mode": "NONE",
                    "message": f"'-- lamt1-sql-ignore {rid}' requires an explicit reason ('-- <reason>').",
                })
            else:
                declared_ignores[rid] = False  # False = not yet used

        # 001. Flyway naming convention
        if not FLYWAY_NAME_RE.match(Path(filename).name):
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-001",
                "severity": "error",
                "lock_mode": "NONE",
                "message": f"Invalid Flyway filename '{Path(filename).name}'. Expected V<YYYYMMDDHHMM>__<snake_case>.sql",
            })

        # Track statements & transaction state
        in_tx = assume_in_transaction
        created_tables: Set[str] = set()
        soft_delete_tables: Set[str] = set()
        fk_columns_by_table: Dict[str, Set[str]] = {}
        indexed_columns_by_table: Dict[str, Set[str]] = {}
        not_valid_added_in_tx: Set[Tuple[str, str]] = set()
        validated_not_null_cols: Set[Tuple[str, str]] = set()
        has_valid_lock_timeout = False
        has_valid_stmt_timeout = False
        touches_existing_table = False

        # Scan timeout settings first (also check disabled '0')
        for m in LOCK_TIMEOUT_RE.finditer(clean_sql):
            if _is_zero_timeout(m.group(1)):
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-014",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": "Disabling lock_timeout ('0') leaves production traffic exposed to lock-queue outages.",
                })
            else:
                has_valid_lock_timeout = True
        for m in STMT_TIMEOUT_RE.finditer(clean_sql):
            if _is_zero_timeout(m.group(1)):
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-014",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": "Disabling statement_timeout ('0') is forbidden in production migrations.",
                })
            else:
                has_valid_stmt_timeout = True

        # 004, 005, DB-02, 019. CREATE TABLE analysis
        for m in CREATE_TABLE_RE.finditer(clean_sql):
            tname = _norm_ident(m.group(1))
            _check_ident_len(m.group(1), filename, raw_violations)
            body = m.group(2)
            body_l = body.lower()
            created_tables.add(tname)
            if "deleted_at" in body_l:
                soft_delete_tables.add(tname)

            if "primary key" not in body_l:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-004",
                    "severity": "error",
                    "lock_mode": "NONE",
                    "message": f"Table '{tname}' is missing a PRIMARY KEY definition.",
                })
            if "created_at" not in body_l or "updated_at" not in body_l:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-005",
                    "severity": "warning",
                    "lock_mode": "NONE",
                    "message": f"Table '{tname}' should include standard audit columns (created_at, updated_at).",
                })

            missing_geo_audit = [c for c in GEO_AUDIT_COLS if not re.search(rf"\b{c}\b", body_l)]
            if missing_geo_audit:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-DB-02",
                    "severity": "error" if strict_profile else "warning",
                    "lock_mode": "NONE",
                    "message": f"Table '{tname}' missing GEO-ERP audit/soft-delete columns: {', '.join(missing_geo_audit)}.",
                })

            # Extract column names for 63-byte check and inline FK detection
            for col_line in body.splitlines():
                s = col_line.strip().rstrip(",")
                if not s:
                    continue
                if re.match(r"^(?:CONSTRAINT|PRIMARY|UNIQUE|FOREIGN|CHECK)\b", s, re.I):
                    cm = re.search(r"CONSTRAINT\s+([\w\"]+)", s, re.I)
                    if cm:
                        _check_ident_len(cm.group(1), filename, raw_violations)
                    fkm = re.search(r"FOREIGN\s+KEY\s*\(([^)]+)\)", s, re.I)
                    if fkm:
                        for c in fkm.group(1).split(","):
                            fk_columns_by_table.setdefault(tname, set()).add(_norm_ident(c))
                    continue
                col_tok = s.split()[0]
                _check_ident_len(col_tok, filename, raw_violations)
                if re.search(r"\bREFERENCES\b", s, re.I):
                    fk_columns_by_table.setdefault(tname, set()).add(_norm_ident(col_tok))

        # Transaction-state sequential scan for CONCURRENTLY & NOT VALID + VALIDATE split
        statements = [s.strip() for s in clean_sql.split(";") if s.strip()]
        for stmt in statements:
            stmt_u = stmt.upper()
            if re.match(r"^(?:BEGIN|START\s+TRANSACTION)\b", stmt_u):
                in_tx = True
                continue
            if re.match(r"^(?:COMMIT|END|ROLLBACK)\b", stmt_u):
                in_tx = bool(re.search(r"\bAND\s+CHAIN\b", stmt_u))
                if not in_tx:
                    not_valid_added_in_tx.clear()
                continue

            # 013. CONCURRENTLY inside transaction block (crashes Flyway!)
            if in_tx and CONCURRENT_DDL_RE.search(stmt):
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-013",
                    "severity": "error",
                    "lock_mode": "TX_ERROR",
                    "message": "CONCURRENTLY DDL cannot execute inside a transaction block (Flyway wraps V*.sql in a tx by default; isolate into a non-transactional migration with executeInTransaction=false).",
                })

            # Track CHECK (col IS NOT NULL) NOT VALID + VALIDATE CONSTRAINT
            chk_m = ADD_CHECK_RE.match(stmt + ";")
            if chk_m:
                tname = _norm_ident(chk_m.group(1))
                cname = _norm_ident(chk_m.group(2) or "")
                expr = chk_m.group(3)
                tail = chk_m.group(4)
                if chk_m.group(2):
                    _check_ident_len(chk_m.group(2), filename, raw_violations)
                if tname not in created_tables:
                    touches_existing_table = True
                    if not re.search(r"\bNOT\s+VALID\b", tail, re.I):
                        raw_violations.append({
                            "file": filename,
                            "rule_id": "LAMT1-SQL-015",
                            "severity": "error",
                            "lock_mode": "ACCESS EXCLUSIVE",
                            "message": f"ADD CONSTRAINT CHECK on existing table '{tname}' requires NOT VALID to avoid full-table ACCESS EXCLUSIVE lock.",
                        })
                    elif cname:
                        not_valid_added_in_tx.add((tname, cname))
                        nn_m = re.match(r"^\s*([\w\"]+)\s+IS\s+NOT\s+NULL\s*$", expr, re.I)
                        if nn_m and not in_tx:
                            validated_not_null_cols.add((tname, _norm_ident(nn_m.group(1))))

            val_m = VALIDATE_CONSTRAINT_RE.match(stmt + ";")
            if val_m:
                tname = _norm_ident(val_m.group(1))
                cname = _norm_ident(val_m.group(2))
                touches_existing_table = True
                if (tname, cname) in not_valid_added_in_tx:
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-015",
                        "severity": "error",
                        "lock_mode": "ACCESS EXCLUSIVE",
                        "message": f"ADD CONSTRAINT '{cname}' NOT VALID and VALIDATE CONSTRAINT must NOT run in the same transaction/migration.",
                    })
                else:
                    # Cross-migration VALIDATE CONSTRAINT unlocks SET NOT NULL for matching column
                    validated_not_null_cols.add((tname, "*"))

            # 016. ALTER COLUMN SET NOT NULL on existing table
            snn_m = SET_NOT_NULL_RE.search(stmt)
            if snn_m:
                tname = _norm_ident(snn_m.group(1))
                col = _norm_ident(snn_m.group(2))
                if tname not in created_tables:
                    touches_existing_table = True
                    if (tname, col) not in validated_not_null_cols and (tname, "*") not in validated_not_null_cols:
                        raw_violations.append({
                            "file": filename,
                            "rule_id": "LAMT1-SQL-016",
                            "severity": "error",
                            "lock_mode": "ACCESS EXCLUSIVE",
                            "message": f"ALTER TABLE '{tname}' ALTER COLUMN '{col}' SET NOT NULL scans the full table under ACCESS EXCLUSIVE lock; add & validate CHECK ({col} IS NOT NULL) NOT VALID first.",
                        })

        # 002 & 020. Destructive DDL & TRUNCATE CASCADE
        for m in TRUNCATE_CASCADE_RE.finditer(clean_sql):
            if not allow_destructive:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-020",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": "TRUNCATE ... CASCADE silently wipes FK-referenced ERP tables and is blocked.",
                })
        for m in DROP_STMT_RE.finditer(clean_sql):
            if not allow_destructive:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-002",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": f"Destructive DDL '{m.group(1).upper()}' blocked without '-- lamt1-allow-destructive'.",
                })

        # 020b. DROP NOT NULL on existing table
        for m in DROP_NOT_NULL_RE.finditer(clean_sql):
            tname = _norm_ident(m.group(1))
            if tname not in created_tables and not allow_destructive:
                touches_existing_table = True
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-020",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": f"DROP NOT NULL on '{tname}.{_norm_ident(m.group(2))}' breaks running JPA @Column(nullable=false) consumers during rolling deploys.",
                })

        # 003 & 017 & 018 (inline). ALTER TABLE ADD COLUMN checks
        for m in ADD_NOT_NULL_RE.finditer(clean_sql):
            tname = _norm_ident(m.group(1))
            if tname not in created_tables:
                touches_existing_table = True
                if not re.search(r"\bDEFAULT\b", m.group(0), re.I):
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-003",
                        "severity": "error",
                        "lock_mode": "ACCESS EXCLUSIVE",
                        "message": "ALTER TABLE ADD COLUMN NOT NULL requires a DEFAULT value for zero-downtime PostgreSQL safety.",
                    })

        for m in ADD_COL_STMT_RE.finditer(clean_sql):
            tname = _norm_ident(m.group(1))
            cname = m.group(2)
            col_def = m.group(3)
            if cname.upper() in ("CONSTRAINT", "PRIMARY", "UNIQUE", "FOREIGN", "CHECK"):
                continue
            _check_ident_len(cname, filename, raw_violations)
            if tname not in created_tables:
                touches_existing_table = True
                if VOLATILE_DEFAULT_RE.search(col_def) or SERIAL_TYPE_RE.search(col_def) or GENERATED_STORED_RE.search(col_def):
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-017",
                        "severity": "error",
                        "lock_mode": "ACCESS EXCLUSIVE",
                        "message": f"ADD COLUMN '{tname}.{_norm_ident(cname)}' uses volatile DEFAULT, SERIAL, or GENERATED STORED causing a full-table rewrite under ACCESS EXCLUSIVE lock.",
                    })
                if re.search(r"\b(?:UNIQUE|PRIMARY\s+KEY)\b", col_def, re.I):
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-018",
                        "severity": "error",
                        "lock_mode": "ACCESS EXCLUSIVE",
                        "message": f"Inline UNIQUE/PRIMARY KEY on ALTER TABLE '{tname}' builds index under ACCESS EXCLUSIVE lock; create UNIQUE INDEX CONCURRENTLY then ADD CONSTRAINT ... USING INDEX.",
                    })

        # 018. ADD CONSTRAINT UNIQUE / PRIMARY KEY without USING INDEX
        for m in ADD_UNIQUE_PK_RE.finditer(clean_sql):
            tname = _norm_ident(m.group(1))
            if m.group(2):
                _check_ident_len(m.group(2), filename, raw_violations)
            tail = m.group(4)
            if tname not in created_tables and not re.search(r"\bUSING\s+INDEX\b", tail, re.I):
                touches_existing_table = True
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-018",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": f"ADD CONSTRAINT {m.group(3).upper()} on existing table '{tname}' requires USING INDEX to avoid ACCESS EXCLUSIVE lock.",
                })

        # 006 & DB-05 & 019. CREATE INDEX checks
        for m in CREATE_INDEX_RE.finditer(clean_sql):
            is_unique = bool(m.group(1))
            is_concurrent = bool(m.group(2))
            idx_name = (m.group(3) or "").strip()
            target_tbl = _norm_ident(m.group(4))
            idx_cols = [_norm_ident(c.split()[0]) for c in m.group(5).split(",") if c.strip()]
            idx_tail = m.group(6) or ""

            for ic in idx_cols:
                indexed_columns_by_table.setdefault(target_tbl, set()).add(ic)

            if not idx_name:
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-DB-05",
                    "severity": "error",
                    "lock_mode": "NONE",
                    "message": f"Unnamed CREATE INDEX on '{target_tbl}' is forbidden (GEO-ERP A4.3 requires explicit idx_* or uq_* name).",
                })
            else:
                _check_ident_len(idx_name, filename, raw_violations)
                norm_idx = _norm_ident(idx_name)
                expected_prefix = "uq_" if is_unique else "idx_"
                if not norm_idx.startswith(("idx_", "uq_")):
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-DB-05",
                        "severity": "error",
                        "lock_mode": "NONE",
                        "message": f"Index '{norm_idx}' must follow GEO-ERP naming convention ('{expected_prefix}*').",
                    })

            if is_unique and target_tbl in soft_delete_tables:
                if not re.search(r"\bWHERE\b[\s\S]*\bdeleted_at\s+IS\s+NULL\b", idx_tail, re.I):
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-DB-05",
                        "severity": "error",
                        "lock_mode": "NONE",
                        "message": f"Unique index on soft-delete table '{target_tbl}' must be a partial unique index with 'WHERE deleted_at IS NULL'.",
                    })

            if not is_concurrent and target_tbl not in created_tables:
                touches_existing_table = True
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-006",
                    "severity": "warning",
                    "lock_mode": "SHARE",
                    "message": f"CREATE INDEX on existing table '{target_tbl}' should use CONCURRENTLY (in a non-transactional migration) to avoid write locks.",
                })

        # 007. DROP INDEX without CONCURRENTLY
        for m in DROP_INDEX_RE.finditer(clean_sql):
            if not m.group(1):
                touches_existing_table = True
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-007",
                    "severity": "warning",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": "DROP INDEX on existing table should use CONCURRENTLY (in a non-transactional migration) to avoid ACCESS EXCLUSIVE lock.",
                })

        # 008. ADD CONSTRAINT FOREIGN KEY without NOT VALID on existing table
        for m in ADD_FK_RE.finditer(clean_sql):
            tname = _norm_ident(m.group(1))
            if m.group(2):
                _check_ident_len(m.group(2), filename, raw_violations)
            for c in m.group(3).split(","):
                fk_columns_by_table.setdefault(tname, set()).add(_norm_ident(c))
            if tname not in created_tables:
                touches_existing_table = True
                if not re.search(r"\bNOT\s+VALID\b", m.group(0), re.I):
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-008",
                        "severity": "error",
                        "lock_mode": "SHARE ROW EXCLUSIVE",
                        "message": f"Adding FOREIGN KEY on existing table '{tname}' requires NOT VALID (then VALIDATE CONSTRAINT in a separate migration) to prevent write locks.",
                    })

        # 009. ALTER COLUMN TYPE
        for m in ALTER_COL_TYPE_RE.finditer(clean_sql):
            if not allow_destructive:
                touches_existing_table = True
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-009",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": f"Changing column type '{m.group(1)}.{m.group(2)}' rewrites the table under ACCESS EXCLUSIVE lock.",
                })

        # 010. CHAR(n) / CHARACTER(n)
        if CHAR_FIELD_RE.search(clean_sql):
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-010",
                "severity": "warning",
                "lock_mode": "NONE",
                "message": "Fixed-width CHAR(n) pads spaces in PostgreSQL; prefer VARCHAR(n) or TEXT.",
            })

        # 011. TIMESTAMP without TIME ZONE
        if NAIVE_TIMESTAMP_RE.search(clean_sql):
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-011",
                "severity": "warning",
                "lock_mode": "NONE",
                "message": "Prefer TIMESTAMPTZ (TIMESTAMP WITH TIME ZONE) over naive TIMESTAMP for timezone safety.",
            })

        # 012. RENAME TABLE / RENAME COLUMN
        for m in RENAME_DDL_RE.finditer(clean_sql):
            if not allow_destructive:
                touches_existing_table = True
                raw_violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-012",
                    "severity": "error",
                    "lock_mode": "ACCESS EXCLUSIVE",
                    "message": f"'{m.group(0)}' breaks running application instances during zero-downtime deployment (use Expand & Contract).",
                })

        # 014. Require lock_timeout & statement_timeout when altering existing tables
        for em in EXISTING_DDL_RE.finditer(clean_sql):
            if _norm_ident(em.group(1)) not in created_tables:
                touches_existing_table = True
        if touches_existing_table and (not has_valid_lock_timeout or not has_valid_stmt_timeout):
            missing_ts = []
            if not has_valid_lock_timeout:
                missing_ts.append("SET lock_timeout")
            if not has_valid_stmt_timeout:
                missing_ts.append("SET statement_timeout")
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-014",
                "severity": "error" if strict_profile else "warning",
                "lock_mode": "ACCESS EXCLUSIVE",
                "message": f"DDL on existing table should set {' & '.join(missing_ts)} (e.g. '2s' / '10s') to prevent lock-queue outages.",
            })

        # DB-01. Mandatory -- ROLLBACK PLAN:
        if "-- rollback plan" not in sql_text.lower():
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-DB-01",
                "severity": "error" if strict_profile else "warning",
                "lock_mode": "NONE",
                "message": "Missing mandatory '-- ROLLBACK PLAN:' comment block at end of Flyway migration (GEO-ERP A4.3).",
            })

        # DB-03. Forbidden FLOAT / REAL / DOUBLE PRECISION
        if FLOAT_TYPE_RE.search(clean_sql):
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-DB-03",
                "severity": "error",
                "lock_mode": "NONE",
                "message": "Forbidden FLOAT/REAL/DOUBLE PRECISION type (GEO-ERP A4.2 requires NUMERIC(18, 2) for currency/quantities).",
            })

        # DB-04. Forbidden CREATE TYPE ... AS ENUM
        if CREATE_ENUM_RE.search(clean_sql):
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-DB-04",
                "severity": "error",
                "lock_mode": "NONE",
                "message": "Forbidden PostgreSQL ENUM type (GEO-ERP A4.2 requires VARCHAR(30) + CHECK constraint).",
            })

        # DB-06. Foreign key columns must have matching index
        for tbl, fk_cols in fk_columns_by_table.items():
            idx_cols = indexed_columns_by_table.get(tbl, set())
            for fkc in sorted(fk_cols):
                if fkc not in idx_cols:
                    raw_violations.append({
                        "file": filename,
                        "rule_id": "LAMT1-SQL-DB-06",
                        "severity": "error" if strict_profile else "warning",
                        "lock_mode": "NONE",
                        "message": f"Foreign key column '{tbl}.{fkc}' is missing an index (GEO-ERP A4.2).",
                    })

        # DB-07. Forbidden INSERT INTO test/dummy data in production migration
        if INSERT_INTO_RE.search(clean_sql) and not allow_seed_data:
            raw_violations.append({
                "file": filename,
                "rule_id": "LAMT1-SQL-DB-07",
                "severity": "error",
                "lock_mode": "NONE",
                "message": "INSERT INTO data statements are forbidden in production migrations (GEO-ERP A4.3) unless '-- lamt1-allow-seed-data' is declared.",
            })

        # Apply declared ignores and flag unused ignores
        violations: List[Dict] = []
        for v in raw_violations:
            rid = v["rule_id"]
            if rid in declared_ignores:
                declared_ignores[rid] = True
                continue
            violations.append(v)

        for rid, used in declared_ignores.items():
            if not used:
                violations.append({
                    "file": filename,
                    "rule_id": "LAMT1-SQL-IGN",
                    "severity": "error",
                    "lock_mode": "NONE",
                    "message": f"Unused '-- lamt1-sql-ignore {rid}' directive; remove stale suppressions.",
                })

        errors = [v for v in violations if v["severity"] == "error"]
        return {
            "tool": "lamt1-sql-guard",
            "file": filename,
            "assume_in_transaction": assume_in_transaction,
            "strict_profile": strict_profile,
            "count": len(violations),
            "error_count": len(errors),
            "passed": len(errors) == 0,
            "violations": violations,
        }

    def lint_file(self, path: Path, strict_profile: bool = False) -> Dict:
        p = Path(path)
        # Auto-detect Flyway companion .conf file for executeInTransaction=false
        assume_tx = True
        conf_path = Path(str(p) + ".conf")
        if conf_path.exists():
            conf_txt = conf_path.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"executeInTransaction\s*=\s*false", conf_txt, re.I):
                assume_tx = False
        return self.lint_migration(
            p.name,
            p.read_text(encoding="utf-8"),
            assume_in_transaction=assume_tx,
            strict_profile=strict_profile,
        )
