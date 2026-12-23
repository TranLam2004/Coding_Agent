"""LamT1TokenMonitor — Local Token Usage, Savings & Skill Telemetry Engine (0 External Deps).

Tracks token consumption across Tasks, Phases, Skills, and Chunks in append-only JSONL ledgers:
- Per-task ledger:  <agent_root>/.ai/workspace/<TASK-ID>/token-usage.jsonl
- Global ledger:    <agent_root>/.ai/workspace/_telemetry/token-usage.jsonl

Supports exact API usage (Mode B) and deterministic estimated input tokens + naive-baseline savings
(Mode A / prompt-pack / mock), plus idempotent backfill from existing workspace artifacts and
rendering to CLI ASCII tables or a single-file offline/live HTML dashboard.
"""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKILL_PHASE_MAP: Dict[str, Tuple[str, str]] = {
    "gate1-qa-analyzer": ("phase-1a-gate1", "/qa"),
    "gate2-planner": ("phase-1b-gate2", "/plan"),
    "db-migration-generator": ("wave-1-db", "/gen-db"),
    "test-scenario-b1": ("wave-1-qa", "/gen-scenario"),
    "test-data-generator": ("wave-1-qa", "/gen-fixture"),
    "backend-generator": ("wave-2-be", "/gen-be"),
    "frontend-generator": ("wave-2-fe", "/gen-fe"),
    "two-stage-reviewer": ("wave-3-review", "/review"),
    "test-generator": ("wave-3-qa", "/gen-test"),
    "patch-fixer": ("fast-path-patch", "/patch"),
    "conflict-resolver": ("wave-3-merge", "conflict-resolver"),
}

PHASE_ORDER = [
    "phase-1a-gate1",
    "phase-1b-gate2",
    "wave-1-db",
    "wave-1-qa",
    "wave-2-be",
    "wave-2-fe",
    "wave-3-review",
    "wave-3-qa",
    "wave-3-merge",
    "fast-path-patch",
]

DEFAULT_PRICING: Dict[str, Dict[str, float]] = {
    "pro": {"input": 1.25, "output": 10.0},
    "flash": {"input": 0.15, "output": 0.6},
}

DEFAULT_PROVIDERS: Dict[str, Dict[str, Any]] = {
    "google": {
        "models": {
            "gemini-2.5-pro": {"input": 1.25, "output": 10.0, "tier": "pro"},
            "gemini-2.5-flash": {"input": 0.15, "output": 0.6, "tier": "flash"},
        }
    },
    "openai": {
        "models": {
            "gpt-4.1": {"input": 2.0, "output": 8.0, "tier": "pro"},
            "gpt-4o-mini": {"input": 0.15, "output": 0.6, "tier": "flash"},
        }
    },
    "anthropic": {
        "models": {
            "claude-sonnet-4": {"input": 3.0, "output": 15.0, "tier": "pro"},
        }
    },
    "local": {
        "models": {
            "ollama": {"input": 0.0, "output": 0.0, "tier": "flash"},
        }
    },
}

_PROMPT_HEADER_RE = re.compile(r"skill=([a-z0-9-]+)\s*\|\s*tier=([a-z0-9-]+)", re.I)


def infer_provider(model_name: str = "", api_url: str = "", explicit_provider: str = "") -> str:
    if explicit_provider and explicit_provider.strip():
        return explicit_provider.strip().lower()
    m = (model_name or "").strip().lower()
    u = (api_url or "").strip().lower()
    if m.startswith("gemini") or "generativelanguage.googleapis.com" in u or "vertex" in u:
        return "google"
    if m.startswith(("gpt-", "o1", "o3", "o4")) or "api.openai.com" in u:
        return "openai"
    if m.startswith("claude") or "api.anthropic.com" in u:
        return "anthropic"
    if m.startswith(("ollama", "llama", "qwen", "deepseek", "local")) or "localhost" in u or "127.0.0.1" in u:
        return "local"
    return "google"


def estimate_tokens(chars_or_text: Any) -> int:
    if isinstance(chars_or_text, int):
        chars = max(0, chars_or_text)
    else:
        chars = len(str(chars_or_text or ""))
    return math.ceil(chars / 4) if chars > 0 else 0


