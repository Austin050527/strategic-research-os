"""Pure DeepSeek / Multi-LLM Agent Configuration Manager (Zero Isophany Dependency, Hot-Reload & Masked Secrets)."""

from __future__ import annotations

import os
import pathlib
import time
from typing import Any

import httpx

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
LOCAL_ENV = ROOT / ".env"

PROVIDER_PRESETS = [
    {
        "id": "deepseek",
        "name": "DeepSeek 官方 API（当前已接通 · 推荐）",
        "api_base": "https://api.deepseek.com/v1",
        "model_heavy": "deepseek-chat",
        "model_light": "deepseek-chat",
        "key_hint": "sk-...",
    },
    {
        "id": "deepseek_r1",
        "name": "DeepSeek R1 深度思考（重推理+轻过滤双模型）",
        "api_base": "https://api.deepseek.com/v1",
        "model_heavy": "deepseek-reasoner",
        "model_light": "deepseek-chat",
        "key_hint": "sk-...",
    },
    {
        "id": "gemini",
        "name": "Google Gemini（OpenAI 兼容端点）",
        "api_base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model_heavy": "gemini-2.5-pro",
        "model_light": "gemini-2.5-flash",
        "key_hint": "AIza...",
    },
    {
        "id": "openai",
        "name": "OpenAI 官方 / 兼容中转",
        "api_base": "https://api.openai.com/v1",
        "model_heavy": "gpt-4o",
        "model_light": "gpt-4o-mini",
        "key_hint": "sk-...",
    },
    {
        "id": "siliconflow",
        "name": "硅基流动 SiliconFlow（国内直连）",
        "api_base": "https://api.siliconflow.cn/v1",
        "model_heavy": "deepseek-ai/DeepSeek-V3",
        "model_light": "Qwen/Qwen2.5-7B-Instruct",
        "key_hint": "sk-...",
    },
    {
        "id": "ollama",
        "name": "本地 Ollama（完全离线私有模型）",
        "api_base": "http://127.0.0.1:11434/v1",
        "model_heavy": "qwen2.5:14b",
        "model_light": "qwen2.5:7b",
        "key_hint": "ollama",
    },
]


