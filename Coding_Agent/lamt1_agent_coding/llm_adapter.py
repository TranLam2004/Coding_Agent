"""LLM Adapter supporting Mode A (IDE/CLI Prompt-Pack), Mode B (API + Multimodal), and Offline Mock.

- mode="prompt-pack" (Default Mode A): Writes a clean, self-contained prompt bundle
  combining SKILL.md + JIT context packet (+ wireframe attachment list) for IDE/CLI agents.
- mode="mock": Deterministic offline responses for CI/automated tests & POC verification.
- mode="api" (Mode B): Calls an OpenAI-compatible endpoint configured via env vars
  `LAMT1_LLM_API_URL` and `LAMT1_LLM_API_KEY` (never hardcoded), supporting multimodal
  wireframe images when present.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from lamt1_agent_coding.engines.token_monitor import estimate_tokens, infer_provider


def _encode_image_data_uri(image_path: Path) -> Optional[str]:
    if not image_path.is_file():
        return None
    mime, _ = mimetypes.guess_type(str(image_path))
    if not mime or not mime.startswith("image/"):
        return None
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


class LLMAdapter:
    def __init__(self, mode: str = "prompt-pack") -> None:
        if mode not in ("prompt-pack", "mock", "api"):
            raise ValueError(f"Unsupported LLM adapter mode: {mode}")
        self.mode = mode

    def invoke(
        self,
        skill_id: str,
        skill_md_path: Path,
        packet_path: Path,
        workspace_dir: Path,
        model_tier: str = "pro",
        extra_context: Optional[Dict] = None,
    ) -> Dict:
        skill_text = skill_md_path.read_text(encoding="utf-8") if skill_md_path.exists() else ""
        packet_text = packet_path.read_text(encoding="utf-8") if packet_path.exists() else ""
        extra = extra_context or {}
        wireframes: List[str] = list(extra.get("wireframes") or [])

        if self.mode == "prompt-pack":
            prompts_dir = workspace_dir / "prompts"
            prompts_dir.mkdir(parents=True, exist_ok=True)
            chunk_suffix = f"-{extra['chunk_id']}" if extra.get("chunk_id") else ""
            prompt_file = prompts_dir / f"{skill_id}{chunk_suffix}.prompt.md"
            wf_hdr = f" | wireframes={len(wireframes)}" if wireframes else ""
            bundle = (
                f"<!-- LamT1_Agent_Coding V2 Prompt Pack | skill={skill_id} | tier={model_tier}{wf_hdr} -->\n\n"
                f"# System / Skill Instructions\n\n{skill_text}\n\n"
                f"---\n\n# Scoped JIT Context Packet\n\n{packet_text}\n"
            )
            prompt_file.write_text(bundle, encoding="utf-8")
            est_in = estimate_tokens(len(skill_text) + len(packet_text))
            return {
                "mode": "prompt-pack",
                "skill_id": skill_id,
                "model_tier": model_tier,
                "model_name": f"tier:{model_tier}",
                "prompt_file": str(prompt_file),
                "skill_chars": len(skill_text),
                "packet_chars": len(packet_text),
                "wireframes_attached": len(wireframes),
                "usage": {
                    "prompt_tokens": est_in,
                    "completion_tokens": 0,
                    "total_tokens": est_in,
                    "measurement": "estimated",
                },
                "status": "PROMPT_READY",
            }

        if self.mode == "mock":
            est_in = estimate_tokens(len(skill_text) + len(packet_text))
            return {
                "mode": "mock",
                "skill_id": skill_id,
                "model_tier": model_tier,
                "model_name": f"mock:{model_tier}",
                "packet_path": str(packet_path),
                "skill_chars": len(skill_text),
                "packet_chars": len(packet_text),
                "chunk_id": extra.get("chunk_id"),
                "wireframes_attached": len(wireframes),
                "usage": {
                    "prompt_tokens": est_in,
                    "completion_tokens": 0,
                    "total_tokens": est_in,
                    "measurement": "estimated",
                },
                "status": "MOCK_COMPLETED",
                "summary": f"[MOCK] Executed {skill_id} (tier={model_tier}, chars={len(packet_text)})",
            }

        # Mode B: Headless HTTP API (supports multimodal wireframe attachments)
        api_url = os.environ.get("LAMT1_LLM_API_URL", "").strip()
        api_key = os.environ.get("LAMT1_LLM_API_KEY", "").strip()
        if not api_url or not api_key:
            raise RuntimeError(
                "Mode 'api' requires environment variables LAMT1_LLM_API_URL and LAMT1_LLM_API_KEY."
            )
        model_name = (
            os.environ.get("LAMT1_LLM_MODEL_PRO", "gemini-2.5-pro")
            if model_tier == "pro"
            else os.environ.get("LAMT1_LLM_MODEL_FLASH", "gemini-2.5-flash")
        )

        user_content: Any = packet_text
        image_parts: List[Dict[str, Any]] = []
        for wf in wireframes[:4]:
            uri = _encode_image_data_uri(Path(wf))
            if uri:
                image_parts.append({"type": "image_url", "image_url": {"url": uri}})
        if image_parts:
            user_content = [{"type": "text", "text": packet_text}, *image_parts]

        payload = json.dumps(
            {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": skill_text},
                    {"role": "user", "content": user_content},
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            api_url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        raw_usage = body.get("usage") if isinstance(body, dict) else None
        if isinstance(raw_usage, dict) and ("prompt_tokens" in raw_usage or "total_tokens" in raw_usage):
            p_tok = int(raw_usage.get("prompt_tokens", 0))
            c_tok = int(raw_usage.get("completion_tokens", 0))
            t_tok = int(raw_usage.get("total_tokens", p_tok + c_tok))
            usage_info = {
                "prompt_tokens": p_tok,
                "completion_tokens": c_tok,
                "total_tokens": t_tok,
                "measurement": "exact",
            }
        else:
            est_in = estimate_tokens(len(skill_text) + len(packet_text))
            usage_info = {
                "prompt_tokens": est_in,
                "completion_tokens": 0,
                "total_tokens": est_in,
                "measurement": "estimated",
            }
        return {
            "mode": "api",
            "skill_id": skill_id,
            "provider": infer_provider(model_name, api_url=api_url, explicit_provider=os.environ.get("LAMT1_LLM_PROVIDER", "")),
            "model_tier": model_tier,
            "model_name": model_name,
            "skill_chars": len(skill_text),
            "packet_chars": len(packet_text),
            "wireframes_attached": len(image_parts),
            "usage": usage_info,
            "status": "API_COMPLETED",
            "response": body,
        }
