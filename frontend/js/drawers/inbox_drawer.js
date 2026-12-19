/* Change Alerts Inbox (Gate 2 Diff Approval), Silent Filter Logs & Immutable Revision History Drawer */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  SROS.renderDiffGrid = function renderDiffGrid(before, after, targetType) {
    if (targetType === "hypothesis") {
      return `
        <div class="diff-grid">
          <div class="diff-col before">
            <h5>当前已确认原假设（v${before.version_no || 1} · 完好保留）</h5>
            <strong>${esc(before.title || "—")}</strong>
            <p style="margin:6px 0 0;">前提：${esc(before.premise || "—")}</p>
            <p style="margin:4px 0 0;">计划：${esc(before.plan || "—")}</p>
          </div>
          <div class="diff-col after">
            <h5>建议修订版本（待确认升格）</h5>
            <strong>${esc(after.title || before.title || "—")}</strong>
            <p style="margin:6px 0 0;">前提：${esc(after.premise || before.premise || "—")}</p>
            <p style="margin:4px 0 0;">计划：${esc(after.plan || before.plan || "—")}</p>
          </div>
        </div>`;
    }
    return `
      <div class="diff-grid">
        <div class="diff-col before">
          <h5>当前已确认版本（v${before.version_no || 1} · 未经确认严禁覆盖）</h5>
          <strong>${esc(before.headline || before.title || "—")}</strong>
          <p style="margin:6px 0 0;">${esc(before.summary || before.root_cause || "")}</p>
        </div>
        <div class="diff-col after">
          <h5>建议调整版本（待您确认）</h5>
          <strong>${esc(after.headline || after.title || before.headline || "—")}</strong>
          <p style="margin:6px 0 0;">${esc(after.summary || after.root_cause || "")}</p>
        </div>
      </div>`;
  };

  SROS.renderInboxDrawer = function (ov) {
    const tab = SROS.state.inboxTab;
    const pending = ov.pending || [];
    const silent = ov.silent || [];
    const offline = SROS.api.isOffline();

    return `
      <div class="subtabs">
        <button type="button" class="subtab-btn ${tab === "pending" ? "active" : ""}" data-switch-inbox-tab="pending">待确认重要变化（${pending.length}）</button>
        <button type="button" class="subtab-btn ${tab === "silent" ? "active" : ""}" data-switch-inbox-tab="silent">静默过滤日志（${silent.length}）</button>
      </div>
      ${tab === "pending" ? (
        pending.length ? pending.map((p) => {
          const ev = p.reason_and_evidence || {};
          const isHigh = p.priority === "high" || p.impact_type === "refutes";
          return `
            <article class="c-block ${isHigh ? "is-counter" : ""}" data-proposal-card="${esc(p.proposal_id)}">
              <div class="c-block-head">
                <span class="status-pill ${isHigh ? "challenged" : "contested"}">${esc(SROS.impactLabel(p.impact_type))} · ${esc(p.track_name || p.track_id)}</span>
                <span style="font-size:12px;color:var(--subtle);">影响度 ${Math.round((p.impact_score || 0.8) * 100)}% · ${esc(ev.evidence_grade || "")}</span>
              </div>
              <p style="margin:0 0 8px;font-size:13px;font-weight:600;color:var(--ink);">${esc(ev.reason || "新证据触发研究判断调整建议")}</p>
              ${ev.quote_snippet ? `<div class="gap-banner" style="margin:0 0 8px;background:var(--bg-paper);color:var(--muted);">原文摘录：${esc(ev.quote_snippet)}</div>` : ""}
              ${(p.affected_cross_links || []).length ? `<div style="font-size:12px;color:var(--red);margin-bottom:6px;">联动影响跨议题验证：${p.affected_cross_links.map((x) => `<code>${esc(x)}</code>`).join(" ")}</div>` : ""}
              ${SROS.renderDiffGrid(p.before_snapshot || {}, p.proposed_snapshot || {}, p.target_type)}
              <div class="btn-row" style="margin-top:10px;">
                <button type="button" class="btn-pine" data-decide-proposal="${esc(p.proposal_id)}|approve">确认升格为已确认版本</button>
                <button type="button" class="btn-secondary" data-decide-proposal="${esc(p.proposal_id)}|reject">驳回并保留原版</button>
                ${ev.doc_id ? `<button type="button" class="act-chip" data-open-doc="${esc(ev.doc_id)}">查看原始依据 ↗</button>` : ""}
              </div>
            </article>`;
        }).join("") : `
          <div class="theory-card">
            <h4>当前无待审的重要研究变化</h4>
            <p>所有已确认判断均处于最新状态；无实质影响的外部资讯已自动沉降到「静默过滤日志」，避免打扰您的阅读。</p>
          </div>`
      ) : `
        <p style="margin:0 0 12px;font-size:12.5px;color:var(--muted);">以下资讯经确定性清洗或影响度评估未达到实质性变化门槛（或经三门禁诚实拒连），已自动静默归档不推提醒，您可随时抽检：</p>
        ${silent.length ? silent.map((item) => `
          <div class="c-block" style="padding:11px 14px;margin-bottom:8px;background:var(--bg-paper);">
            <div class="c-block-head" style="margin-bottom:4px;">
              <strong style="font-size:13px;">${esc(item.raw_title)}</strong>
              <span class="status-pill gap">${esc(item.pipeline_status === "honest_no_link" ? "诚实拒连" : "静默过滤")}</span>
            </div>
            <p style="margin:0;font-size:12.5px;color:var(--muted);">${esc(item.prefilter_reason || item.impact_summary?.reason || item.latent_connection?.rejection_reason || "无实质影响，已静默归档。")}</p>
          </div>`).join("") : `<p style="color:var(--subtle);">暂无静默过滤记录。</p>`}
      `}`;
  };

  SROS.renderHistoryDrawer = function (ov) {
    const items = ov.items || [];
    const offline = SROS.api.isOffline();
    return items.length ? items.map((h) => `
      <article class="c-block" style="padding:14px 16px;">
        <div class="c-block-head">
          <span class="status-pill supported">版本 v${h.version_no} · ${esc(h.actor)}</span>
          <span style="font-size:12px;color:var(--subtle);">${esc(h.created_at)}</span>
        </div>
        <p style="margin:0 0 8px;font-size:12.5px;color:var(--muted);">修订理由：${esc(h.edit_reason)}</p>
        ${SROS.renderDiffGrid(h.before_content || {}, h.after_content || {}, h.target_type)}
        ${offline ? "" : `<div class="btn-row"><button type="button" class="btn-secondary" data-rollback-rev="${esc(h.rev_id)}">一键回滚至修订前版本</button></div>`}
      </article>`).join("") : `
      <div class="theory-card">
        <h4>当前为初始确认版本（v1）</h4>
        <p>该条目尚未产生已升格的历史修订；所有待审草案在您点击确认升格后，都会在此永久留痕并支持一键回滚。</p>
      </div>`;
  };
})();
