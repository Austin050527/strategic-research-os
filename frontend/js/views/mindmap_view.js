/* Interactive Horizontal Mind Map View (v5.2) — Question + Conclusion Dual Clarity, Explicit MECE Decomposition Logic & Inline Drill/Decision */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  function ensureMindMapState() {
    if (!SROS.state.mmCollapsed) SROS.state.mmCollapsed = {};
    if (!SROS.state.mmZoom) SROS.state.mmZoom = 0.92;
    if (!SROS.state.mmFilter) SROS.state.mmFilter = "all"; // all | undecided | decided | stopped
    if (!SROS.state.mmDisplay) SROS.state.mmDisplay = "mindmap"; // mindmap | outline
  }

  function countDescendants(allTopics, parentId) {
    const kids = allTopics.filter((t) => t.parent_topic_id === parentId);
    let total = kids.length;
    for (const k of kids) total += countDescendants(allTopics, k.topic_id);
    return total;
  }

  function matchesFilter(topic, filter) {
    if (filter === "all") return true;
    if (filter === "decided") return Boolean(topic.active_decision);
    if (filter === "undecided") return !topic.active_decision;
    if (filter === "stopped") return Boolean(topic.drill_stopped);
    return true;
  }

  function summarizeChildrenLogic(kids) {
    const dims = kids.map((k) => (k.split_dimension || "").trim()).filter(Boolean);
    if (!dims.length) return "";
    return dims.slice(0, 3).join(" ｜ ");
  }

  function renderTopicMindNode(topic, allTopics, activeTopicId, trackId) {
    const collapsed = Boolean(SROS.state.mmCollapsed[topic.topic_id]);
    const kids = allTopics.filter((t) => t.parent_topic_id === topic.topic_id);
    const descCount = countDescendants(allTopics, topic.topic_id);
    const dec = topic.active_decision;
    const isAct = topic.topic_id === activeTopicId;
    const depth = topic.depth || 1;
    const filter = SROS.state.mmFilter || "all";
    const dimmed = !matchesFilter(topic, filter);
    const statusCls = dec ? "is-decided" : (topic.drill_stopped ? "is-stopped" : `is-${topic.status || "contested"}`);

    return `
      <div class="mm-branch mm-topic-branch" data-mm-branch="${esc(topic.topic_id)}">
        <div class="mm-card mm-topic-card treemap-node ${statusCls} ${isAct ? "active" : ""} ${topic.drill_stopped ? "stopped" : ""} ${dimmed ? "is-dimmed" : ""}"
          data-mm-node-id="${esc(topic.topic_id)}"
          data-mm-parent-id="${esc(topic.parent_topic_id || topic.stage_id)}"
          data-mm-edge-state="${dec ? "decided" : (topic.drill_stopped ? "stopped" : "normal")}"
          data-mm-dimmed="${dimmed ? "1" : "0"}">
          <div class="mm-card-meta">
            <span class="depth-pill ${topic.drill_stopped ? "stopped" : ""}">L${depth} · ${esc(topic.code)}</span>
            ${topic.split_dimension ? `<span class="mm-logic-pill" title="拆解逻辑：${esc(topic.split_dimension)}">↳ ${esc(topic.split_dimension)}</span>` : ""}
            <span class="mm-meta-right">
              ${dec
                ? `<span class="decision-badge done" style="font-size:10.5px;padding:1px 7px;">✓ 已拍板</span>`
                : `<span class="decision-badge" style="font-size:10.5px;padding:1px 7px;">待拍板</span>`}
              ${topic.drill_stopped ? `<span class="mm-stop-tag" title="已人为停止下钻">⏹ 收口</span>` : ""}
            </span>
          </div>

          <div class="mm-qa-block">
            <div class="mm-q-row">
              <span class="qa-badge q">问</span>
              <button type="button" class="mm-q-text" data-select-topic="${esc(topic.topic_id)}" title="点击进入单题精读">${esc(topic.title)}</button>
            </div>
            <div class="mm-a-row">
              <span class="qa-badge a">结</span>
              <div class="mm-a-text">${esc(topic.short_verdict || "待补充一句核心结论")}</div>
            </div>
          </div>

          ${dec ? `<div class="mm-dec-line">⚡ 拍板：${esc(dec.choice_label)}</div>` : ""}

          <div class="mm-card-actions">
            <button type="button" class="mm-act-btn primary" data-select-topic="${esc(topic.topic_id)}">精读详情 →</button>
            <button type="button" class="mm-act-btn decide ${dec ? "done" : ""}"
              data-open-decision="${esc(trackId)}|topic|${esc(topic.topic_id)}|${esc(topic.code + ' ' + topic.title)}">⚡ ${dec ? "改拍板" : "拍板"}</button>
            ${!topic.drill_stopped ? `
              <button type="button" class="mm-act-btn drill"
                data-open-subtopic="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}">+ 拆解</button>
              <button type="button" class="mm-act-btn stop"
                data-open-stop-drill="${esc(topic.topic_id)}|${esc(topic.code)}|${esc(topic.title)}|${depth}" title="在此停止下钻并收口">⏹ 收口</button>
            ` : `
              <button type="button" class="mm-act-btn" data-reopen-drill="${esc(topic.topic_id)}" title="重新开放下钻">↻ 重开</button>
            `}
            ${kids.length ? `
              <button type="button" class="mm-collapse-btn" data-mm-toggle="${esc(topic.topic_id)}" title="${collapsed ? "展开下级子问题" : "收起下级子问题"}">
                ${collapsed ? `+${descCount} ▸` : `− 收起`}
              </button>` : ""}
          </div>
        </div>

        ${kids.length && !collapsed ? `
          <div class="mm-children">
            ${kids.map((ch) => renderTopicMindNode(ch, allTopics, activeTopicId, trackId)).join("")}
          </div>` : ""}
      </div>`;
  }

  function renderStageMindNode(stage, allTopics, activeTopicId, trackId) {
    const collapsed = Boolean(SROS.state.mmCollapsed[stage.stage_id]);
    const l1Topics = allTopics.filter((t) => t.stage_id === stage.stage_id && !t.parent_topic_id);
    const totalInStage = allTopics.filter((t) => t.stage_id === stage.stage_id).length;
    const decidedInStage = allTopics.filter((t) => t.stage_id === stage.stage_id && t.active_decision).length;
    const logicPreview = stage.split_rationale || summarizeChildrenLogic(l1Topics);

    return `
      <div class="mm-branch mm-stage-branch treemap-stage" data-mm-branch="${esc(stage.stage_id)}">
        <div class="mm-card mm-stage-card"
          data-mm-node-id="${esc(stage.stage_id)}"
          data-mm-parent-id="__root__">
          <div class="mm-card-meta">
            <span class="mm-stage-code">${esc(stage.code)} ${esc(stage.label)}</span>
            <span class="mm-meta-right" style="font-size:11px;color:var(--subtle);">${totalInStage}题${decidedInStage ? ` · 已拍${decidedInStage}` : ""}</span>
          </div>

          <div class="mm-qa-block">
            <div class="mm-q-row">
              <span class="qa-badge q">问</span>
              <div class="mm-q-text static">${esc(stage.question || stage.label)}</div>
            </div>
            <div class="mm-a-row">
              <span class="qa-badge a">结</span>
              <div class="mm-a-text">${esc(stage.short_verdict || "待补充本阶段结论")}</div>
            </div>
          </div>

          ${logicPreview ? `
            <div class="mm-stage-logic" title="${esc(logicPreview)}">
              <strong>🧭 拆解逻辑：</strong>${esc(logicPreview.length > 58 ? logicPreview.slice(0, 58) + "…" : logicPreview)}
            </div>` : ""}

          <div class="mm-card-actions">
            <button type="button" class="mm-act-btn drill" data-open-new-topic-stage="${esc(trackId)}|${esc(stage.stage_id)}">+ 加一级子题</button>
            ${l1Topics.length ? `
              <button type="button" class="mm-collapse-btn" data-mm-toggle="${esc(stage.stage_id)}">
                ${collapsed ? `+${totalInStage} ▸` : `− 收起`}
              </button>` : ""}
          </div>
        </div>

        ${l1Topics.length && !collapsed ? `
          <div class="mm-children">
            ${l1Topics.map((t) => renderTopicMindNode(t, allTopics, activeTopicId, trackId)).join("")}
          </div>` : ""}
      </div>`;
  }

  function renderCompactOutline(stages, allTopics, activeTopicId, trackId) {
    function renderBranch(parentId) {
      const kids = allTopics.filter((t) => t.parent_topic_id === parentId);
      if (!kids.length) return "";
      return `<div class="treemap-branch">${kids.map((ch) => renderOutlineNode(ch)).join("")}</div>`;
    }
    function renderOutlineNode(t) {
      const dec = t.active_decision;
      const isAct = t.topic_id === activeTopicId;
      const depth = t.depth || 1;
      const filter = SROS.state.mmFilter || "all";
      const dimmed = !matchesFilter(t, filter);
      return `
        <div>
          <div class="treemap-node ${isAct ? "active" : ""} ${t.drill_stopped ? "stopped" : ""} ${dimmed ? "is-dimmed" : ""}">
            <div style="flex:1;min-width:240px;">
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
                <span class="depth-pill ${t.drill_stopped ? "stopped" : ""}">L${depth} · ${esc(t.code)}${t.drill_stopped ? " · ⏹ 已收口" : ""}</span>
                ${t.split_dimension ? `<span class="mm-logic-pill">↳ ${esc(t.split_dimension)}</span>` : ""}
                ${dec ? `<span class="decision-badge done" style="font-size:11px;padding:1px 8px;">✓ ${esc(dec.choice_label)}</span>` : `<span class="decision-badge" style="font-size:11px;padding:1px 8px;">待拍板</span>`}
              </div>
              <div class="mm-q-row" style="margin-bottom:3px;"><span class="qa-badge q">问</span><strong style="font-size:13.5px;color:var(--ink);">${esc(t.title)}</strong></div>
              <div class="mm-a-row"><span class="qa-badge a">结</span><span style="font-size:12.5px;color:var(--pine);">${esc(t.short_verdict)}</span></div>
            </div>
            <div class="btn-row">
              ${!t.drill_stopped ? `
                <button type="button" class="act-chip" data-open-subtopic="${esc(t.topic_id)}|${esc(t.code)}|${esc(t.title)}|${depth}">+ 拆解</button>
                <button type="button" class="act-chip" data-open-stop-drill="${esc(t.topic_id)}|${esc(t.code)}|${esc(t.title)}|${depth}">⏹ 收口</button>
              ` : `<button type="button" class="act-chip" data-reopen-drill="${esc(t.topic_id)}">↻ 重开</button>`}
              <button type="button" class="btn-decide ${dec ? "done" : ""}" style="padding:4px 9px;font-size:11.5px;"
                data-open-decision="${esc(trackId)}|topic|${esc(t.topic_id)}|${esc(t.code + ' ' + t.title)}">⚡ ${dec ? "改拍板" : "拍板"}</button>
              <button type="button" class="btn-pine" style="padding:4px 10px;font-size:11.5px;" data-select-topic="${esc(t.topic_id)}">精读 →</button>
            </div>
          </div>
          ${renderBranch(t.topic_id)}
        </div>`;
    }
    return stages.map((st) => {
      const l1s = allTopics.filter((t) => t.stage_id === st.stage_id && !t.parent_topic_id);
      return `
        <div class="treemap-stage">
          <div class="treemap-stage-head">
            <div style="flex:1;">
              <strong style="font-size:14px;color:var(--pine);">${esc(st.code)} ${esc(st.label)}</strong>
              <div style="font-size:12.5px;color:var(--ink);margin-top:2px;"><span class="qa-badge q">问</span> ${esc(st.question)}</div>
              <div style="font-size:12px;color:var(--pine);margin-top:2px;"><span class="qa-badge a">结</span> ${esc(st.short_verdict)}</div>
              ${st.split_rationale ? `<div style="font-size:11.5px;color:var(--muted);margin-top:3px;"><strong>🧭 拆解逻辑：</strong>${esc(st.split_rationale)}</div>` : ""}
            </div>
            <button type="button" class="act-chip" data-open-new-topic-stage="${esc(trackId)}|${esc(st.stage_id)}">+ 新增一级子题</button>
          </div>
          <div style="display:flex;flex-direction:column;gap:10px;">${l1s.map((t) => renderOutlineNode(t)).join("")}</div>
        </div>`;
    }).join("");
  }

  SROS.renderMindMapTab = function renderMindMapTab(tr, stages, allTopics, activeTopicId) {
    ensureMindMapState();
    const trackId = tr.track_id;
    const decidedCnt = allTopics.filter((t) => t.active_decision).length;
    const stoppedCnt = allTopics.filter((t) => t.drill_stopped).length;
    const maxDepth = Math.max(1, ...allTopics.map((t) => t.depth || 1));
    const zoom = SROS.state.mmZoom || 0.92;
    const filter = SROS.state.mmFilter || "all";
    const display = SROS.state.mmDisplay || "mindmap";
    const showGuide = Boolean(SROS.state.mmShowGuide);
    const railVisible = Boolean(SROS.state.mmShowRail);
    const trackDec = tr.active_decision;

    return `
      <div class="mm-shell">
        <div class="mm-toolbar">
          <div class="mm-tb-group">
            <div class="mm-seg" role="group" aria-label="视图切换">
              <button type="button" class="mm-seg-btn ${display === "mindmap" ? "active" : ""}" data-mm-display="mindmap">🧠 思维导图</button>
              <button type="button" class="mm-seg-btn ${display === "outline" ? "active" : ""}" data-mm-display="outline">📋 清单大纲</button>
            </div>
            <span class="mm-stats-pill">${allTopics.length} 题 · 深至 L${maxDepth} · 已拍 ${decidedCnt} · 收口 ${stoppedCnt}</span>
          </div>

          <div class="mm-tb-group">
            <button type="button" class="mm-pill-btn ${filter === "all" ? "active" : ""}" data-mm-filter="all">全部</button>
            <button type="button" class="mm-pill-btn ${filter === "undecided" ? "active" : ""}" data-mm-filter="undecided">待拍板</button>
            <button type="button" class="mm-pill-btn ${filter === "decided" ? "active" : ""}" data-mm-filter="decided">已拍板</button>
            <button type="button" class="mm-pill-btn ${filter === "stopped" ? "active" : ""}" data-mm-filter="stopped">已收口</button>
          </div>

          <div class="mm-tb-group">
            ${display === "mindmap" ? `
              <button type="button" class="mm-pill-btn" data-mm-expand="all" title="展开全部分支">全部展开</button>
              <button type="button" class="mm-pill-btn" data-mm-expand="l1" title="只展开到一级子问题">只看一级</button>
              <span class="mm-zoom-group">
                <button type="button" class="mm-zoom-btn" data-mm-zoom="out" aria-label="缩小">−</button>
                <span class="mm-zoom-val">${Math.round(zoom * 100)}%</span>
                <button type="button" class="mm-zoom-btn" data-mm-zoom="in" aria-label="放大">＋</button>
                <button type="button" class="mm-zoom-btn fit" data-mm-zoom="fit" title="自动缩放适配当前窗口">适配</button>
              </span>` : ""}
            <button type="button" class="mm-pill-btn ${showGuide ? "active" : ""}" data-mm-toggle-guide>🧭 怎么拆解子问题？</button>
            <button type="button" class="mm-pill-btn" data-mm-toggle-rail>${railVisible ? "隐藏目录栏" : "显示目录栏"}</button>
          </div>
        </div>

        ${showGuide ? `
          <div class="mm-guide-panel">
            <div class="mm-guide-item">
              <b>① 每个节点「问 + 结」双清</b>
              <span><span class="qa-badge q">问</span> 必须是带问号的具体疑问；<span class="qa-badge a">结</span> 必须是一句话直给判断，彻底杜绝模糊名词标题。</span>
            </div>
            <div class="mm-guide-item">
              <b>② 拆解逻辑显性挂在分支上</b>
              <span>每个阶段与子节点顶部都标明 <code>↳ 拆解逻辑</code>（如因果前提、流程卡点、财务毛利、红军反证），一眼看懂为什么这么拆。</span>
            </div>
            <div class="mm-guide-item">
              <b>③ 怎么加 / 怎么拆子问题？</b>
              <span>点任意节点的 <strong>「+ 拆解」</strong> 或阶段的 <strong>「+ 加一级子题」</strong>：可选 6 大 MECE 视角让 AI 拆出 3 题并一键批量采纳，也可手动添加。</span>
            </div>
            <div class="mm-guide-item">
              <b>④ 何时停止下钻？</b>
              <span>当问题已拆到可直接拍板或现场尽调的定量清单（如 <code>L3 1.1.1.1</code>），点击 <strong>「⏹ 在此停止下钻」</strong> 收口即可。</span>
            </div>
          </div>` : ""}

        ${display === "mindmap" ? `
          <div class="mm-viewport" id="sros-mm-viewport">
            <div class="mm-canvas-sizer" id="sros-mm-sizer">
              <div class="mm-canvas-scaler" id="sros-mm-scaler" style="transform:scale(${zoom});">
                <div class="mm-canvas-inner" id="sros-mm-inner">
                  <svg class="mm-svg-layer" id="sros-mm-svg" aria-hidden="true"></svg>
                  <div class="mm-tree-root">
                    <div class="mm-branch mm-root-branch">
                      <div class="mm-card mm-root-card" data-mm-node-id="__root__">
                        <div class="mm-card-meta">
                          <span class="mm-root-tag">${esc(tr.tag || "战略议题")}</span>
                          ${trackDec ? `<span class="decision-badge done" style="font-size:10.5px;padding:1px 7px;">✓ 总议题已拍板</span>` : `<span class="decision-badge" style="font-size:10.5px;padding:1px 7px;">总议题待拍板</span>`}
                        </div>
                        <h3 class="mm-root-name">${esc(tr.name)}</h3>
                        <div class="mm-root-q"><span class="qa-badge q-inv">总问</span> ${esc(tr.question)}</div>
                        <div class="mm-root-a"><span class="qa-badge a-inv">总结</span> ${esc(tr.short_verdict)}</div>
                        <div class="mm-card-actions" style="border-top-color:rgba(255,255,255,0.16);">
                          <button type="button" class="mm-act-btn decide ${trackDec ? "done" : ""}"
                            data-open-decision="${esc(trackId)}|track|${esc(trackId)}|${esc(tr.name + ' · ' + tr.decision_line)}">⚡ ${trackDec ? "改总拍板" : "拍板总议题"}</button>
                          <button type="button" class="mm-act-btn root-ghost" data-open-perspectives="${esc(trackId)}">+ 拓展盲区视角</button>
                        </div>
                      </div>
                      <div class="mm-children mm-stages-col">
                        ${stages.map((st) => renderStageMindNode(st, allTopics, activeTopicId, trackId)).join("")}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div class="mm-hint-bar">提示：按住画布空白处可拖拽平移 · 点卡片「问」或「精读详情」进入该节点完整正反论据 · 点「+ 拆解」按 MECE 视角无限向下拆题</div>
        ` : renderCompactOutline(stages, allTopics, activeTopicId, trackId)}
      </div>`;
  };

  SROS.drawMindMapEdges = function drawMindMapEdges() {
    const inner = document.getElementById("sros-mm-inner");
    const svg = document.getElementById("sros-mm-svg");
    const sizer = document.getElementById("sros-mm-sizer");
    if (!inner || !svg) return;

    const zoom = SROS.state.mmZoom || 0.92;
    const innerRect = inner.getBoundingClientRect();
    const w = inner.scrollWidth;
    const h = inner.scrollHeight;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(h));
    if (sizer) {
      sizer.style.width = `${Math.ceil(w * zoom)}px`;
      sizer.style.height = `${Math.ceil(h * zoom)}px`;
    }

    const nodeMap = new Map();
    inner.querySelectorAll("[data-mm-node-id]").forEach((el) => {
      nodeMap.set(el.getAttribute("data-mm-node-id"), el.getBoundingClientRect());
    });

    const paths = [];
    inner.querySelectorAll("[data-mm-parent-id]").forEach((childEl) => {
      const pid = childEl.getAttribute("data-mm-parent-id");
      const pRect = nodeMap.get(pid);
      if (!pRect) return;
      const cRect = childEl.getBoundingClientRect();
      const x1 = (pRect.right - innerRect.left) / zoom;
      const y1 = (pRect.top + pRect.height / 2 - innerRect.top) / zoom;
      const x2 = (cRect.left - innerRect.left) / zoom;
      const y2 = (cRect.top + cRect.height / 2 - innerRect.top) / zoom;
      const dx = Math.max(24, (x2 - x1) * 0.52);
      const state = childEl.getAttribute("data-mm-edge-state") || "normal";
      const isDim = childEl.getAttribute("data-mm-dimmed") === "1";
      const isRoot = pid === "__root__";
      const stroke = state === "decided" ? "#1c5d48" : (state === "stopped" ? "#b38a3e" : (isRoot ? "#4d6b61" : "#9eb3aa"));
      const strokeW = isRoot ? 2.2 : (state === "decided" ? 2.2 : 1.7);
      const dash = state === "stopped" ? ' stroke-dasharray="5 4"' : "";
      const opAttr = isDim ? ' opacity="0.22"' : "";
      paths.push(`<path d="M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${(x1 + dx).toFixed(1)} ${y1.toFixed(1)}, ${(x2 - dx).toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}" fill="none" stroke="${stroke}" stroke-width="${strokeW}"${dash}${opAttr} stroke-linecap="round" />`);
      paths.push(`<circle cx="${x2.toFixed(1)}" cy="${y2.toFixed(1)}" r="3.2" fill="${stroke}"${opAttr} />`);
    });
    svg.innerHTML = paths.join("");
  };

  const panState = { vp: null, dragging: false, startX: 0, startY: 0, sl: 0, st: 0, winBound: false };

  SROS.bindMindMapPan = function bindMindMapPan() {
    const vp = document.getElementById("sros-mm-viewport");
    if (!vp || vp.dataset.panBound) return;
    vp.dataset.panBound = "1";
    vp.addEventListener("mousedown", (e) => {
      if (e.target.closest("button, a, input, select, textarea")) return;
      panState.vp = vp;
      panState.dragging = true;
      vp.classList.add("grabbing");
      panState.startX = e.clientX;
      panState.startY = e.clientY;
      panState.sl = vp.scrollLeft;
      panState.st = vp.scrollTop;
    });
    vp.addEventListener("wheel", (e) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const cur = SROS.state.mmZoom || 0.92;
      const next = e.deltaY < 0 ? Math.min(1.3, +(cur + 0.08).toFixed(2)) : Math.max(0.5, +(cur - 0.08).toFixed(2));
      if (next !== cur) {
        SROS.state.mmZoom = next;
        SROS.renderApp();
      }
    }, { passive: false });
    if (!panState.winBound) {
      panState.winBound = true;
      window.addEventListener("mousemove", (e) => {
        if (!panState.dragging || !panState.vp) return;
        panState.vp.scrollLeft = panState.sl - (e.clientX - panState.startX);
        panState.vp.scrollTop = panState.st - (e.clientY - panState.startY);
      });
      window.addEventListener("mouseup", () => {
        if (!panState.dragging) return;
        panState.dragging = false;
        if (panState.vp) panState.vp.classList.remove("grabbing");
        panState.vp = null;
      });
    }
  };

  SROS.fitMindMapToViewport = function fitMindMapToViewport() {
    const vp = document.getElementById("sros-mm-viewport");
    const inner = document.getElementById("sros-mm-inner");
    if (!vp || !inner) return;
    const fitW = (vp.clientWidth - 28) / Math.max(1, inner.scrollWidth);
    const nextZoom = Math.min(1.05, Math.max(0.52, Number(fitW.toFixed(2))));
    SROS.state.mmZoom = nextZoom;
    SROS.renderApp();
  };
})();