class LamT1TokenMonitor:
    def __init__(self, agent_root: Path, project_root: Optional[Path] = None) -> None:
        self.agent_root = Path(agent_root).resolve()
        self.workspace_root = self.agent_root / ".ai" / "workspace"
        self.telemetry_dir = self.workspace_root / "_telemetry"
        self.global_ledger = self.telemetry_dir / "token-usage.jsonl"
        self.pricing, self.providers, self.default_provider = self._load_pricing_catalog()
        self.project_root = self._resolve_project_root(project_root)
        self._baseline_cache: Optional[int] = None

    def _resolve_project_root(self, override: Optional[Path]) -> Optional[Path]:
        if override and Path(override).exists():
            return Path(override).resolve()
        reg_path = self.agent_root / ".ai" / "registry.json"
        if reg_path.exists():
            try:
                reg = json.loads(reg_path.read_text(encoding="utf-8"))
                rel = reg.get("project_root_rel")
                if rel:
                    cand = (self.agent_root / rel).resolve()
                    if cand.exists():
                        return cand
            except Exception:
                pass
        return None

    def _load_pricing_catalog(self) -> Tuple[Dict[str, Dict[str, float]], Dict[str, Dict[str, Any]], str]:
        tiers_merged = dict(DEFAULT_PRICING)
        providers_merged: Dict[str, Dict[str, Any]] = {
            p: {"models": dict(cfg.get("models", {}))} for p, cfg in DEFAULT_PROVIDERS.items()
        }
        default_provider = "google"
        cfg_path = self.agent_root / ".ai" / "token-pricing.json"
        if cfg_path.exists():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                if data.get("default_provider"):
                    default_provider = str(data["default_provider"]).strip().lower()
                tiers = data.get("tiers")
                if isinstance(tiers, dict):
                    for k, v in tiers.items():
                        if isinstance(v, dict):
                            tiers_merged[k] = {
                                "input": float(v.get("input", 1.25)),
                                "output": float(v.get("output", 10.0)),
                            }
                provs = data.get("providers")
                if isinstance(provs, dict):
                    for pname, pcfg in provs.items():
                        if not isinstance(pcfg, dict):
                            continue
                        models_in = pcfg.get("models") or {}
                        norm_models: Dict[str, Dict[str, Any]] = {}
                        for mname, mcfg in models_in.items():
                            if isinstance(mcfg, dict):
                                norm_models[mname] = {
                                    "input": float(mcfg.get("input", 1.25)),
                                    "output": float(mcfg.get("output", 10.0)),
                                    "tier": str(mcfg.get("tier", "pro")),
                                }
                        providers_merged[pname.lower()] = {"models": norm_models}
            except Exception:
                pass
        return tiers_merged, providers_merged, default_provider

    def resolve_rates(
        self,
        provider: str = "",
        model_name: str = "",
        model_tier: str = "pro",
    ) -> Tuple[Dict[str, float], str]:
        """3-level pricing lookup: (1) provider+model, (2) model across providers, (3) tier fallback."""
        prov = (provider or "").strip().lower()
        mod = (model_name or "").strip().lower()

        def _match_in_models(pname: str, models_map: Dict[str, Dict[str, Any]]) -> Optional[Tuple[Dict[str, float], str]]:
            if not mod:
                return None
            for k, v in models_map.items():
                if k.lower() == mod:
                    return ({"input": float(v["input"]), "output": float(v["output"])}, f"{pname}/{k}")
            for k, v in sorted(models_map.items(), key=lambda kv: len(kv[0]), reverse=True):
                if mod.startswith(k.lower()):
                    return ({"input": float(v["input"]), "output": float(v["output"])}, f"{pname}/{k}")
            return None

        if prov and prov in self.providers:
            hit = _match_in_models(prov, self.providers[prov].get("models", {}))
            if hit:
                return hit

        if mod:
            for pname, pcfg in self.providers.items():
                hit = _match_in_models(pname, pcfg.get("models", {}))
                if hit:
                    return hit

        tier_key = model_tier if model_tier in self.pricing else "pro"
        return self.pricing[tier_key], f"tier:{tier_key}"

    def compute_naive_baseline_tokens(self) -> int:
        if self._baseline_cache is not None:
            return self._baseline_cache
        if not self.project_root or not self.project_root.exists():
            self._baseline_cache = 0
            return 0
        total_chars = 0
        for folder in ("docs", "governance"):
            base = self.project_root / folder
            if base.exists():
                for p in base.rglob("*"):
                    if p.is_file() and p.suffix.lower() in (".md", ".json", ".sql", ".yaml", ".yml"):
                        try:
                            total_chars += len(p.read_text(encoding="utf-8", errors="ignore"))
                        except Exception:
                            pass
        self._baseline_cache = estimate_tokens(total_chars)
        return self._baseline_cache

    def estimate_cost_usd(
        self,
        input_tokens: int,
        output_tokens: int,
        model_tier: str = "pro",
        provider: str = "",
        model_name: str = "",
    ) -> float:
        rates, _ = self.resolve_rates(provider=provider, model_name=model_name, model_tier=model_tier)
        cost = (input_tokens / 1_000_000.0) * rates["input"] + (output_tokens / 1_000_000.0) * rates["output"]
        return round(cost, 6)

    def task_ledger(self, task_id: str) -> Path:
        return self.workspace_root / task_id / "token-usage.jsonl"

    def record_event(
        self,
        *,
        task_id: str,
        skill_id: str,
        mode: str = "prompt-pack",
        model_tier: str = "pro",
        provider: str = "",
        model_name: str = "",
        chunk_id: Optional[str] = None,
        skill_chars: int = 0,
        packet_chars: int = 0,
        input_tokens: Optional[int] = None,
        output_tokens: int = 0,
        measurement: str = "estimated",
        duration_ms: int = 0,
        status: str = "OK",
        source: str = "orchestrator",
        timestamp: Optional[str] = None,
        dedup_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        phase, command = SKILL_PHASE_MAP.get(skill_id, ("other", skill_id))
        in_tok = int(input_tokens) if input_tokens is not None else estimate_tokens(skill_chars + packet_chars)
        out_tok = max(0, int(output_tokens))
        total_tok = in_tok + out_tok

        naive_tok = self.compute_naive_baseline_tokens()
        # Compare JIT packet tokens against naive full-docs baseline when available
        packet_tok = estimate_tokens(packet_chars) if packet_chars > 0 else in_tok
        tokens_saved = max(0, naive_tok - packet_tok) if naive_tok > 0 else 0
        saving_pct = round((tokens_saved / naive_tok) * 100.0, 1) if naive_tok > 0 else 0.0

        resolved_provider = infer_provider(model_name, explicit_provider=provider) if (provider or model_name) else self.default_provider
        resolved_model = model_name or f"tier:{model_tier}"
        _, pricing_source = self.resolve_rates(provider=resolved_provider, model_name=model_name, model_tier=model_tier)

        event: Dict[str, Any] = {
            "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
            "task_id": task_id,
            "phase": phase,
            "skill_id": skill_id,
            "command": command,
            "chunk_id": chunk_id or "all",
            "mode": mode,
            "provider": resolved_provider,
            "model_tier": model_tier,
            "model_name": resolved_model,
            "pricing_source": pricing_source,
            "measurement": measurement,
            "skill_chars": int(skill_chars),
            "packet_chars": int(packet_chars),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "total_tokens": total_tok,
            "naive_baseline_tokens": naive_tok,
            "tokens_saved": tokens_saved,
            "saving_pct": saving_pct,
            "estimated_cost_usd": self.estimate_cost_usd(
                in_tok, out_tok, model_tier=model_tier, provider=resolved_provider, model_name=model_name
            ),
            "duration_ms": int(duration_ms),
            "status": status,
            "source": source,
        }
        if dedup_key:
            event["dedup_key"] = dedup_key

        line = json.dumps(event, ensure_ascii=False) + "\n"
        t_ledger = self.task_ledger(task_id)
        t_ledger.parent.mkdir(parents=True, exist_ok=True)
        with t_ledger.open("a", encoding="utf-8") as fh:
            fh.write(line)

        self.telemetry_dir.mkdir(parents=True, exist_ok=True)
        with self.global_ledger.open("a", encoding="utf-8") as fh:
            fh.write(line)

        return event

    def load_events(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        events: List[Dict[str, Any]] = []
        target = self.task_ledger(task_id) if task_id else self.global_ledger
        if target.exists():
            for raw in target.read_text(encoding="utf-8", errors="ignore").splitlines():
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    ev = json.loads(raw)
                    if isinstance(ev, dict):
                        events.append(ev)
                except Exception:
                    continue
        return events

    def backfill_from_workspace(self) -> Dict[str, Any]:
        """Idempotently scan existing .ai/workspace/<TASK-ID>/prompts & context-packets."""
        if not self.workspace_root.exists():
            return {"added": 0, "skipped": 0, "tasks_scanned": []}

        existing_keys = {
            ev.get("dedup_key") for ev in self.load_events() if ev.get("dedup_key")
        }
        added = 0
        skipped = 0
        tasks_scanned: List[str] = []

        for task_dir in sorted(self.workspace_root.iterdir()):
            if not task_dir.is_dir() or task_dir.name.startswith("_"):
                continue
            task_id = task_dir.name
            tasks_scanned.append(task_id)
            prompts_dir = task_dir / "prompts"
            packets_dir = task_dir / "context-packets"

            seen_stems: set[str] = set()
            if prompts_dir.exists():
                for pf in sorted(prompts_dir.glob("*.prompt.md")):
                    stem = pf.name[: -len(".prompt.md")]
                    seen_stems.add(stem)
                    dk = f"backfill:{task_id}:prompt:{pf.name}"
                    if dk in existing_keys:
                        skipped += 1
                        continue
                    text = pf.read_text(encoding="utf-8", errors="ignore")
                    m = _PROMPT_HEADER_RE.search(text[:300])
                    skill_id = m.group(1) if m else self._infer_skill_from_stem(stem)
                    tier = m.group(2) if m else "pro"
                    chunk_id = self._infer_chunk_from_stem(stem, skill_id)

                    pkt_file = packets_dir / f"{stem}.md"
                    pkt_chars = len(pkt_file.read_text(encoding="utf-8", errors="ignore")) if pkt_file.is_file() else 0
                    skill_chars = max(0, len(text) - pkt_chars) if pkt_chars else 0
                    if pkt_chars == 0:
                        pkt_chars = len(text)
                    ts = datetime.fromtimestamp(pf.stat().st_mtime, tz=timezone.utc).isoformat()
                    self.record_event(
                        task_id=task_id,
                        skill_id=skill_id,
                        mode="prompt-pack",
                        model_tier=tier,
                        chunk_id=chunk_id,
                        skill_chars=skill_chars,
                        packet_chars=pkt_chars,
                        measurement="estimated",
                        status="BACKFILLED",
                        source="workspace-sync",
                        timestamp=ts,
                        dedup_key=dk,
                    )
                    existing_keys.add(dk)
                    added += 1

            if packets_dir.exists():
                for cf in sorted(packets_dir.glob("*.md")):
                    stem = cf.stem
                    if stem in seen_stems:
                        continue
                    dk = f"backfill:{task_id}:packet:{cf.name}"
                    if dk in existing_keys:
                        skipped += 1
                        continue
                    text = cf.read_text(encoding="utf-8", errors="ignore")
                    skill_id = self._infer_skill_from_stem(stem)
                    chunk_id = self._infer_chunk_from_stem(stem, skill_id)
                    ts = datetime.fromtimestamp(cf.stat().st_mtime, tz=timezone.utc).isoformat()
                    self.record_event(
                        task_id=task_id,
                        skill_id=skill_id,
                        mode="context-compile",
                        model_tier="pro",
                        chunk_id=chunk_id,
                        skill_chars=0,
                        packet_chars=len(text),
                        measurement="estimated",
                        status="BACKFILLED",
                        source="workspace-sync",
                        timestamp=ts,
                        dedup_key=dk,
                    )
                    existing_keys.add(dk)
                    added += 1

        return {"added": added, "skipped": skipped, "tasks_scanned": tasks_scanned}

    @staticmethod
    def _infer_skill_from_stem(stem: str) -> str:
        for sid in sorted(SKILL_PHASE_MAP.keys(), key=len, reverse=True):
            if stem == sid or stem.startswith(f"{sid}-"):
                return sid
        return stem

    @staticmethod
    def _infer_chunk_from_stem(stem: str, skill_id: str) -> str:
        if stem.startswith(f"{skill_id}-"):
            return stem[len(skill_id) + 1 :]
        return "all"

    def aggregate(
        self,
        task_id: Optional[str] = None,
        override_provider: Optional[str] = None,
        override_model: Optional[str] = None,
    ) -> Dict[str, Any]:
        raw_events = self.load_events(task_id=task_id)
        events: List[Dict[str, Any]] = []
        for raw in raw_events:
            ev = dict(raw)
            ev.setdefault("provider", infer_provider(str(ev.get("model_name", "")), explicit_provider=str(ev.get("provider", ""))))
            if override_provider or override_model:
                sim_prov = override_provider or str(ev.get("provider", self.default_provider))
                sim_mod = override_model or ""
                ev["estimated_cost_usd"] = self.estimate_cost_usd(
                    int(ev.get("input_tokens", 0)),
                    int(ev.get("output_tokens", 0)),
                    model_tier=str(ev.get("model_tier", "pro")),
                    provider=sim_prov,
                    model_name=sim_mod,
                )
                _, src = self.resolve_rates(sim_prov, sim_mod, str(ev.get("model_tier", "pro")))
                ev["pricing_source"] = src
            events.append(ev)
        total_in = sum(int(e.get("input_tokens", 0)) for e in events)
        total_out = sum(int(e.get("output_tokens", 0)) for e in events)
        total_tok = sum(int(e.get("total_tokens", 0)) for e in events)
        total_saved = sum(int(e.get("tokens_saved", 0)) for e in events)
        total_cost = round(sum(float(e.get("estimated_cost_usd", 0.0)) for e in events), 6)
        saving_vals = [float(e.get("saving_pct", 0.0)) for e in events if int(e.get("naive_baseline_tokens", 0)) > 0]
        avg_saving_pct = round(sum(saving_vals) / len(saving_vals), 1) if saving_vals else 0.0

        by_task: Dict[str, Dict[str, Any]] = {}
        by_phase: Dict[str, Dict[str, Any]] = {}
        by_skill: Dict[str, Dict[str, Any]] = {}

        def _acc(bucket: Dict[str, Dict[str, Any]], key: str, ev: Dict[str, Any], extra: Optional[Dict[str, Any]] = None) -> None:
            row = bucket.setdefault(
                key,
                {
                    "key": key,
                    "calls": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "tokens_saved": 0,
                    "estimated_cost_usd": 0.0,
                    **(extra or {}),
                },
            )
            row["calls"] += 1
            row["input_tokens"] += int(ev.get("input_tokens", 0))
            row["output_tokens"] += int(ev.get("output_tokens", 0))
            row["total_tokens"] += int(ev.get("total_tokens", 0))
            row["tokens_saved"] += int(ev.get("tokens_saved", 0))
            row["estimated_cost_usd"] = round(row["estimated_cost_usd"] + float(ev.get("estimated_cost_usd", 0.0)), 6)

        for ev in events:
            _acc(by_task, str(ev.get("task_id", "unknown")), ev)
            _acc(by_phase, str(ev.get("phase", "other")), ev)
            _acc(
                by_skill,
                str(ev.get("skill_id", "unknown")),
                ev,
                extra={"phase": ev.get("phase", "other"), "command": ev.get("command", "")},
            )

        ordered_phases = sorted(
            by_phase.values(),
            key=lambda r: (PHASE_ORDER.index(r["key"]) if r["key"] in PHASE_ORDER else 999, r["key"]),
        )
        ordered_skills = sorted(by_skill.values(), key=lambda r: r["total_tokens"], reverse=True)
        ordered_tasks = sorted(by_task.values(), key=lambda r: r["key"])

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "filter_task": task_id,
            "pricing_override": (
                f"{override_provider or '*'}/{override_model or '*'}"
                if (override_provider or override_model)
                else None
            ),
            "pricing_catalog": {
                "tiers": self.pricing,
                "providers": self.providers,
            },
            "kpis": {
                "total_invocations": len(events),
                "unique_tasks": len(by_task),
                "input_tokens": total_in,
                "output_tokens": total_out,
                "total_tokens": total_tok,
                "tokens_saved": total_saved,
                "avg_saving_pct": avg_saving_pct,
                "estimated_cost_usd": total_cost,
                "exact_count": sum(1 for e in events if e.get("measurement") == "exact"),
                "estimated_count": sum(1 for e in events if e.get("measurement") != "exact"),
            },
            "by_task": ordered_tasks,
            "by_phase": ordered_phases,
            "by_skill": ordered_skills,
            "events": list(reversed(events)),
        }

    @staticmethod
    def render_cli_table(summary: Dict[str, Any]) -> str:
        k = summary["kpis"]
        lines = [
            f"=== LamT1 Token Monitor ({summary['filter_task'] or 'ALL TASKS'}) ===",
            f"Invocations: {k['total_invocations']} | Tasks: {k['unique_tasks']} | "
            f"Total Tokens: {k['total_tokens']:,} (In: {k['input_tokens']:,}, Out: {k['output_tokens']:,}) | "
            f"Saved: {k['tokens_saved']:,} (Avg {k['avg_saving_pct']}%) | Est. Cost: ${k['estimated_cost_usd']:.4f}",
            "",
            "-- By Phase --",
            f"{'Phase':<18} {'Calls':>5} {'Input':>10} {'Output':>9} {'Total':>10} {'Saved':>10} {'Cost($)':>9}",
            "-" * 77,
        ]
        for row in summary["by_phase"]:
            lines.append(
                f"{row['key']:<18} {row['calls']:>5} {row['input_tokens']:>10,} "
                f"{row['output_tokens']:>9,} {row['total_tokens']:>10,} "
                f"{row['tokens_saved']:>10,} {row['estimated_cost_usd']:>9.4f}"
            )
        lines.extend([
            "",
            "-- By Skill --",
            f"{'Skill':<26} {'Phase':<16} {'Calls':>5} {'Total':>10} {'Saved':>10} {'Cost($)':>9}",
            "-" * 82,
        ])
        for row in summary["by_skill"]:
            lines.append(
                f"{row['key']:<26} {row.get('phase', ''):<16} {row['calls']:>5} "
                f"{row['total_tokens']:>10,} {row['tokens_saved']:>10,} {row['estimated_cost_usd']:>9.4f}"
            )
        return "\n".join(lines)

    @staticmethod
    def render_dashboard_html(summary: Dict[str, Any], live_api: bool = False) -> str:
        initial_json = json.dumps(summary, ensure_ascii=False).replace("</", "<\\/")
        live_flag = "true" if live_api else "false"
        return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LamT1 Token Monitor Dashboard</title>
<style>
  :root {{
    --bg: #0b1120; --surface: #111827; --card: #1e293b; --border: #334155;
    --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8; --green: #34d399;
    --amber: #fbbf24; --purple: #a78bfa; --danger: #f87171;
  }}
  [data-theme="light"] {{
    --bg: #f8fafc; --surface: #ffffff; --card: #ffffff; --border: #e2e8f0;
    --text: #0f172a; --muted: #475569; --accent: #0284c7; --green: #059669;
    --amber: #d97706; --purple: #7c3aed; --danger: #dc2626;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); }}
  header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding: 16px 24px; background: var(--surface); border-bottom: 1px solid var(--border); }}
  h1 {{ margin: 0; font-size: 20px; display: flex; align-items: center; gap: 10px; }}
  .badge {{ font-size: 11px; padding: 3px 8px; border-radius: 999px; background: rgba(56,189,248,0.15); color: var(--accent); font-weight: 600; }}
  .badge.live {{ background: rgba(52,211,153,0.15); color: var(--green); }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  select, input, button {{ background: var(--card); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 7px 11px; font-size: 13px; }}
  button {{ cursor: pointer; font-weight: 500; }}
  button:hover {{ border-color: var(--accent); }}
  main {{ max-width: 1400px; margin: 0 auto; padding: 20px 24px 40px; display: grid; gap: 18px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }}
  .kpi-label {{ font-size: 12px; color: var(--muted); margin-bottom: 6px; }}
  .kpi-val {{ font-size: 24px; font-weight: 700; letter-spacing: -0.5px; }}
  .kpi-sub {{ font-size: 11px; color: var(--muted); margin-top: 4px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 18px; }}
  .panel {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; }}
  .panel h2 {{ margin: 0 0 12px; font-size: 15px; display: flex; justify-content: space-between; align-items: center; }}
  .bar-row {{ display: grid; grid-template-columns: 165px 1fr 95px; align-items: center; gap: 10px; margin-bottom: 10px; font-size: 13px; }}
  .bar-track {{ height: 14px; background: rgba(148,163,184,0.16); border-radius: 7px; overflow: hidden; display: flex; }}
  .bar-fill {{ height: 100%; background: var(--accent); }}
  .bar-saved {{ height: 100%; background: rgba(52,211,153,0.45); }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ color: var(--muted); font-weight: 600; font-size: 12px; }}
  .tag {{ display: inline-block; padding: 2px 7px; border-radius: 6px; font-size: 11px; font-weight: 600; background: rgba(167,139,250,0.16); color: var(--purple); }}
  .tag.exact {{ background: rgba(52,211,153,0.16); color: var(--green); }}
  .tag.est {{ background: rgba(251,191,36,0.16); color: var(--amber); }}
  .table-wrap {{ overflow-x: auto; }}
