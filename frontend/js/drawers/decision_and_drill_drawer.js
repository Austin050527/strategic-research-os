/* v5.0 Executive Decision Drawer, Global Decision Ledger & Infinite-Nesting Sub-Question / Human-Stop Drawers */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  function defaultOptionsFor(targetType) {
    if (targetType === "conflict") {
      return [
        { key: "adopt_a", label: "采纳正方观点（A）" },
        { key: "adopt_b", label: "采纳反方观点（B）" },
        { key: "conditional", label: "设条件继续验证（暂不选边）" },
        { key: "defer", label: "暂缓推进 / 观察" },
      ];
    }
    if (targetType === "hypothesis_pair") {
      return [
        { key: "adopt_a", label: "按假设 A 作为主路径" },
        { key: "adopt_b", label: "按假设 B 作为主路径" },
        { key: "conditional", label: "双轨小步验证后再定" },
        { key: "reject", label: "双假设均不成立 · 重新设题" },
      ];
    }
    if (targetType === "proposal") {
      return [
        { key: "proceed", label: "批准推进执行" },
        { key: "conditional", label: "附带条件小步试点" },
        { key: "defer", label: "暂缓排队观察" },
        { key: "reject", label: "明确否决 / 停止投入" },
      ];
    }
    return [
      { key: "proceed", label: "确认结论并推进下一步" },
      { key: "conditional", label: "设量化触发条件继续观察" },
      { key: "defer", label: "暂缓资源投入" },
      { key: "reject", label: "否决当前方向 / 转向" },
    ];
  }

  SROS.renderDecisionDrawer = function (ov) {
    const opts = ov.options || defaultOptionsFor(ov.targetType);
    const cur = ov.existingDecision;
    const selectedKey = ov.selectedChoiceKey || cur?.choice_key || opts[0].key;
    const selectedObj = opts.find((o) => o.key === selectedKey) || opts[0];
    const sim = ov.simulation;
    const simLoading = ov.simLoading;

    return `
      <div class="c-block" style="background:var(--bg);margin-bottom:14px;">
        <div style="font-size:12px;color:var(--subtle);margin-bottom:4px;">待拍板决策事项</div>
        <strong style="font-size:15px;color:var(--ink);">${esc(ov.targetTitle || ov.targetId)}</strong>
        ${cur ? `<div style="margin-top:8px;font-size:12.5px;color:var(--pine);">当前已拍板：<strong>${esc(cur.choice_label)}</strong>（${esc(cur.decided_at || "")}）</div>` : ""}
      </div>

      <div style="margin-bottom:14px;">
        <button type="button" class="btn-secondary" data-run-decision-sim ${simLoading ? "disabled" : ""}>
          ${simLoading ? "DeepSeek 正在做红蓝军后果推演…" : "✦ 拍板前先让 AI 做红蓝军推演（收益 / 大坑 / 止损线）"}
        </button>
        ${sim ? `
          <div class="latent-box" style="margin-top:10px;">
            <div class="c-block-head">
              <strong style="color:var(--pine);">AI 决策推演参谋（${esc(sim.engine_mode || "deepseek")}）</strong>
              <span class="status-pill supported">建议倾向：${esc(sim.simulation?.recommended_option || "")}</span>
            </div>
            <p class="c-summary" style="margin-top:6px;"><strong>一句话理由：</strong>${esc(sim.simulation?.one_line_reason || "")}</p>
            <dl class="hyp-dl" style="margin-top:8px;">
              <div><dt>押对的核心收益</dt><dd>${esc(sim.simulation?.upside_if_right || "")}</dd></div>
              <div><dt style="color:var(--red);">红军警示（最易踩的坑）</dt><dd>${esc(sim.simulation?.trap_if_wrong || "")}</dd></div>
              <div><dt>建议同时写死的止损条件</dt><dd>${esc(sim.simulation?.kill_criteria || "")}</dd></div>
              <div><dt>拍板后的动态联动范围</dt><dd>${esc(sim.simulation?.cascade_hint || "")}</dd></div>
            </dl>
          </div>` : ""}
      </div>

      <form class="form-stack" data-submit-decision>
        <input type="hidden" name="track_id" value="${esc(ov.trackId)}" />
        <input type="hidden" name="target_type" value="${esc(ov.targetType)}" />
        <input type="hidden" name="target_id" value="${esc(ov.targetId)}" />
        <input type="hidden" name="target_title" value="${esc(ov.targetTitle || ov.targetId)}" />
        <input type="hidden" name="choice_key" value="${esc(selectedKey)}" />

        <div style="font-size:13px;font-weight:600;color:var(--ink);">1. 选择您的决策选项</div>
        <div class="choice-radio-grid">
          ${opts.map((o) => `
            <button type="button" class="choice-pill-btn ${o.key === selectedKey ? "active" : ""}" data-pick-decision-opt="${esc(o.key)}">
              ${o.key === selectedKey ? "● " : "○ "}${esc(o.label)}
            </button>`).join("")}
        </div>

        <label>2. 决策结论标签（可微调成您自己的拍板表述）
          <input name="choice_label" required value="${esc(ov.customLabel || cur?.choice_label || selectedObj.label)}" />
        </label>
        <label>3. 拍板理由 / 核心判断依据（留痕供团队与后续复盘）
          <textarea name="rationale" rows="3" placeholder="例如：优先押注 6–18 个月短验证切口与 AI 原生表征仪器，暂不重仓重资产通用实验室…">${esc(cur?.rationale || "")}</textarea>
        </label>
        <div class="diff-grid">
          <label>决策人
            <input name="owner" value="${esc(cur?.owner || "战略负责人")}" />
          </label>
          <label>复盘 / 转向触发条件（可选）
            <input name="review_trigger" value="${esc(cur?.review_trigger || sim?.simulation?.kill_criteria || "")}" placeholder="例如：若 6 个月内未签下首家标杆客户则重议" />
          </label>
        </div>

        <div class="btn-row" style="margin-top:6px;">
          <button type="submit" class="btn-pine">✓ 确认拍板并动态更新全链路</button>
          ${cur ? `<button type="button" class="btn-secondary" data-revert-decision="${esc(cur.decision_id)}">撤回此决策</button>` : ""}
          <button type="button" class="btn-secondary" data-close-overlay>取消</button>
        </div>
      </form>`;
  };

  SROS.renderDecisionLedgerDrawer = function (ov) {
    const items = ov.items || [];
    return `
      <p style="margin:0 0 14px;font-size:13px;color:var(--muted);">汇总全系统全部已拍板决策，任何决策均可随时追溯理由、查看下游联动影响或一键撤回重议。</p>
      ${items.length ? items.map((d) => `
        <article class="decision-card decided" style="margin:0 0 12px;">
          <div class="decision-card-head">
            <span class="decision-badge done">✓ ${esc(d.choice_label)}</span>
            <span style="font-size:11.5px;color:var(--subtle);">${esc(d.owner || "战略负责人")} · ${esc(d.decided_at || "")}</span>
          </div>
          <strong style="font-size:14px;color:var(--ink);">${esc(d.target_title)}</strong>
          ${d.rationale ? `<p class="c-summary" style="margin-top:6px;"><strong>拍板理由：</strong>${esc(d.rationale)}</p>` : ""}
          ${d.review_trigger ? `<p class="c-summary" style="margin-top:4px;color:var(--gold);"><strong>复盘触发条件：</strong>${esc(d.review_trigger)}</p>` : ""}
          ${d.cascade_summary ? `<p class="c-summary" style="margin-top:4px;color:var(--pine);"><strong>动态联动：</strong>${esc(d.cascade_summary)}</p>` : ""}
          <div class="btn-row" style="margin-top:10px;">
            <button type="button" class="btn-secondary" data-jump-decision="${esc(d.track_id)}|${esc(d.target_type)}|${esc(d.target_id)}">直达所在页面 ↗</button>
            <button type="button" class="btn-secondary" data-revert-decision="${esc(d.decision_id)}">撤回重议</button>
          </div>
        </article>`).join("") : `
        <div class="theory-card">
          <h4>当前尚未产生已拍板记录</h4>
          <p>在全局总览或任意研究问题、假设分歧、行动建议处点击「⚡ 拍板决策」，即可动态记录决策并自动联动下游子问题。</p>
        </div>`}`;
  };

  const DECOMP_LENSES = [
    { key: "auto", label: "🤖 AI 自动 MECE", desc: "按财务 × 落地 × 反证三维度正交拆" },
    { key: "causal", label: "🔗 因果假设树", desc: "拆结论成立必须同时满足的前置条件" },
    { key: "value_chain", label: "⚙️ 产业链 / 流程", desc: "按上游供给 → 中游放大 → 下游交付找卡点" },
    { key: "economics", label: "💰 财务与单位经济", desc: "拆定价上限、扣非毛利与现金流回本" },
    { key: "red_team", label: "🛡️ 红军证伪与止损", desc: "拆最致命死因、历史反例与退出红线" },
    { key: "dd_checklist", label: "🎯 尽调定量拷问", desc: "落到现场可问的 3 道题，拆完即收口" },
  ];

  SROS.renderSubTopicDrawer = function (ov) {
    const decomp = ov.decomposition;
    const loading = ov.decompLoading;
    const nextDepth = (ov.parentDepth || 1) + 1;
    const activeLens = ov.selectedLens || "auto";
    const activeLensObj = DECOMP_LENSES.find((x) => x.key === activeLens) || DECOMP_LENSES[0];
    const parentTopic = (SROS.state.trackData?.topics || []).find((t) => t.topic_id === ov.parentTopicId);
    const parentVerdict = parentTopic?.short_verdict || "";
    const manualChips = ["因果前置前提", "产业链瓶颈", "财务与毛利", "客户落地阻力", "红军反证边界", "尽调定量核验"];

    return `
      <div class="c-block" style="background:var(--bg);margin-bottom:14px;">
        <div style="font-size:12px;color:var(--subtle);margin-bottom:5px;">当前父级问题（第 L${ov.parentDepth || 1} 层 · ${esc(ov.parentCode || "")}） → 拆出第 L${nextDepth} 层子问题</div>
        <div class="mm-q-row" style="margin-bottom:5px;">
          <span class="qa-badge q">问</span>
          <strong style="font-size:14.5px;color:var(--ink);">${esc(ov.parentTitle || "")}</strong>
        </div>
        ${parentVerdict ? `
          <div class="mm-a-row">
            <span class="qa-badge a">结</span>
            <span style="font-size:12.5px;color:var(--pine);">${esc(parentVerdict)}</span>
          </div>` : ""}
      </div>

      <div class="c-block" style="margin-bottom:16px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
          <strong style="color:var(--pine);font-size:14px;">方式一 · 按 MECE 拆解逻辑让 AI 自动拆题（生成清晰的 问 + 结）</strong>
          <span style="font-size:11.5px;color:var(--subtle);">选完视角后一键拆出 3 题</span>
        </div>

        <div class="lens-grid">
          ${DECOMP_LENSES.map((l) => `
            <button type="button" class="lens-card ${l.key === activeLens ? "active" : ""}" data-pick-decomp-lens="${esc(l.key)}">
              <b>${esc(l.label)}</b>
              <span>${esc(l.desc)}</span>
            </button>`).join("")}
        </div>

        <div style="margin:10px 0;">
          <label style="font-size:12px;color:var(--muted);display:flex;flex-direction:column;gap:4px;">
            补充自定义拆解方向（可选，如「按中美市场差异拆」「按大客户 vs 中小客户拆」）
            <input type="text" id="sros-decomp-hint" value="${esc(ov.customHint || "")}" placeholder="留空则直接按「${esc(activeLensObj.label)}」拆解…" style="padding:8px 10px;border:1px solid var(--border);border-radius:8px;font-size:13px;" />
          </label>
        </div>

        <button type="button" class="btn-pine" data-run-ai-decompose="${esc(ov.parentTopicId)}" ${loading ? "disabled" : ""}>
          ${loading ? `DeepSeek 正在按「${esc(activeLensObj.label)}」拆出第 L${nextDepth} 层子问题…` : `✦ 按「${esc(activeLensObj.label)}」拆出第 L${nextDepth} 层子问题`}
        </button>

        ${decomp ? `
          <div style="margin-top:14px;">
            <div class="theory-card" style="margin-bottom:10px;border-left:3.5px solid ${decomp.recommend_stop ? "#8c621c" : "var(--pine)"};">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                <h4 style="margin:0;">${decomp.recommend_stop ? "AI 收口提示：当前颗粒度已较细，采纳后即可收口" : `AI 已生成 ${(decomp.candidates || []).length} 个第 L${decomp.next_depth} 层候选子问题`}（${esc(decomp.engine_mode || "")}）</h4>
                ${(decomp.candidates || []).length >= 2 ? `<button type="button" class="btn-pine" style="padding:5px 11px;font-size:12px;" data-adopt-all-subtopics>+ 全部采纳并看思维导图 🧠</button>` : ""}
              </div>
              ${decomp.decomposition_logic ? `<p style="margin:6px 0 3px;color:var(--pine);"><strong>🧭 本次拆解逻辑：</strong>${esc(decomp.decomposition_logic)}</p>` : ""}
              <p style="margin:3px 0 0;">${esc(decomp.stop_advice || "")}</p>
            </div>
            ${(decomp.candidates || []).map((c, idx) => `
              <article class="c-block" style="margin-bottom:10px;background:#fff;">
                <div class="c-block-head">
                  <span class="mm-logic-pill">↳ 拆解逻辑：${esc(c.split_dimension || `L${nextDepth} 拆解`)}</span>
                  <button type="button" class="btn-pine" style="padding:5px 12px;font-size:12px;" data-adopt-subtopic="${idx}">+ 采纳并进入 →</button>
                </div>
                <div class="mm-q-row" style="margin:8px 0 5px;">
                  <span class="qa-badge q">问</span>
                  <h4 class="c-headline" style="font-size:14.5px;margin:0;">${esc(c.title)}</h4>
                </div>
                <div class="mm-a-row" style="margin-bottom:5px;">
                  <span class="qa-badge a">结</span>
                  <p class="c-summary" style="margin:0;color:var(--pine);">${esc(c.short_verdict || c.headline || "")}</p>
                </div>
                ${c.counter_headline ? `<p class="c-summary" style="margin-top:4px;font-size:12px;color:var(--red);"><strong>反面风险：</strong>${esc(c.counter_headline)}</p>` : ""}
              </article>`).join("")}
          </div>` : ""}
      </div>

      <form class="form-stack c-block" data-submit-new-subtopic="${esc(ov.parentTopicId)}">
        <strong style="color:var(--pine);font-size:14px;">方式二 · 手动新增一个第 L${nextDepth} 层子问题（严格写清 问 + 结 + 拆解逻辑）</strong>
        <label>1. 核心问题（问 · 建议用明确问句，以「？」结尾）
          <input name="title" required placeholder="例如：该材料切入车企供应链的真实认证周期与单车价值量是多少？" />
        </label>
        <label>2. 一句话初步结论 / 假设（结 · 直接写判断，不要写名词短语）
          <input name="short_verdict" required placeholder="例如：预计需 18–24 个月车规认证，但可先靠售后替换件切入跑通现金流" />
        </label>
        <label>3. 拆解逻辑维度（为什么从父问题拆出这一支？）
          <input name="split_dimension" id="sros-manual-split-dim" value="L${nextDepth} · 前提与落地验证" />
          <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:5px;">
            ${manualChips.map((ch) => `<button type="button" class="act-chip" style="font-size:11px;padding:2px 8px;" data-fill-split-dim="L${nextDepth} · ${esc(ch)}">+ ${esc(ch)}</button>`).join("")}
          </div>
        </label>
        <label>4. 支撑论据或待查重点（可选）
          <textarea name="summary" rows="2" placeholder="写下当前已知事实或计划去核查的渠道…"></textarea>
        </label>
        <label>5. 主要反面风险（可选）
          <input name="counter_headline" placeholder="例如：若车企坚持全套车规认证豁免不了，资金链可能承压" />
        </label>
        <div class="btn-row">
          <button type="submit" class="btn-pine">创建并跳转至该子问题 →</button>
          <button type="button" class="btn-secondary" data-close-overlay>取消</button>
        </div>
      </form>`;
  };

  SROS.renderStopDrillDrawer = function (ov) {
    return `
      <form class="form-stack" data-submit-stop-drill="${esc(ov.topicId)}">
        <div class="theory-card">
          <h4>确认在第 L${ov.depth || 1} 层「人为停止继续下钻」？</h4>
          <p>标记停止后，当前问题 <strong>${esc(ov.code || "")} ${esc(ov.title || "")}</strong> 将作为可执行/可拍板终点收口，不再提示继续向下拆分子问题（后续随时可一键「重新开放下钻」）。</p>
        </div>
        <label>收口理由（记录为什么查到这里就够了）
          <textarea name="stop_reason" rows="3" required>已拆解至可直接拍板和落地验证的颗粒度，无需继续向下嵌套，转入决策执行与结果追踪。</textarea>
        </label>
        <div class="btn-row">
          <button type="submit" class="btn-pine">⏹ 确认在此停止下钻</button>
          <button type="button" class="btn-secondary" data-close-overlay>先不停止</button>
        </div>
      </form>`;
  };
})();
