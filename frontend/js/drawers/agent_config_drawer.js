/* F-10 Pure DeepSeek / Multi-LLM 6-Agent Wiring & Configuration Center (Hot-Reload .env + Masked Secrets + Telemetry) */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  SROS.renderAgentConfigDrawer = function (ov) {
    const offline = SROS.api.isOffline();
    const cfg = ov.config || { llm: {}, alerts: {}, agents: [], presets: [] };
    const testRes = ov.testResult;
    const llm = cfg.llm || {};
    const providerLabel = llm.provider_label || "DeepSeek";
    const cloudMode = Boolean(cfg.cloud_mode);
    const authRequired = Boolean(cfg.auth_required);
    const byok = Boolean(cfg.browser_byok || offline);

    return `
      ${byok ? `
        <div class="theory-card" style="margin-bottom:12px;border-left:3px solid var(--pine);">
          <h4>云端在线轻装版（全量 1,032 篇 / 17,833 边 HLG + 浏览器直连真 DeepSeek）</h4>
          <p>当前页面已内置全部 <strong>1,032 篇文献 / 17,833 条 HLG 图谱</strong>与三大战略议题；在下方粘贴您的 DeepSeek API Key 即可<strong>从浏览器直接实时调用真 DeepSeek 战略参谋</strong>（密钥仅存您自己的浏览器缓存，绝不上传或暴露给任何第三方）。</p>
        </div>` : ""}
      ${cloudMode ? `
        <div class="theory-card" style="margin-bottom:12px;border-left:3px solid var(--pine);">
          <h4>云端公网安全模式已启用${authRequired ? " · 访问口令门禁保护中" : ""}</h4>
          <p>为防止公网环境下密钥泄露或被误改，API 密钥由云端平台环境变量安全托管，当前网页仅开放连通性测试，禁止从浏览器改写服务器配置。</p>
          ${authRequired ? `<div class="btn-row" style="margin-top:8px;"><button type="button" class="btn-secondary" data-auth-logout>锁定并退出当前访问会话</button></div>` : ""}
        </div>` : ""}
      <div class="section-head">
        <h2>${(cfg.agents || []).length || 8} 大纯大模型智能体实时运行态（${esc(providerLabel)}）</h2>
        <span>零外部 Isophany 依赖 · 密钥仅存本机 .env / 浏览器本地 · 绝不写入离线快照</span>
      </div>
      <div class="c-block" style="padding:10px 14px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;background:var(--pine-soft);">
        <div style="font-size:12.5px;color:var(--pine);">
          <strong>引擎状态：</strong>${llm.configured ? `✓ 已接通 ${esc(providerLabel)}（重模型 <code>${esc(llm.model_heavy || "deepseek-chat")}</code> · 轻模型 <code>${esc(llm.model_light || "deepseek-chat")}</code>）` : "当前未配置密钥（本地规则演练态）"}
        </div>
        <div style="font-size:12px;color:var(--muted);">
          今日调用 <strong>${Number(llm.today_calls || 0)}</strong> / ${Number(llm.daily_limit || 300)} 次
          ${llm.last_latency_ms ? ` · 最近耗时 <strong>${Number(llm.last_latency_ms)} ms</strong>` : ""}
        </div>
      </div>

      <div style="display:grid;gap:8px;margin-bottom:16px;">
        ${(cfg.agents || []).map((ag) => `
          <div class="c-block" style="padding:10px 14px;margin:0;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:13px;color:var(--ink);"><i class="agent-dot ${ag.live ? "live" : "local"}" style="margin-right:6px;"></i>${esc(ag.name)}</strong>
              ${ag.source_note ? `<div style="font-size:11.5px;color:var(--subtle);margin-top:2px;">${esc(ag.source_note)}</div>` : ""}
            </div>
            <span class="status-pill ${ag.live ? "supported" : "contested"}">${esc(ag.mode_label)}</span>
          </div>`).join("")}
      </div>

      <div class="section-head">
        <h2>一键切换大模型服务商预设</h2>
        <span>DeepSeek / DeepSeek-R1 / Gemini / OpenAI / 硅基流动 / Ollama</span>
      </div>
      <div class="filter-row" style="margin-bottom:14px;">
        ${(cfg.presets || []).map((pr) => `<button type="button" class="filter-pill" data-apply-preset="${esc(pr.id)}">${esc(pr.name)}</button>`).join("")}
      </div>

      <form class="form-stack c-block" data-save-agent-config>
        <strong style="color:var(--pine);">一、主推理大模型配置（统一驱动全部 6 大智能体）</strong>
        <label>API Base URL（兼容全部 OpenAI Chat Completions 协议）
          <input name="llm_api_base" value="${esc(llm.api_base || "https://api.deepseek.com/v1")}" placeholder="https://api.deepseek.com/v1" />
        </label>
        <label>API Key（留空或保持掩码则不修改现有密钥）
          <input type="password" name="llm_api_key" value="" placeholder="${llm.api_key_masked ? "当前已生效：" + esc(llm.api_key_masked) + "（留空保持不变）" : "粘贴您的 sk-... 或 AIza... 密钥"}" />
        </label>
        <div class="diff-grid">
          <label>深度推理模型（战略参谋 / 潜在联系 / 质疑重算 / 视角拓展）
            <input name="llm_model_heavy" value="${esc(llm.model_heavy || "deepseek-chat")}" />
          </label>
          <label>轻量过滤模型（HLG 增量抽取 / 资讯初筛降噪）
            <input name="llm_model_light" value="${esc(llm.model_light || "deepseek-chat")}" />
          </label>
        </div>
        <label>每日调用预算上限（防止意外刷爆额度）
          <input type="number" name="llm_daily_limit" min="20" max="5000" value="${Number(llm.daily_limit || 300)}" />
        </label>

        <strong style="color:var(--pine);margin-top:8px;">二、重要变化主动提醒（可选 · 飞书机器人 Webhook）</strong>
        <label>飞书 Webhook URL（仅在命中高优反证时推送，无事不扰）
          <input type="password" name="feishu_webhook_url" value="" placeholder="${cfg.alerts?.feishu_webhook_masked ? "已配置：" + esc(cfg.alerts.feishu_webhook_masked) : "https://open.feishu.cn/open-apis/bot/v2/hook/..."}" />
        </label>

        <div class="btn-row" style="margin-top:6px;">
          ${cloudMode ? `<button type="button" class="btn-secondary" disabled title="云端模式下请到云平台环境变量中修改">已锁定（云端环境变量托管）</button>` : `<button type="submit" class="btn-pine">保存至本机 .env 并立即热重载</button>`}
          <button type="button" class="btn-secondary" data-test-agent="llm">测试大模型连通性</button>
          <button type="button" class="btn-secondary" data-test-agent="feishu">测试飞书推送</button>
        </div>
      </form>

      ${testRes ? `
        <div class="latent-box ${testRes.ok ? "" : "honest-reject"}" style="margin-top:12px;">
          <strong style="color:${testRes.ok ? "var(--pine)" : "var(--red)"};">${testRes.ok ? "✓ 连通测试通过" : "× 连通测试未通过"}（${esc(testRes.target)}）</strong>
          <p style="margin:6px 0 0;font-size:13px;">${esc(testRes.message)}</p>
        </div>` : ""}`;
  };
})();
