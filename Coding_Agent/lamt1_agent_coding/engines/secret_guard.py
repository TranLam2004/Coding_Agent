"""LamT1_Agent_Coding Internal Enterprise Secret & PII Guard (LamT1SecretGuard).

Production-grade secret scrubber & scanner before any content reaches an LLM:
1. Shannon Entropy gating computed on the CAPTURED secret value only (prevents false alarms).
2. Multi-pass encoding detector (percent URL-decode -> unicode escape -> base64 decode)
   to catch obfuscated/encoded credentials (Basic Auth, Base64 JWT, URL-encoded JDBC).
3. Enterprise Java/Spring/React/Cloud rule catalog (AWS, GCP, Azure AD, GitHub, GitLab,
   Slack, Vault, Sonar, Kubernetes Secret YAML, Bearer/Basic Auth, JWT/Base64-JWT,
   JDBC/PostgreSQL URLs, Spring application.yml/.properties secrets, Private Keys, optional PII).
4. 3-tier Allowlist & Stopwords tailored for Java/Spring/Maven/React (primaryKey, foreignKey,
   csrfToken, *:jar:, ${ENV_VAR}, {{template}}, @maven.prop@, lockfiles, dummy test strings).
5. Strict 100% redaction in finding reports (NEVER echoes raw secret values).
"""

from __future__ import annotations

import base64
import math
import re
import urllib.parse
from collections import Counter
from typing import Dict, List, Optional, Tuple

TEMPLATE_ALLOWLIST_RE = re.compile(
    r"(\$\{[A-Za-z0-9_.:-]+\}|\{\{[^{}]+\}\}|@[A-Za-z0-9_.-]+@|<[A-Za-z0-9_ -]+>)"
)

JAVA_NON_SECRET_IDENT_RE = re.compile(
    r"\b(?:primary[_-]?key|foreign[_-]?key|schema[_-]?key|sort[_-]?key|partition[_-]?key|"
    r"cache[_-]?key|csrf[_-]?token|public[_-]?key|key[_-]?vault[_-]?name|keystore[_-]?file|"
    r"keytab[_-]?file|key[-_]store[-_]path|i18n[_-]?key|translation[_-]?key)\b",
    re.I,
)

MAVEN_COORD_RE = re.compile(r"[a-z0-9_.-]+:[a-z0-9_.-]*api[a-z0-9_.-]*:jar:", re.I)

STOPWORDS = frozenset({
    "changeme", "change_me", "example", "sample", "dummy", "placeholder", "your_api_key",
    "your_secret", "your_password", "test", "testing", "test123", "password", "secret",
    "secret123", "localhost", "undefined", "null", "true", "false", "none", "empty",
    "redacted", "mock_token", "fake_token", "todo",
})

EXCLUDED_PATH_RES = [
    re.compile(r"(?:^|/)(?:package-lock\.json|pnpm-lock\.yaml|yarn\.lock|mvnw|gradlew)$", re.I),
]

BINARY_SECRET_PATH_RE = re.compile(r"\.(?:p12|pfx|jks|keystore|pem|key)$", re.I)

BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])")
PERCENT_ENCODED_RE = re.compile(r"%[0-9A-Fa-f]{2}")
UNICODE_ESCAPE_RE = re.compile(r"\\u[0-9A-Fa-f]{4}")


def shannon_entropy(data: str) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    length = len(data)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _is_dummy_or_repeated(val: str) -> bool:
    clean = val.strip().strip("'\"")
    if not clean:
        return True
    if TEMPLATE_ALLOWLIST_RE.search(clean):
        return True
    low = clean.lower()
    if low in STOPWORDS:
        return True
    # Repeated single char like "aaaaaaaaaaaa" or "************"
    if len(set(clean)) <= 2 and len(clean) >= 6:
        return True
    return False


