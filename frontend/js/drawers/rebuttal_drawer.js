/* F-07 In-Situ Rebuttal & Conflict Reanalysis Drawer (Non-Sycophantic + Zero Overwrite) */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  SROS.renderRebuttalDrawer = function (ov) {
    const res = ov.result;
    const loading = ov.loading;
    return `
      <div class="theory-card">
        <h4>当前质疑对象：${esc(ov.targetTitle || ov.targetId)}</h4>
        <p>提出反驳或补充新信息后，智能体将反向检索底库正反 HLG 重新推演，并生成待确认的修订草案；<strong>在您明确点击「确认升格」之前，原已确认判断绝不会被修改。</strong></p>
      </div>
      <form class="form-stack" data-submit-rebuttal>
        <input type="hidden" name="track_id" value="${esc(ov.trackId)}" />
        <input type="hidden" name="target_type" value="${esc(ov.targetType)}" />
        <input type="hidden" name="target_id" value="${esc(ov.targetId)}" />
        <label>质疑类型
          <select name="rebuttal_type">
            <option value="前提不成立">成立前提不成立 / 已过时</option>
            <option value="有反例补充">我有新的反例或一手案例补充</option>
            <option value="证据口径有误">统计口径或证据归类有误</option>
            <option value="推理逻辑跳跃">推导逻辑存在跳跃或遗漏变量</option>
          </select>
        </label>
        <label>您的反驳理由 / 质疑核心<textarea name="user_argument" required placeholder="例如：近期访谈发现某细分领域 12 个月即完成量产认证，原结论把 3–7 年泛化到了全部细分场景…"></textarea></label>
        <label>可选补充证据 / 数据片段<textarea name="attached_text" style="min-height:60px;" placeholder="可贴入具体数据、访谈纪要或文章摘录，系统将结合底库重新权衡"></textarea></label>
        <div class="btn-row">
          <button type="submit" class="btn-pine" ${loading ? "disabled" : ""}>${loading ? "正在反向检索 HLG 并重新分析…" : "触发智能体重新分析"}</button>
        </div>
      </form>
      ${res ? renderRebuttalResult(res) : ""}`;
  };

  function renderRebuttalResult(res) {
    const an = res.analysis || {};
    const prop = res.proposal;
    return `
      <div style="margin-top:18px;border-top:1px solid var(--border);padding-top:14px;">
        <div class="c-block-head">
          <strong style="color:var(--pine);">重分析回应（${esc(an.stance_assessment || "客观复核")}）</strong>
          <span class="status-pill contested">已生成待审草案 · 原文未改动</span>
        </div>
        <div class="c-block" style="background:var(--bg-paper);padding:14px 16px;">
          <p style="margin:0 0 8px;font-size:13px;"><strong>1. 对质疑的客观评估：</strong>${esc(an.direct_response)}</p>
          <p style="margin:0 0 8px;font-size:12.5px;color:var(--muted);"><strong>2. 受影响范围：</strong>${esc(an.impact_scope)}</p>
          <p style="margin:0;font-size:12.5px;color:var(--gold);"><strong>3. 仍存分歧与待补一手数据：</strong>${esc(an.unresolved_tension)}</p>
        </div>
        ${prop ? `
          <div class="section-head"><h2>生成的候选修订草案（左右 Diff 对照）</h2></div>
          ${SROS.renderDiffGrid(prop.before_snapshot || {}, prop.proposed_snapshot || {}, prop.target_type)}
          <div class="btn-row" style="margin-top:10px;">
            <button type="button" class="btn-pine" data-decide-proposal="${esc(prop.proposal_id)}|approve">确认升格该草案</button>
            <button type="button" class="btn-secondary" data-decide-proposal="${esc(prop.proposal_id)}|reject">保留原版，驳回草案</button>
          </div>` : ""}
        <form class="btn-row" data-followup-rebuttal="${esc(res.rebuttal_id)}" style="margin-top:14px;">
          <input name="message" required placeholder="继续追问或补充新条件重新推演…" style="flex:1;padding:8px 10px;border:1px solid var(--border-strong);border-radius:8px;" />
          <button type="submit" class="btn-secondary">继续追问</button>
        </form>
      </div>`;
  }
})();