</style>
</head>
<body>
<header>
  <h1>
    LamT1 Token Monitor
    <span id="modeBadge" class="badge">OFFLINE SNAPSHOT</span>
  </h1>
  <div class="controls">
    <select id="taskFilter"><option value="">All Tasks</option></select>
    <select id="phaseFilter"><option value="">All Phases</option></select>
    <select id="skillFilter"><option value="">All Skills</option></select>
    <select id="pricingSim" title="Simulate cost under another Provider / Model"><option value="">Pricing: Recorded</option></select>
    <button id="exportCsvBtn">Export CSV</button>
    <button id="exportJsonBtn">Export JSON</button>
    <button id="themeBtn">Light / Dark</button>
  </div>
</header>
<main>
  <section class="kpis" id="kpiGrid"></section>
  <section class="grid-2">
    <div class="panel">
      <h2>Token Usage by Phase <span style="font-size:11px;color:var(--muted)">Blue: Used · Green: Saved</span></h2>
      <div id="phaseChart"></div>
    </div>
    <div class="panel">
      <h2>Token Usage by Skill <span style="font-size:11px;color:var(--muted)">Sorted by Total Tokens</span></h2>
      <div id="skillChart"></div>
    </div>
  </section>
  <section class="panel">
    <h2>Skill Invocation Timeline <span id="rowCount" style="font-size:12px;color:var(--muted)"></span></h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Timestamp (UTC)</th>
            <th>Task</th>
            <th>Phase</th>
            <th>Skill</th>
            <th>Chunk</th>
            <th>Provider / Model</th>
            <th>Mode / Type</th>
            <th class="num">Input</th>
            <th class="num">Output</th>
            <th class="num">Total</th>
            <th class="num">Saved %</th>
            <th class="num">Est. Cost</th>
          </tr>
        </thead>
        <tbody id="eventRows"></tbody>
      </table>
    </div>
  </section>