# Tuple: (label, compiled_regex, secret_group_idx, min_entropy, priority_specific)
SECRET_RULES: List[Tuple[str, re.Pattern, int, float, bool]] = [
    ("PRIVATE_KEY", re.compile(r"(-----BEGIN [A-Z ]+PRIVATE KEY-----[\s\S]*?-----END [A-Z ]+PRIVATE KEY-----)"), 1, 0.0, True),
    ("JWT", re.compile(r"\b(eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})\b"), 1, 2.5, True),
    ("JWT_BASE64", re.compile(r"\b(ZXlK[A-Za-z0-9+/=]{32,})\b"), 1, 3.0, True),
    ("AWS_KEY", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b"), 1, 2.5, True),
    ("GCP_API_KEY", re.compile(r"\b(AIza[0-9A-Za-z_-]{35})\b"), 1, 3.5, True),
    ("AZURE_CLIENT_SECRET", re.compile(r"(?i)(?:azure|client)[_-]?secret\s*[:=]\s*['\"]?([A-Za-z0-9_~.-]{30,45})['\"]?"), 1, 3.0, True),
    ("GH_TOKEN", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,})\b"), 1, 2.5, True),
    ("GL_TOKEN", re.compile(r"\b(glpat-[A-Za-z0-9_-]{20,})\b"), 1, 2.5, True),
    ("SLACK_TOKEN", re.compile(r"\b(xox[baprs]-[A-Za-z0-9-]{10,})\b"), 1, 2.5, True),
    ("VAULT_TOKEN", re.compile(r"\b(hv[sb]\.[A-Za-z0-9_-]{20,})\b"), 1, 3.0, True),
    ("SONAR_TOKEN", re.compile(r"\b(sq[upa]_[0-9a-f]{32,40})\b"), 1, 3.0, True),
    ("CONN_STR", re.compile(r"(?i)((?:jdbc:)?postgres(?:ql)?://[^\s'\"<>]+)"), 1, 0.0, True),
    ("BASIC_AUTH", re.compile(r"(?i)Authorization\s*:\s*Basic\s+([A-Za-z0-9+/=]{8,})"), 1, 2.0, True),
    ("BEARER_TOKEN", re.compile(r"(?i)Authorization\s*:\s*Bearer\s+([A-Za-z0-9_.-]{16,})"), 1, 2.8, True),
    ("SPRING_SECRET_PROP", re.compile(r"(?i)(?:spring\.(?:datasource|redis|mail|security\.oauth2[\w.-]*)\.(?:password|client-secret|secret))\s*[:=]\s*['\"]?([^\s'\",;]{6,})['\"]?"), 1, 2.2, True),
    ("API_KEY", re.compile(r"(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|client[_-]?secret)\s*[:=]\s*['\"]?([A-Za-z0-9_\-.]{12,})['\"]?"), 1, 2.6, False),
    ("PASSWORD", re.compile(r"(?i)(?:password|passwd|pwd)\s*[:=]\s*['\"]?([^\s'\",;]{6,})['\"]?"), 1, 2.0, False),
]

