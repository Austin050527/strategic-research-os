"""Smart OpenAI-Compatible LLM Router (DeepSeek Native + Gemini/OpenAI/Ollama Compat, Auto Proxy Bypass & JSON Mode)."""

from __future__ import annotations

import json
import os
import re
import time
from datetime import date
from typing import Any

import httpx

DIRECT_CHINA_HOSTS = ("api.deepseek.com", "api.siliconflow.cn", "ark.cn-beijing.volces.com", "aliyuncs.com", "127.0.0.1", "localhost")


class LLMRouter:
    def __init__(self, *, disable_live: bool = False):
        self.disable_live = disable_live
        self.reload_from_env()
        self._call_date = date.today()
        self._call_count = 0
        self.last_latency_ms = 0
        self.last_model_used = ""
        self.last_error = ""

    def reload_from_env(self):
        self.api_base = (os.getenv("LLM_API_BASE") or "https://api.deepseek.com/v1").rstrip("/")
        self.api_key = (os.getenv("LLM_API_KEY") or "").strip()
        self.model_heavy = os.getenv("LLM_MODEL_HEAVY") or "deepseek-chat"
        self.model_light = os.getenv("LLM_MODEL_LIGHT") or self.model_heavy
        self.daily_limit = int(os.getenv("LLM_DAILY_CALL_LIMIT") or "300")

    @property
    def configured(self) -> bool:
        return (not self.disable_live) and bool(self.api_key)

    @property
    def today_calls(self) -> int:
        if date.today() != self._call_date:
            self._call_date = date.today()
            self._call_count = 0
        return self._call_count

    def _check_budget(self) -> bool:
        if date.today() != self._call_date:
            self._call_date = date.today()
            self._call_count = 0
        if self._call_count >= self.daily_limit:
            self.last_error = "已达到每日 LLM 调用预算上限"
            return False
        self._call_count += 1
        return True

    def _should_bypass_proxy(self) -> bool:
        return any(h in self.api_base.lower() for h in DIRECT_CHINA_HOSTS)

    def _post_chat(self, body: dict[str, Any], timeout_sec: float) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        # Prefer direct connection for China endpoints (avoids SOCKS proxy overhead), auto-fallback to system proxy
        trust_order = (False, True) if self._should_bypass_proxy() else (True, False)
        last_exc: Exception | None = None
        for trust_env in trust_order:
            try:
                with httpx.Client(timeout=timeout_sec, trust_env=trust_env) as client:
                    resp = client.post(f"{self.api_base}/chat/completions", headers=headers, json=body)
                    resp.raise_for_status()
                    return resp.json()
            except Exception as exc:
                last_exc = exc
        raise last_exc or RuntimeError("LLM request failed")

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        tier: str = "heavy",
        temperature: float = 0.2,
        timeout_sec: float = 45.0,
        max_tokens: int = 2400,
    ) -> dict[str, Any] | None:
        """Call DeepSeek / OpenAI-compatible /chat/completions with JSON mode and safe extraction."""
        if not self.configured or not self._check_budget():
            return None
        model = self.model_heavy if tier == "heavy" else self.model_light
        is_reasoner = "reasoner" in model.lower()
        body: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if not is_reasoner:
            body["temperature"] = temperature
            body["response_format"] = {"type": "json_object"}

        t0 = time.time()
        try:
            data = self._post_chat(body, timeout_sec)
            self.last_latency_ms = int((time.time() - t0) * 1000)
            self.last_model_used = model
            self.last_error = ""
            content = data["choices"][0]["message"]["content"]
            return self._extract_json(content)
        except Exception as exc:
            # Retry once without response_format in case provider rejects json_object
            if "response_format" in body:
                body.pop("response_format", None)
                try:
                    data = self._post_chat(body, timeout_sec)
                    self.last_latency_ms = int((time.time() - t0) * 1000)
                    self.last_model_used = model
                    self.last_error = ""
                    return self._extract_json(data["choices"][0]["message"]["content"])
                except Exception as exc2:
                    self.last_error = str(exc2)[:160]
                    return None
            self.last_error = str(exc)[:160]
            return None

    @staticmethod
    def _extract_json(raw: str) -> dict[str, Any] | None:
        raw = (raw or "").strip()
        m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", raw, re.DOTALL)
        if m:
            raw = m.group(1)
        try:
            obj = json.loads(raw)
            return obj if isinstance(obj, dict) else None
        except Exception:
            start = raw.find("{")
            end = raw.rfind("}")
            if start != -1 and end > start:
                try:
                    obj = json.loads(raw[start : end + 1])
                    return obj if isinstance(obj, dict) else None
                except Exception:
                    return None
            return None