</main>
<script>
const LIVE_API = {live_flag};
let DATA = {initial_json};
const fmt = (n) => Number(n || 0).toLocaleString('en-US');

function esc(s) {{
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}

function populateSelect(el, values, placeholder) {{
  const cur = el.value;
  el.innerHTML = `<option value="">${{placeholder}}</option>` +
    values.map((v) => `<option value="${{esc(v)}}">${{esc(v)}}</option>`).join('');
  if (values.includes(cur)) el.value = cur;
}}

function getFilteredEvents() {{
  const t = document.getElementById('taskFilter').value;
  const p = document.getElementById('phaseFilter').value;
  const s = document.getElementById('skillFilter').value;
  return (DATA.events || []).filter((e) =>
    (!t || e.task_id === t) && (!p || e.phase === p) && (!s || e.skill_id === s)
  );
}}

function render() {{
  const allEvents = DATA.events || [];
  populateSelect(document.getElementById('taskFilter'), [...new Set(allEvents.map((e) => e.task_id))].sort(), 'All Tasks');
  populateSelect(document.getElementById('phaseFilter'), [...new Set(allEvents.map((e) => e.phase))], 'All Phases');
  populateSelect(document.getElementById('skillFilter'), [...new Set(allEvents.map((e) => e.skill_id))].sort(), 'All Skills');

  const pricingEl = document.getElementById('pricingSim');
  const catalog = (DATA.pricing_catalog && DATA.pricing_catalog.providers) || {{}};
  const modelChoices = [];
  for (const [prov, pcfg] of Object.entries(catalog)) {{
    for (const [mname, mcfg] of Object.entries((pcfg && pcfg.models) || {{}})) {{
      modelChoices.push(`${{prov}}/${{mname}} ($${{mcfg.input}}/$${{mcfg.output}})`);
    }}
  }}
  populateSelect(pricingEl, modelChoices, 'Pricing: Recorded');
  const simSelected = pricingEl.value;
  let simRate = null;
  if (simSelected) {{
    const pm = simSelected.split(' ')[0];
    const [sp, sm] = pm.split('/');
    simRate = catalog[sp] && catalog[sp].models && catalog[sp].models[sm] ? catalog[sp].models[sm] : null;
  }}

  const costOf = (e) => {{
    if (simRate) {{
      return ((e.input_tokens || 0) / 1e6) * simRate.input + ((e.output_tokens || 0) / 1e6) * simRate.output;
    }}
    return Number(e.estimated_cost_usd || 0);
  }};

  const evs = getFilteredEvents();
  const totalIn = evs.reduce((a, e) => a + (e.input_tokens || 0), 0);
  const totalOut = evs.reduce((a, e) => a + (e.output_tokens || 0), 0);
  const totalTok = evs.reduce((a, e) => a + (e.total_tokens || 0), 0);
  const totalSaved = evs.reduce((a, e) => a + (e.tokens_saved || 0), 0);
  const totalCost = evs.reduce((a, e) => a + costOf(e), 0);
  const savingEvs = evs.filter((e) => (e.naive_baseline_tokens || 0) > 0);
  const avgSaving = savingEvs.length ? (savingEvs.reduce((a, e) => a + (e.saving_pct || 0), 0) / savingEvs.length).toFixed(1) : '0.0';
  const exactCnt = evs.filter((e) => e.measurement === 'exact').length;

  document.getElementById('kpiGrid').innerHTML = `
    <div class="kpi"><div class="kpi-label">Total Tokens</div><div class="kpi-val">${{fmt(totalTok)}}</div><div class="kpi-sub">In: ${{fmt(totalIn)}} · Out: ${{fmt(totalOut)}}</div></div>
    <div class="kpi"><div class="kpi-label">Tokens Saved (JIT)</div><div class="kpi-val" style="color:var(--green)">${{fmt(totalSaved)}}</div><div class="kpi-sub">Avg Saving: ${{avgSaving}}% vs full docs</div></div>
    <div class="kpi"><div class="kpi-label">Skill Invocations</div><div class="kpi-val">${{fmt(evs.length)}}</div><div class="kpi-sub">Exact API: ${{exactCnt}} · Estimated: ${{evs.length - exactCnt}}</div></div>
    <div class="kpi"><div class="kpi-label">Estimated Cost</div><div class="kpi-val" style="color:var(--amber)">$${{totalCost.toFixed(4)}}</div><div class="kpi-sub">Configured in .ai/token-pricing.json</div></div>
  `;

  const groupBy = (field) => {{
    const m = new Map();
    for (const e of evs) {{
      const k = e[field] || 'other';
      const cur = m.get(k) || {{ key: k, total: 0, saved: 0, calls: 0 }};
      cur.total += e.total_tokens || 0;
      cur.saved += e.tokens_saved || 0;
      cur.calls += 1;
      m.set(k, cur);
    }}
    return [...m.values()];
  }};

  const renderBars = (elId, rows) => {{
    const maxVal = Math.max(1, ...rows.map((r) => r.total + r.saved));
    document.getElementById(elId).innerHTML = rows.length ? rows.map((r) => `
      <div class="bar-row">
        <div title="${{esc(r.key)}}">${{esc(r.key)}} <span style="color:var(--muted)">(${{r.calls}})</span></div>
        <div class="bar-track">
          <div class="bar-fill" style="width:${{((r.total / maxVal) * 100).toFixed(1)}}%"></div>
          <div class="bar-saved" style="width:${{((r.saved / maxVal) * 100).toFixed(1)}}%"></div>
        </div>
        <div class="num">${{fmt(r.total)}}</div>
      </div>
    `).join('') : '<div style="color:var(--muted);font-size:13px">No telemetry records yet.</div>';
  }};

  renderBars('phaseChart', groupBy('phase'));
  renderBars('skillChart', groupBy('skill_id').sort((a, b) => b.total - a.total));

  document.getElementById('rowCount').textContent = `${{evs.length}} records`;
  document.getElementById('eventRows').innerHTML = evs.map((e) => `
    <tr>
      <td>${{esc((e.timestamp || '').replace('T', ' ').slice(0, 19))}}</td>
      <td><strong>${{esc(e.task_id)}}</strong></td>
      <td><span class="tag">${{esc(e.phase)}}</span></td>
      <td>${{esc(e.skill_id)}}</td>
      <td>${{esc(e.chunk_id)}}</td>
      <td>${{esc(e.provider || 'google')}} / <strong>${{esc(e.model_name || '')}}</strong></td>
      <td>${{esc(e.mode)}} <span class="tag ${{e.measurement === 'exact' ? 'exact' : 'est'}}">${{esc(e.measurement)}}</span></td>
      <td class="num">${{fmt(e.input_tokens)}}</td>
      <td class="num">${{fmt(e.output_tokens)}}</td>
      <td class="num"><strong>${{fmt(e.total_tokens)}}</strong></td>
      <td class="num" style="color:var(--green)">${{e.saving_pct ?? 0}}%</td>
      <td class="num">$${{costOf(e).toFixed(4)}}</td>
    </tr>
  `).join('');
}}

function download(filename, content, mime) {{
  const blob = new Blob([content], {{ type: mime }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
}}

document.getElementById('taskFilter').addEventListener('change', render);
document.getElementById('phaseFilter').addEventListener('change', render);
document.getElementById('skillFilter').addEventListener('change', render);
document.getElementById('pricingSim').addEventListener('change', render);
document.getElementById('themeBtn').addEventListener('click', () => {{
  document.documentElement.dataset.theme = document.documentElement.dataset.theme === 'light' ? '' : 'light';
}});
document.getElementById('exportJsonBtn').addEventListener('click', () => {{
  download('lamt1-token-usage.json', JSON.stringify(getFilteredEvents(), null, 2), 'application/json');
}});
document.getElementById('exportCsvBtn').addEventListener('click', () => {{
  const cols = ['timestamp','task_id','phase','skill_id','chunk_id','mode','measurement','input_tokens','output_tokens','total_tokens','tokens_saved','saving_pct','estimated_cost_usd'];
  const rows = [cols.join(','), ...getFilteredEvents().map((e) => cols.map((c) => JSON.stringify(e[c] ?? '')).join(','))];
  download('lamt1-token-usage.csv', rows.join('\\n'), 'text/csv');
}});

if (LIVE_API) {{
  const badge = document.getElementById('modeBadge');
  badge.textContent = 'LIVE AUTO-REFRESH (3s)';
  badge.classList.add('live');
  setInterval(async () => {{
    try {{
      const res = await fetch('/api/metrics');
      if (res.ok) {{ DATA = await res.json(); render(); }}
    }} catch (_) {{}}
  }}, 3000);
}}
render();
</script>
</body>
</html>"""
