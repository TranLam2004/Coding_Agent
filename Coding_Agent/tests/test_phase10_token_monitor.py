import json
import sys
import tempfile
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]
if str(AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENT_ROOT))

from lamt1_agent_coding.engines.token_monitor import LamT1TokenMonitor, estimate_tokens
from lamt1_agent_coding.monitor import main as monitor_main


class TestPhase10TokenMonitor(unittest.TestCase):
    def test_record_exact_and_estimated_events_and_aggregate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_agent = Path(td)
            (tmp_agent / ".ai").mkdir(parents=True, exist_ok=True)
            (tmp_agent / ".ai" / "token-pricing.json").write_text(
                json.dumps({"tiers": {"pro": {"input": 1.25, "output": 10.0}, "flash": {"input": 0.15, "output": 0.6}}}),
                encoding="utf-8",
            )
            proj = tmp_agent / "proj"
            (proj / "docs").mkdir(parents=True, exist_ok=True)
            (proj / "docs" / "big.md").write_text("x" * 40000, encoding="utf-8")

            mon = LamT1TokenMonitor(tmp_agent, project_root=proj)
            e1 = mon.record_event(
                task_id="TASK-1",
                skill_id="gate1-qa-analyzer",
                mode="prompt-pack",
                model_tier="pro",
                skill_chars=4000,
                packet_chars=12000,
                measurement="estimated",
            )
            e2 = mon.record_event(
                task_id="TASK-1",
                skill_id="backend-generator",
                mode="api",
                model_tier="pro",
                chunk_id="be-chunk-1",
                packet_chars=16000,
                input_tokens=5000,
                output_tokens=1500,
                measurement="exact",
            )
            self.assertEqual(e1["input_tokens"], estimate_tokens(16000))
            self.assertEqual(e1["phase"], "phase-1a-gate1")
            self.assertGreater(e1["saving_pct"], 50.0)
            self.assertEqual(e2["total_tokens"], 6500)
            self.assertEqual(e2["measurement"], "exact")

            summary = mon.aggregate(task_id="TASK-1")
            self.assertEqual(summary["kpis"]["total_invocations"], 2)
            self.assertEqual(summary["kpis"]["exact_count"], 1)
            self.assertEqual(summary["kpis"]["estimated_count"], 1)
            self.assertEqual(len(summary["by_phase"]), 2)
            self.assertEqual(len(summary["by_skill"]), 2)

            table = mon.render_cli_table(summary)
            self.assertIn("gate1-qa-analyzer", table)
            self.assertIn("backend-generator", table)

            html = mon.render_dashboard_html(summary, live_api=False)
            self.assertIn("<!DOCTYPE html>", html)
            self.assertIn("LamT1 Token Monitor", html)
            self.assertNotIn("https://cdn.", html)

    def test_backfill_is_idempotent_and_cli_export_works(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_agent = Path(td)
            prompts = tmp_agent / ".ai" / "workspace" / "SCR-DEMO-1" / "prompts"
            packets = tmp_agent / ".ai" / "workspace" / "SCR-DEMO-1" / "context-packets"
            prompts.mkdir(parents=True, exist_ok=True)
            packets.mkdir(parents=True, exist_ok=True)
            (prompts / "backend-generator-be-chunk-1.prompt.md").write_text(
                "<!-- LamT1_Agent_Coding V2 Prompt Pack | skill=backend-generator | tier=pro -->\n" + ("a" * 4000),
                encoding="utf-8",
            )
            (packets / "backend-generator-be-chunk-1.md").write_text("b" * 2400, encoding="utf-8")

            mon = LamT1TokenMonitor(tmp_agent)
            r1 = mon.backfill_from_workspace()
            self.assertEqual(r1["added"], 1)
            self.assertEqual(r1["skipped"], 0)
            r2 = mon.backfill_from_workspace()
            self.assertEqual(r2["added"], 0)
            self.assertEqual(r2["skipped"], 1)

            out_html = tmp_agent / "report.html"
            rc = monitor_main(["--agent-root", str(tmp_agent), "export", "--out", str(out_html)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_html.is_file())
            self.assertIn("SCR-DEMO-1", out_html.read_text(encoding="utf-8"))

    def test_provider_and_model_pricing_lookup_and_simulation(self) -> None:
        mon = LamT1TokenMonitor(AGENT_ROOT)
        c_gemini = mon.estimate_cost_usd(1_000_000, 100_000, provider="google", model_name="gemini-2.5-pro")
        c_claude = mon.estimate_cost_usd(1_000_000, 100_000, provider="anthropic", model_name="claude-sonnet-4")
        c_openai = mon.estimate_cost_usd(1_000_000, 100_000, provider="openai", model_name="gpt-4.1")
        c_local = mon.estimate_cost_usd(1_000_000, 100_000, provider="local", model_name="ollama")
        c_fallback = mon.estimate_cost_usd(1_000_000, 0, model_tier="flash", provider="custom", model_name="unknown-x")

        self.assertAlmostEqual(c_gemini, 2.25, places=4)
        self.assertAlmostEqual(c_claude, 4.50, places=4)
        self.assertAlmostEqual(c_openai, 2.80, places=4)
        self.assertEqual(c_local, 0.0)
        self.assertAlmostEqual(c_fallback, 0.15, places=4)


if __name__ == "__main__":
    unittest.main()