PII_RULES: List[Tuple[str, re.Pattern]] = [
    ("PII_EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.com\b|geo\.local\b|test\.local\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("PII_PHONE_VN", re.compile(r"(?<!\d)(?:\+84|0)(?:3|5|7|8|9)\d{8}(?!\d)")),
    ("PII_NATIONAL_ID", re.compile(r"(?i)(?:cccd|cmnd|citizen[_-]?id)\s*[:=]\s*['\"]?(\d{9}|\d{12})['\"]?")),
]


def _decode_variants(text: str, max_depth: int = 2) -> List[Tuple[str, str]]:
    """Produce decoded views (percent -> unicode -> base64) to uncover encoded secrets."""
    variants: List[Tuple[str, str]] = []
    cur = text
    for depth in range(max_depth):
        changed = False
        if PERCENT_ENCODED_RE.search(cur):
            dec = urllib.parse.unquote(cur)
            if dec != cur:
                variants.append((f"percent_d{depth + 1}", dec))
                cur = dec
                changed = True
        if UNICODE_ESCAPE_RE.search(cur):
            try:
                dec = re.sub(r"\\u([0-9A-Fa-f]{4})", lambda m: chr(int(m.group(1), 16)), cur)
                if dec != cur:
                    variants.append((f"unicode_d{depth + 1}", dec))
                    cur = dec
                    changed = True
            except Exception:
                pass
        if not changed:
            break

    # Decode standalone base64 tokens that decode to printable ASCII
    b64_decoded_chunks: List[str] = []
    for m in BASE64_CANDIDATE_RE.finditer(text):
        tok = m.group(0)
        if tok.startswith("eyJ") or tok.startswith("ZXlK"):
            continue  # Already handled directly by JWT rules
        try:
            padded = tok + "=" * ((4 - len(tok) % 4) % 4)
            raw = base64.b64decode(padded, validate=True)
            decoded = raw.decode("utf-8")
            if all(32 <= ord(c) <= 126 or c in "\r\n\t" for c in decoded) and len(decoded) >= 8:
                b64_decoded_chunks.append(decoded)
        except Exception:
            continue
    if b64_decoded_chunks:
        variants.append(("base64", "\n".join(b64_decoded_chunks)))
    return variants


class LamT1SecretGuard:
    """Enterprise secret & PII scrubber with Shannon entropy, multi-pass decoding, and Java/Spring allowlists."""

    def _is_line_allowlisted(self, line: str) -> bool:
        if MAVEN_COORD_RE.search(line):
            return True
        return False

    def _match_is_valid(self, label: str, full_match: str, secret_val: str, min_entropy: float, line: str) -> bool:
        if _is_dummy_or_repeated(secret_val):
            return False
        if TEMPLATE_ALLOWLIST_RE.search(full_match):
            return False
        if not label.startswith(("PRIVATE_KEY", "CONN_STR", "JWT", "AWS_", "GCP_", "GH_", "GL_", "SLACK_", "VAULT_", "SONAR_")):
            if JAVA_NON_SECRET_IDENT_RE.search(line) and not re.search(r"sk_live_|AKIA|ghp_|eyJ", secret_val):
                return False
            if self._is_line_allowlisted(line):
                return False
        if min_entropy > 0.0 and shannon_entropy(secret_val) < min_entropy:
            return False
        return True

    def scrub_text(self, text: str, rel_path: str = "", include_pii: bool = False) -> Tuple[str, int]:
        """Redact secrets (and optional PII) in text; returns (cleaned_text, redaction_count)."""
        if rel_path and any(p.search(rel_path.replace("\\", "/")) for p in EXCLUDED_PATH_RES):
            return text, 0

        redactions = 0
        cleaned = text

        # Specific rules run BEFORE generic rules (deduplication by precedence)
        for label, pat, grp_idx, min_ent, _specific in SECRET_RULES:
            def _repl(m: re.Match) -> str:
                nonlocal redactions
                full_m = m.group(0)
                if "[REDACTED_" in full_m:
                    return full_m
                sec_val = m.group(grp_idx) if grp_idx <= (m.lastindex or 0) else full_m
                # Extract enclosing line for context allowlist check
                line_start = cleaned.rfind("\n", 0, m.start()) + 1
                line_end = cleaned.find("\n", m.end())
                line = cleaned[line_start : (line_end if line_end != -1 else len(cleaned))]
                if not self._match_is_valid(label, full_m, sec_val, min_ent, line):
                    return full_m
                redactions += 1
                # Special handling: Bearer JWT should redact with [REDACTED_JWT] if token is a JWT
                return f"[REDACTED_{label}]"

            cleaned = pat.sub(_repl, cleaned)

        # Kubernetes Secret YAML `data:` block detection (skip ExternalSecret / SopsSecret)
        if re.search(r"kind\s*:\s*Secret\b", cleaned) and not re.search(r"kind\s*:\s*(?:ExternalSecret|SopsSecret)\b", cleaned):
            def _k8s_repl(m: re.Match) -> str:
                nonlocal redactions
                val = m.group(2)
                if _is_dummy_or_repeated(val) or "[REDACTED_" in val:
                    return m.group(0)
                redactions += 1
                return f"{m.group(1)}[REDACTED_K8S_SECRET_DATA]"

            cleaned = re.sub(
                r"(^\s+[A-Za-z0-9_.-]+\s*:\s*)([A-Za-z0-9+/]{16,}={0,2})\s*$",
                _k8s_repl,
                cleaned,
                flags=re.MULTILINE,
            )

        # Multi-pass encoded secret check: if a base64 token decodes to a secret, redact the raw token
        for m in list(BASE64_CANDIDATE_RE.finditer(cleaned)):
            tok = m.group(0)
            try:
                padded = tok + "=" * ((4 - len(tok) % 4) % 4)
                decoded = base64.b64decode(padded, validate=True).decode("utf-8")
                if not all(32 <= ord(c) <= 126 or c in "\r\n\t" for c in decoded):
                    continue
                _, sub_cnt = self._scan_decoded_only(decoded)
                if sub_cnt > 0:
                    cleaned = cleaned.replace(tok, "[REDACTED_ENCODED_SECRET]", 1)
                    redactions += 1
            except Exception:
                continue

        if include_pii:
            for p_label, p_pat in PII_RULES:
                def _pii_repl(m: re.Match) -> str:
                    nonlocal redactions
                    if "[REDACTED_" in m.group(0):
                        return m.group(0)
                    redactions += 1
                    return f"[REDACTED_{p_label}]"
                cleaned = p_pat.sub(_pii_repl, cleaned)

        return cleaned, redactions

    def _scan_decoded_only(self, decoded_text: str) -> Tuple[List[str], int]:
        labels: List[str] = []
        for label, pat, grp_idx, min_ent, _ in SECRET_RULES:
            for m in pat.finditer(decoded_text):
                sec = m.group(grp_idx) if grp_idx <= (m.lastindex or 0) else m.group(0)
                if self._match_is_valid(label, m.group(0), sec, min_ent, decoded_text):
                    labels.append(label)
        return labels, len(labels)

    def scan_text(self, text: str, rel_path: str = "", include_pii: bool = False) -> Dict:
        """Scan text and return 100%-redacted findings (never exposes raw secrets)."""
        findings: List[Dict] = []
        norm_path = rel_path.replace("\\", "/")
        if norm_path and BINARY_SECRET_PATH_RE.search(norm_path):
            findings.append({
                "file": norm_path,
                "line": 1,
                "rule_id": "LAMT1-SEC-BINARY-KEYSTORE",
                "severity": "error",
                "message": "Binary keystore / private key file must never be committed or sent to LLM.",
            })
        if norm_path and any(p.search(norm_path) for p in EXCLUDED_PATH_RES):
            return {"tool": "lamt1-secret-guard", "passed": len(findings) == 0, "count": len(findings), "findings": findings}

        seen_spans: List[Tuple[int, int]] = []
        lines = text.splitlines()

        for label, pat, grp_idx, min_ent, _specific in SECRET_RULES:
            for m in pat.finditer(text):
                span = (m.start(), m.end())
                # Deduplicate generic rules overlapping an already-matched specific rule
                if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in seen_spans):
                    continue
                sec_val = m.group(grp_idx) if grp_idx <= (m.lastindex or 0) else m.group(0)
                line_no = text.count("\n", 0, m.start()) + 1
                line_txt = lines[line_no - 1] if 1 <= line_no <= len(lines) else ""
                if not self._match_is_valid(label, m.group(0), sec_val, min_ent, line_txt):
                    continue
                seen_spans.append(span)
                findings.append({
                    "file": norm_path or "<memory>",
                    "line": line_no,
                    "rule_id": f"LAMT1-SEC-{label}",
                    "severity": "error",
                    "entropy": round(shannon_entropy(sec_val), 2),
                    "message": f"Detected potential {label} secret (value redacted).",
                })

        # Multi-pass decoded scan
        for codec_name, variant in _decode_variants(text):
            sub_labels, _ = self._scan_decoded_only(variant)
            for lb in sorted(set(sub_labels)):
                findings.append({
                    "file": norm_path or "<memory>",
                    "line": 1,
                    "rule_id": f"LAMT1-SEC-ENCODED-{lb}",
                    "severity": "error",
                    "message": f"Detected {codec_name}-encoded {lb} secret (value redacted).",
                })

        if include_pii:
            for p_label, p_pat in PII_RULES:
                for m in p_pat.finditer(text):
                    line_no = text.count("\n", 0, m.start()) + 1
                    findings.append({
                        "file": norm_path or "<memory>",
                        "line": line_no,
                        "rule_id": f"LAMT1-SEC-{p_label}",
                        "severity": "warning",
                        "message": f"Detected {p_label} in text (value redacted).",
                    })

        return {
            "tool": "lamt1-secret-guard",
            "passed": not any(f["severity"] == "error" for f in findings),
            "count": len(findings),
            "findings": findings,
        }