def _parse_env_file(path: pathlib.Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def mask_secret(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "****"
    return f"{s[:5]}****{s[-4:]}"


def bootstrap_local_env() -> dict[str, Any]:
    """Load local .env cleanly (100% DeepSeek / OpenAI-Compat native, no Isophany external dependency)."""
    local_vals = _parse_env_file(LOCAL_ENV)
    for k, v in local_vals.items():
        if v:
            os.environ[k] = v
    return {"loaded_keys": len(local_vals)}


def get_agent_config_status(llm) -> dict[str, Any]:
    """Return masked config and live status of all 6 Pure-LLM Agents — NEVER returns raw secrets."""
    llm_key = (os.getenv("LLM_API_KEY") or "").strip()
    feishu_url = (os.getenv("FEISHU_WEBHOOK_URL") or "").strip()
    provider_label = "DeepSeek" if "deepseek" in llm.api_base.lower() else ("Gemini" if "googleapis" in llm.api_base.lower() else "OpenAI 兼容模型")

    agents = [
        {
            "id": "hlg_extractor",
            "name": "HLG 增量抽取 Agent（8 类关系 + Rationale τ）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} 实时抽取（{llm.model_light}）" if llm.configured else "本地结构化抽取演练态",
            "source_note": "已完全替换为原生大模型抽取（不再依赖 Isophany API），每投入一篇新资料自动沉淀进 HLG 图谱",
        },
        {
            "id": "strategic_copilot",
            "name": "战略参谋问答 Agent（跨 9,290 边 + 红军挑刺模式）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} 深度综合（{llm.model_heavy}）" if llm.configured else "本地 HLG 检索引导演练态",
        },
        {
            "id": "perspective_expander",
            "name": "视角与理论盲区拓展 Agent（F-03 · 真实 21 域空白感知）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} 实时推理（{llm.model_heavy}）" if llm.configured else "本地领域框架库演练态",
        },
        {
            "id": "impact_analyzer",
            "name": "动态影响分析与静默降噪 Agent（F-05）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} 分层降噪（{llm.model_light}）" if llm.configured else "本地三阶规则漏斗演练态",
        },
        {
            "id": "latent_connection",
            "name": "跨领域潜在联系与诚实拒连 Agent（F-06 · 两阶段盲抽机制）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} 机制同构推理（{llm.model_heavy}）" if llm.configured else "本地 T2 机制原型 + 三门禁演练态",
        },
        {
            "id": "rebuttal_reanalysis",
            "name": "分歧复核与反拍马屁重分析 Agent（F-07）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} 双向 HLG 重算（{llm.model_heavy}）" if llm.configured else "本地反拍马屁重算演练态",
        },
        {
            "id": "subquestion_decomposer",
            "name": "递归子问题拆解与收口评估 Agent（v5.0 无限嵌套引擎）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} MECE 递归拆题（{llm.model_heavy}）" if llm.configured else "本地 MECE 拆题演练态",
        },
        {
            "id": "decision_advisor",
            "name": "决策推演与动态联动 Agent（v5.0 拍板红蓝军参谋）",
            "live": llm.configured,
            "mode_label": f"真 {provider_label} 决策推演与新题立项（{llm.model_heavy}）" if llm.configured else "本地决策推演演练态",
        },
    ]

    return {
        "llm": {
            "configured": llm.configured,
            "provider_label": provider_label,
            "api_base": llm.api_base,
            "api_key_masked": mask_secret(llm_key),
            "model_heavy": llm.model_heavy,
            "model_light": llm.model_light,
            "daily_limit": llm.daily_limit,
            "today_calls": llm.today_calls,
            "last_latency_ms": llm.last_latency_ms,
        },
        "alerts": {
            "feishu_configured": bool(feishu_url),
            "feishu_webhook_masked": mask_secret(feishu_url),
        },
        "agents": agents,
        "presets": PROVIDER_PRESETS,
    }


def save_agent_config(payload: dict[str, Any], llm) -> dict[str, Any]:
    """Safely persist non-masked values into local .env and hot-reload LLMRouter immediately."""
    existing = _parse_env_file(LOCAL_ENV)

    def _update_plain(env_key: str, val: str | None):
        if val is not None and str(val).strip() != "":
            existing[env_key] = str(val).strip()
            os.environ[env_key] = str(val).strip()

    def _update_secret(env_key: str, val: str | None):
        if val is None:
            return
        s = str(val).strip()
        if not s or "****" in s:
            return
        existing[env_key] = s
        os.environ[env_key] = s

    _update_plain("LLM_API_BASE", payload.get("llm_api_base"))
    _update_secret("LLM_API_KEY", payload.get("llm_api_key"))
    _update_plain("LLM_MODEL_HEAVY", payload.get("llm_model_heavy"))
    _update_plain("LLM_MODEL_LIGHT", payload.get("llm_model_light"))
    if payload.get("llm_daily_limit"):
        _update_plain("LLM_DAILY_CALL_LIMIT", str(payload.get("llm_daily_limit")))
    _update_secret("FEISHU_WEBHOOK_URL", payload.get("feishu_webhook_url"))

    lines = ["# Strategic Research OS v4.2 Local Secrets (DeepSeek / Multi-LLM Native, gitignored)"]
    for k, v in existing.items():
        lines.append(f"{k}={v}")
    LOCAL_ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")

    llm.reload_from_env()
    return get_agent_config_status(llm)


def test_agent_connection(target: str, llm) -> dict[str, Any]:
    """Run a live connectivity smoke test for LLM (auto proxy bypass for DeepSeek) or Feishu Webhook."""
    t0 = time.time()
    if target == "llm":
        if not llm.configured:
            return {"ok": False, "target": "llm", "message": "尚未填写 LLM_API_KEY，当前处于本地规则演练态。"}
        try:
            data = llm._post_chat(
                {
                    "model": llm.model_light,
                    "max_tokens": 16,
                    "temperature": 0,
                    "messages": [{"role": "user", "content": "回复OK"}],
                },
                timeout_sec=18.0,
            )
            reply = data["choices"][0]["message"]["content"].strip()
            ms = int((time.time() - t0) * 1000)
            llm.last_latency_ms = ms
            return {"ok": True, "target": "llm", "latency_ms": ms, "message": f"连通成功（{llm.model_light} · {ms} ms · 返回：{reply[:24]}）"}
        except Exception as exc:
            return {"ok": False, "target": "llm", "message": f"大模型连通失败：{exc}"}

    if target == "feishu":
        url = (os.getenv("FEISHU_WEBHOOK_URL") or "").strip()
        if not url:
            return {"ok": False, "target": "feishu", "message": "尚未配置飞书 Webhook 地址。"}
        try:
            with httpx.Client(timeout=10.0, trust_env=False) as client:
                r = client.post(url, json={"msg_type": "text", "content": {"text": "【Strategic Research OS v4.2】主动提醒通道测试成功。"}})
                r.raise_for_status()
            return {"ok": True, "target": "feishu", "message": "飞书测试提醒发送成功。"}
        except Exception as exc:
            return {"ok": False, "target": "feishu", "message": f"飞书推送失败：{exc}"}

    return {"ok": False, "target": target, "message": "未知测试目标"}
