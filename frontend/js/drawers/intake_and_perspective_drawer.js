/* Strategic Copilot Q&A + Manual Intake (+ DeepSeek HLG Extraction & Latent Connection), Perspective Expansion, New Track/Topic & Export Drawers */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  const STARTER_QUESTIONS = [
    {
      label: "AI4M 中试放大 vs 药物临床",
      q: "为什么 AI4M 赛道不能照搬 AI 制药的管线估值逻辑？从 Schrodinger、晶泰、Citrine 和 Orbital 的收费账本看，谁先跑通了现金流？",
      scope: "ai4m",
    },
    {
      label: "Venture Studio 股权留存红线",
      q: "结合 Flagship、AI Fund 和原子基金的实证，Venture Studio 孵化硬科技项目时，股权分配和共享中台复用各自最大的隐蔽陷阱是什么？",
      scope: "studio",
    },
    {
      label: "跨议题：AI 投资价值捕获",
      q: "把「AI 与价值创造」「Venture Studio」「AI4M」三个议题放在一起看，为什么算力/数据红利最终总被下游工作流或物理交付环节吃掉？",
      scope: "all",
    },
  ];

  SROS.renderIntakeDrawer = function (ov) {
    const tab = SROS.state.intakeTab || "text";
    const res = ov.result;
    const copilotRes = ov.copilotResult;
    const loading = ov.loading;

    return `
      <div class="subtabs">
        <button type="button" class="subtab-btn ${tab === "copilot" ? "active" : ""}" data-switch-intake-tab="copilot">✦ 问战略参谋（全库 17,833 边）</button>
        <button type="button" class="subtab-btn ${tab === "text" ? "active" : ""}" data-switch-intake-tab="text">粘贴文本 / 案例</button>
        <button type="button" class="subtab-btn ${tab === "file" ? "active" : ""}" data-switch-intake-tab="file">上传文件 (PDF/Word)</button>
        <button type="button" class="subtab-btn ${tab === "url" ? "active" : ""}" data-switch-intake-tab="url">粘贴网页链接</button>
        <button type="button" class="subtab-btn ${tab === "note" ? "active" : ""}" data-switch-intake-tab="note">记录个人观点</button>
      </div>
      ${tab === "copilot" ? renderCopilotPanel(ov, copilotRes, loading) : renderIntakeForm(tab, res, loading)}`;
  };

  function renderCopilotPanel(ov, res, loading) {
    const mode = ov.copilotMode || "standard";
    const scope = ov.copilotScope || "all";
    const qVal = ov.copilotQuestion || "";
    return `
      <p style="margin:0 0 10px;font-size:13px;color:var(--muted);">
        直接向 <strong>DeepSeek 首席战略参谋</strong>提问。系统会实时检索全库 <strong>1,032 篇文献 / 17,833 条 HLG 逻辑边、18 项冲突矩阵与 79 家标杆档案</strong>，按「核心判断 → 深度综合 → 支撑证据 → 反证与盲区 → 下一步验证」结构作答，并附上可一键穿透原文的 HLG 逻辑卡片。
      </p>
      <div class="filter-row" style="margin-bottom:10px;">
        ${STARTER_QUESTIONS.map((sq, idx) => `
          <button type="button" class="filter-pill" data-quick-ask="${idx}">试问：${esc(sq.label)}</button>`).join("")}
      </div>
      <form class="form-stack" data-submit-copilot>
        <label>您的战略追问或尽调问题
          <textarea name="question" required rows="3" placeholder="例如：对比 Schrodinger、Citrine 和 Orbital，AI4M 团队切入电池材料时最容易死在哪个环节？">${esc(qVal)}</textarea>
        </label>
        <div class="diff-grid">
          <label>回答视角模式
            <select name="mode">
              <option value="standard" ${mode === "standard" ? "selected" : ""}>首席参谋模式（客观综合 · 事实判断分离）</option>
              <option value="red_team" ${mode === "red_team" ? "selected" : ""}>红军挑刺模式（Red-Team · 专找盲区与反例）</option>
            </select>
          </label>
          <label>检索议题范围
            <select name="track_scope">
              <option value="all" ${scope === "all" ? "selected" : ""}>全部三大议题 + 跨议题交叉验证</option>
              <option value="ai4m" ${scope === "ai4m" ? "selected" : ""}>聚焦：AI4M 材料科学</option>
              <option value="studio" ${scope === "studio" ? "selected" : ""}>聚焦：Venture Studio</option>
              <option value="ai" ${scope === "ai" ? "selected" : ""}>聚焦：AI 与价值创造</option>
            </select>
          </label>
        </div>
        <div class="btn-row">
          <button type="submit" class="btn-pine" ${loading ? "disabled" : ""}>${loading ? "DeepSeek 正在检索全库 HLG 并综合推演…" : "立即向战略参谋提问"}</button>
        </div>
      </form>
      ${res ? renderCopilotAnswer(res) : ""}`;
  }

  function renderCopilotAnswer(res) {
    const a = res.answer || {};
    const isRed = res.mode === "red_team";
    const rels = res.cited_relations || [];
    const blocks = res.cited_blocks || [];
    const ents = res.cited_entities || [];
    return `
      <div style="margin-top:16px;border-top:1px solid var(--border);padding-top:14px;">
        <div class="latent-box ${isRed ? "honest-reject" : ""}">
          <div class="c-block-head">
            <strong style="color:${isRed ? "var(--red)" : "var(--pine)"};">${isRed ? "红军挑刺简报（Red-Team）" : "首席战略参谋简报"}</strong>
            <span class="status-pill ${isRed ? "challenged" : "supported"}">${esc(res.engine_mode || "deepseek_live")}${res.latency_ms ? ` · ${res.latency_ms} ms` : ""}</span>
          </div>
          <h4 class="c-headline" style="font-size:15.5px;margin:8px 0 8px;">${esc(a.headline || "")}</h4>
          <p class="c-summary" style="white-space:pre-line;line-height:1.68;">${esc(a.synthesis || "")}</p>

          ${(a.evidence_points || []).length ? `
            <div style="margin-top:12px;">
              <strong style="font-size:12.5px;color:var(--pine);">一、核心支撑证据（源于 HLG 底库）</strong>
              <ul style="margin:6px 0 0 18px;padding:0;font-size:13px;display:grid;gap:4px;">
                ${a.evidence_points.map((pt) => `<li>${esc(pt)}</li>`).join("")}
              </ul>
            </div>` : ""}

          ${(a.counter_and_blindspots || []).length ? `
            <div style="margin-top:12px;">
              <strong style="font-size:12.5px;color:var(--red);">二、反证、失效前提与盲区提示</strong>
              <ul style="margin:6px 0 0 18px;padding:0;font-size:13px;display:grid;gap:4px;">
                ${a.counter_and_blindspots.map((pt) => `<li>${esc(pt)}</li>`).join("")}
              </ul>
            </div>` : ""}

          ${(a.next_actions || []).length ? `
            <div style="margin-top:12px;">
              <strong style="font-size:12.5px;color:var(--ink);">三、下一步可验证动作 / 停止条件</strong>
              <ul style="margin:6px 0 0 18px;padding:0;font-size:13px;display:grid;gap:4px;">
                ${a.next_actions.map((pt) => `<li>${esc(pt)}</li>`).join("")}
              </ul>
            </div>` : ""}

          ${a.honest_gap_note ? `<div class="gap-banner" style="margin-top:10px;"><strong>待补一手数据：</strong>${esc(a.honest_gap_note)}</div>` : ""}
        </div>

        ${rels.length ? `
          <div style="margin-top:12px;">
            <strong style="font-size:12.5px;color:var(--muted);">可穿透核验的引用 HLG 逻辑边（点击查看 Rationale τ 与原文）：</strong>
            <div class="ev-chip-list" style="margin-top:6px;">
              ${rels.map((r) => `
                <button type="button" class="ev-chip" data-open-rel="${esc(r.rel_id)}">
                  <span style="color:${esc(r.rel_color || "#1c3d35")};font-weight:700;">[${esc(r.rel_cn || r.relation_type)}]</span>
                  <span>${esc(r.source_cn)} → ${esc(r.target_cn)}</span>
                  <span style="color:var(--subtle);">· ${esc(r.entity_name || r.evidence_grade || "")}</span>
                </button>`).join("")}
            </div>
          </div>` : ""}

        ${(blocks.length || ents.length) ? `
          <div class="btn-row" style="margin-top:10px;">
            ${blocks.map((b) => `<button type="button" class="btn-secondary" data-jump-track-topic="${esc(b.track_id)}|${esc(b.stage_id)}|${esc(b.topic_id)}">直达结论：${esc(b.topic_title)} ↗</button>`).join("")}
            ${ents.map((e) => `<button type="button" class="btn-secondary" data-open-entity="${esc(e.entity_id)}">公司档案：${esc(e.name)} ↗</button>`).join("")}
          </div>` : ""}
      </div>`;
  }

  function renderIntakeForm(tab, res, loading) {
    return `
      <p style="margin:0 0 12px;font-size:13px;color:var(--muted);">投入外部文章、研究文件、跨行业案例或您的个人观点。系统将由 <strong>DeepSeek 原生抽取 8 类 HLG 逻辑边入库</strong>，同步完成常规影响分析与跨领域「发现潜在联系」；无合理联系时诚实拒连。</p>
      <form class="form-stack" data-submit-intake>
        <input type="hidden" name="channel" value="${tab === "file" ? "manual_file" : tab === "url" ? "manual_url" : tab === "note" ? "personal_note" : "manual_text"}" />
        ${tab === "file" ? `<label>选择文件（支持 PDF / DOCX / MD / TXT，≤ 30 MB）<input type="file" name="file" accept=".pdf,.docx,.md,.txt,.json" required /></label>` : ""}
        ${tab === "url" ? `<label>网页链接 URL<input type="url" name="source_url" required placeholder="https://..." /></label>` : ""}
        <label>标题（可选）<input name="title" placeholder="${tab === "note" ? "例如：关于 AI4M 中试收费模式的直觉假设" : "例如：某精密制造通过共担中试锁定大客户案例"}" /></label>
        ${tab !== "file" ? `<label>${tab === "note" ? "您的个人观点或直觉假设（系统自动标注为内部观点，与核实事实隔离）" : "正文内容 / 案例摘录"}<textarea name="text" ${tab === "url" ? "" : "required"} placeholder="${tab === "url" ? "如目标网页需登录，也可直接粘贴正文兜底" : "粘贴完整案例、新闻、会议纪要或观点…"}"></textarea></label>` : ""}
        <div class="diff-grid">
          <label>分析范围
            <select name="track_scope">
              <option value="all">全议题自动扫描 & 发现潜在联系（推荐）</option>
              <option value="ai">仅针对：AI 与价值创造</option>
              <option value="studio">仅针对：Venture Studio</option>
              <option value="ai4m">仅针对：AI4M 材料科学</option>
            </select>
          </label>
          <label>深度联系挖掘
            <select name="run_latent">
              <option value="true">开启跨领域「发现潜在联系 + 诚实拒连」</option>
              <option value="false">仅做常规影响分析</option>
            </select>
          </label>
        </div>
        <div class="btn-row" style="flex-wrap:wrap;">
          <button type="submit" class="btn-pine" ${loading ? "disabled" : ""}>${loading ? "DeepSeek 正在抽取 HLG 逻辑边并跨议题比对…" : "开始分析、抽取 HLG 并比对现有研究"}</button>
          ${tab !== "note" ? `<button type="button" class="btn-decide" data-intake-to-new-track ${loading ? "disabled" : ""}>🚀 据此文档新建独立研究议题</button>` : ""}
        </div>
      </form>
      ${res ? renderIntakeResult(res) : ""}`;
  }

  function renderIntakeResult(res) {
    const ext = res.extracted_hlg;
    const imp = res.impact;
    const lat = res.latent_connection;
    const warn = res.warning;
    return `
      <div style="margin-top:18px;border-top:1px solid var(--border);padding-top:14px;">
        ${warn ? `<div class="gap-banner" style="margin-bottom:10px;">${esc(warn)}</div>` : ""}
        ${ext && (ext.edges || []).length ? `
          <div class="c-block" style="padding:14px 16px;border-left:3px solid var(--pine);">
            <div class="c-block-head">
              <strong style="color:var(--pine);">Step 1 · 原生 HLG 逻辑边自动抽取入库（+${ext.extracted_count || ext.edges.length} 条）</strong>
              <span class="status-pill supported">${ext.mode === "deepseek_live" ? "DeepSeek 实时抽取" : "本地结构化抽取"}</span>
            </div>
            <div class="ev-chip-list" style="margin-top:8px;">
              ${(ext.edges || []).map((e, i) => {
                const rid = (ext.rel_ids || [])[i] || "";
                return `
                  <button type="button" class="ev-chip" ${rid ? `data-open-rel="${esc(rid)}"` : ""}>
                    <span style="color:var(--pine);font-weight:700;">[${esc(e.relation_type)}]</span>
                    <span>${esc(e.source_cn)} → ${esc(e.target_cn)}</span>
                    <span style="color:var(--subtle);">· ${esc(e.evidence_grade || "")}</span>
                  </button>`;
              }).join("")}
            </div>
          </div>` : ""}
        ${imp ? `
          <div class="c-block" style="padding:14px 16px;">
            <div class="c-block-head">
              <strong>Step 2 · 常规动态影响分析：${esc(SROS.impactLabel(imp.classification))}</strong>
              <span class="status-pill ${imp.alerted ? "challenged" : "gap"}">${imp.alerted ? "已生成待审草案" : "无实质影响 · 已静默归档"}</span>
            </div>
            <p class="c-summary">${esc(imp.reason)}</p>
            ${imp.proposal ? `<div class="btn-row" style="margin-top:10px;"><button type="button" class="btn-pine" data-open-inbox>前往「变化提醒」审阅 Diff 与确认 ↗</button></div>` : ""}
          </div>` : ""}
        ${lat ? (
          lat.connected ? `
            <div class="latent-box">
              <div class="c-block-head">
                <strong style="color:var(--pine);">Step 3 · 发现深层潜在联系 · 机制同构度 ${Math.round((lat.analogy_score || 0.8) * 100)}%</strong>
                <span class="status-pill supported">通过 3 道防牵强门禁</span>
              </div>
              <dl class="hyp-dl" style="margin-top:8px;">
                <div><dt>提炼的底层机制</dt><dd><strong>${esc(lat.extracted_mechanism)}</strong></dd></div>
                <div><dt>命中目标议题锚点</dt><dd>${esc(lat.target_anchor)}</dd></div>
                <div><dt>深层机制映射路径</dt><dd>${esc(lat.reasoning_path)}</dd></div>
                <div><dt>带来的研究启发</dt><dd>${esc(lat.research_insight)}</dd></div>
                <div><dt style="color:var(--red);">不可直接照搬的差异边界</dt><dd>${esc(lat.difference_boundary)}</dd></div>
              </dl>
              ${lat.target_track ? `<div class="btn-row" style="margin-top:12px;"><button type="button" class="btn-pine" data-jump-track-topic="${esc(lat.target_track)}||${esc(lat.target_topic || "")}">直达命中议题查看 ↗</button></div>` : ""}
            </div>` : `
            <div class="latent-box honest-reject">
              <div class="c-block-head">
                <strong style="color:var(--ink);">Step 3 · 未发现与现有议题的合理深层联系（诚实拒连）</strong>
                <span class="status-pill gap">防牵强门禁生效</span>
              </div>
              <dl class="hyp-dl" style="margin-top:8px;">
                <div><dt>已比对议题范围</dt><dd>${esc((lat.checked_tracks || []).join(" / "))}</dd></div>
                <div><dt>内容机制评估</dt><dd>${esc(lat.extracted_mechanism)}</dd></div>
                <div><dt>不建立关联的明确原因</dt><dd>${esc(lat.rejection_reason)}</dd></div>
                <div><dt>建议处理方式</dt><dd>${esc(lat.suggested_action)}</dd></div>
              </dl>
            </div>`
        ) : ""}
        <div class="c-block" style="margin-top:12px;padding:12px 14px;background:#f4faf7;border-color:#b8d4c8;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:13px;color:var(--pine);">想把这篇材料直接展开成独立研究台？</strong>
              <div style="font-size:12px;color:var(--muted);margin-top:2px;">自动基于本次文档与已抽 HLG 生成新顶层问题、3 阶段四段论据、正反假设、显式分歧与行动提案</div>
            </div>
            <button type="button" class="btn-pine" style="padding:6px 13px;font-size:12.5px;" data-intake-result-to-track>🚀 据此文档新建独立研究议题 →</button>
          </div>
        </div>
      </div>`;
  }

  SROS.COPILOT_STARTERS = STARTER_QUESTIONS;

  SROS.renderPerspectiveDrawer = function (ov) {
    const items = ov.items || [];
    const loading = ov.loading;
    const offline = SROS.api.isOffline();
    return `
      <p style="margin:0 0 12px;font-size:13px;color:var(--muted);">围绕当前议题扫描尚未覆盖的经济学、产业组织与管理学理论盲区（结合底库 16 战略域真实覆盖薄弱点），生成正交候选新视角。经您点击「采纳」后才会正式写入议题树。</p>
      ${loading ? `<div class="theory-card"><h4>DeepSeek 正在扫描当前议题 16 战略域薄弱点与理论框架…</h4><p>请稍候片刻。</p></div>` : (
        items.length ? items.map((p) => `
          <article class="c-block">
            <div class="c-block-head">
              <span class="tc-tag">${esc(p.framework_name)}</span>
              <span class="status-pill supported">候选新视角</span>
            </div>
            <h4 class="c-headline" style="font-size:15px;">${esc(p.title)}</h4>
            <p class="c-summary"><strong>盲区原因：</strong>${esc(p.blindspot_reason)}</p>
            <p class="c-summary" style="margin-top:6px;"><strong>决策价值：</strong>${esc(p.decision_value)}</p>
            <div style="margin-top:8px;font-size:12.5px;color:var(--pine);">
              <strong>建议新增追问：</strong>
              <ul style="margin:4px 0 0 18px;padding:0;">${(p.proposed_questions || []).map((q) => `<li>${esc(q)}</li>`).join("")}</ul>
            </div>
            ${offline ? "" : `
              <div class="btn-row" style="margin-top:12px;">
                <button type="button" class="btn-pine" data-adopt-perspective="${esc(p.suggestion_id)}">采纳为新子议题</button>
                <button type="button" class="btn-secondary" data-dismiss-perspective="${esc(p.suggestion_id)}">暂不采纳（防重复推荐）</button>
              </div>`}
          </article>`).join("") : `<p style="color:var(--subtle);">暂无新的待审视角建议。</p>`
      )}`;
  };

  const PIPELINE_STEPS_META = [
    { step: 1, key: "preclean_frame", label: "① 预清洗与意图/立题解析" },
    { step: 2, key: "hlg_extract_recall", label: "② 全量 1,032 篇后端 HLG 大库提取与对照" },
    { step: 3, key: "tree_hypotheses", label: "③ 3 阶段问题树与正反假设拆解" },
    { step: 4, key: "evidence_conflicts", label: "④ 证据锚定与显式分歧/红军挑刺" },
    { step: 5, key: "proposals_commit", label: "⑤ 行动提案与止损线综合" },
  ];

  function renderPipelineProgress(stepsState, finalResult, errMsg) {
    const map = stepsState || {};
    return `
      <div class="dr-pipeline-box" aria-live="polite">
        <div class="dr-pipeline-head">
          <strong style="color:var(--pine);font-size:14px;">🧬 5 步全流程自动化深度研究流水线</strong>
          <span class="status-pill ${errMsg ? "challenged" : (finalResult ? "supported" : "contested")}">
            ${errMsg ? "执行中断" : (finalResult ? `✓ 全部完成 · ${finalResult.hlg_count || 0} 条 HLG · ${finalResult.topic_count || 0} 子题` : "实时执行中…")}
          </span>
        </div>
        <div class="dr-step-list">
          ${PIPELINE_STEPS_META.map((m) => {
            const st = map[m.step] || { status: "pending" };
            const icon = st.status === "done" ? "✓" : (st.status === "running" ? "⏳" : "○");
            return `
              <div class="dr-step-item is-${esc(st.status || "pending")}">
                <span class="dr-step-dot">${icon}</span>
                <div style="flex:1;min-width:0;">
                  <div class="dr-step-top">
                    <strong>${esc(m.label)}</strong>
                    ${st.duration_ms !== undefined ? `<span class="dr-step-ms">${st.duration_ms} ms</span>` : ""}
                  </div>
                  <div class="dr-step-msg">${esc(st.summary || st.message || "等待前置步骤完成…")}</div>
                </div>
              </div>`;
          }).join("")}
        </div>
        ${errMsg ? `<div class="gap-banner" style="margin-top:10px;"><strong>错误：</strong>${esc(errMsg)}</div>` : ""}
        ${finalResult ? `
          <div class="dr-done-banner">
            <div>
              <strong>✓ 已生成准 AI4M 高密度研究台「${esc(finalResult.name || "")}」</strong>
              <div style="font-size:12px;color:var(--muted);margin-top:3px;">
                挂载 <strong>${finalResult.hlg_count || 0}</strong> 条 Rationale-τ HLG 边 ·
                <strong>${finalResult.stage_count || 3}</strong> 阶段 × <strong>${finalResult.topic_count || 7}</strong> 问+结子题（含 L2 下钻） ·
                <strong>${finalResult.conflict_count || 3}</strong> 组可拍板分歧 ·
                <strong>${finalResult.proposal_count || 2}</strong> 项行动提案
              </div>
            </div>
            <div class="btn-row">
              <button type="button" class="btn-pine" data-jump-deep-track="${esc(finalResult.track_id)}|${esc(finalResult.stage_id || "")}|${esc(finalResult.topic_id || "")}|conclusions">进入研究台精读 →</button>
              <button type="button" class="btn-secondary" data-jump-deep-track="${esc(finalResult.track_id)}|${esc(finalResult.stage_id || "")}|${esc(finalResult.topic_id || "")}|trace">查看论证过程与 HLG 溯源 🧬</button>
            </div>
          </div>` : ""}
      </div>`;
  }

  SROS.renderNewTrackDrawer = function (ov) {
    const o = ov || {};
    const loading = Boolean(o.loading);
    const mode = o.newTrackMode || "question"; // question | document
    const docs = o.attachedDocs || [];
    const showPipeline = Boolean(o.pipelineSteps || o.pipelineResult || o.pipelineError);
    const isDeep = o.deepResearch !== false;

    return `
      <div class="subtabs" style="margin-bottom:12px;">
        <button type="button" class="subtab-btn ${mode === "question" ? "active" : ""}" data-switch-nt-mode="question" ${loading ? "disabled" : ""}>💡 提出新研究问题（可选附文档）</button>
        <button type="button" class="subtab-btn ${mode === "document" ? "active" : ""}" data-switch-nt-mode="document" ${loading ? "disabled" : ""}>📄 投入文档 → 自动立题并全流程深研</button>
      </div>

      ${showPipeline ? renderPipelineProgress(o.pipelineSteps, o.pipelineResult, o.pipelineError) : ""}

      <form class="form-stack" data-submit-new-track>
        <input type="hidden" name="mode" value="${esc(mode)}" />
        ${mode === "question" ? `
          <div class="theory-card" style="margin-bottom:4px;">
            <h4>从零发起深度研究（直接提取 1,032 篇 / 17,833 边后端 HLG 大库 + 完整论证过程）</h4>
            <p>输入研究问题后，系统自动执行 <strong>5 步深研流水线</strong>：通过中英双语锚点直接从 <strong>1,032 篇后端 HLG 文献库（17,833 条逻辑边，含全量 997 篇战略信号库）</strong> 平衡提取正向验证与反证约束边（底库缺口才显式标「模型推断/待补一手数据」），产出 3 阶段 × 7 道问+结子题（含 L2 下钻）、四段式论据、正反假设、显式分歧与行动提案。</p>
          </div>
          <label>研究问题简称（显示在首页卡片和顶部导航栏）
            <input name="name" required value="${esc(o.draftName || "")}" placeholder="例如：具身智能工业落地 / 固态电池量产拐点" />
          </label>
          <label>核心战略追问（用一句清晰的话问出您最想搞清楚的问题）
            <textarea name="question" required rows="2" placeholder="例如：具身智能在工厂结构化场景中，何时能真正算平 ROI 替代人工？">${esc(o.draftQuestion || "")}</textarea>
          </label>
          <div class="diff-grid">
            <label>分类标签
              <input name="tag" value="${esc(o.draftTag || "深研新议题")}" />
            </label>
            <label>初始直觉判断（可选 · 留空由系统归纳）
              <input name="short_verdict" value="${esc(o.draftVerdict || "")}" placeholder="例如：工业结构化场景先行，通用场景受制于可靠性" />
            </label>
          </div>
          <label>核心待拍板问题（可选）
            <input name="decision_line" value="${esc(o.draftDecision || "")}" placeholder="战略待决：应优先切入本体整机、核心零部件还是数据平台？" />
          </label>
        ` : `
          <div class="theory-card" style="margin-bottom:4px;border-left:3.5px solid var(--pine);">
            <h4>拖入文档作检索探针 → 直接提取 1,032 篇后端 HLG 大库并自动立题深研</h4>
            <p>支持直接拖拽或上传 <strong>Word (.docx) / PDF (.pdf) / Markdown (.md) / TXT (.txt)</strong>（本地版与在线网页版均原生解析）。无需手动敲字，默认以<strong>全量 1,032 篇 / 17,833 边后端 HLG 数据库</strong>为主源提取跨机构实证，同时将上传文档作为问题探针与局部对照。</p>
          </div>
        `}

        <div class="c-block" style="padding:12px 14px;background:#faf9f5;margin:2px 0;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
            <strong style="font-size:13px;color:var(--pine);">📎 ${mode === "document" ? "直接拖入或上传文档（支持 Word / PDF / TXT / Markdown，免敲字）" : "附带参考文档（可选 · 拖入 Word / PDF / TXT / MD 将自动切换免输入立题）"}</strong>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button type="button" class="act-chip" data-nt-load-sample="0" ${loading ? "disabled" : ""}>试玩样文1：AI多步成本</button>
              <button type="button" class="act-chip" data-nt-load-sample="1" ${loading ? "disabled" : ""}>试玩样文2：Studio三本账</button>
              <button type="button" class="act-chip" data-nt-load-sample="2" ${loading ? "disabled" : ""}>试玩样文3：AI4M表征</button>
            </div>
          </div>

          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:8px;">
            <label class="s2-file-drop" data-drop-target="sros-nt-file-input" style="flex:1;padding:15px 14px;margin:0;">
              <input type="file" id="sros-nt-file-input" multiple accept=".docx,.pdf,.txt,.md,.markdown,.json,.csv" style="display:none;" />
              <div style="font-size:13.5px;font-weight:700;color:var(--pine);">📂 拖拽文件到此处，或点击选择上传（Word .docx / PDF / TXT / Markdown）</div>
              <div style="font-size:11.5px;color:var(--muted);font-weight:400;margin-top:3px;">自动提取文档正文 + 零 LLM 确定性预清洗门禁 + 自动提炼顶层研究问题与 HLG 逻辑图谱</div>
            </label>
          </div>

          ${docs.length ? `
            <div class="s2-queue-list" style="margin:0 0 10px;">
              ${docs.map((d, i) => {
                const pc = d.preclean || {};
                const vCls = pc.verdict === "pass" ? "supported" : (pc.verdict === "caution" ? "contested" : "challenged");
                const fmt = String(d.doc_format || (d.name || "").split(".").pop() || "DOC").toUpperCase();
                const chars = (d.text || "").length;
                return `
                  <div class="s2-queue-item">
                    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                      <span class="tc-tag" style="font-size:10.5px;padding:1px 6px;">${esc(fmt)}</span>
                      <strong style="font-size:12.5px;">${i + 1}. ${esc(d.name)}</strong>
                      <span style="font-size:11px;color:var(--subtle);">已提取 ${chars.toLocaleString()} 字</span>
                      <span class="status-pill ${vCls}">预检 ${pc.quality_score ?? 85} 分 · 封顶 ${esc(pc.recommended_grade || d.evidence_grade || "B-机构自报")}</span>
                      <button type="button" class="act-chip" style="margin-left:auto;color:var(--red);" data-nt-rm-doc="${i}">移除</button>
                    </div>
                    <div style="font-size:11.5px;color:var(--muted);margin-top:4px;line-height:1.45;word-break:break-word;">正文预览：${esc((d.text || "").replace(/\s+/g, " ").slice(0, 110))}${(d.text || "").length > 110 ? "…" : ""}</div>
                    ${(pc.flags || []).length ? `<div class="s2-flag-list">${pc.flags.map((f) => `<span class="s2-flag ${esc(f.severity)}">⚑ ${esc(f.label)}</span>`).join("")}</div>` : ""}
                  </div>`;
              }).join("")}
            </div>` : ""}

          <details class="stage-fold" style="margin:0;" ${o.pasteDocText ? "open" : ""}>
            <summary>▸ 或直接粘贴文档正文（可选，上传文件时无需填写）</summary>
            <div style="display:grid;gap:6px;margin-top:8px;">
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <input type="text" name="paste_doc_title" value="${esc(o.pasteDocTitle || "")}" placeholder="粘贴文档标题（可选）" style="flex:1;min-width:160px;" />
                <select name="paste_doc_grade" style="width:136px;">
                  <option value="B-机构自报">B-机构自报</option>
                  <option value="A-已核实事实">A-已核实事实</option>
                  <option value="C-第三方估算">C-第三方估算</option>
                  <option value="D-内部观点">D-内部观点</option>
                </select>
              </div>
              <textarea name="paste_doc_text" rows="3" placeholder="若不想上传文件，也可直接粘贴研报摘录、访谈纪要、BP 或行业案例正文…">${esc(o.pasteDocText || "")}</textarea>
            </div>
          </details>
        </div>

        ${mode === "document" ? `
          <details class="stage-fold" style="margin:0;" ${(o.draftName || o.draftQuestion) ? "open" : ""}>
            <summary>▸ 高级：自定义议题名称或核心追问（可选 · 留空由系统全自动从文档提炼）</summary>
            <div class="diff-grid" style="margin-top:8px;">
              <label>自定义议题简称（可选）
                <input name="name" value="${esc(o.draftName || "")}" placeholder="留空则自动提炼简洁议题名" />
              </label>
              <label>自定义核心追问（可选）
                <input name="question" value="${esc(o.draftQuestion || "")}" placeholder="留空则自动提炼可证伪顶层追问？" />
              </label>
            </div>
          </details>` : ""}

        <div class="c-block" style="padding:10px 14px;background:#f3faf6;border-color:#b8d4c8;margin:2px 0;">
          <label style="margin:0;display:grid;gap:5px;">
            <span style="font-size:12.5px;font-weight:700;color:var(--pine);">🕸️ HLG 逻辑图谱提取来源（已接入全量 1,032 篇文献 / 17,833 条 HLG 边）</span>
            <select name="hlg_source_mode" style="padding:7px 10px;border:1px solid var(--pine);border-radius:8px;background:#fff;font-size:12.5px;color:var(--ink);">
              <option value="corpus_997_primary" ${(o.hlgSourceMode || "corpus_997_primary") === "corpus_997_primary" ? "selected" : ""}>🎯 直接从 1,032 篇后端 HLG 大库提取为主（推荐 · 10–12 条跨机构大库边 + 最多 3 条文档对照边）</option>
              <option value="corpus_997_only" ${o.hlgSourceMode === "corpus_997_only" ? "selected" : ""}>📚 仅从 1,032 篇后端 HLG 大库提取（上传文档仅作问题识别与双语检索探针，不抽取单篇边）</option>
              <option value="doc_and_corpus_blend" ${o.hlgSourceMode === "doc_and_corpus_blend" ? "selected" : ""}>⚖️ 上传文档 Stage 2 + 1,032 篇后端大库均衡融合（适合深度解剖特定公司 BP）</option>
            </select>
          </label>
        </div>

        ${mode === "question" ? `
          <label style="display:flex;align-items:center;gap:8px;flex-direction:row;cursor:pointer;background:var(--pine-soft);padding:10px 12px;border-radius:10px;color:var(--pine);font-weight:600;">
            <input type="checkbox" name="deep_research" value="true" ${isDeep ? "checked" : ""} style="width:auto;" />
            <span>🚀 启动全流程深度研究（直接提取 1,032 篇后端 HLG 大库 + 3 阶段四段论据 + 显式分歧 + 行动提案，推荐）</span>
          </label>` : `<input type="hidden" name="deep_research" value="true" />`}

        <div class="btn-row">
          <button type="submit" class="btn-pine" ${loading ? "disabled" : ""}>
            ${loading ? "⏳ 正在执行 5 步全流程深度研究流水线…" : (mode === "document" ? "🚀 一键提取文档 HLG、问题与论证过程并建站 →" : "🚀 启动全流程深度研究并建站 →")}
          </button>
          <button type="button" class="btn-secondary" data-close-overlay>关闭</button>
        </div>
      </form>`;
  };

  SROS.renderNewTopicDrawer = function (ov) {
    const stages = (SROS.state.trackData && SROS.state.trackData.stages) || [];
    const targetStageId = ov.stageId || SROS.state.stageId;
    return `
      <form class="form-stack" data-submit-new-topic="${esc(ov.trackId)}">
        <div class="theory-card" style="margin-bottom:4px;">
          <h4>在该阶段新增一个一级子问题（问 + 结 + 拆解逻辑）</h4>
          <p>请直接写出明确带问号的「核心问题」与一句话「初步结论」，系统会自动将其挂入该阶段的思维导图分支。</p>
        </div>
        <label>归属一级阶段
          <select name="stage_id" required>
            ${stages.map((s) => `<option value="${esc(s.stage_id)}" ${s.stage_id === targetStageId ? "selected" : ""}>${esc(s.code)} ${esc(s.label)}</option>`).join("")}
          </select>
        </label>
        <label>1. 核心问题（问 · 建议用问句，以「？」结尾）
          <input name="title" required placeholder="例如：AI 生成材料的专利归属与 FTO 侵权风险该如何界定？" />
        </label>
        <label>2. 一句话初步结论 / 假设（结 · 直接说判断）
          <textarea name="headline" rows="2" required placeholder="例如：当前缺乏司法判例，核心在于合同里是否明确约定训练数据与衍生专利归属"></textarea>
        </label>
        <label>3. 拆解逻辑维度（为什么在该阶段拆出这一支？）
          <input name="split_dimension" value="合规与产权补充维度" placeholder="例如：法律合规侧 / 供应链成本侧 / 竞品替代侧" />
        </label>
        <div class="btn-row">
          <button type="submit" class="btn-pine">添加一级子问题</button>
          <button type="button" class="btn-secondary" data-close-overlay>取消</button>
        </div>
      </form>`;
  };

  SROS.renderExportDrawer = function (ov) {
    const offline = SROS.api.isOffline();
    return `
      <p style="margin:0 0 14px;font-size:13px;color:var(--muted);">可将当前全部已确认研究判断、三大议题 HLG 依据、冲突矩阵与待补一手数据清单导出为可独立发送的离线文件。</p>
      ${offline ? `<div class="theory-card"><h4>当前已在离线只读快照中</h4><p>如需重新导出最新 Word 简报或刷新快照，请在本地启动服务后操作。</p></div>` : `
        <div class="diff-grid">
          <div class="c-block">
            <h4 style="margin:0 0 6px;color:var(--pine);">1. 单文件离线交互 HTML 快照</h4>
            <p class="c-summary" style="margin-bottom:12px;">零依赖单个 HTML 文件，发给老板或外部伙伴双击即开，保留三大议题与全量 1,032 篇 / 17,833 条 HLG 多跳。</p>
            <button type="button" class="btn-pine" data-run-export="html_snapshot">生成并下载 HTML 快照</button>
          </div>
          <div class="c-block">
            <h4 style="margin:0 0 6px;color:var(--pine);">2. 规范排版 Word 战略简报（.docx）</h4>
            <p class="c-summary" style="margin-bottom:12px;">一键汇总三大议题总览、6 条交叉验证、待审变化与一手数据缺口，直接用于会议传阅。</p>
            <button type="button" class="btn-pine" data-run-export="docx_brief">生成并下载 Word 简报</button>
          </div>
        </div>
        ${ov.lastExport ? `<div class="theory-card" style="margin-top:12px;"><h4>导出成功：${esc(ov.lastExport.filename)}</h4><p>文件大小：${(ov.lastExport.size_bytes / 1024).toFixed(1)} KB · <a href="${esc(ov.lastExport.download_url)}" target="_blank">点击立即下载 ↗</a></p></div>` : ""}`}`;
  };
})();
