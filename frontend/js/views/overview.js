/* Default Landing Screen v5.0: Plain-Language 30s Guide + Always-Visible Create New Question + Dynamic Decision Buttons */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  SROS.renderOverviewPage = function renderOverviewPage() {
    const ov = SROS.state.overview;
    if (!ov) return `<div class="page-shell"><p style="color:var(--muted);">正在加载战略研究总览…</p></div>`;
    const tracks = ov.tracks || [];
    const xlinks = ov.cross_links || [];
    const totalDecs = ov.meta?.total_decisions || 0;
    const guideHidden = Boolean(SROS.state.guideDismissed);

    return `
      <main class="page-shell overview-page">
        <header class="ov-header">
          <div>
            <div class="ov-kicker">Strategic Research OS v5.0 · 战略研究与决策工作台</div>
            <h1 class="ov-title">战略研究议题、无限下钻与拍板中心</h1>
            <p class="ov-sub">${tracks.length} 条独立战略议题 · ${xlinks.length} 条跨议题交叉验证 · 已拍板 <strong>${totalDecs}</strong> 项决策 · 所有结论皆可展开正反证据与原文</p>
          </div>
          <div class="ov-actions">
            <button type="button" class="btn-pine" data-open-new-track>+ 创建新研究问题</button>
            <button type="button" class="btn-secondary" style="border-color:#9cc2b3;color:var(--pine);font-weight:700;" data-open-new-track-doc>📄 拖文档自动立题</button>
            <button type="button" class="btn-secondary" data-open-copilot>✦ 问战略参谋</button>
            <button type="button" class="btn-secondary" data-open-decision-ledger>决策台账 (${totalDecs})</button>
            <button type="button" class="btn-secondary" data-open-export>导出简报</button>
          </div>
        </header>

        ${!guideHidden ? `
          <section class="guide-strip" aria-label="30秒看懂本系统">
            <div class="guide-strip-head">
              <strong>30 秒看懂研究逻辑（第一次看也能直接上手）</strong>
              <button type="button" class="act-chip" data-dismiss-guide>收起引导 ×</button>
            </div>
            <div class="guide-steps">
              <div class="guide-step"><b>① 思维导图看全局</b>点任意卡片「🧠 思维导图」一屏看清全部问题树与拆解逻辑，告别信息散乱。</div>
              <div class="guide-step"><b>② 每个节点「问 + 结」双清</b>每个问题先给明确问句（问）与一句直给判断（结），再左右对照正反依据与出处。</div>
              <div class="guide-step"><b>③ 按 6 大 MECE 视角拆题</b>点任意节点「+ 拆解」，按因果/流程/财务/红军/尽调视角逐层下钻，够细随时「⏹ 收口」。</div>
              <div class="guide-step"><b>④ 处处可拍板 · 动态联动</b>每个待决策点都配「⚡ 拍板」与 AI 红蓝军推演，拍板后自动刷新进度并联动下游子问题。</div>
            </div>
          </section>` : ""}

        <section class="tracks-grid" aria-label="独立战略研究议题">
          ${tracks.map((tr) => {
            const dec = tr.active_decision;
            return `
            <article class="track-card" data-track-card="${esc(tr.track_id)}">
              <div>
                <div class="tc-top">
                  <span class="tc-tag">${esc(tr.tag)}</span>
                  <div class="tc-badges">
                    ${dec ? `<span class="decision-badge done">✓ 已拍板：${esc(dec.choice_label)}</span>` : `<span class="decision-badge">待拍板</span>`}
                    ${tr.pending_changes > 0 ? `<span class="status-pill alert" data-open-inbox-track="${esc(tr.track_id)}" style="cursor:pointer;">${tr.pending_changes} 项新变化</span>` : ""}
                  </div>
                </div>
                <h2 class="tc-name">${esc(tr.name)}</h2>
                <p class="tc-q">${esc(tr.question)}</p>
                <div class="tc-verdict">${esc(tr.short_verdict)}</div>

                <div style="margin:10px 0;padding:9px 11px;border-radius:10px;background:${dec ? "#eef7f2" : "#fbf7ee"};border:1px solid ${dec ? "#b9d7ca" : "#e6d4ad"};font-size:12px;">
                  <div style="color:${dec ? "var(--pine)" : "#7c5616"};font-weight:600;margin-bottom:4px;">
                    ${dec ? `✓ 当前拍板：${esc(dec.choice_label)}` : esc(tr.decision_line || "战略待决：点击下方按钮拍板核心方向")}
                  </div>
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                    <span style="color:var(--subtle);">决策进度：<strong>${tr.decided_count || 0}</strong> / ${tr.decision_points_count || (1 + (tr.topic_count || 0))} 项</span>
                    <button type="button" class="btn-decide ${dec ? "done" : ""}" style="padding:4px 10px;font-size:11.5px;"
                      data-open-decision="${esc(tr.track_id)}|track|${esc(tr.track_id)}|${esc(tr.name + ' · ' + (tr.decision_line || tr.question))}">
                      ⚡ ${dec ? "修改决策" : "拍板决策"}
                    </button>
                  </div>
                  <div class="progress-track">
                    <div class="progress-fill" style="width:${Math.min(100, Math.round(((tr.decided_count || 0) / Math.max(1, tr.decision_points_count || 1)) * 100))}%;"></div>
                  </div>
                </div>

                <div class="stage-ribbon">
                  ${(tr.stages || []).map((st) => `
                    <button type="button" class="stage-chip" data-jump-track-topic="${esc(tr.track_id)}|${esc(st.stage_id)}|">
                      ${esc(st.code)} ${esc(st.label)} · ${st.topic_count}子题
                    </button>`).join("")}
                </div>
              </div>
              <div class="tc-foot">
                <span class="tc-meta">${tr.stage_count} 阶段 · ${tr.topic_count} 子问题${tr.nested_count ? `（含 ${tr.nested_count} 深层嵌套）` : ""}</span>
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                  ${String(tr.track_id).startsWith("custom-") ? `<button type="button" class="act-chip" style="color:var(--red);" data-delete-custom-track="${esc(tr.track_id)}">删除</button>` : ""}
                  <button type="button" class="act-chip" style="color:var(--pine);border-color:#b8cfc5;background:#f2f8f5;font-weight:600;" data-enter-track-mindmap="${esc(tr.track_id)}">🧠 思维导图</button>
                  <button type="button" class="tc-enter" data-enter-track="${esc(tr.track_id)}">进入研究台 →</button>
                </div>
              </div>
            </article>`;
          }).join("")}

          <button type="button" class="new-track-tile" data-open-new-track>
            <span style="font-size:28px;line-height:1;font-weight:300;">＋</span>
            <strong style="font-size:15px;">创建新的战略研究问题 / 投文档立题</strong>
            <span style="font-size:12.5px;color:var(--muted);max-width:250px;">输入大问题或直接拖入研报/纪要/BP，自动抽 HLG、召回全库实证并生成完整论据、分歧与论证过程</span>
          </button>
        </section>

        <section class="xval-section" aria-label="跨议题交叉验证">
          <div class="section-head">
            <h2>跨议题交叉验证（独立成树 · 关键规律互相印证）</h2>
            <span>只在底层证据形成因果传导、同构反证或周期印证时显性串联</span>
          </div>
          <div class="xval-grid">
            ${xlinks.map((xl) => `
              <button type="button" class="xval-card" data-open-xval="${esc(xl.link_id)}">
                <div>
                  <div class="xval-top">
                    <span class="xval-kind ${esc(xl.kind)}">${esc(xl.kind_label)}</span>
                    <span style="font-size:11.5px;color:var(--subtle);">${(xl.bridge_rel_ids || []).length} 条桥接证据</span>
                  </div>
                  <h3 class="xval-title" style="margin-top:8px;">${esc(xl.title)}</h3>
                  <p class="xval-desc" style="margin-top:6px;">${esc(xl.rationale)}</p>
                </div>
                <div class="xval-foot">
                  <span>双栏对照与证据逻辑图</span>
                  <span>打开验证 ↗</span>
                </div>
              </button>`).join("")}
          </div>
        </section>
      </main>`;
  };
})();
