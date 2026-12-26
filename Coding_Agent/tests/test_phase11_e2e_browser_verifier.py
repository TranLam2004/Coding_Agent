"""Phase 11 Tests: Playwright E2E Browser Verifier (e2e-browser-verifier / /verify-e2e).

Verifies:
1. SSRF allowlist blocks non-localhost hosts (public domains, AWS metadata IP, file://).
2. Sensitive header & report redaction via LamT1SecretGuard.
3. Static scanner rule `lamt1-e2e-no-wait-for-timeout` catches `page.waitForTimeout(...)`.
4. `verify_runner.py` parses both LamT1 E2E reports and Playwright JSON reporter outputs,
   and wires `repos.json` `e2e` command when `include_e2e=True`.
5. CLI `verify-e2e` registers cleanly, compiles JIT packet without context bleed, and honors
   headless-first defaults.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = AGENT_ROOT / ".ai" / "scripts"
for p in (str(AGENT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import e2e_runner
import verify_runner
from lamt1_agent_coding.cli import ALL_17_COMMANDS, build_parser
from lamt1_agent_coding.engines import LamT1StaticScanner
from lamt1_agent_coding.orchestrator import CodingAgentOrchestrator


class TestPhase11E2EBrowserVerifier(unittest.TestCase):
    def test_ssrf_allowlist_allows_local_and_blocks_external(self) -> None:
        self.assertEqual(e2e_runner.validate_local_url("http://localhost:5173/orders"), "http://localhost:5173/orders")
        self.assertEqual(e2e_runner.validate_local_url("http://127.0.0.1:3000"), "http://127.0.0.1:3000")
        self.assertEqual(e2e_runner.validate_local_url("https://localhost:8443"), "https://localhost:8443")

        for bad_url in (
            "https://example.com",
            "http://169.254.169.254/latest/meta-data/",
            "file:///etc/passwd",
            "ftp://localhost:21",
            "",
        ):
            with self.assertRaises(ValueError, msg=f"Should block SSRF URL: {bad_url}"):
                e2e_runner.validate_local_url(bad_url)

    def test_header_and_report_secret_redaction(self) -> None:
        safe = e2e_runner.sanitize_headers({
            "Authorization": "Bearer super-secret-jwt-token-value",
            "Cookie": "session=abc123",
            "X-Request-ID": "req-001",
        })
        self.assertEqual(safe["Authorization"], "[REDACTED]")
        self.assertEqual(safe["Cookie"], "[REDACTED]")
        self.assertEqual(safe["X-Request-ID"], "req-001")

        fake_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyLTEyMyIsInJvbGUiOiJhZG1pbiJ9.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
        redacted = e2e_runner.redact_report_secrets({
            "tool": "lamt1-e2e-runner",
            "passed": True,
            "error": f"Authorization: Bearer {fake_jwt}",
        })
        self.assertNotIn(fake_jwt, json.dumps(redacted))
        self.assertGreaterEqual(redacted["secrets_redacted"], 1)

    def test_static_scanner_blocks_wait_for_timeout(self) -> None:
        scanner = LamT1StaticScanner(AGENT_ROOT / ".ai" / "rules" / "lamt1-scanner" / "a2-anti-patterns.yml")
        bad_spec = (
            "test('[REQ-ORD-001] flaky sleep', async ({ page }) => {\n"
            "  await page.waitForTimeout(2000);\n"
            "});\n"
        )
        violations = scanner.scan_text("frontend/e2e/orders.spec.ts", bad_spec)
        rule_ids = {v["rule_id"] for v in violations}
        self.assertIn("lamt1-e2e-no-wait-for-timeout", rule_ids)

        good_spec = (
            "test('[REQ-ORD-001] web-first wait', async ({ page }) => {\n"
            "  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();\n"
            "});\n"
        )
        good_violations = scanner.scan_text("frontend/e2e/orders.spec.ts", good_spec)
        self.assertNotIn("lamt1-e2e-no-wait-for-timeout", {v["rule_id"] for v in good_violations})

    def test_verify_runner_parses_e2e_reports_and_loads_e2e_command(self) -> None:
        lamt1_pass = json.dumps({
            "tool": "lamt1-e2e-runner",
            "passed": True,
            "checks_executed": 3,
            "console_errors": [],
            "page_errors": [],
            "failed_requests": [],
            "screenshots": ["smoke-desktop.png"],
        })
        parsed_ok = e2e_runner.parse_e2e_report(lamt1_pass)
        self.assertTrue(parsed_ok["passed"])
        self.assertEqual(parsed_ok["checks_executed"], 3)

        lamt1_zero = json.dumps({
            "tool": "lamt1-e2e-runner",
            "passed": True,
            "checks_executed": 0,
            "console_errors": [],
            "page_errors": [],
            "failed_requests": [],
        })
        self.assertFalse(e2e_runner.parse_e2e_report(lamt1_zero)["passed"])

        pw_fail = json.dumps({"stats": {"expected": 2, "unexpected": 1, "flaky": 0, "skipped": 0}})
        parsed_pw = e2e_runner.parse_e2e_report(pw_fail)
        self.assertFalse(parsed_pw["passed"])
        self.assertEqual(parsed_pw["failed"], 1)

        cmds_default = verify_runner.load_repo_build_commands(AGENT_ROOT, mode="pre-mr", scope="fe", include_e2e=False)
        self.assertFalse(any("test:e2e" in c[1] for c in cmds_default))

        cmds_with_e2e = verify_runner.load_repo_build_commands(AGENT_ROOT, mode="pre-mr", scope="fe", include_e2e=True)
        self.assertTrue(any("test:e2e" in c[1] for c in cmds_with_e2e))

        with tempfile.TemporaryDirectory() as tmp:
            rp = Path(tmp) / "e2e-report.json"
            rp.write_text(lamt1_pass, encoding="utf-8")
            rc = verify_runner.main(["--mode", "pre-mr", "--e2e-report", str(rp)])
            self.assertEqual(rc, 0)

    def test_cli_verify_e2e_command_and_prompt_pack(self) -> None:
        self.assertIn("verify-e2e", ALL_17_COMMANDS)
        self.assertEqual(len(ALL_17_COMMANDS), 17)
        parser = build_parser()
        ns = parser.parse_args(["verify-e2e", "--task", "TASK-2026-042", "--base-url", "http://localhost:5173"])
        self.assertEqual(ns.command, "verify-e2e")
        self.assertFalse(ns.headed)

        orch = CodingAgentOrchestrator(agent_root=AGENT_ROOT, mode="prompt-pack")
        out = orch.cmd_verify_e2e("TASK-2026-042")
        self.assertEqual(out["command"], "verify-e2e")
        self.assertEqual(out["status"], "E2E_READY")
        self.assertTrue(out["headless"])
        self.assertEqual(out["packet"]["skill_id"], "e2e-browser-verifier")
        self.assertIn("browser-e2e-patterns.md", out["packet"]["available_references"])


if __name__ == "__main__":
    unittest.main()
