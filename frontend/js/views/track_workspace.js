/* Single-Track Focus Workspace v5.0 — Infinite Nesting Sub-Pages, Plain-Language Pro/Con Flow, Dynamic Decisions & AI4M 12.08 */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  function renderRailTopicButton(ch, isAct, isNested, compact) {
    const dec = ch.active_decision;
    return `
      <button type="button" class="tree-child-btn rail-qa-btn ${compact ? "is-compact" : ""} ${isAct ? "active" : ""}" data-select-topic="${esc(ch.topic_id)}" title="${esc(ch.short_verdict || ch.title)}" style="${isNested ? "font-size:12px;" : ""}">
        <div class="rail-qa-top">
          <span class="rail-code">${esc(ch.code)}</span>
          <span class="rail-q-txt">${esc(ch.title)}</span>
          <span class="rail-icons">
            ${dec ? `<span title="已拍板" style="color:${isAct ? "#a7f3d0" : "var(--pine)"};font-weight:700;">✓</span>` : ""}
            ${ch.drill_stopped ? `<span title="已人为停止下钻" style="color:${isAct ? "#fde68a" : "#8c6a2b"};">⏹</span>` : ""}
          </span>
        </div>
        ${!compact && ch.short_verdict ? `<div class="rail-a-txt">结：${esc(ch.short_verdict)}</div>` : ""}
      </button>`;
  }

  function renderNestedRailNodes(allTopics, parentId, activeTopicId, compact) {
    const kids = allTopics.filter((t) => t.parent_topic_id === parentId);
    if (!kids.length) return "";
    return `
      <div class="tree-nested-group">
        ${kids.map((ch) => `
          ${renderRailTopicButton(ch, ch.topic_id === activeTopicId, true, compact)}
          ${renderNestedRailNodes(allTopics, ch.topic_id, activeTopicId, compact)}`).join("")}
      </div>`;
  }

  SROS.renderTrackWorkspace = function renderTrackWorkspace() {
    const td = SROS.state.trackData;
    if (!td) return `<div class="page-shell"><p style="color:var(--muted);">正在加载议题研究台…</p></div>`;
    const tr = td.track;
    const stages = td.stages || [];
    const topics = td.topics || [];
    const relMap = td.relations_map || {};
    const isEdit = SROS.state.mode === "edit" && !SROS.api.isOffline();
    const offline = SROS.api.isOffline();

    const activeStage = stages.find((s) => s.stage_id === SROS.state.stageId) || stages[0];
    const stageL1Topics = topics.filter((t) => t.stage_id === activeStage?.stage_id && !t.parent_topic_id);
    const activeTopic = topics.find((t) => t.topic_id === SROS.state.topicId) || stageL1Topics[0] || topics[0];
    const hitXlinks = (td.cross_links || []).filter(
      (xl) => xl.from_topic === activeTopic?.topic_id || xl.to_topic === activeTopic?.topic_id
    );
    const hasCompanies = (td.players || []).length > 0;
    const traces = td.research_traces || [];
    const showTraceTab = traces.length > 0 || String(tr.track_id).startsWith("custom-");
    const trackConflicts = td.conflicts || [];
    const subtab = SROS.state.subtab;
    const trackDec = tr.active_decision;
    const decCount = (td.decisions || []).length;

    return `
      <main class="page-shell">
        <section class="decision-strip" style="${trackDec ? "border-color:#2b6f57;background:#f2faf6;" : ""}">
          <div class="decision-row">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;flex:1;">
              ${trackDec
                ? `<span class="decision-badge done">✓ 本议题已拍板：${esc(trackDec.choice_label)}</span>`
                : `<span class="decision-badge">待拍板</span>`}
              <span class="decision-text">${esc(tr.decision_line)}</span>
            </div>
            <div class="decision-controls">
              <button type="button" class="btn-decide ${trackDec ? "done" : ""}"
                data-open-decision="${esc(tr.track_id)}|track|${esc(tr.track_id)}|${esc(tr.name + ' · ' + tr.decision_line)}">
                ⚡ ${trackDec ? "修改议题拍板" : "拍板决策"}
              </button>
              <button type="button" class="act-chip" data-open-decision-ledger>决策台账 (${decCount})</button>
              <button type="button" class="act-chip" data-toggle-stop>${SROS.state.showStopCondition ? "收起止损条件 ▴" : "止损条件 ▾"}</button>
              <button type="button" class="tb-btn" data-open-perspectives="${esc(tr.track_id)}">拓展视角</button>
              <button type="button" class="act-chip" style="color:var(--pine);border-color:#b8cfc5;background:#f2f8f5;font-weight:600;" data-switch-subtab="trace">🧬 论证过程与继续深化</button>
            </div>
          </div>
          ${trackDec && trackDec.rationale ? `<div style="margin-top:6px;font-size:12px;color:var(--pine);"><strong>拍板理由：</strong>${esc(trackDec.rationale)}${trackDec.review_trigger ? ` ｜ <strong>复盘条件：</strong>${esc(trackDec.review_trigger)}` : ""}</div>` : ""}
          ${SROS.state.showStopCondition ? `
            <div class="stop-box">
              <div><strong>${esc(tr.stop_condition)}</strong></div>
              <div>${esc(tr.review_trigger)}</div>
            </div>` : ""}
        </section>

        <div class="ws-layout ${subtab === "treemap" && !SROS.state.mmShowRail ? "mindmap-full" : ""}">
          <aside class="ws-rail" aria-label="本议题阶段与无限嵌套子问题目录">
            <button type="button" class="rail-back" data-go-overview>← 返回全局总览</button>
            <div class="rail-track-title">${esc(tr.name)}</div>
            <button type="button" class="rail-mm-jump ${subtab === "treemap" ? "active" : ""}" data-switch-subtab="treemap">
              🧠 ${subtab === "treemap" ? "正在查看思维导图" : `打开思维导图视图（${topics.length}题）`}
            </button>
            ${stages.map((st) => {
              const expanded = st.stage_id === activeStage?.stage_id;
              const l1Children = topics.filter((t) => t.stage_id === st.stage_id && !t.parent_topic_id);
              const totalInStage = topics.filter((t) => t.stage_id === st.stage_id).length;
              return `
                <div class="tree-stage">
                  <button type="button" class="tree-stage-btn ${expanded ? "active" : ""}" data-select-stage="${esc(st.stage_id)}">
                    <span>${esc(st.code)} ${esc(st.label)}</span>
                    <span class="tree-stage-meta">${totalInStage}题 ${expanded ? "▾" : "▸"}</span>
                  </button>
                  ${expanded ? `
                    <div class="tree-children">
                      ${l1Children.map((ch) => `
                        ${renderRailTopicButton(ch, ch.topic_id === activeTopic?.topic_id, false, tr.track_id === "outlook")}
                        ${renderNestedRailNodes(topics, ch.topic_id, activeTopic?.topic_id, tr.track_id === "outlook")}`).join("")}
                    </div>` : ""}
                </div>`;
            }).join("")}
            <button type="button" class="btn-secondary" style="width:100%;margin-top:10px;font-size:12px;" data-open-new-topic="${esc(tr.track_id)}">+ 在本阶段新增一级子题</button>
          </aside>

          <section class="main-card">
            ${activeTopic ? renderBreadcrumbBar(tr, activeStage, activeTopic) : ""}

            <div class="subtabs">
              <button type="button" class="subtab-btn ${subtab === "conclusions" ? "active" : ""}" data-switch-subtab="conclusions">📄 问题精读与拍板</button>
              <button type="button" class="subtab-btn ${subtab === "treemap" ? "active" : ""}" data-switch-subtab="treemap">🧠 思维导图（${topics.length}题）</button>
              <button type="button" class="subtab-btn ${subtab === "hypotheses" ? "active" : ""}" data-switch-subtab="hypotheses">⚖️ 正反假设与分歧（${trackConflicts.length}）</button>
              <button type="button" class="subtab-btn ${subtab === "graph" ? "active" : ""}" data-switch-subtab="graph">🔗 证据逻辑图与提案</button>
              ${showTraceTab || subtab === "trace" ? `<button type="button" class="subtab-btn ${subtab === "trace" ? "active" : ""}" data-switch-subtab="trace">🧬 论证过程与 HLG 溯源${traces.length ? `（${traces.length}轮）` : ""}</button>` : ""}
              ${hasCompanies ? `<button type="button" class="subtab-btn ${subtab === "companies" ? "active" : ""}" data-switch-subtab="companies">🏢 ${tr.track_id === "studio" ? "标杆 Studio 与形成案例" : tr.track_id === "outlook" ? "机构样本库与预测打分" : "标的公司解剖"}（${td.players.length}）</button>` : ""}
            </div>

            ${subtab === "treemap" ? (
              SROS.renderMindMapTab ? SROS.renderMindMapTab(tr, stages, topics, activeTopic?.topic_id) : ""
            ) : subtab === "trace" ? (
              renderResearchTraceTab(td, tr, traces, relMap)
            ) : (activeTopic ? `
              ${activeTopic?.upstream_decision ? `
                <div class="cascade-banner">
                  <span>⚡ <strong>上游决策联动提醒</strong>：上级已拍板「<strong>${esc(activeTopic.upstream_decision.choice_label)}</strong>」${activeTopic.upstream_decision.rationale ? `（${esc(activeTopic.upstream_decision.rationale.slice(0, 56))}）` : ""}，请对照此口径审阅当前子问题。</span>
                  <button type="button" class="act-chip" data-open-decision-ledger>查看台账</button>
                </div>` : ""}

              <div class="canvas-head qa-hero-card">
                <div style="flex:1;">
                  <div class="canvas-crumb">
                    <span class="depth-pill ${activeTopic.drill_stopped ? "stopped" : ""}">第 L${activeTopic.depth || 1} 层 · ${esc(activeTopic.code)}${activeTopic.drill_stopped ? " · 已收口" : ""}</span>
                    <span class="mm-logic-pill">🧭 拆解逻辑：${esc(activeTopic.split_dimension || "研究子问题")}</span>
                    <span class="status-pill ${esc(activeTopic.status)}">${esc(SROS.statusLabel(activeTopic.status))}</span>
                    ${hitXlinks.length ? `<button type="button" class="ev-chip" data-open-xval="${esc(hitXlinks[0].link_id)}">跨议题验证 (${hitXlinks.length}) ↗</button>` : ""}
                    <div style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap;">
                      ${!activeTopic.drill_stopped ? `<button type="button" class="act-chip" style="color:var(--pine);border-color:#b8cfc5;background:#f2f8f5;font-weight:600;" data-open-subtopic="${esc(activeTopic.topic_id)}|${esc(activeTopic.code)}|${esc(activeTopic.title)}|${activeTopic.depth || 1}">+ 向下拆解子题</button>` : ""}
                      <button type="button" class="act-chip" data-switch-subtab="treemap">🧠 看思维导图</button>
                      ${(String(activeTopic.topic_id).includes("-c") || String(activeTopic.topic_id).includes("-t") || String(tr.track_id).startsWith("custom-")) ? `<button type="button" class="act-chip" style="color:var(--red);" data-delete-custom-topic="${esc(activeTopic.topic_id)}">删除</button>` : ""}
                    </div>
                  </div>

                  <div class="qa-hero-q">
                    <span class="qa-badge q lg">核心问题</span>
                    <h1 class="canvas-title">${esc(activeTopic.title)}</h1>
                  </div>

                  <div class="qa-hero-a">
                    <span class="qa-badge a lg">核心结论</span>
                    <p class="canvas-sub">${esc(activeTopic.short_verdict)}</p>
                  </div>

                  ${activeStage && activeStage.split_rationale ? `
                    <details class="stage-fold compact">
                      <summary>▸ 查看本阶段「${esc(activeStage.code)} ${esc(activeStage.label)}」的整体拆解逻辑</summary>
                      <p style="margin:6px 0 0;line-height:1.6;"><strong>阶段追问：</strong>${esc(activeStage.question)}<br/><strong>拆解逻辑：</strong>${esc(activeStage.split_rationale)}</p>
                    </details>` : ""}
                </div>
              </div>

              ${subtab === "conclusions" ? renderConclusionsTab(activeTopic, topics, relMap, tr.track_id, isEdit, offline) : ""}
              ${subtab === "hypotheses" ? renderHypothesesAndConflictsTab(activeTopic, trackConflicts, relMap, tr.track_id, isEdit, offline) : ""}
              ${subtab === "graph" ? renderTopicGraphTab(activeTopic, relMap, td.scenarios_and_proposals || [], tr.track_id) : ""}
              ${subtab === "companies" ? renderCompaniesTab(td.players || [], td.scenarios_and_proposals || [], tr.track_id) : ""}

              ${hitXlinks.length ? `
                <div class="inline-xval-bar">
                  <span style="font-size:12.5px;color:var(--muted);">本子问题已与其它议题建立 <strong>${hitXlinks.length} 条</strong>交叉验证：${esc(hitXlinks[0].title)}</span>
                  <button type="button" class="ev-chip" data-open-xval="${esc(hitXlinks[0].link_id)}">展开双栏对比 ↗</button>
                </div>` : ""}
            ` : `<p style="color:var(--subtle);">请选择左侧子问题查看研究判断。</p>`)}
          </section>
        </div>
      </main>`;
  };

  function renderBreadcrumbBar(tr, stage, topic) {
    const ancs = topic.ancestor_path || [];
    return `
      <nav class="nested-crumb-bar" aria-label="嵌套子页面导航路径">
        <button type="button" class="crumb-link" data-go-overview>全局总览</button>
        <span class="crumb-sep">›</span>
        <button type="button" class="crumb-link" data-enter-track="${esc(tr.track_id)}">${esc(tr.name)}</button>
        ${stage ? `<span class="crumb-sep">›</span><button type="button" class="crumb-link" data-select-stage="${esc(stage.stage_id)}">${esc(stage.code)} ${esc(stage.label)}</button>` : ""}
        ${ancs.map((a) => `
          <span class="crumb-sep">›</span>
          <button type="button" class="crumb-link" data-select-topic="${esc(a.topic_id)}">L${a.depth} ${esc(a.code)} ${esc(a.title.slice(0, 14))}</button>`).join("")}
        <span class="crumb-sep">›</span>
        <strong style="color:var(--ink);">当前第 L${topic.depth || 1} 层：${esc(topic.code)}</strong>
      </nav>`;
  }

  function formatSummaryHtml(text) {
    const raw = String(text || "").trim();
    if (!raw) return "";
    const renderInline = (s) =>
      esc(s).replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    const lines = raw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    if (lines.length > 1 || lines.some((l) => /^[-•▪①②③④⑤]/.test(l))) {
      const items = lines.map((l) => `<li>${renderInline(l.replace(/^[-•▪]\s*/, ""))}</li>`).join("");
      return `<ul class="summary-list">${items}</ul>`;
    }
    return `<p class="c-summary">${renderInline(raw)}</p>`;
  }

  function renderSingleBlock(b, relMap, trackId, isEdit, customLabel) {
    const rels = (b.source_rel_ids || []).map((id) => relMap[id]).filter(Boolean);
    const isCounter = b.slot_type === "counter" || b.status === "challenged";
    const isGap = b.status === "gap" || Boolean(b.gap_note);
    const editKey = `conclusion_block:${b.block_id}`;
    const editing = isEdit && SROS.state.editingTargetKey === editKey;
    const pending = b.pending_proposals || [];

    return `
      <article class="c-block ${isCounter ? "is-counter" : ""} ${isGap ? "is-gap" : ""}" data-block-id="${esc(b.block_id)}" style="margin-bottom:12px;">
        <div class="c-block-head">
          <span class="c-slot ${isCounter ? "counter" : ""}">${esc(customLabel || b.slot_label)} <span style="font-weight:400;color:var(--subtle);">v${b.version_no || 1}</span></span>
          <div class="c-actions">
            ${rels.length ? `
              <button type="button" class="ev-chip ${isCounter ? "challenged" : ""}" data-open-block-ev="${esc(b.block_id)}">
                ${isCounter ? "反证" : "出处"} · ${rels.length} 条证据链 ↗
              </button>` : `<button type="button" class="ev-chip" data-open-block-ev="${esc(b.block_id)}">查看证据</button>`}
            <button type="button" class="act-chip" data-open-rebuttal="${esc(trackId)}|conclusion_block|${esc(b.block_id)}|${esc(b.headline)}">质疑 / 补充</button>
            <button type="button" class="act-chip" data-open-history="conclusion_block|${esc(b.block_id)}">版本史</button>
            ${isEdit ? `<button type="button" class="act-chip" data-toggle-edit="${esc(editKey)}">${editing ? "取消" : "修订"}</button>` : ""}
            ${isEdit ? `<button type="button" class="act-chip" data-open-pin="${esc(b.block_id)}">+ 挂证据</button>` : ""}
          </div>
        </div>
        <h3 class="c-headline">${esc(b.headline)}</h3>
        ${formatSummaryHtml(b.summary)}
        ${b.gap_note ? `<div class="gap-banner"><strong>待补一手数据：</strong>${esc(b.gap_note)}</div>` : ""}

        ${rels.length && b.slot_type === "verdict" && trackId !== "outlook" ? `
          <div class="hlg-inline-list">
            ${rels.slice(0, 2).map((r) => `
              <button type="button" class="hlg-inline-card" data-open-rel="${esc(r.rel_id)}">
                <div class="hlg-inline-top">
                  <span class="status-pill" style="background:${r.rel_color || "#1c3d35"}18;color:${r.rel_color || "#1c3d35"};padding:1px 7px;font-size:11px;">${esc(r.rel_cn || r.relation_type)}</span>
                  ${r.entity_name ? `<span style="color:var(--gold);font-weight:600;">${esc(r.entity_name)}</span>` : ""}
                  <span>${esc(r.source_cn)} → ${esc(r.target_cn)}</span>
                </div>
                <div class="hlg-inline-exp">${esc((r.explanation_cn || "").slice(0, 118))}</div>
              </button>`).join("")}
          </div>` : ""}

        ${pending.map((p) => `
          <div class="pending-draft-card">
            <div class="pending-draft-head">
              <span class="pending-draft-title ${p.priority === "high" ? "high" : ""}">候选修订草案（待人工确认 · 原文保留）｜${esc(SROS.impactLabel(p.impact_type))}</span>
              <button type="button" class="act-chip" data-open-inbox>打开 Diff 确认 ↗</button>
            </div>
            <div style="font-size:12.5px;color:var(--ink);"><strong>建议结论：</strong>${esc(p.proposed_snapshot?.headline || "")}</div>
          </div>`).join("")}

        ${editing ? `
          <form class="form-stack" data-submit-manual-edit="${esc(trackId)}|conclusion_block|${esc(b.block_id)}" style="margin-top:12px;padding-top:12px;border-top:1px dashed var(--border);">
            <label>建议新结论（作为待审草案，不直接覆盖原版）<input name="headline" required value="${esc(b.headline)}" /></label>
            <label>建议新论据<textarea name="summary" required>${esc(b.summary)}</textarea></label>
            <label>修订理由（必填）<input name="edit_reason" required placeholder="说明依据变化或边界调整原因" /></label>
            <div class="btn-row">
              <button type="submit" class="btn-pine">提交修订草案</button>
              <button type="button" class="btn-secondary" data-toggle-edit="${esc(editKey)}">取消</button>
            </div>
          </form>` : ""}
      </article>`;
  }

  function renderNextBestActionBar(topic, children, trackId) {
    const blocks = topic.blocks || [];
    const hasGap = topic.status === "gap" || blocks.some((b) => b.gap_note);
    const hasCounter = blocks.some((b) => b.slot_type === "counter");
    const depth = topic.depth || 1;
    const dec = topic.active_decision;

    let msg = "";
    let btnHtml = "";
    if (dec && !topic.drill_stopped) {
      msg = `本题已拍板「${dec.choice_label}」，若无需继续深挖，可一键人为收口标记为可执行终点。`;
      btnHtml = `<button type="button" class="btn-secondary" style="padding:5px 11px;font-size:12px;" data-open-stop-drill="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}">⏹ 收口停止下钻</button>`;
    } else if (hasGap) {
      msg = "检测到本题存在一手数据缺口，建议先补充外部案例或让战略参谋跨全库检索交叉证据，再行拍板。";
      btnHtml = `<button type="button" class="btn-pine" style="padding:5px 11px;font-size:12px;" data-nba-redteam="${esc(trackId)}|${esc(topic.title)}|standard">✦ 问战略参谋补证</button>`;
    } else if (!hasCounter) {
      msg = "当前节点缺少显式反面风险对照，存在确认偏误隐患，建议立刻执行一次红军挑刺。";
      btnHtml = `<button type="button" class="btn-pine" style="padding:5px 11px;font-size:12px;" data-nba-redteam="${esc(trackId)}|${esc(topic.title)}|red_team">✦ 一键红军挑刺</button>`;
    } else if (depth >= 3 || topic.drill_stopped) {
      msg = `已下钻至第 L${depth} 层且正反证据完备，建议先做 AI 红蓝军推演后直接拍板落地。`;
      btnHtml = `<button type="button" class="btn-decide" style="padding:5px 11px;font-size:12px;" data-open-decision="${esc(trackId)}|topic|${esc(topic.topic_id)}|${esc(topic.code + ' ' + topic.title)}">⚡ 立即拍板决策</button>`;
    } else if (!children.length) {
      msg = `当前处于第 L${depth} 层，如仍有模糊前提未拆清，可让 AI 拆出第 L${depth + 1} 层子问题，或直接拍板。`;
      btnHtml = `<div class="btn-row"><button type="button" class="btn-pine" style="padding:5px 11px;font-size:12px;" data-open-subtopic="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}">✦ AI 拆出下一层</button><button type="button" class="btn-secondary" style="padding:5px 11px;font-size:12px;" data-nba-redteam="${esc(trackId)}|${esc(topic.title)}|red_team">红军挑刺</button></div>`;
    } else {
      msg = `本题已拆出 ${children.length} 个下级子问题，可切到思维导图看全局结构，或点入下方子页面逐个验证后拍板。`;
      btnHtml = `<button type="button" class="btn-secondary" style="padding:5px 11px;font-size:12px;" data-switch-subtab="treemap">🧠 查看思维导图</button>`;
    }

    return `
      <div class="nba-bar">
        <span><strong>✦ Agent 诊断建议：</strong>${esc(msg)}</span>
        ${btnHtml}
      </div>`;
  }

  function renderConclusionsTab(topic, allTopics, relMap, trackId, isEdit, offline) {
    const blocks = topic.blocks || [];
    const verdictBlk = blocks.find((b) => b.slot_type === "verdict");
    const mechBlk = blocks.find((b) => b.slot_type === "mechanism");
    const counterBlk = blocks.find((b) => b.slot_type === "counter");
    const boundBlk = blocks.find((b) => b.slot_type === "boundary");
    const others = blocks.filter((b) => !["verdict", "mechanism", "counter", "boundary"].includes(b.slot_type));
    const dec = topic.active_decision;
    const children = allTopics.filter((t) => t.parent_topic_id === topic.topic_id);
    const depth = topic.depth || 1;

    if (trackId === "outlook") {
      const evCount = (verdictBlk?.source_rel_ids?.length || 0) + (mechBlk?.source_rel_ids?.length || 0) + (counterBlk?.source_rel_ids?.length || 0);
      return `
        ${verdictBlk ? renderSingleBlock(verdictBlk, relMap, trackId, isEdit, "核心结论与要点") : ""}

        ${mechBlk ? `
          <details class="clean-fold">
            <summary><span>▸ 支撑逻辑与跨机构印证</span><span class="fold-meta">${(mechBlk.source_rel_ids || []).length} 条证据 · 点击展开</span></summary>
            <div class="clean-fold-body">${renderSingleBlock(mechBlk, relMap, trackId, isEdit, "支撑逻辑")}</div>
          </details>` : ""}

        ${counterBlk ? `
          <details class="clean-fold warn">
            <summary><span>▸ 反面风险与反证（什么情况下会错）</span><span class="fold-meta">${(counterBlk.source_rel_ids || []).length} 条反证 · 点击展开</span></summary>
            <div class="clean-fold-body">${renderSingleBlock(counterBlk, relMap, trackId, isEdit, "反面风险与反证")}</div>
          </details>` : ""}

        ${boundBlk ? `
          <details class="clean-fold">
            <summary><span>▸ 适用边界与待补数据</span><span class="fold-meta">点击展开</span></summary>
            <div class="clean-fold-body">${renderSingleBlock(boundBlk, relMap, trackId, isEdit, "适用边界")}</div>
          </details>` : ""}

        <details class="clean-fold">
          <summary><span>▸ 本题拍板决策与继续下钻${dec ? `（✓ 已拍板：${esc(dec.choice_label)}）` : ""}</span><span class="fold-meta">共关联 ${evCount} 条证据 · 点击展开</span></summary>
          <div class="clean-fold-body">
            <section class="decision-card ${dec ? "decided" : ""}" style="margin-top:0;">
              <div class="decision-card-head">
                <strong style="font-size:14px;color:${dec ? "var(--pine)" : "#7c5616"};">${dec ? `✓ 已拍板：${esc(dec.choice_label)}` : "待决策 · 点击拍板"}</strong>
                <button type="button" class="btn-decide ${dec ? "done" : ""}" data-open-decision="${esc(trackId)}|topic|${esc(topic.topic_id)}|${esc(topic.code + ' ' + topic.title)}">⚡ ${dec ? "修改 / 撤回" : "拍板决策"}</button>
              </div>
              ${dec ? `<p class="c-summary" style="margin:6px 0 0;">${esc(dec.rationale || "已确认执行")}</p>` : ""}
            </section>
            ${!topic.drill_stopped ? `
              <div class="btn-row" style="margin-top:10px;">
                <button type="button" class="btn-secondary" style="font-size:12px;" data-open-subtopic="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}">+ 拆出下一层子题</button>
                <button type="button" class="btn-secondary" style="font-size:12px;" data-open-stop-drill="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}">⏹ 在此停止下钻</button>
              </div>` : `<div style="margin-top:8px;font-size:12.5px;color:var(--muted);">⏹ 已收口为可执行终点：${esc(topic.stop_reason || "")}</div>`}
          </div>
        </details>`;
    }

    return `
      ${renderNextBestActionBar(topic, children, trackId)}
      ${verdictBlk ? renderSingleBlock(verdictBlk, relMap, trackId, isEdit, "1 · 一句话核心结论") : ""}

      ${(mechBlk && counterBlk) ? `
        <div class="pro-con-grid">
          ${renderSingleBlock(mechBlk, relMap, trackId, isEdit, "2A · 为什么这样判断（支撑逻辑）")}
          ${renderSingleBlock(counterBlk, relMap, trackId, isEdit, "2B · 什么情况下会错（反面风险）")}
        </div>` : `
        ${mechBlk ? renderSingleBlock(mechBlk, relMap, trackId, isEdit, "2A · 为什么这样判断（支撑逻辑）") : ""}
        ${counterBlk ? renderSingleBlock(counterBlk, relMap, trackId, isEdit, "2 · 什么情况下会错（反面风险与边界）") : ""}`}

      ${boundBlk ? renderSingleBlock(boundBlk, relMap, trackId, isEdit, "适用边界与待补数据") : ""}
      ${others.map((b) => renderSingleBlock(b, relMap, trackId, isEdit)).join("")}

      <section class="decision-card ${dec ? "decided" : ""}" aria-label="本问题拍板决策区">
        <div class="decision-card-head">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <strong style="font-size:14.5px;color:${dec ? "var(--pine)" : "#7c5616"};">3 · 本问题拍板决策</strong>
            ${dec ? `<span class="decision-badge done">✓ 已拍板：${esc(dec.choice_label)}</span>` : `<span class="decision-badge">待决策 · 点击拍板动态更新</span>`}
          </div>
          <div class="btn-row">
            <button type="button" class="btn-decide ${dec ? "done" : ""}"
              data-open-decision="${esc(trackId)}|topic|${esc(topic.topic_id)}|${esc(topic.code + ' ' + topic.title)}">
              ⚡ ${dec ? "修改 / 撤回决策" : "做出决策（拍板）"}
            </button>
          </div>
        </div>
        ${dec ? `
          <p class="c-summary" style="margin:0;"><strong>拍板理由：</strong>${esc(dec.rationale || "已确认执行")} ｜ <strong>决策人：</strong>${esc(dec.owner || "战略负责人")}（${esc(dec.decided_at || "")}）</p>
          ${dec.review_trigger ? `<p class="c-summary" style="margin:4px 0 0;color:#8c621c;"><strong>复盘触发条件：</strong>${esc(dec.review_trigger)}</p>` : ""}
          ${dec.cascade_summary ? `<p class="c-summary" style="margin:4px 0 0;color:var(--pine);"><strong>动态联动：</strong>${esc(dec.cascade_summary)}</p>` : ""}
        ` : `<p class="c-summary" style="margin:0;">基于上方正反依据，拍板后系统会立即更新本节点状态、首页进度条，并动态联动所有下游子问题（拍板前可先让 AI 做红蓝军推演）。</p>`}
      </section>

      <section class="subq-section" aria-label="下一层子问题无限嵌套区">
        <div class="decision-card-head" style="margin-bottom:6px;">
          <div>
            <strong style="font-size:14.5px;color:var(--pine);">4 · 继续向下拆解子问题（当前第 L${depth} 层 → 可无限嵌套至 L${depth + 1}…）</strong>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">每个子问题都是独立可跳转页面，支持无限追问；觉得已经足够落地时，随时由您人为停止下钻。</div>
          </div>
          <div class="btn-row">
            ${!topic.drill_stopped ? `
              <button type="button" class="btn-pine" style="padding:6px 12px;font-size:12.5px;"
                data-open-subtopic="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}">
                + 拆出第 L${depth + 1} 层子问题（手动 / AI）
              </button>
              <button type="button" class="btn-secondary" style="padding:6px 12px;font-size:12.5px;"
                data-open-stop-drill="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}">
                ⏹ 在此停止下钻
              </button>` : ""}
          </div>
        </div>

        ${topic.drill_stopped ? `
          <div class="subq-stopped-box">
            <div>
              <strong>✓ 已人为停止继续下钻（第 L${depth} 层为可执行终点）</strong>
              <div style="color:var(--muted);margin-top:2px;">收口理由：${esc(topic.stop_reason || "已拆到可直接拍板与落地的颗粒度。")}</div>
            </div>
            <button type="button" class="btn-secondary" style="font-size:12px;padding:5px 10px;" data-reopen-drill="${esc(topic.topic_id)}">重新开放下钻</button>
          </div>` : ""}

        ${children.length ? `
          <div class="subq-logic-strip">
            <strong>🧭 本节点下级拆解逻辑：</strong>已拆出 <strong>${children.length} 支</strong>（${children.map((c) => `↳ ${esc(c.split_dimension || c.code)}`).join(" ｜ ")}）
          </div>
          <div class="subq-grid">
            ${children.map((ch) => {
              const grandKids = allTopics.filter((x) => x.parent_topic_id === ch.topic_id).length;
              return `
                <article class="subq-card">
                  <div>
                    <div class="c-block-head" style="margin-bottom:6px;">
                      <span class="depth-pill ${ch.drill_stopped ? "stopped" : ""}">L${ch.depth || depth + 1} · ${esc(ch.code)}${ch.drill_stopped ? " · 已收口" : ""}</span>
                      ${ch.split_dimension ? `<span class="mm-logic-pill">↳ ${esc(ch.split_dimension)}</span>` : ""}
                      ${ch.active_decision
                        ? `<span class="decision-badge done" style="font-size:11px;padding:2px 8px;">✓ ${esc(ch.active_decision.choice_label)}</span>`
                        : `<span class="status-pill ${esc(ch.status)}">${esc(SROS.statusLabel(ch.status))}</span>`}
                    </div>
                    <div class="mm-q-row" style="margin-bottom:5px;">
                      <span class="qa-badge q">问</span>
                      <h4 style="margin:0;font-size:14px;color:var(--ink);line-height:1.45;">${esc(ch.title)}</h4>
                    </div>
                    <div class="mm-a-row">
                      <span class="qa-badge a">结</span>
                      <p style="margin:0;font-size:12.5px;color:var(--pine);line-height:1.5;">${esc(ch.short_verdict)}</p>
                    </div>
                  </div>
                  <div style="display:flex;justify-content:space-between;align-items:center;padding-top:8px;border-top:1px solid var(--border);font-size:12px;">
                    <span style="color:var(--subtle);">${grandKids ? `含 ${grandKids} 个更深层子题` : (ch.drill_stopped ? "可执行终点" : "可继续向下拆分")}</span>
                    <button type="button" class="btn-pine" style="padding:5px 11px;font-size:12px;" data-select-topic="${esc(ch.topic_id)}">进入子页面 →</button>
                  </div>
                </article>`;
            }).join("")}
          </div>` : (!topic.drill_stopped ? `<p style="margin:10px 0 0;font-size:12.5px;color:var(--subtle);">当前节点下尚未拆出第 L${depth + 1} 层子问题。点上方「+ 拆出第 L${depth + 1} 层子问题」可按 6 大 MECE 视角让 AI 拆题（自动给出 问+结），或直接点「⏹ 在此停止下钻」收口。</p>` : "")}
      </section>`;
  }

  function renderHypothesesAndConflictsTab(topic, conflicts, relMap, trackId, isEdit, offline) {
    const hA = topic.hypotheses?.h_a;
    const hB = topic.hypotheses?.h_b;
    const hypDec = topic.hypothesis_decision;
    const renderHyp = (h, isB) => {
      if (!h) return "";
      const rels = (h.source_rel_ids || []).map((id) => relMap[id]).filter(Boolean);
      const editKey = `hypothesis:${h.hyp_id}`;
      const editing = isEdit && SROS.state.editingTargetKey === editKey;
      const pending = h.pending_proposals || [];
      return `
        <article class="hyp-card ${isB ? "is-b" : ""}" data-hyp-id="${esc(h.hyp_id)}">
          <div class="c-block-head">
            <span class="c-slot ${isB ? "counter" : ""}">${esc(h.code)} <span style="font-weight:400;color:var(--subtle);">v${h.version_no || 1}</span></span>
            <div class="c-actions">
              <button type="button" class="ev-chip ${isB ? "challenged" : ""}" data-open-hyp-ev="${esc(topic.topic_id)}|${isB ? "h_b" : "h_a"}">${isB ? "反证" : "依据"} · ${rels.length} 链 ↗</button>
              <button type="button" class="act-chip" data-open-rebuttal="${esc(trackId)}|hypothesis|${esc(h.hyp_id)}|${esc(h.title)}">质疑</button>
              ${isEdit ? `<button type="button" class="act-chip" data-toggle-edit="${esc(editKey)}">${editing ? "取消" : "修订"}</button>` : ""}
            </div>
          </div>
          <h3>${esc(h.title)}</h3>
          <dl class="hyp-dl">
            <div><dt>成立前提</dt><dd>${esc(h.premise)}</dd></div>
            <div><dt>验证计划</dt><dd>${esc(h.plan)}</dd></div>
          </dl>
          ${pending.map((p) => `
            <div class="pending-draft-card">
              <div class="pending-draft-head">
                <span class="pending-draft-title">候选假设修订（待审核 · 原假设保留）</span>
                <button type="button" class="act-chip" data-open-inbox>审阅确认 ↗</button>
              </div>
              <div style="font-size:12.5px;"><strong>建议假设：</strong>${esc(p.proposed_snapshot?.title || "")}</div>
            </div>`).join("")}
          ${editing ? `
            <form class="form-stack" data-submit-manual-edit="${esc(trackId)}|hypothesis|${esc(h.hyp_id)}" style="margin-top:12px;padding-top:12px;border-top:1px dashed var(--border);">
              <label>建议假设陈述<input name="title" required value="${esc(h.title)}" /></label>
              <label>成立前提<textarea name="premise" required>${esc(h.premise)}</textarea></label>
              <label>验证计划<textarea name="plan" required>${esc(h.plan)}</textarea></label>
              <label>修订理由（必填）<input name="edit_reason" required placeholder="说明调整原因" /></label>
              <div class="btn-row"><button type="submit" class="btn-pine">提交假设修订草案</button></div>
            </form>` : ""}
        </article>`;
    };

    return `
      ${(hA || hB) ? `
        <div class="decision-card ${hypDec ? "decided" : ""}" style="margin-top:0;">
          <div class="decision-card-head" style="margin:0;">
            <div>
              <strong style="font-size:13.5px;color:var(--ink);">竞争假设二选一 / 双轨拍板：${esc(topic.title)}</strong>
              ${hypDec ? `<span class="decision-badge done" style="margin-left:8px;">✓ 已拍板：${esc(hypDec.choice_label)}</span>` : ""}
            </div>
            <button type="button" class="btn-decide ${hypDec ? "done" : ""}"
              data-decision-opts="${esc(JSON.stringify([
                { key: "adopt_a", label: "采纳 A：" + (hA?.title || "假设 A").slice(0, 26) },
                { key: "adopt_b", label: "采纳 B：" + (hB?.title || "假设 B").slice(0, 26) },
                { key: "conditional", label: "双轨小步验证后再定" },
                { key: "reject", label: "两假设均不成立 · 重新设题" },
              ]))}"
              data-open-decision="${esc(trackId)}|hypothesis_pair|${esc(topic.topic_id)}|${esc('假设选边：' + topic.title)}">
              ⚡ ${hypDec ? "修改假设拍板" : "对此组假设拍板"}
            </button>
          </div>
        </div>
        <div class="hyp-grid">${renderHyp(hA, false)}${renderHyp(hB, true)}</div>` : ""}
      <div class="section-head">
        <h2>显式核心分歧矩阵（并列正反观点 · 每一组均可直接拍板）</h2>
        <span>共 ${conflicts.length} 组结构性分歧</span>
      </div>
      ${conflicts.map((cf) => {
        const cdec = cf.active_decision;
        return `
        <article class="conflict-card" style="${cdec ? "border-color:#2b6f57;" : ""}">
          <div class="c-block-head">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <strong style="font-size:14.5px;color:var(--pine);">${esc(cf.conflict_id)} · ${esc(cf.title)}</strong>
              ${cdec ? `<span class="decision-badge done">✓ 已拍板：${esc(cdec.choice_label)}</span>` : `<span class="decision-badge">待拍板</span>`}
            </div>
            <div class="c-actions">
              <button type="button" class="btn-decide ${cdec ? "done" : ""}" style="padding:5px 11px;font-size:12px;"
                data-decision-opts="${esc(JSON.stringify([
                  { key: "adopt_a", label: "采纳正方：" + (cf.camp_a?.label || "正方").slice(0, 24) },
                  { key: "adopt_b", label: "采纳反方：" + (cf.camp_b?.label || "反方").slice(0, 24) },
                  { key: "conditional", label: "按验证条件定胜负（暂不选边）" },
                  { key: "defer", label: "暂缓观察" },
                ]))}"
                data-open-decision="${esc(trackId)}|conflict|${esc(cf.conflict_id)}|${esc(cf.conflict_id + ' · ' + cf.title)}">
                ⚡ ${cdec ? "修改拍板" : "对此分歧拍板"}
              </button>
              <button type="button" class="ev-chip" data-open-conflict-ev="${esc(cf.conflict_id)}">证据 (${(cf.linked_rel_ids || []).length}) ↗</button>
              <button type="button" class="act-chip" data-open-rebuttal="${esc(trackId)}|conflict|${esc(cf.conflict_id)}|${esc(cf.title)}">质疑</button>
            </div>
          </div>
          <div class="conflict-sides">
            <div class="conflict-side side-a"><h5>${esc(cf.camp_a?.label || "正方观点")}</h5><div>${esc(cf.camp_a?.thesis || "")}</div></div>
            <div class="conflict-side side-b"><h5>${esc(cf.camp_b?.label || "反方观点")}</h5><div>${esc(cf.camp_b?.thesis || "")}</div></div>
          </div>
          <p style="margin:0;font-size:12.5px;color:var(--muted);"><strong>分歧根源：</strong>${esc(cf.root_cause)} ｜ <strong>验证状态：</strong>${esc(cf.verification_action)}</p>
          ${cdec && cdec.rationale ? `<p style="margin:6px 0 0;font-size:12px;color:var(--pine);"><strong>拍板记录：</strong>${esc(cdec.rationale)}</p>` : ""}
        </article>`;
      }).join("")}`;
  }

  function renderTopicGraphTab(topic, relMap, scenarios, trackId) {
    const rids = new Set();
    for (const b of topic.blocks || []) (b.source_rel_ids || []).forEach((x) => rids.add(x));
    const rels = [...rids].map((id) => relMap[id]).filter(Boolean);
    const shocks = scenarios.filter((s) => s.kind === "shock_scenario");
    const proposals = scenarios.filter((s) => s.kind === "proposal_audit");
    return `
      ${SROS.renderHlgSvg(rels, { width: 880, height: 380, graphId: "topic-main" })}
      <p style="font-size:12px;color:var(--subtle);margin:8px 0 18px;">三层结构：上层「宏观趋势」→ 中层「核心机制」→ 下层「一线事实」。点击任意节点或连线即可穿透原文与失效前提。</p>
      ${proposals.length ? `
        <div class="section-head"><h2>战略行动提案体检与拍板（${proposals.length}）</h2><span>每一项均可直接拍板批准 / 条件试点 / 否决</span></div>
        <div class="diff-grid" style="margin-bottom:16px;">
          ${proposals.map((p) => {
            const pdec = p.active_decision;
            return `
            <div class="c-block" style="margin:0;padding:13px 15px;${pdec ? "border-color:#2b6f57;background:#f3faf6;" : ""}">
              <div class="c-block-head" style="margin-bottom:6px;">
                <strong style="color:var(--pine);font-size:13.5px;">${esc(p.title)}</strong>
                ${pdec ? `<span class="decision-badge done" style="font-size:11px;">✓ ${esc(pdec.choice_label)}</span>` : ""}
              </div>
              <p class="c-summary" style="font-size:12px;margin:0 0 10px;">${esc(p.payload?.verdict || p.payload?.summary || p.payload?.fatal_risk || "")}</p>
              <button type="button" class="btn-decide ${pdec ? "done" : ""}" style="padding:4px 10px;font-size:11.5px;"
                data-open-decision="${esc(trackId)}|proposal|${esc(p.item_id)}|${esc(p.title)}">
                ⚡ ${pdec ? "修改提案拍板" : "拍板此提案"}
              </button>
            </div>`;
          }).join("")}
        </div>` : ""}
      ${shocks.length ? `
        <div class="section-head"><h2>外部冲击推演场景（${shocks.length}）</h2><span>前提被击穿时的连锁推演</span></div>
        <div class="diff-grid">
          ${shocks.map((s) => `<div class="c-block" style="margin:0;padding:12px 14px;"><strong style="color:var(--red);font-size:13px;">${esc(s.title)}</strong><p class="c-summary" style="font-size:12px;margin-top:4px;">${esc(s.payload?.chain_reaction || s.payload?.impact || s.payload?.strategic_response || "")}</p></div>`).join("")}
        </div>` : ""}`;
  }

  function classifyCompanyPath(p, trackId) {
    const blob = `${p.name} ${p.en_name} ${p.tier} ${p.profile_fact} ${p.pricing_ledger}`.toLowerCase();
    if (trackId === "outlook") {
      return (p.enriched && p.enriched.path) || "other";
    }
    if (trackId === "ai") {
      if (blob.includes("路径一") || /thomson|microsoft|nuance|github|salesforce/.test(blob)) return "path1";
      if (blob.includes("路径二") || /harvey|casetext|abridge|glean/.test(blob)) return "path2";
      if (blob.includes("路径三") || /cursor|replit|writer/.test(blob)) return "path3";
      if (blob.includes("路径四") || /perplexity|character|humane/.test(blob)) return "path4";
      if (blob.includes("路径五") || /insilico|recursion|moderna|rubius/.test(blob)) return "path5";
      return "other";
    }
    if (trackId === "studio") {
      if (blob.includes("公司形成案例") || String(p.entity_id || "").startsWith("ST-FORM-")) return "path5";
      if (blob.includes("独立共同创办") || /hexa|atomic|rocket|late checkout/.test(blob)) return "path1";
      if (blob.includes("ai 能力与行业共创") || /ai fund|redesign|merantix|idealab/.test(blob)) return "path2";
      if (blob.includes("科研平台创建") || /flagship|deep science|marble/.test(blob)) return "path3";
      if (blob.includes("企业联合创建") || /vantora|up\.labs|founders factory|one health/.test(blob)) return "path4";
      return "other";
    }
    if (/albert|uncountable|citrine|nobleai|materials.?zone|eln|配方.*saas/.test(blob)) return "path1";
    if (/schr|matlantis|鸿之微|深势|分子之心|entalpic|dft|力场|大模型/.test(blob)) return "path2";
    if (/lila|radical|镁伽|青葵|ecl|清析|表征仪器|机器人|自动化实验/.test(blob)) return "path3";
    if (/晶泰|xtalpi|深度原理|cusp|aionics|kebotix|foundry|分成|里程碑/.test(blob)) return "path4";
    if (/forge|atlant|orbital|periodic|zymergen|镀膜|ald|液冷|实体材料/.test(blob)) return "path5";
    return "other";
  }

  function getTrackBenchmarkConfig(trackId, totalCount) {
    if (trackId === "outlook") {
      return {
        heading: `2027 展望机构样本库（${totalCount} 家 · 中美双极）`,
        sub: "按机构类型分组；每张卡片给出该机构的立场、2027 预测条数与去年预测打分，点开看原文出处",
        niches: [
          ["读法一 · 先看立场再看观点", "VC 与投行的展望同时是募资与卖方材料，持仓赛道上的乐观判断默认打折，需找第三方事实核对"],
          ["读法二 · 只信可证伪的预测", "带数字、时间和判定标准的预测才能打分；「Agent 将改变一切」这类方向性判断只作信号，不作证据"],
          ["读法三 · 用去年命中率加权", "同一机构去年对 2026 的预测命中情况，决定今年其观点在共识地图中的权重"],
          ["读法四 · 共识 ≠ 正确", "多家机构引用同一数据源形成的「共识」只算一条证据；独立来源交叉印证才计入高证据"],
        ],
        paths: [
          { id: "all", label: `全部机构 (${totalCount})` },
          { id: "path1", label: "美国 VC" },
          { id: "path2", label: "投行与卖方研究" },
          { id: "path3", label: "咨询与数据平台" },
          { id: "path4", label: "独立研究与学术" },
          { id: "path5", label: "中国机构" },
        ],
      };
    }
    if (trackId === "ai") {
      return {
        heading: "AI 时代价值捕获四大终局生态位（22 对象 7 组对照深研）",
        sub: "五大商业化路径正加速收敛至以下四个可留存现金流的生态位",
        niches: [
          ["生态位一 · 存量系统与入口捆绑", "占据 CRM/代码库/EHR/权威内容既有账单，零新增审批放大 ARR（Salesforce Agentforce $8亿 / GitHub / Nuance / Westlaw）"],
          ["生态位二 · 垂直强合规工作流", "卡住高错误代价专业工作流与跨系统权限图谱，构筑高切换成本（Harvey / Abridge / Glean）"],
          ["生态位三 · 高频开发与路由底座", "以交付单元管控推理成本，结合多模型路由与托管运行时守住留存（Cursor Router / Replit Agent）"],
          ["生态位四 · 物理与临床硬验证资产", "超越纯软件提示词，叠加湿实验、专利与临床终点建立长周期壁垒（Insilico / Recursion / Moderna 对照）"],
        ],
        paths: [
          { id: "all", label: `全部样本 (${totalCount})` },
          { id: "path1", label: "路径一 · 平台入口与存量捆绑" },
          { id: "path2", label: "路径二 · 垂直工作流与行业 Agent" },
          { id: "path3", label: "路径三 · 开发者与自研底座" },
          { id: "path4", label: "路径四 · 消费 AI 与硬件反例" },
          { id: "path5", label: "路径五 · 深科技/生物长验证对照" },
        ],
      };
    }
    if (trackId === "studio") {
      return {
        heading: "Venture Studio 四大组织组合与终局生态位（14 机构 + 10 公司形成案）",
        sub: "按「谁主导 G0 形成门与互补资产装配」收敛为四大组织组合与 10 例形成过程追踪",
        niches: [
          ["生态位一 · 独立标准化共同创办", "沉淀十年 B2B 命题库与创始人匹配品牌，靠清晰条款与独立市场扩张取胜（Hexa：Aircall / Front / Spendesk）"],
          ["生态位二 · 科研平台自主创建", "集中湿实验设施、专利布局与长久期资本，突破实验室到 NewCo 断层（Flagship / DSV / Marble）"],
          ["生态位三 · 企业联合首客共创", "由产业龙头带入真实运营数据与首客，前提是锁死非关联第二客户与数据迁移权（Vantora/UP.Labs / Founders Factory）"],
          ["生态位四 · AI/垂直知识图谱赋能", "以行业知识图谱与 Agentic 运营压低 G0 探索成本，服务垂直高约束赛道（AI Fund / Redesign Health / One Health）"],
        ],
        paths: [
          { id: "all", label: `全部样本 (${totalCount})` },
          { id: "path1", label: "独立共同创办型" },
          { id: "path2", label: "AI 能力与行业共创型" },
          { id: "path3", label: "科研平台创建型" },
          { id: "path4", label: "企业联合创建型" },
          { id: "path5", label: "10 家公司形成案例 (G0)" },
        ],
      };
    }
    return {
      heading: "2026–2030 AI4M 四大高壁垒终局生态位（12.08 最新全景行研）",
      sub: "五大商业路径正加速收敛至以下四个生态位",
      niches: [
        ["生态位一 · ELN 工作流入口", "占据一线科学家日常配方录入台，70–85% 高毛利复利（Albert Invent / Uncountable）"],
        ["生态位二 · 前沿模型与国产底座", "攻克电子/长程/反应/OOD 深水区或物理断网国产替代（鸿之微 / 深势 / 分子之心 / Schrödinger）"],
        ["生态位三 · 本地自动化与 AI 表征", "本地私有化工作站与攻克 PXRD 误判的 AI 原生表征仪器（镁伽 / 青葵 / 清析智研）"],
        ["生态位四 · 垂直实体与分成闭环", "工业装备底盘 + 强制法规/短验证刚需交付（Forge Nano $12 亿上市 / 晶泰 / 深度原理 / Orbital）"],
      ],
      paths: [
        { id: "all", label: `全部样本 (${totalCount})` },
        { id: "path1", label: "路径一 · 数据与工作流 SaaS" },
        { id: "path2", label: "路径二 · 基础计算与大模型" },
        { id: "path3", label: "路径三 · 自动化与表征硬件" },
        { id: "path4", label: "路径四 · 合作研发与分成" },
        { id: "path5", label: "路径五 · 实体材料与工艺" },
      ],
    };
  }

  function renderCompaniesTab(players, scenarios, trackId) {
    const pks = scenarios.filter((s) => s.kind === "pk_pair");
    const activePath = SROS.state.companyPathFilter || "all";
    const cfg = getTrackBenchmarkConfig(trackId, players.length);
    const filtered = activePath === "all" ? players : players.filter((p) => classifyCompanyPath(p, trackId) === activePath);

    return `
      <div class="section-head" style="margin-top:0;">
        <h2>${esc(cfg.heading)}</h2>
        <span>${esc(cfg.sub)}</span>
      </div>
      <div class="niche-grid">
        ${cfg.niches.map(([title, desc]) => `<div class="niche-card"><strong>${esc(title)}</strong>${esc(desc)}</div>`).join("")}
      </div>

      <div class="filter-row" style="margin-bottom:14px;">
        ${cfg.paths.map((pt) => `<button type="button" class="filter-pill ${activePath === pt.id ? "active" : ""}" data-filter-company-path="${pt.id}">${esc(pt.label)}</button>`).join("")}
      </div>

      <div class="company-grid">
        ${filtered.map((p) => {
          const has5D = Boolean(p.enriched && p.enriched.dna_name);
          return `
            <button type="button" class="company-card" data-open-entity="${esc(p.entity_id)}">
              <h4><span>${esc(p.name)}</span><span class="status-pill ${has5D ? "supported" : "contested"}">${has5D ? "五维精拆" : esc(p.tier || "代表样本")}</span></h4>
              <div class="company-fact">${esc(p.profile_fact || p.tech_scenario)}</div>
              <div class="company-tags">
                ${p.region ? `<span class="tc-tag">${esc(p.region === "china" ? "中国" : p.region === "overseas" ? "海外" : p.region)}</span>` : ""}
                ${p.enriched?.primary_billing_short ? `<span class="stage-chip">${esc(p.enriched.primary_billing_short)}</span>` : ""}
                <span style="font-size:11.5px;color:var(--pine);margin-left:auto;">查看档案 ↗</span>
              </div>
            </button>`;
        }).join("")}
      </div>
      ${pks.length ? `
        <div class="section-head" style="margin-top:22px;"><h2>控制变量标杆 PK 对照（${pks.length} 组）</h2></div>
        ${pks.map((pk) => `<div class="c-block" style="padding:12px 14px;"><strong style="color:var(--pine);">${esc(pk.title)}</strong><p class="c-summary" style="margin-top:4px;">${esc(pk.payload?.tagline || "")} — ${esc(pk.payload?.verdict || "")}</p></div>`).join("")}` : ""}`;
  }

  function originBadge(origin) {
    if (origin === "doc_stage2") return `<span class="status-pill supported">上传文档对照边</span>`;
    if (origin === "corpus_recall") return `<span class="status-pill contested">1,032 篇后端 HLG 大库提取</span>`;
    return `<span class="status-pill gap">模型推断 · 待补一手数据</span>`;
  }

  function renderResearchTraceTab(td, tr, traces, relMap) {
    const dpState = SROS.state.deepenDraft || { docs: [], loading: false, focusHint: "", mode: "add_stage" };
    const allTraceEdges = [];
    const seenRid = new Set();
    for (const rt of traces) {
      for (const e of rt.hlg_edges || []) {
        if (e.rel_id && !seenRid.has(e.rel_id)) {
          seenRid.add(e.rel_id);
          allTraceEdges.push(e);
        }
      }
    }
    const docCnt = allTraceEdges.filter((e) => e.origin === "doc_stage2").length;
    const corCnt = allTraceEdges.filter((e) => e.origin === "corpus_recall").length;
    const infCnt = allTraceEdges.filter((e) => e.origin === "model_inferred").length;
    const firstTrace = traces[0] || {};
    const audit = firstTrace.epistemic_audit || {};
    const step2Metrics = ((firstTrace.steps || []).find((s) => s.key === "hlg_extract_recall") || {}).metrics || {};
    const dbDocsLabel = step2Metrics.backend_db_docs ? `${Number(step2Metrics.backend_db_docs).toLocaleString()} 篇` : "1,032 篇";
    const dbRelsLabel = step2Metrics.backend_db_relations ? `${Number(step2Metrics.backend_db_relations).toLocaleString()} 边` : "17,833 边";
    const modeNameMap = {
      corpus_997_primary: "1,032 篇后端 HLG 大库主提取",
      corpus_997_only: "纯 1,032 篇后端大库提取（文档仅作探针）",
      doc_and_corpus_blend: "上传文档 + 后端大库均衡融合",
    };
    const modeBadgeText = modeNameMap[step2Metrics.hlg_source_mode] || "1,032 篇后端 HLG 大库主提取";

    return `
      <div class="dr-trace-shell">
        <div class="section-head" style="margin-top:0;">
          <h2>🧬 论证过程、证据分层与 HLG 溯源台账</h2>
          <span>永久留痕每一步推理依据、文档预清洗预警与底库碰撞，随时可继续深化</span>
        </div>

        <div class="dr-kpi-grid">
          <div class="dr-kpi-card">
            <small>专属 / 挂载 HLG 逻辑边</small>
            <strong>${allTraceEdges.length || Object.keys(relMap || {}).length} 条</strong>
            <span>全部附完整 Rationale-τ</span>
          </div>
          <div class="dr-kpi-card">
            <small>${dbDocsLabel} / ${dbRelsLabel} 大库直接提取</small>
            <strong style="color:#8c6a2b;">${corCnt} 条</strong>
            <span>中英双语跨机构实证（含反证边）</span>
          </div>
          <div class="dr-kpi-card">
            <small>上传文档 Stage 2 对照边</small>
            <strong style="color:var(--pine);">${docCnt} 条</strong>
            <span>受预清洗门禁与自报封顶保护</span>
          </div>
          <div class="dr-kpi-card">
            <small>模型推断（待补一手数据）</small>
            <strong style="color:#5b7290;">${infCnt} 条</strong>
            <span>严禁冒充已核实事实</span>
          </div>
        </div>

        <div class="dr-guard-strip">
          <span class="decision-badge done">🕸️ 模式：${esc(modeBadgeText)}</span>
          <span class="decision-badge done">✓ 事实与模型推断严格分层</span>
          <span class="decision-badge done">✓ 融资/账面 MOIC 与实收现金 DPI 隔离</span>
          ${(step2Metrics.bilingual_terms || []).length ? `<span class="status-pill supported">双语检索词：${esc(step2Metrics.bilingual_terms.slice(0, 6).join(" · "))}</span>` : ""}
          ${audit.self_report_capped ? `<span class="status-pill contested">⚑ 检测到机构自报 · 已封顶 B-机构自报</span>` : ""}
          ${audit.moic_dpi_risk_detected ? `<span class="status-pill challenged">⚑ 命中 MOIC/DPI 混写预警 · 已加边界提醒</span>` : ""}
        </div>

        ${traces.length ? traces.map((rt) => `
          <article class="c-block dr-round-card">
            <div class="c-block-head">
              <div>
                <strong style="font-size:14.5px;color:var(--pine);">第 ${rt.round || 1} 轮 · ${esc(rt.title || "全流程深度研究")}</strong>
                <span style="font-size:11.5px;color:var(--subtle);margin-left:8px;">${esc(rt.created_at || "")} · 引擎：${esc(rt.engine_mode || "local")}</span>
              </div>
              ${rt.total_duration_ms ? `<span class="status-pill supported">耗时 ${(rt.total_duration_ms / 1000).toFixed(1)} s</span>` : ""}
            </div>

            ${(rt.input_summary?.doc_titles || []).length ? `
              <div style="font-size:12px;color:var(--muted);margin:6px 0 8px;">
                <strong>本轮投入文档：</strong>${rt.input_summary.doc_titles.map((d) => `<span class="stage-chip" style="margin-right:4px;">📄 ${esc(d)}</span>`).join("")}
              </div>` : ""}

            ${(rt.input_summary?.preclean_flags || []).length ? `
              <div class="s2-flag-list" style="margin-bottom:10px;">
                ${rt.input_summary.preclean_flags.map((f) => `<span class="s2-flag ${esc(f.severity || "warn")}" title="${esc(f.detail || "")}">⚑ ${esc(f.label)}</span>`).join("")}
              </div>` : ""}

            <div class="dr-step-list compact">
              ${(rt.steps || []).map((st) => `
                <div class="dr-step-item is-done">
                  <span class="dr-step-dot">✓</span>
                  <div style="flex:1;">
                    <div class="dr-step-top">
                      <strong>${esc(st.label)}</strong>
                      ${st.duration_ms !== undefined ? `<span class="dr-step-ms">${st.duration_ms} ms</span>` : ""}
                    </div>
                    <div class="dr-step-msg">${esc(st.summary || "")}</div>
                  </div>
                </div>`).join("")}
            </div>

            ${(rt.collisions || []).length ? `
              <div class="s2-collision-box" style="margin-top:10px;">
                <strong style="font-size:12.5px;color:#8b2635;">⚡ 本轮全库交叉碰撞（命中 ${rt.collisions.length} 处既有研究）</strong>
                <div class="s2-collision-grid" style="margin-top:6px;">
                  ${rt.collisions.slice(0, 4).map((c) => `
                    <div class="s2-collision-card">
                      <div style="display:flex;justify-content:space-between;gap:6px;align-items:center;">
                        <span class="status-pill ${c.target_type === "conflict" ? "challenged" : "contested"}">${c.target_type === "conflict" ? "既有分歧" : "既有子题"} · ${esc(String(c.track_id || "").toUpperCase())}</span>
                        <button type="button" class="act-chip" data-enter-track="${esc(c.track_id)}">前往对照 ↗</button>
                      </div>
                      <div style="font-size:12px;font-weight:700;margin-top:4px;">${esc(c.title)}</div>
                    </div>`).join("")}
                </div>
              </div>` : ""}
          </article>`).join("") : `
          <div class="theory-card" style="margin-bottom:14px;">
            <h4>本议题为内置/手工建站议题</h4>
            <p>可通过下方「继续深化」随时补充新文档、追加新一轮研究阶段与 HLG 逻辑边，并自动沉淀完整论证过程溯源记录。</p>
          </div>`}

        ${allTraceEdges.length ? `
          <div class="section-head" style="margin-top:18px;">
            <h2>本议题专属与召回 HLG 逻辑边台账（${allTraceEdges.length} 条 · 点击穿透原文）</h2>
            <span>每条边均含完整 Rationale-τ（作用机制 / 成立前提 / 失效触发器）</span>
          </div>
          <div class="dr-hlg-ledger">
            ${allTraceEdges.map((e) => {
              const tau = e.rationale_tau || {};
              return `
                <article class="dr-hlg-card">
                  <div class="c-block-head" style="margin-bottom:6px;">
                    <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
                      <span class="status-pill" style="background:${esc(e.rel_color || "#1c3d35")}18;color:${esc(e.rel_color || "#1c3d35")};font-weight:700;">${esc(e.rel_cn || e.relation_type)}</span>
                      ${originBadge(e.origin)}
                      <span style="font-size:11px;color:var(--subtle);">${esc(e.evidence_grade || "")}</span>
                    </div>
                    <button type="button" class="act-chip" data-open-rel="${esc(e.rel_id)}">1-Hop 穿透 ↗</button>
                  </div>
                  <div style="font-size:13.5px;font-weight:700;color:var(--ink);margin-bottom:4px;">
                    [${esc(e.source_layer || "T1")}] ${esc(e.source_cn)} <span style="color:${esc(e.rel_color || "#1c3d35")};">→</span> [${esc(e.target_layer || "T2")}] ${esc(e.target_cn)}
                  </div>
                  <p class="c-summary" style="font-size:12.5px;margin:0 0 8px;">${esc(e.explanation_cn || "")}</p>
                  <div class="dr-tau-mini">
                    <div><b>机制：</b>${esc(tau.mechanism || "—")}</div>
                    <div><b>前提：</b>${esc(tau.preconditions || "—")}</div>
                    <div><b>失效：</b>${esc(tau.invalidation_trigger || "—")}</div>
                  </div>
                </article>`;
            }).join("")}
          </div>` : ""}

        <section class="c-block dr-deepen-panel" style="margin-top:20px;border:1.5px solid #2b6f57;background:#f4faf7;">
          <div class="c-block-head">
            <div>
              <strong style="font-size:15px;color:var(--pine);">✦ 继续深化本议题（补充文档 / 追加研究阶段 / 重跑深度推演）</strong>
              <div style="font-size:12px;color:var(--muted);margin-top:2px;">向当前议题补充新研报/访谈纪要或指定新的深化方向，自动抽取增量 HLG 并追加新研究阶段、四段论据、显式分歧与行动提案。</div>
            </div>
          </div>
          <form class="form-stack" data-submit-deepen-track="${esc(tr.track_id)}" style="margin-top:10px;">
            <div class="diff-grid">
              <label>深化模式
                <select name="deepen_mode">
                  <option value="add_stage" ${dpState.mode === "add_stage" ? "selected" : ""}>追加新研究阶段 + 重跑深度推理</option>
                  <option value="add_docs" ${dpState.mode === "add_docs" ? "selected" : ""}>补充新文档（抽取增量 Stage 2 HLG）</option>
                  <option value="rerun_reasoning" ${dpState.mode === "rerun_reasoning" ? "selected" : ""}>围绕红军盲区重跑反证深化</option>
                </select>
              </label>
              <label>本次深化焦点 / 追问方向（可选）
                <input name="focus_hint" value="${esc(dpState.focusHint || "")}" placeholder="例如：中美监管与出口管制差异 / 头部标杆扣非毛利实测" />
              </label>
            </div>
            <label class="s2-file-drop" style="padding:8px 12px;margin:0;">
              <input type="file" id="sros-deepen-file-input" multiple accept=".md,.txt,.pdf,.docx,.json" style="display:none;" />
              <span>📎 可选：上传补充文档（PDF / DOCX / MD / TXT）</span>
            </label>
            <textarea name="paste_doc_text" rows="2" placeholder="可选：直接粘贴新访谈纪要、财报摘录或行业案例，作为本轮深化增量依据…">${esc(dpState.pasteText || "")}</textarea>
            ${(dpState.docs || []).length ? `
              <div class="s2-queue-list">
                ${dpState.docs.map((d, i) => `
                  <div class="s2-queue-item" style="display:flex;align-items:center;gap:8px;">
                    <strong style="font-size:12px;">📄 ${esc(d.name)}</strong>
                    <span class="status-pill supported">预检 ${d.preclean?.quality_score ?? 85} 分</span>
                    <button type="button" class="act-chip" style="margin-left:auto;color:var(--red);" data-deepen-rm-doc="${i}">移除</button>
                  </div>`).join("")}
              </div>` : ""}
            <div class="btn-row">
              <button type="submit" class="btn-pine" ${dpState.loading ? "disabled" : ""}>${dpState.loading ? "⏳ 正在抽取增量 HLG 并深化研究台…" : "🚀 立即继续深化（追加阶段与增量 HLG）"}</button>
            </div>
          </form>
        </section>
      </div>`;
  }
})();
