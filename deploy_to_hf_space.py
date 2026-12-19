#!/usr/bin/env python3
"""Automated Hugging Face Spaces Deployer for SR-OS v4.2.

Supports:
  --mode static (default, 100% FREE forever on HF Spaces): exports zero-secret 9,290-edge full HLG SPA
                with Browser-Direct DeepSeek BYOK support, pushes index.html + README.md, and verifies HTTPS 200.
  --mode docker (for HF PRO accounts): uploads full Python FastAPI + SQLite Docker container + hidden HF Secrets.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys
import tempfile
import time

import httpx
from huggingface_hub import HfApi

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
LOCAL_ENV = ROOT / ".env"

IGNORE_PATTERNS = [
    ".env",
    ".env.*",
    "!.env.example",
    ".git/**",
    ".gitignore",
    ".pytest_cache/**",
    "**/__pycache__/**",
    "**/*.pyc",
    "**/*.pyo",
    "backend/db/sros_v4.db-wal",
    "backend/db/sros_v4.db-shm",
    "backend/uploads/**",
    "qa/**",
    "release/**",
    "tools/**",
    "*.bat",
    "*.zip",
    "deploy_to_hf_space.py",
]


def read_local_env() -> dict[str, str]:
    out: dict[str, str] = {}
    if LOCAL_ENV.exists():
        for raw in LOCAL_ENV.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def deploy_static(api: HfApi, username: str, space_name: str, private: bool) -> tuple[str, str]:
    repo_id = f"{username}/{space_name}"
    slug = username.lower().replace("_", "-") + "-" + space_name.lower().replace("_", "-")
    direct_url = f"https://{slug}.static.hf.space"
    space_url = f"https://huggingface.co/spaces/{repo_id}"

    from backend.db.repository import SrosRepository
    from backend.services.exporter import FRONTEND_DIR, build_offline_snapshot_data, export_offline_html

    repo = SrosRepository()
    html_path = export_offline_html(repo)
    snap = build_offline_snapshot_data(repo)
    import json as _json
    snap_json = _json.dumps(snap, ensure_ascii=False, separators=(",", ":"))
    assert "sk-48" not in snap_json and "LLM_API_KEY=" not in snap_json, "SECRET LEAK DETECTED!"

    css = (FRONTEND_DIR / "styles" / "sros-v4.css").read_text(encoding="utf-8")
    js_order = [
        FRONTEND_DIR / "js" / "utils" / "browser_doc_parser.js",
        FRONTEND_DIR / "js" / "api.js",
        FRONTEND_DIR / "js" / "store.js",
        FRONTEND_DIR / "js" / "drawers" / "graph_svg.js",
        FRONTEND_DIR / "js" / "drawers" / "evidence_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "inbox_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "intake_and_perspective_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "rebuttal_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "agent_config_drawer.js",
        FRONTEND_DIR / "js" / "drawers" / "decision_and_drill_drawer.js",
        FRONTEND_DIR / "js" / "views" / "overview.js",
        FRONTEND_DIR / "js" / "views" / "mindmap_view.js",
        FRONTEND_DIR / "js" / "views" / "track_workspace.js",
        FRONTEND_DIR / "js" / "views" / "hlg_stage2_view.js",
        FRONTEND_DIR / "js" / "app.js",
    ]
    bundled_js = "\n\n".join(p.read_text(encoding="utf-8") for p in js_order if p.exists())

    # Split index.html (<100KB) + app_bundle.js (<600KB) + snapshot.json so HF NEVER stores index.html as Xet/LFS 302 download!
    light_index_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Strategic Research OS · 战略研究智能体</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231c3d35'/%3E%3Ctext x='16' y='21' text-anchor='middle' fill='%23faf7f2' font-family='sans-serif' font-size='14' font-weight='700'%3ESR%3C/text%3E%3C/svg%3E" />
  <style>
{css}
  </style>
</head>
<body>
  <div id="app" class="sros-app">
    <div style="max-width:520px;margin:120px auto;padding:28px 32px;background:#fff;border:1px solid #e5dfd2;border-radius:14px;text-align:center;box-shadow:0 8px 28px rgba(24,32,30,.06);">
      <div style="font-size:18px;font-weight:700;color:#1c3d35;margin-bottom:8px;">Strategic Research OS · 战略研究智能体</div>
      <div id="boot-status" style="font-size:13.5px;color:#55615d;">正在加载 4 条战略议题与 18,321 条证据链，请稍候…</div>
    </div>
  </div>
  <div id="overlay-root"></div>
  <div id="toast-root" role="status" aria-live="polite"></div>
  <script>
    (async function () {{
      try {{
        const res = await fetch("./snapshot.json", {{ cache: "no-cache" }});
        if (!res.ok) throw new Error("数据加载失败 (HTTP " + res.status + ")");
        window.__SROS_V4_SNAPSHOT__ = await res.json();
        const s = document.createElement("script");
        s.src = "./app_bundle.js";
        document.body.appendChild(s);
      }} catch (err) {{
        const el = document.getElementById("boot-status");
        if (el) el.textContent = "加载失败：" + (err && err.message ? err.message : String(err));
      }}
    }})();
  </script>
</body>
</html>
"""
    print(f"[1/3] Built split web SPA: index.html={len(light_index_html)/1024:.1f} KB, app_bundle.js={len(bundled_js)/1024:.1f} KB, snapshot.json={len(snap_json)/1024/1024:.2f} MB")

    api.create_repo(repo_id=repo_id, repo_type="space", space_sdk="static", private=private, exist_ok=True)
    readme = (
        "---\n"
        "title: Strategic Research OS\n"
        "emoji: 🧭\n"
        "colorFrom: green\n"
        "colorTo: gray\n"
        "sdk: static\n"
        "app_file: index.html\n"
        "pinned: false\n"
        "---\n\n"
        "# Strategic Research OS（SR-OS v5.9）\n\n"
        "四大等深战略研究议题（AI 与价值创造 / Venture Studio / AI4M 材料科学 / 市场对 2026 的总结与 2027 的预测）× 18,321 条 HLG 证据边 × 交互式横向思维导图 × 无限嵌套与全链路拍板 × 内嵌 HLG Stage 2 交互图谱与实时建图工坊。\n"
    )
    print(f"[2/3] Uploading to Hugging Face Static Space: {repo_id} ...")
    with tempfile.TemporaryDirectory() as td:
        tdp = pathlib.Path(td)
        (tdp / "README.md").write_text(readme, encoding="utf-8")
        (tdp / "index.html").write_text(light_index_html, encoding="utf-8")
        (tdp / "app_bundle.js").write_text(bundled_js, encoding="utf-8")
        (tdp / "snapshot.json").write_text(snap_json, encoding="utf-8")
        api.upload_folder(
            folder_path=str(tdp),
            repo_id=repo_id,
            repo_type="space",
            commit_message="Deploy SR-OS v5.9.1 (Fix HTML download via split index.html + editorial readability polish)",
        )

    print(f"[3/3] Verifying live HTTPS endpoint: {direct_url} ...")
    for i in range(15):
        time.sleep(2)
        try:
            r = httpx.get(direct_url, timeout=15.0, follow_redirects=False)
            ct = r.headers.get("content-type", "")
            print(f"      Check[{i}]: HTTP {r.status_code} | content-type={ct} | bytes={len(r.content)}")
            if r.status_code == 200 and "text/html" in ct and b"snapshot.json" in r.content:
                print("      LIVE_STATIC_SPACE_VERIFIED_200_INLINE_HTML_OK")
                break
        except Exception as exc:
            print(f"      Check[{i}]: {exc}")

    return direct_url, space_url


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["static", "docker"], default="static")
    parser.add_argument("--token", default=os.getenv("HF_TOKEN", ""))
    parser.add_argument("--space-name", default="strategic-research-os")
    parser.add_argument("--passcode", default="sros2026")
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()

    token = (args.token or "").strip()
    if not token:
        print("ERROR: Missing HF_TOKEN.")
        sys.exit(2)

    api = HfApi(token=token)
    username = api.whoami()["name"]
    print(f"Authenticated as HF user: {username}")

    if args.mode == "static":
        direct_url, space_url = deploy_static(api, username, args.space_name, args.private)
    else:
        local_env = read_local_env()
        deepseek_key = (local_env.get("LLM_API_KEY") or os.getenv("LLM_API_KEY") or "").strip()
        repo_id = f"{username}/{args.space_name}"
        slug = username.lower().replace("_", "-") + "-" + args.space_name.lower().replace("_", "-")
        direct_url = f"https://{slug}.hf.space"
        space_url = f"https://huggingface.co/spaces/{repo_id}"
        api.create_repo(repo_id=repo_id, repo_type="space", space_sdk="docker", private=args.private, exist_ok=True)
        if deepseek_key:
            api.add_space_secret(repo_id=repo_id, key="LLM_API_KEY", value=deepseek_key)
        api.add_space_secret(repo_id=repo_id, key="SROS_ACCESS_CODE", value=args.passcode)
        api.add_space_variable(repo_id=repo_id, key="SROS_CLOUD_MODE", value="1")
        api.upload_folder(folder_path=str(ROOT), repo_id=repo_id, repo_type="space", ignore_patterns=IGNORE_PATTERNS)

    print("\n=== DEPLOYMENT COMPLETE ===")
    print(f"DIRECT_URL={direct_url}")
    print(f"SPACE_URL={space_url}")


if __name__ == "__main__":
    main()
