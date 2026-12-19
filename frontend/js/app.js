/* Main Application Controller v4.2 — Pure DeepSeek 6 Agents, Strategic Copilot, Full 9,290 HLG Explorer & Dual-Mode */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  function renderTopbar() {
    const ov = SROS.state.overview || { tracks: [], meta: {} };
    const tracks = ov.tracks || [];
    const pendingCnt = ov.meta?.total_pending_changes || 0;
    const offline = SROS.api.isOffline();
    const health = SROS.state.agentHealth || {};
    const anyLive = Boolean(health.llm_live);

    return `
      <header class="topbar">
        <div class="topbar-left">
          <button type="button" class="brand" data-go-overview>
            <span class="brand-mark">SR</span>
            <span>Strategic Research OS</span>
          </button>
          <nav class="nav-tabs" aria-label="战略议题导航">
            <button type="button" class="nav-tab ${SROS.state.page === "overview" ? "active" : ""}" data-go-overview>全局总览</button>
            ${tracks.map((tr) => `
              <button type="button" class="nav-tab ${SROS.state.page === "track" && SROS.state.trackId === tr.track_id ? "active" : ""}" data-enter-track="${esc(tr.track_id)}">
                <span>${esc(tr.name)}</span>
                ${tr.pending_changes > 0 ? `<span class="nav-dot">${tr.pending_changes}</span>` : ""}
              </button>`).join("")}
            <button type="button" class="nav-tab s2-nav-tab ${SROS.state.page === "hlg_stage2" ? "active" : ""}" data-open-stage2-studio="explorer|all">
              <span>🧬 HLG 工坊</span>
            </button>
          </nav>
        </div>
        <div class="topbar-right">
          <button type="button" class="tb-btn" data-open-search>检索 <span class="tb-kbd">⌘K</span></button>
          <button type="button" class="tb-btn primary" data-open-intake>+ 投入 / 问参谋</button>
          <button type="button" class="tb-btn ${pendingCnt > 0 ? "has-alert" : ""}" data-open-inbox>
            变化提醒${pendingCnt > 0 ? ` (${pendingCnt})` : ""}
          </button>
          <button type="button" class="tb-btn" data-open-corpus>底库</button>
          <button type="button" class="tb-btn" data-open-agent-config title="配置 DeepSeek / Gemini / OpenAI 6 大智能体接入">
            <i class="agent-dot ${anyLive ? "live" : "local"}"></i>
            <span>智能体</span>
          </button>
          <div class="mode-switch" role="group" aria-label="查看与编辑双态切换">
            <button type="button" class="mode-btn ${SROS.state.mode === "view" ? "active" : ""}" data-set-mode="view">查看</button>
            <button type="button" class="mode-btn ${SROS.state.mode === "edit" ? "active" : ""}" data-set-mode="edit">编辑</button>
          </div>
        </div>
      </header>`;
  }

  SROS.renderApp = function renderApp() {
    const root = document.getElementById("app");
    if (!root) return;
    const body = SROS.state.page === "overview"
      ? SROS.renderOverviewPage()
      : SROS.state.page === "hlg_stage2"
        ? (SROS.renderHlgStage2Page ? SROS.renderHlgStage2Page() : "")
        : SROS.renderTrackWorkspace();
    root.innerHTML = renderTopbar() + body;
    if (SROS.state.page === "track" && SROS.state.subtab === "treemap") {
      requestAnimationFrame(() => {
        if (SROS.drawMindMapEdges) SROS.drawMindMapEdges();
        if (SROS.bindMindMapPan) SROS.bindMindMapPan();
      });
    } else if (SROS.state.page === "hlg_stage2") {
      requestAnimationFrame(() => {
        if (SROS.bindStage2PanZoom) SROS.bindStage2PanZoom();
      });
    }
  };

  SROS.renderOverlay = function renderOverlay() {
    const root = document.getElementById("overlay-root");
    if (!root) return;
    const stack = SROS.state.overlayStack;
    if (!stack.length) {
      root.innerHTML = "";
      return;
    }
    const ov = stack[stack.length - 1];
    let inner = "";
    let wide = false;
    let isModal = false;

    if (ov.type === "evidence") { inner = SROS.renderEvidenceDrawer(ov); wide = true; }
    else if (ov.type === "relation") { inner = SROS.renderRelationDrawer(ov); wide = true; }
    else if (ov.type === "node") { inner = SROS.renderNodeDrawer(ov); wide = true; }
    else if (ov.type === "entity") { inner = SROS.renderEntityDrawer(ov); wide = true; }
    else if (ov.type === "doc") { inner = SROS.renderDocDrawer(ov); wide = true; }
    else if (ov.type === "cross_val") { inner = SROS.renderCrossValDrawer(ov); wide = true; }
    else if (ov.type === "corpus") { inner = SROS.renderCorpusDrawer(ov); wide = true; }
    else if (ov.type === "pin") inner = SROS.renderPinDrawer(ov);
    else if (ov.type === "inbox") { inner = SROS.renderInboxDrawer(ov); wide = true; }
    else if (ov.type === "history") { inner = SROS.renderHistoryDrawer(ov); wide = true; }
    else if (ov.type === "intake") { inner = SROS.renderIntakeDrawer(ov); wide = true; }
    else if (ov.type === "perspectives") inner = SROS.renderPerspectiveDrawer(ov);
    else if (ov.type === "rebuttal") { inner = SROS.renderRebuttalDrawer(ov); wide = true; }
    else if (ov.type === "agent_config") { inner = SROS.renderAgentConfigDrawer(ov); wide = true; }
    else if (ov.type === "decision") { inner = SROS.renderDecisionDrawer(ov); wide = true; }
    else if (ov.type === "decision_ledger") { inner = SROS.renderDecisionLedgerDrawer(ov); wide = true; }
    else if (ov.type === "new_subtopic") { inner = SROS.renderSubTopicDrawer(ov); wide = true; }
    else if (ov.type === "stop_drill") { inner = SROS.renderStopDrillDrawer(ov); }
    else if (ov.type === "new_track") inner = SROS.renderNewTrackDrawer(ov);
    else if (ov.type === "new_topic") inner = SROS.renderNewTopicDrawer(ov);
    else if (ov.type === "export") inner = SROS.renderExportDrawer(ov);
    else if (ov.type === "search") { inner = SROS.renderSearchModal(ov); wide = true; }
    else if (ov.type === "fullscreen_graph") {
      isModal = true;
      inner = SROS.renderHlgSvg(ov.relations || [], { width: 1180, fullscreen: true, fullLegend: true, maxEdges: 24 });
    }

    const trail = stack.length > 1 ? `
      <div class="drawer-trail">
        ${stack.map((s, i) => `
          ${i > 0 ? `<span style="color:var(--subtle);">›</span>` : ""}
          <button type="button" class="trail-btn" data-pop-trail="${i}">${esc(s.crumb || s.title || "层级")}</button>`).join("")}
      </div>` : "";

    root.innerHTML = `
      <div class="backdrop ${isModal ? "center" : ""}" data-backdrop-close>
        <aside class="${isModal ? "modal-box" : "drawer" + (wide ? " wide" : "")}" role="dialog" aria-modal="true" aria-label="${esc(ov.title || "详情抽屉")}">
          <div class="drawer-head">
            <div>
              <small>${esc(ov.kicker || "Strategic Research OS")}</small>
              <h3>${esc(ov.title || "")}</h3>
            </div>
            <button type="button" class="close-btn" data-close-overlay aria-label="关闭">×</button>
          </div>
          ${trail}
          <div class="drawer-body">${inner}</div>
        </aside>
      </div>`;
  };

  async function refreshCurrentView() {
    const [ov, health] = await Promise.all([SROS.api.getOverview(), SROS.api.getHealth()]);
    SROS.state.overview = ov;
    SROS.state.agentHealth = health || {};
    if (SROS.state.page === "track" && SROS.state.trackId) {
      SROS.state.trackData = await SROS.api.getTrack(SROS.state.trackId);
    }
    SROS.renderApp();
  }

  function syncHash() {
    const h = SROS.state.page === "track" && SROS.state.trackId
      ? `#/track/${encodeURIComponent(SROS.state.trackId)}/topic/${encodeURIComponent(SROS.state.topicId || "")}`
      : SROS.state.page === "hlg_stage2"
        ? "#/hlg-stage2"
        : "#/overview";
    if (window.location.hash !== h) {
      try { history.pushState(null, "", h); } catch (_) { window.location.hash = h; }
    }
  }

  async function reloadStage2Explorer() {
    const s2 = SROS.state.stage2;
    s2.loadingGraph = true;
    SROS.renderApp();
    try {
      s2.graphData = await SROS.api.queryStage2Graph({
        track_id: s2.trackId,
        org_group: s2.orgGroup,
        entity_id: s2.entityId,
        relation_types: s2.relTypes,
        q: s2.query,
        min_confidence: s2.minConfidence,
        max_per_layer: s2.maxPerLayer,
        mode: s2.clusterMode,
      });
    } finally {
      s2.loadingGraph = false;
      SROS.renderApp();
    }
  }

  async function openStage2Studio(subtab, trackId, skipHash) {
    const s2 = SROS.state.stage2;
    SROS.state.page = "hlg_stage2";
    if (subtab) s2.subtab = subtab;
    if (trackId && trackId !== "") s2.trackId = trackId;
    SROS.closeOverlays();
    if (!skipHash) syncHash();
    if (!s2.presets) {
      const pr = await SROS.api.getStage2Presets();
      s2.presets = pr.presets || [];
      s2.sampleDocs = pr.sample_docs || [];
    }
    if (s2.subtab === "explorer") {
      await reloadStage2Explorer();
    } else {
      SROS.renderApp();
    }
  }

  async function openTrack(trackId, stageId, topicId, skipHash, initialSubtab) {
    SROS.state.page = "track";
    SROS.state.trackId = trackId;
    SROS.state.companyPathFilter = "all";
    SROS.state.subtab = initialSubtab || "conclusions";
    SROS.state.editingTargetKey = null;
    SROS.state.trackData = await SROS.api.getTrack(trackId);
    const stages = SROS.state.trackData.stages || [];
    const topics = SROS.state.trackData.topics || [];
    let targetTopic = topicId ? topics.find((t) => t.topic_id === topicId) : null;
    let targetStage = stageId ? stages.find((s) => s.stage_id === stageId) : null;
    if (targetTopic && !targetStage) targetStage = stages.find((s) => s.stage_id === targetTopic.stage_id);
    if (!targetStage) targetStage = stages[0];
    if (!targetTopic && targetStage) targetTopic = topics.find((t) => t.stage_id === targetStage.stage_id && !t.parent_topic_id) || topics.find((t) => t.stage_id === targetStage.stage_id);
    SROS.state.stageId = targetStage?.stage_id || null;
    SROS.state.topicId = targetTopic?.topic_id || null;
    SROS.closeOverlays();
    if (!skipHash) syncHash();
    SROS.renderApp();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function openInbox(trackId) {
    const [pRes, sRes] = await Promise.all([
      SROS.api.getInbox("pending_review", trackId || ""),
      SROS.api.getSilentLogs(),
    ]);
    SROS.replaceOverlay({
      type: "inbox",
      kicker: "主动提醒与人工确认闸门",
      title: "重要研究变化收件箱（Diff 对照审阅）",
      crumb: "变化提醒",
      pending: pRes.items || [],
      silent: sRes.items || [],
      trackId: trackId || "",
    });
  }

  async function openCorpus(filters, preserveCompare) {
    const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
    const merged = {
      q: filters?.q !== undefined ? filters.q : (top?.type === "corpus" ? (top.q || "") : ""),
      domain_id: filters?.domain_id !== undefined ? filters.domain_id : (top?.type === "corpus" ? (top.domain_id || "") : ""),
      org_group: filters?.org_group !== undefined ? filters.org_group : (top?.type === "corpus" ? (top.org_group || "") : ""),
      relation_type: filters?.relation_type !== undefined ? filters.relation_type : (top?.type === "corpus" ? (top.relation_type || "") : ""),
      high_signal_only: filters?.high_signal_only !== undefined ? filters.high_signal_only : (top?.type === "corpus" ? Boolean(top.high_signal_only) : false),
      track_id: filters?.track_id !== undefined ? filters.track_id : (top?.type === "corpus" ? (top.track_id || "") : ""),
    };
    const [cRes, sRes] = await Promise.all([
      SROS.api.exploreCorpusFull(merged),
      SROS.api.listSources(),
    ]);
    SROS.replaceOverlay({
      type: "corpus",
      kicker: "底层 HLG 证据与逻辑库（按需探索，不干扰主结论阅读）",
      title: "全库图谱、机构对标与信号检索",
      crumb: "底库探索",
      corpusFull: cRes,
      sources: sRes.items || [],
      alert_logs: sRes.alert_logs || [],
      compareData: preserveCompare && top ? top.compareData : null,
      compareA: preserveCompare && top ? top.compareA : "",
      compareB: preserveCompare && top ? top.compareB : "",
      ...merged,
    });
  }

  async function openAgentConfig(testResult) {
    const config = await SROS.api.getAgentConfig();
    SROS.replaceOverlay({
      type: "agent_config",
      kicker: "纯大模型智能体热重载配置（DeepSeek / Gemini / OpenAI）",
      title: "6 大智能体运行态与大模型接入中心",
      crumb: "智能体配置",
      config,
      testResult: testResult || null,
    });
  }

  // ---- Global Click Delegation ----
  document.addEventListener("click", async (ev) => {
    const el = ev.target.closest("button, [data-jump-track-topic], [data-backdrop-close], [data-pick-svg-rel], [data-pick-svg-node], [data-s2-pick-node], [data-s2-pick-edge]");
    if (!el) return;

    if (el.hasAttribute("data-set-hlg-layout")) {
      SROS.state.hlgLayout = el.getAttribute("data-set-hlg-layout");
      SROS.renderApp();
      if (SROS.state.overlayStack.length) SROS.renderOverlay();
      return;
    }
    if (el.hasAttribute("data-open-stage2-studio")) {
      const [sub, tid] = (el.getAttribute("data-open-stage2-studio") || "explorer|all").split("|");
      await openStage2Studio(sub || "explorer", tid || "all");
      return;
    }
    if (el.hasAttribute("data-s2-subtab")) {
      const sub = el.getAttribute("data-s2-subtab");
      SROS.state.stage2.subtab = sub;
      if (sub === "explorer" && !SROS.state.stage2.graphData) await reloadStage2Explorer();
      else SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-set-layout")) {
      const [scope, lay] = el.getAttribute("data-s2-set-layout").split("|");
      if (scope === "builder") SROS.state.stage2.batchLayout = lay;
      else { SROS.state.stage2.layout = lay; SROS.state.stage2.panX = 0; SROS.state.stage2.panY = 0; SROS.state.stage2.zoom = 1; }
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-set-cluster")) {
      SROS.state.stage2.clusterMode = el.getAttribute("data-s2-set-cluster");
      SROS.state.stage2.selectedNodeKey = null;
      SROS.state.stage2.selectedEdgeId = null;
      await reloadStage2Explorer();
      return;
    }
    if (el.hasAttribute("data-s2-zoom")) {
      const act = el.getAttribute("data-s2-zoom");
      const s2 = SROS.state.stage2;
      if (act === "in") s2.zoom = Math.min(2.4, +(s2.zoom * 1.18).toFixed(2));
      else if (act === "out") s2.zoom = Math.max(0.45, +(s2.zoom * 0.85).toFixed(2));
      else { s2.zoom = 1; s2.panX = 0; s2.panY = 0; }
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-pick-node")) {
      const [scope, key] = el.getAttribute("data-s2-pick-node").split("|");
      if (scope === "builder") { SROS.state.stage2.batchSelectedNode = key; SROS.state.stage2.batchSelectedEdge = null; }
      else { SROS.state.stage2.selectedNodeKey = key; SROS.state.stage2.selectedEdgeId = null; }
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-pick-edge")) {
      const [scope, rid] = el.getAttribute("data-s2-pick-edge").split("|");
      if (scope === "builder") { SROS.state.stage2.batchSelectedEdge = rid; SROS.state.stage2.batchSelectedNode = null; }
      else { SROS.state.stage2.selectedEdgeId = rid; SROS.state.stage2.selectedNodeKey = null; }
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-clear-focus")) {
      const scope = el.getAttribute("data-s2-clear-focus");
      if (scope === "builder") { SROS.state.stage2.batchSelectedNode = null; SROS.state.stage2.batchSelectedEdge = null; }
      else { SROS.state.stage2.selectedNodeKey = null; SROS.state.stage2.selectedEdgeId = null; }
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-apply-search")) {
      const inp = document.getElementById("s2-q-input");
      SROS.state.stage2.query = inp ? inp.value.trim() : "";
      SROS.state.stage2.selectedNodeKey = null;
      await reloadStage2Explorer();
      return;
    }
    if (el.hasAttribute("data-s2-export")) {
      const [fmt, scope] = el.getAttribute("data-s2-export").split("|");
      if (SROS.exportStage2Artifact) SROS.exportStage2Artifact(fmt, scope);
      SROS.toast(`✓ 已导出 HLG Stage 2 ${fmt.toUpperCase()}`);
      return;
    }
    if (el.hasAttribute("data-s2-pick-schema")) {
      SROS.state.stage2.schemaId = el.getAttribute("data-s2-pick-schema");
      SROS.state.stage2.customLevels = null;
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-toggle-schema-edit")) {
      SROS.state.stage2.customSchemaOpen = !SROS.state.stage2.customSchemaOpen;
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-load-samples") || el.hasAttribute("data-s2-load-and-run-demo")) {
      const autoRun = el.hasAttribute("data-s2-load-and-run-demo");
      const s2 = SROS.state.stage2;
      if (!s2.presets) {
        const pr = await SROS.api.getStage2Presets();
        s2.presets = pr.presets || [];
        s2.sampleDocs = pr.sample_docs || [];
      }
      const loaded = [];
      for (const sd of s2.sampleDocs || []) {
        const pc = await SROS.api.precleanStage2(sd.name, sd.text, sd.evidence_grade);
        loaded.push({ ...sd, preclean: pc });
      }
      s2.docQueue = loaded;
      SROS.renderApp();
      SROS.toast(`✓ 已加载 ${loaded.length} 篇高信号示例并完成预清洗门禁体检`);
      if (autoRun && loaded.length) {
        s2.runningBatch = true;
        SROS.renderApp();
        try {
          s2.batchResult = await SROS.api.runStage2Batch({
            schema_id: s2.schemaId,
            documents: s2.docQueue,
            track_ids: s2.batchTargetTracks,
            max_edges_per_doc: 4,
            persist: false,
          });
          s2.batchSelectedNode = null;
          s2.batchSelectedEdge = null;
          SROS.toast(`✓ Stage 2 批量建图完成：生成 ${s2.batchResult.merged_graph?.edges?.length || 0} 条逻辑边`);
        } finally {
          s2.runningBatch = false;
          SROS.renderApp();
        }
      }
      return;
    }
    if (el.hasAttribute("data-s2-clear-queue")) {
      SROS.state.stage2.docQueue = [];
      SROS.state.stage2.batchResult = null;
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-rm-doc")) {
      const idx = Number(el.getAttribute("data-s2-rm-doc"));
      SROS.state.stage2.docQueue.splice(idx, 1);
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-s2-run-batch")) {
      const s2 = SROS.state.stage2;
      if (!s2.docQueue.length || s2.runningBatch) return;
      s2.runningBatch = true;
      SROS.renderApp();
      try {
        const customSchema = s2.customLevels ? { schema_id: s2.schemaId, hierarchy_levels: s2.customLevels } : null;
        s2.batchResult = await SROS.api.runStage2Batch({
          schema_id: s2.schemaId,
          custom_schema: customSchema,
          documents: s2.docQueue,
          track_ids: s2.batchTargetTracks,
          max_edges_per_doc: 5,
          persist: false,
        });
        s2.batchSelectedNode = null;
        s2.batchSelectedEdge = null;
        SROS.toast(`✓ HLG Stage 2 建图完成：抽取 ${s2.batchResult.merged_graph?.nodes?.length || 0} 节点 / ${s2.batchResult.merged_graph?.edges?.length || 0} 边`);
      } catch (err) {
        SROS.toast(`Stage 2 建图失败：${err.message}`, true);
      } finally {
        s2.runningBatch = false;
        SROS.renderApp();
      }
      return;
    }
    if (el.hasAttribute("data-s2-commit-batch")) {
      const s2 = SROS.state.stage2;
      if (!s2.batchResult) return;
      try {
        const cr = await SROS.api.commitStage2Batch(s2.batchResult, s2.batchTargetTracks);
        s2.batchResult.committed = true;
        s2.batchResult.commit_info = cr;
        s2.graphData = null; // refresh explorer next time
        SROS.toast(`✓ 已融合入库 ${cr.persisted_docs || 0} 篇文档与 ${cr.persisted_relations || 0} 条 HLG 逻辑边！`);
        SROS.renderApp();
      } catch (err) {
        SROS.toast(`入库失败：${err.message}`, true);
      }
      return;
    }

    // ---- Entry 2: HLG Stage 2 Studio -> One-Click Deep Research Track ----
    if (el.hasAttribute("data-s2-to-deep-track")) {
      const s2 = SROS.state.stage2;
      if (!s2.batchResult || !(s2.batchResult.merged_graph?.edges || []).length) {
        SROS.toast("请先运行 Stage 2 建图后再生成新研究议题", true);
        return;
      }
      await launchDeepResearchFlow({
        mode: "stage2_bundle",
        stage2_result: s2.batchResult,
        schema_id: s2.schemaId || "v22_strategic",
        hlg_source_mode: "doc_and_corpus_blend",
      }, { newTrackMode: "document", hlgSourceMode: "doc_and_corpus_blend", attachedDocs: (s2.batchResult.documents || []).map((d) => ({ id: d.id, name: d.name, text: d.raw_text || d.text_preview || "", evidence_grade: d.evidence_grade, preclean: d.preclean })) });
      return;
    }

    function snapshotNewTrackDraft(ov) {
      if (!ov) return;
      const f = document.querySelector("form[data-submit-new-track]");
      if (!f) return;
      const getVal = (nm) => { const inp = f.querySelector(`[name="${nm}"]`); return inp ? String(inp.value || "") : null; };
      const nv = getVal("name"); if (nv !== null) ov.draftName = nv;
      const qv = getVal("question"); if (qv !== null) ov.draftQuestion = qv;
      const tv = getVal("tag"); if (tv !== null) ov.draftTag = tv;
      const sv = getVal("short_verdict"); if (sv !== null) ov.draftVerdict = sv;
      const dv = getVal("decision_line"); if (dv !== null) ov.draftDecision = dv;
      const pt = getVal("paste_doc_title"); if (pt !== null) ov.pasteDocTitle = pt;
      const px = getVal("paste_doc_text"); if (px !== null) ov.pasteDocText = px;
      const hm = getVal("hlg_source_mode"); if (hm !== null) ov.hlgSourceMode = hm;
    }

    // ---- Entry 1 Dual-Mode New Track Drawer Controls ----
    if (el.hasAttribute("data-switch-nt-mode")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.type === "new_track") {
        snapshotNewTrackDraft(top);
        top.newTrackMode = el.getAttribute("data-switch-nt-mode");
        SROS.renderOverlay();
      }
      return;
    }
    if (el.hasAttribute("data-nt-load-sample")) {
      const idx = Number(el.getAttribute("data-nt-load-sample"));
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.type === "new_track") {
        snapshotNewTrackDraft(top);
        let samples = SROS.state.stage2.sampleDocs || [];
        if (!samples.length) {
          const pr = await SROS.api.getStage2Presets();
          SROS.state.stage2.presets = pr.presets || [];
          SROS.state.stage2.sampleDocs = pr.sample_docs || [];
          samples = SROS.state.stage2.sampleDocs;
        }
        const sd = samples[idx];
        if (sd) {
          const pc = await SROS.api.precleanStage2(sd.name, sd.text, sd.evidence_grade || "B-机构自报");
          top.attachedDocs = top.attachedDocs || [];
          if (!top.attachedDocs.some((x) => x.name === sd.name)) {
            top.attachedDocs.push({ id: sd.id, name: sd.name, text: sd.text, evidence_grade: pc.recommended_grade, preclean: pc });
          }
          SROS.toast(`✓ 已加载样文「${sd.name.slice(0, 18)}」（预检 ${pc.quality_score} 分）`);
          SROS.renderOverlay();
        }
      }
      return;
    }
    if (el.hasAttribute("data-nt-rm-doc")) {
      const idx = Number(el.getAttribute("data-nt-rm-doc"));
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.attachedDocs) {
        snapshotNewTrackDraft(top);
        top.attachedDocs.splice(idx, 1);
        SROS.renderOverlay();
      }
      return;
    }
    if (el.hasAttribute("data-jump-deep-track")) {
      const [tid, sid, tpid, sub] = el.getAttribute("data-jump-deep-track").split("|");
      SROS.closeOverlays();
      await openTrack(tid, sid || null, tpid || null, false, sub || "conclusions");
      return;
    }

    // ---- Entry 3: Intake Form / Result -> One-Click New Deep Research Track ----
    if (el.hasAttribute("data-intake-to-new-track")) {
      const formEl = el.closest("form[data-submit-intake]");
      if (!formEl) return;
      const fd = new FormData(formEl);
      const docs = [];
      const fileInp = formEl.querySelector('input[type="file"]');
      if (fileInp && fileInp.files && fileInp.files.length) {
        try {
          const parsed = await SROS.api.parseStage2File(fileInp.files[0]);
          if (!String(parsed.text || "").trim()) {
            SROS.toast(parsed.warning || "未能从该文件中提取到有效正文内容", true);
            return;
          }
          docs.push({ id: `in-up-${Date.now()}`, name: parsed.name || fileInp.files[0].name, text: parsed.text || "", evidence_grade: parsed.preclean?.recommended_grade || "B-机构自报", preclean: parsed.preclean });
        } catch (err) {
          SROS.toast(`解析上传文件失败：${err.message}`, true);
          return;
        }
      } else {
        const title = String(fd.get("title") || "").trim();
        const text = String(fd.get("text") || "").trim();
        if (!text && !title) {
          SROS.toast("请先填写标题/正文或选择文档后再新建研究议题", true);
          return;
        }
        const pc = await SROS.api.precleanStage2(title || "投入材料", text || title, "B-机构自报");
        docs.push({ id: `in-txt-${Date.now()}`, name: title || `投入材料_${text.slice(0, 14)}`, text: text || title, evidence_grade: pc.recommended_grade, preclean: pc });
      }
      await launchDeepResearchFlow({ mode: "document", documents: docs }, { newTrackMode: "document", attachedDocs: docs });
      return;
    }
    if (el.hasAttribute("data-intake-result-to-track")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const lastDoc = top?.lastIntakeDoc;
      const res = top?.result;
      const docs = [];
      // Always prefer persisted fulltext (critical when Intake submitted an uploaded PDF/DOCX or fetched URL!)
      if (!SROS.api.isOffline() && res?.intake?.doc_id) {
        try {
          const ft = await SROS.api.getDocFulltext(res.intake.doc_id);
          if (ft && String(ft.text || ft.excerpt || "").trim()) {
            const pc = await SROS.api.precleanStage2(ft.title || "投入文档", ft.text || ft.excerpt || "", ft.evidence_grade || "B-机构自报");
            docs.push({ id: ft.doc_id, name: ft.title, text: ft.text || ft.excerpt || "", evidence_grade: pc.recommended_grade, preclean: pc });
          }
        } catch (_) {}
      }
      if (!docs.length && res?.intake?.text && String(res.intake.text).trim()) {
        const pc = await SROS.api.precleanStage2(res.intake.title || "投入文档", res.intake.text, res.intake.evidence_grade || "B-机构自报");
        docs.push({ id: res.intake.doc_id || `in-off-${Date.now()}`, name: res.intake.title || "投入文档", text: res.intake.text, evidence_grade: pc.recommended_grade, preclean: pc });
      }
      if (!docs.length && lastDoc && String(lastDoc.text || "").trim()) {
        const pc = lastDoc.preclean || await SROS.api.precleanStage2(lastDoc.name || "投入文档", lastDoc.text, lastDoc.evidence_grade || "B-机构自报");
        docs.push({ ...lastDoc, evidence_grade: pc.recommended_grade, preclean: pc });
      }
      if (!docs.length && res?.extracted_hlg?.edges?.length) {
        docs.push({ id: `in-hlg-${Date.now()}`, name: res.extracted_hlg.edges[0].source_cn || "投入文档", text: res.extracted_hlg.edges.map((e) => e.explanation_cn || `${e.source_cn}->${e.target_cn}`).join("\n"), evidence_grade: "B-机构自报" });
      }
      if (!docs.length) { SROS.toast("未找到可转化为新议题的文档内容", true); return; }
      await launchDeepResearchFlow({ mode: "intake_doc", hlg_source_mode: "corpus_997_primary", documents: docs }, { newTrackMode: "document", hlgSourceMode: "corpus_997_primary", attachedDocs: docs });
      return;
    }
    if (el.hasAttribute("data-deepen-rm-doc")) {
      const idx = Number(el.getAttribute("data-deepen-rm-doc"));
      const df = document.querySelector("form[data-submit-deepen-track]");
      if (df && SROS.state.deepenDraft) {
        SROS.state.deepenDraft.focusHint = String(df.querySelector('[name="focus_hint"]')?.value || "");
        SROS.state.deepenDraft.mode = String(df.querySelector('[name="deepen_mode"]')?.value || "add_stage");
        SROS.state.deepenDraft.pasteText = String(df.querySelector('[name="paste_doc_text"]')?.value || "");
      }
      if (SROS.state.deepenDraft?.docs) {
        SROS.state.deepenDraft.docs.splice(idx, 1);
        SROS.renderApp();
      }
      return;
    }

    if (el.hasAttribute("data-backdrop-close") && ev.target === el) { SROS.closeOverlays(); return; }
    if (el.hasAttribute("data-auth-logout")) {
      await SROS.api.logoutAccess();
      SROS.closeOverlays();
      renderAuthLockScreen("您已主动锁定当前会话，请输入口令重新进入。");
      return;
    }
    if (el.hasAttribute("data-close-overlay")) { SROS.closeOverlays(); return; }
    if (el.hasAttribute("data-pop-trail")) { SROS.popOverlayTo(Number(el.getAttribute("data-pop-trail"))); return; }
    if (el.hasAttribute("data-go-overview")) { SROS.state.page = "overview"; SROS.closeOverlays(); syncHash(); await refreshCurrentView(); return; }
    if (el.hasAttribute("data-dismiss-guide")) { SROS.state.guideDismissed = true; SROS.renderApp(); return; }
    if (el.hasAttribute("data-enter-track")) { await openTrack(el.getAttribute("data-enter-track")); return; }
    if (el.hasAttribute("data-enter-track-mindmap")) {
      await openTrack(el.getAttribute("data-enter-track-mindmap"), null, null, false, "treemap");
      return;
    }
    if (el.hasAttribute("data-open-new-topic-stage")) {
      const [tid, sid] = el.getAttribute("data-open-new-topic-stage").split("|");
      SROS.replaceOverlay({ type: "new_topic", kicker: "问题树 · 新增一级子问题", title: "在该阶段新增一个一级子问题（问 + 结）", crumb: "新增一级子题", trackId: tid, stageId: sid });
      return;
    }
    if (el.hasAttribute("data-mm-toggle")) {
      const nid = el.getAttribute("data-mm-toggle");
      SROS.state.mmCollapsed = SROS.state.mmCollapsed || {};
      SROS.state.mmCollapsed[nid] = !SROS.state.mmCollapsed[nid];
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-mm-display")) {
      SROS.state.mmDisplay = el.getAttribute("data-mm-display");
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-mm-filter")) {
      SROS.state.mmFilter = el.getAttribute("data-mm-filter");
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-mm-expand")) {
      const mode = el.getAttribute("data-mm-expand");
      SROS.state.mmCollapsed = {};
      if (mode === "l1") {
        for (const t of SROS.state.trackData?.topics || []) {
          if (!t.parent_topic_id) SROS.state.mmCollapsed[t.topic_id] = true;
        }
      }
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-mm-zoom")) {
      const act = el.getAttribute("data-mm-zoom");
      if (act === "fit") {
        if (SROS.fitMindMapToViewport) SROS.fitMindMapToViewport();
        return;
      }
      const cur = SROS.state.mmZoom || 0.92;
      const next = act === "in" ? Math.min(1.3, +(cur + 0.1).toFixed(2)) : Math.max(0.5, +(cur - 0.1).toFixed(2));
      SROS.state.mmZoom = next;
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-mm-toggle-guide")) {
      SROS.state.mmShowGuide = !SROS.state.mmShowGuide;
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-mm-toggle-rail")) {
      SROS.state.mmShowRail = !SROS.state.mmShowRail;
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-jump-track-topic")) {
      const [tid, sid, tpid] = el.getAttribute("data-jump-track-topic").split("|");
      await openTrack(tid, sid || null, tpid || null);
      return;
    }
    if (el.hasAttribute("data-set-mode")) { SROS.state.mode = el.getAttribute("data-set-mode"); SROS.state.editingTargetKey = null; SROS.renderApp(); return; }
    if (el.hasAttribute("data-toggle-stop")) { SROS.state.showStopCondition = !SROS.state.showStopCondition; SROS.renderApp(); return; }
    if (el.hasAttribute("data-select-stage")) {
      const sid = el.getAttribute("data-select-stage");
      SROS.state.stageId = sid;
      const firstTopic = (SROS.state.trackData?.topics || []).find((t) => t.stage_id === sid && !t.parent_topic_id) || (SROS.state.trackData?.topics || []).find((t) => t.stage_id === sid);
      if (firstTopic) SROS.state.topicId = firstTopic.topic_id;
      syncHash();
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-select-topic")) {
      const tid = el.getAttribute("data-select-topic");
      const tp = (SROS.state.trackData?.topics || []).find((t) => t.topic_id === tid);
      if (tp) SROS.state.stageId = tp.stage_id;
      SROS.state.topicId = tid;
      SROS.state.subtab = "conclusions";
      SROS.state.editingTargetKey = null;
      syncHash();
      SROS.renderApp();
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }

    // ---- v5.0 / v5.1 Executive Decisions, Semantic Options, Tree Map, NBA Red-Team & Safe Delete ----
    if (el.hasAttribute("data-filter-company-path")) {
      SROS.state.companyPathFilter = el.getAttribute("data-filter-company-path");
      SROS.renderApp();
      return;
    }
    if (el.hasAttribute("data-delete-custom-track")) {
      const tid = el.getAttribute("data-delete-custom-track");
      if (!window.confirm("确认删除该自定义试错研究问题及其下级子题？")) return;
      await SROS.api.deleteCustomTrack(tid);
      SROS.toast("已安全清理自定义研究问题");
      SROS.state.page = "overview";
      await refreshCurrentView();
      return;
    }
    if (el.hasAttribute("data-delete-custom-topic")) {
      const tpid = el.getAttribute("data-delete-custom-topic");
      if (!window.confirm("确认删除该自定义子问题及其下级嵌套节点？")) return;
      const cur = (SROS.state.trackData?.topics || []).find((t) => t.topic_id === tpid);
      const fallbackParent = cur?.parent_topic_id || null;
      await SROS.api.deleteCustomTopic(tpid);
      SROS.toast("已安全删除该自定义子问题");
      await openTrack(SROS.state.trackId, SROS.state.stageId, fallbackParent);
      return;
    }
    if (el.hasAttribute("data-nba-redteam")) {
      const parts = el.getAttribute("data-nba-redteam").split("|");
      const tid = parts[0] || "";
      const mode = parts.length >= 3 ? parts[parts.length - 1] : "red_team";
      const title = parts.length >= 3 ? parts.slice(1, -1).join("|") : (parts[1] || "");
      const q = mode === "red_team"
        ? `请对「${title}」发起红军挑刺：找出最容易被忽略的反例、失效前提与盲区。`
        : `围绕「${title}」，目前存在哪些一手数据缺口？底库里已有哪几条最关键的正反证据？`;
      SROS.state.intakeTab = "copilot";
      SROS.replaceOverlay({
        type: "intake",
        kicker: mode === "red_team" ? "✦ Agent 主动红军挑刺" : "✦ Agent 主动补证检索",
        title: "战略参谋深度诊断",
        crumb: "战略参谋",
        copilotQuestion: q,
        copilotScope: tid || "all",
        copilotMode: mode || "red_team",
        loading: true,
      });
      try {
        const res = await SROS.api.askCopilot({ question: q, track_scope: tid || "all", mode: mode || "red_team" });
        const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
        if (top) { top.loading = false; top.copilotResult = res; SROS.renderOverlay(); }
      } catch (_) {
        const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
        if (top) { top.loading = false; SROS.renderOverlay(); }
      }
      return;
    }
    if (el.hasAttribute("data-open-decision")) {
      const parts = el.getAttribute("data-open-decision").split("|");
      const trackId = parts[0] || "";
      const targetType = parts[1] || "topic";
      const targetId = parts[2] || "";
      const targetTitle = parts.slice(3).join("|");
      let customOpts = null;
      if (el.hasAttribute("data-decision-opts")) {
        try { customOpts = JSON.parse(el.getAttribute("data-decision-opts")); } catch (_) {}
      }
      let existingDecision = null;
      if (SROS.state.trackData?.decisions_map) existingDecision = SROS.state.trackData.decisions_map[`${targetType}:${targetId}`] || null;
      if (!existingDecision && SROS.state.overview?.decisions) {
        existingDecision = SROS.state.overview.decisions.find((d) => d.target_type === targetType && d.target_id === targetId) || null;
      }
      SROS.replaceOverlay({
        type: "decision",
        kicker: "战略拍板与动态联动",
        title: "做出决策（拍板后立即全链路动态更新）",
        crumb: "拍板决策",
        trackId, targetType, targetId, targetTitle, existingDecision,
        options: customOpts,
      });
      return;
    }
    if (el.hasAttribute("data-pick-decision-opt")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.type === "decision") {
        const key = el.getAttribute("data-pick-decision-opt");
        top.selectedChoiceKey = key;
        top.customLabel = el.textContent.replace(/^[●○]\s*/, "").trim();
        SROS.renderOverlay();
      }
      return;
    }
    if (el.hasAttribute("data-run-decision-sim")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.type === "decision") {
        top.simLoading = true; SROS.renderOverlay();
        try {
          const res = await SROS.api.simulateDecision({
            track_id: top.trackId, target_type: top.targetType, target_id: top.targetId, target_title: top.targetTitle,
          });
          top.simLoading = false; top.simulation = res; SROS.renderOverlay();
        } catch (_) { top.simLoading = false; SROS.renderOverlay(); }
      }
      return;
    }
    if (el.hasAttribute("data-revert-decision")) {
      const did = el.getAttribute("data-revert-decision");
      await SROS.api.revertDecision(did);
      SROS.toast("已撤回该项决策，状态已恢复为待拍板");
      SROS.closeOverlays();
      await refreshCurrentView();
      return;
    }
    if (el.hasAttribute("data-open-decision-ledger")) {
      const res = await SROS.api.listDecisions("");
      SROS.replaceOverlay({
        type: "decision_ledger",
        kicker: "全局决策台账",
        title: `全部已拍板决策记录（${(res.items || []).length}）`,
        crumb: "决策台账",
        items: res.items || [],
      });
      return;
    }
    if (el.hasAttribute("data-jump-decision")) {
      const [tid, ttype, targetId] = el.getAttribute("data-jump-decision").split("|");
      await openTrack(tid, null, ttype === "topic" || ttype === "hypothesis_pair" ? targetId : null);
      if (ttype === "conflict" || ttype === "hypothesis_pair") { SROS.state.subtab = "hypotheses"; SROS.renderApp(); }
      else if (ttype === "proposal") { SROS.state.subtab = "graph"; SROS.renderApp(); }
      return;
    }
    if (el.hasAttribute("data-open-subtopic")) {
      const parts = el.getAttribute("data-open-subtopic").split("|");
      const parentTopicId = parts[0] || "";
      const tp = (SROS.state.trackData?.topics || []).find((t) => t.topic_id === parentTopicId);
      const parentCode = tp?.code || parts[1] || "";
      const parentTitle = tp?.title || (parts.length >= 4 ? parts.slice(2, -1).join("|") : (parts[2] || ""));
      const parentDepth = Number(tp?.depth || parts[parts.length - 1] || 1) || 1;
      SROS.replaceOverlay({
        type: "new_subtopic",
        kicker: "MECE 子问题拆解（6 大视角 · 自动生成 问 + 结）",
        title: `拆出第 L${parentDepth + 1} 层子问题`,
        crumb: "拆分子问题",
        parentTopicId, parentCode, parentTitle, parentDepth,
        selectedLens: "auto",
        customHint: "",
      });
      return;
    }
    if (el.hasAttribute("data-pick-decomp-lens")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.type === "new_subtopic") {
        const hintEl = document.getElementById("sros-decomp-hint");
        if (hintEl) top.customHint = hintEl.value;
        top.selectedLens = el.getAttribute("data-pick-decomp-lens");
        SROS.renderOverlay();
      }
      return;
    }
    if (el.hasAttribute("data-fill-split-dim")) {
      const inp = document.getElementById("sros-manual-split-dim");
      if (inp) { inp.value = el.getAttribute("data-fill-split-dim"); inp.focus(); }
      return;
    }
    if (el.hasAttribute("data-run-ai-decompose")) {
      const pid = el.getAttribute("data-run-ai-decompose");
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const hintEl = document.getElementById("sros-decomp-hint");
      const customHint = hintEl ? hintEl.value.trim() : (top?.customHint || "");
      const lens = top?.selectedLens || "auto";
      if (top) { top.customHint = customHint; top.decompLoading = true; SROS.renderOverlay(); }
      try {
        const res = await SROS.api.decomposeTopic(pid, { lens, custom_hint: customHint });
        if (top) { top.decompLoading = false; top.decomposition = res; SROS.renderOverlay(); }
      } catch (_) { if (top) { top.decompLoading = false; SROS.renderOverlay(); } }
      return;
    }
    if (el.hasAttribute("data-adopt-subtopic")) {
      const idx = Number(el.getAttribute("data-adopt-subtopic"));
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const cand = top?.decomposition?.candidates?.[idx];
      if (cand && top?.parentTopicId) {
        const created = await SROS.api.createSubTopic(top.parentTopicId, cand);
        SROS.toast(`已采纳并创建第 L${created.depth} 层子问题：${created.code}`);
        await openTrack(created.track_id, created.stage_id, created.topic_id);
      }
      return;
    }
    if (el.hasAttribute("data-adopt-all-subtopics")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const cands = top?.decomposition?.candidates || [];
      if (cands.length && top?.parentTopicId) {
        let lastCreated = null;
        for (const cand of cands) {
          lastCreated = await SROS.api.createSubTopic(top.parentTopicId, cand);
        }
        SROS.toast(`✓ 已批量采纳 ${cands.length} 个子问题并展开至思维导图`);
        SROS.closeOverlays();
        if (lastCreated) {
          if (SROS.state.mmCollapsed) delete SROS.state.mmCollapsed[top.parentTopicId];
          await openTrack(lastCreated.track_id, lastCreated.stage_id, top.parentTopicId, false, "treemap");
        }
      }
      return;
    }
    if (el.hasAttribute("data-open-stop-drill")) {
      const parts = el.getAttribute("data-open-stop-drill").split("|");
      const topicId = parts[0] || "";
      const tp = (SROS.state.trackData?.topics || []).find((t) => t.topic_id === topicId);
      const code = tp?.code || parts[1] || "";
      const title = tp?.title || (parts.length >= 4 ? parts.slice(2, -1).join("|") : (parts[2] || ""));
      const depth = Number(tp?.depth || parts[parts.length - 1] || 1) || 1;
      SROS.replaceOverlay({
        type: "stop_drill",
        kicker: "人为控制下钻边界",
        title: "在此停止继续下钻（设为可执行终点）",
        crumb: "停止下钻",
        topicId, code, title, depth,
      });
      return;
    }
    if (el.hasAttribute("data-reopen-drill")) {
      const tid = el.getAttribute("data-reopen-drill");
      await SROS.api.setTopicDrillStop(tid, false, "");
      SROS.toast("已重新开放该问题继续向下拆解");
      await refreshCurrentView();
      return;
    }
    if (el.hasAttribute("data-switch-subtab")) { SROS.state.subtab = el.getAttribute("data-switch-subtab"); SROS.renderApp(); return; }
    if (el.hasAttribute("data-toggle-edit")) {
      const k = el.getAttribute("data-toggle-edit");
      SROS.state.editingTargetKey = SROS.state.editingTargetKey === k ? null : k;
      SROS.renderApp();
      return;
    }

    // Evidence & Multi-hop drawers (+1 Hop & Verify)
    if (el.hasAttribute("data-open-block-ev")) {
      const bid = el.getAttribute("data-open-block-ev");
      const tp = (SROS.state.trackData?.topics || []).find((t) => t.topic_id === SROS.state.topicId);
      const blk = (tp?.blocks || []).find((b) => b.block_id === bid);
      const relMap = SROS.state.trackData?.relations_map || {};
      const rels = (blk?.source_rel_ids || []).map((id) => relMap[id]).filter(Boolean);
      SROS.pushOverlay({ type: "evidence", kicker: `${tp?.title || ""} · ${blk?.slot_label || "结论溯源"}`, title: blk?.headline || "依据明细", subtitle: blk?.summary || "", crumb: "结论依据", relations: rels, expandedRelations: [], expandedLoaded: false });
      return;
    }
    if (el.hasAttribute("data-open-hyp-ev")) {
      const [tid, side] = el.getAttribute("data-open-hyp-ev").split("|");
      const tp = (SROS.state.trackData?.topics || []).find((t) => t.topic_id === tid);
      const hyp = tp?.hypotheses?.[side];
      const relMap = SROS.state.trackData?.relations_map || {};
      const rels = (hyp?.source_rel_ids || []).map((id) => relMap[id]).filter(Boolean);
      SROS.pushOverlay({ type: "evidence", kicker: "竞争假设 HLG 依据", title: hyp?.title || "假设依据", subtitle: hyp?.premise || "", crumb: hyp?.code || "假设", relations: rels, expandedRelations: [], expandedLoaded: false });
      return;
    }
    if (el.hasAttribute("data-open-conflict-ev")) {
      const cfid = el.getAttribute("data-open-conflict-ev");
      const cf = (SROS.state.trackData?.conflicts || []).find((c) => c.conflict_id === cfid);
      const relMap = SROS.state.trackData?.relations_map || {};
      const rels = (cf?.linked_rel_ids || []).map((id) => relMap[id]).filter(Boolean);
      SROS.pushOverlay({ type: "evidence", kicker: "核心分歧双方依据", title: cf?.title || cfid, subtitle: cf?.root_cause || "", crumb: cfid, relations: rels, expandedRelations: [], expandedLoaded: false });
      return;
    }
    if (el.hasAttribute("data-expand-ev-onehop")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (!top || top.type !== "evidence") return;
      const seedIds = (top.relations || []).map((r) => r.rel_id);
      const res = await SROS.api.expandRelations(seedIds);
      top.expandedRelations = res.expanded_relations || [];
      top.expandedLoaded = true;
      SROS.toast(`已动态展开 +${top.expandedRelations.length} 条一跳相邻 HLG 关联边`);
      SROS.renderOverlay();
      return;
    }
    if (el.hasAttribute("data-verify-rel")) {
      const [rid, st] = el.getAttribute("data-verify-rel").split("|");
      await SROS.api.verifyRelation(rid, st);
      SROS.toast(st === "verified" ? "已标记该逻辑链为「✓ 已复核」" : "已将该逻辑链标为「⚑ 存疑」待核查");
      // Update in-memory overlay items immediately for crisp feedback
      for (const ov of SROS.state.overlayStack) {
        for (const arr of [ov.relations, ov.expandedRelations, ov.corpusFull?.relations, ov.data?.neighbors, ov.data?.relations]) {
          (arr || []).forEach((x) => { if (x && x.rel_id === rid) x.verification_status = st; });
        }
        if (ov.data?.relation?.rel_id === rid) ov.data.relation.verification_status = st;
      }
      SROS.renderOverlay();
      return;
    }
    if (el.hasAttribute("data-open-rel") || el.hasAttribute("data-pick-svg-rel")) {
      const rid = el.getAttribute("data-open-rel") || el.getAttribute("data-pick-svg-rel");
      const data = await SROS.api.getRelation(rid);
      SROS.pushOverlay({ type: "relation", kicker: "HLG 逻辑关系详情", title: `${data?.relation?.source_cn || ""} → ${data?.relation?.target_cn || ""}`, crumb: "逻辑边", data });
      return;
    }
    if (el.hasAttribute("data-open-node") || el.hasAttribute("data-pick-svg-node")) {
      const nk = el.getAttribute("data-open-node") || el.getAttribute("data-pick-svg-node");
      const data = await SROS.api.getNode(nk);
      SROS.pushOverlay({ type: "node", kicker: "概念节点多跳", title: data?.node?.label_cn || nk, crumb: "概念节点", data });
      return;
    }
    if (el.hasAttribute("data-open-entity")) {
      const eid = el.getAttribute("data-open-entity");
      if (!eid) return;
      const data = await SROS.api.getEntity(eid);
      SROS.pushOverlay({ type: "entity", kicker: "机构与标的公司档案", title: data?.entity?.name || eid, crumb: data?.entity?.name || "档案", data });
      return;
    }
    if (el.hasAttribute("data-open-doc")) {
      const did = el.getAttribute("data-open-doc");
      const data = await SROS.api.getDocFulltext(did);
      if (data) SROS.pushOverlay({ type: "doc", kicker: "原始文献全文核验", title: data.title || did, crumb: "原始文献", data });
      return;
    }
    if (el.hasAttribute("data-open-xval")) {
      const xlid = el.getAttribute("data-open-xval");
      const xl = (SROS.state.overview?.cross_links || []).find((x) => x.link_id === xlid) ||
        (SROS.state.trackData?.cross_links || []).find((x) => x.link_id === xlid);
      if (!xl) return;
      const rels = [];
      for (const rid of (xl.bridge_rel_ids || []).slice(0, 12)) {
        const res = await SROS.api.getRelation(rid);
        if (res && res.relation) rels.push(res.relation);
      }
      SROS.pushOverlay({ type: "cross_val", kicker: "跨议题双栏交叉验证", title: xl.title, crumb: xl.link_id, xlink: xl, relations: rels });
      return;
    }
    if (el.hasAttribute("data-open-fullscreen-graph")) {
      const topOv = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      let rels = [...(topOv?.relations || []), ...(topOv?.expandedRelations || [])];
      if (!rels.length && topOv?.corpusFull?.graph_relations) rels = topOv.corpusFull.graph_relations;
      if (!rels.length && topOv?.data?.relations) rels = topOv.data.relations;
      if (!rels.length && SROS.state.trackData) {
        const tp = (SROS.state.trackData.topics || []).find((t) => t.topic_id === SROS.state.topicId);
        const relMap = SROS.state.trackData.relations_map || {};
        const rids = new Set();
        (tp?.blocks || []).forEach((b) => (b.source_rel_ids || []).forEach((x) => rids.add(x)));
        rels = [...rids].map((id) => relMap[id]).filter(Boolean);
      }
      SROS.pushOverlay({ type: "fullscreen_graph", kicker: "全屏三层泳道 HLG 图谱", title: "8 类 HLG 语义关系全景", crumb: "全屏图谱", relations: rels });
      return;
    }

    // Corpus Full Explorer Filters & Tabs
    if (el.hasAttribute("data-open-corpus")) { SROS.state.corpusTab = "domains"; await openCorpus({ domain_id: "", org_group: "", relation_type: "", high_signal_only: false, q: "" }); return; }
    if (el.hasAttribute("data-switch-corpus-tab")) {
      SROS.state.corpusTab = el.getAttribute("data-switch-corpus-tab");
      SROS.renderOverlay();
      return;
    }
    if (el.hasAttribute("data-corpus-filter")) {
      const [key, val] = el.getAttribute("data-corpus-filter").split("|");
      if (key === "rel_reset") await openCorpus({ relation_type: "", high_signal_only: false }, true);
      else if (key === "high_signal_only") await openCorpus({ relation_type: "", high_signal_only: true }, true);
      else if (key === "relation_type") await openCorpus({ relation_type: val, high_signal_only: false }, true);
      else await openCorpus({ [key]: val }, true);
      return;
    }

    // Agent Config Center
    if (el.hasAttribute("data-open-agent-config")) { await openAgentConfig(); return; }
    if (el.hasAttribute("data-apply-preset")) {
      const pid = el.getAttribute("data-apply-preset");
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const pr = (top?.config?.presets || []).find((x) => x.id === pid);
      if (pr) {
        const form = document.querySelector("[data-save-agent-config]");
        if (form) {
          form.querySelector('[name="llm_api_base"]').value = pr.api_base;
          form.querySelector('[name="llm_model_heavy"]').value = pr.model_heavy;
          form.querySelector('[name="llm_model_light"]').value = pr.model_light;
          SROS.toast(`已预填「${pr.name}」端点与模型，粘贴 API Key 后点击保存即可`);
        }
      }
      return;
    }
    if (el.hasAttribute("data-test-agent")) {
      const tgt = el.getAttribute("data-test-agent");
      SROS.toast(`正在测试 ${tgt} 实时连通性…`);
      const res = await SROS.api.testAgent(tgt);
      await openAgentConfig(res);
      return;
    }

    // Inbox, Silent Logs, History & Approval
    if (el.hasAttribute("data-open-inbox")) { await openInbox(""); return; }
    if (el.hasAttribute("data-open-inbox-track")) { await openInbox(el.getAttribute("data-open-inbox-track")); return; }
    if (el.hasAttribute("data-switch-inbox-tab")) { SROS.state.inboxTab = el.getAttribute("data-switch-inbox-tab"); SROS.renderOverlay(); return; }
    if (el.hasAttribute("data-decide-proposal")) {
      const [pid, dec] = el.getAttribute("data-decide-proposal").split("|");
      await SROS.api.decideProposal(pid, { decision: dec });
      SROS.toast(dec === "approve" ? "已确认升格并写入不可变版本史" : "已驳回草案，原已确认版本保持不变");
      await refreshCurrentView();
      await openInbox("");
      return;
    }
    if (el.hasAttribute("data-open-history")) {
      const [tt, tid] = el.getAttribute("data-open-history").split("|");
      const res = await SROS.api.getHistory(tt, tid);
      SROS.pushOverlay({ type: "history", kicker: "不可变版本审计链", title: "历史修订记录与一键回滚", crumb: "版本史", items: res.items || [], targetType: tt, targetId: tid });
      return;
    }
    if (el.hasAttribute("data-rollback-rev")) {
      const revId = el.getAttribute("data-rollback-rev");
      await SROS.api.rollbackRevision(revId);
      SROS.toast("已成功回滚至所选历史版本并记录回滚日志");
      SROS.closeOverlays();
      await refreshCurrentView();
      return;
    }

    // Intake, Strategic Copilot, Perspectives, Rebuttal, Pin, Sources, Search, Export
    if (el.hasAttribute("data-open-intake")) {
      SROS.replaceOverlay({ type: "intake", kicker: "DeepSeek 战略参谋 · 资料投入与 HLG 抽取", title: "战略参谋问答与跨领域「发现潜在联系」", crumb: "投入 / 参谋" });
      return;
    }
    if (el.hasAttribute("data-open-copilot")) {
      SROS.state.intakeTab = "copilot";
      SROS.replaceOverlay({ type: "intake", kicker: "DeepSeek 首席战略参谋（全库 9,290 边 + 红军挑刺）", title: "战略参谋问答与跨领域「发现潜在联系」", crumb: "战略参谋" });
      return;
    }
    if (el.hasAttribute("data-quick-ask")) {
      const idx = Number(el.getAttribute("data-quick-ask"));
      const sq = (SROS.COPILOT_STARTERS || [])[idx];
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (sq && top) {
        top.copilotQuestion = sq.q;
        top.copilotScope = sq.scope;
        top.loading = true;
        SROS.renderOverlay();
        try {
          const res = await SROS.api.askCopilot({ question: sq.q, track_scope: sq.scope, mode: top.copilotMode || "standard" });
          top.loading = false;
          top.copilotResult = res;
          SROS.renderOverlay();
        } catch (_) { top.loading = false; SROS.renderOverlay(); }
      }
      return;
    }
    if (el.hasAttribute("data-switch-intake-tab")) { SROS.state.intakeTab = el.getAttribute("data-switch-intake-tab"); SROS.renderOverlay(); return; }
    if (el.hasAttribute("data-open-perspectives")) {
      const tid = el.getAttribute("data-open-perspectives");
      SROS.replaceOverlay({ type: "perspectives", kicker: "研究视角与理论盲区拓展", title: "候选新研究视角", crumb: "拓展视角", loading: true, items: [] });
      const res = await SROS.api.expandPerspectives(tid, SROS.state.stageId || "");
      SROS.replaceOverlay({ type: "perspectives", kicker: "研究视角与理论盲区拓展", title: "候选新研究视角（可一键采纳进议题树）", crumb: "拓展视角", loading: false, items: res.items || [] });
      return;
    }
    if (el.hasAttribute("data-adopt-perspective")) {
      const sid = el.getAttribute("data-adopt-perspective");
      await SROS.api.adoptPerspective(sid, SROS.state.stageId || null);
      SROS.toast("已采纳为新子议题并加入左侧手风琴议题树");
      SROS.closeOverlays();
      await refreshCurrentView();
      return;
    }
    if (el.hasAttribute("data-dismiss-perspective")) {
      const sid = el.getAttribute("data-dismiss-perspective");
      await SROS.api.dismissPerspective(sid, "暂不纳入当前优先级");
      SROS.toast("已标记暂不采纳，后续将避免重复推荐");
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.items) { top.items = top.items.filter((x) => x.suggestion_id !== sid); SROS.renderOverlay(); }
      return;
    }
    if (el.hasAttribute("data-open-rebuttal")) {
      const parts = el.getAttribute("data-open-rebuttal").split("|");
      const trackId = parts[0] || "";
      const targetType = parts[1] || "conclusion_block";
      const targetId = parts[2] || "";
      const targetTitle = parts.slice(3).join("|");
      SROS.replaceOverlay({ type: "rebuttal", kicker: "分歧复核与反拍马屁重分析", title: "提出质疑或补充新信息", crumb: "质疑重分析", trackId, targetType, targetId, targetTitle });
      return;
    }
    if (el.hasAttribute("data-open-pin")) {
      const bid = el.getAttribute("data-open-pin");
      const res = await SROS.api.searchDocs("", "");
      SROS.replaceOverlay({ type: "pin", kicker: "编辑态 · 全库文献挂载", title: "为当前结论挂载外部机构文献", crumb: "挂载依据", blockId: bid, docs: res.items || [], total: res.total });
      return;
    }
    if (el.hasAttribute("data-toggle-source")) {
      const sid = el.getAttribute("data-toggle-source");
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const src = (top?.sources || []).find((s) => s.source_id === sid);
      if (src) {
        await SROS.api.upsertSource({ ...src, enabled: !src.enabled });
        SROS.toast(!src.enabled ? "已启用该优质信源定时采集" : "已暂停该信源定时采集");
        await openCorpus({}, true);
      }
      return;
    }
    if (el.hasAttribute("data-run-source")) {
      const sid = el.getAttribute("data-run-source");
      SROS.toast("正在执行指定信源采集与静默降噪…");
      const res = await SROS.api.runSourceNow(sid);
      SROS.toast(res.warning || `采集完成：发现 ${res.fetched} 条，新增 ${res.added} 条，去重 ${res.duplicates} 条`);
      await refreshCurrentView();
      await openCorpus({}, true);
      return;
    }
    if (el.hasAttribute("data-open-search")) {
      SROS.replaceOverlay({ type: "search", kicker: "全局检索", title: "搜索三大议题结论、全量 9,290 条 HLG 关系与标的公司", crumb: "检索", q: "", results: { blocks: [], relations: [], documents: [], entities: [] } });
      return;
    }
    if (el.hasAttribute("data-open-new-track-doc")) {
      SROS.replaceOverlay({
        type: "new_track",
        kicker: "全流程深研 · 文档自动立题（支持 Word / PDF / TXT / MD）",
        title: "上传文档 → 自动提取问题、HLG 与论证过程",
        crumb: "文档自动立题",
        newTrackMode: "document",
        deepResearch: true,
        attachedDocs: [],
      });
      return;
    }
    if (el.hasAttribute("data-open-new-track")) {
      SROS.replaceOverlay({
        type: "new_track",
        kicker: "全流程深研 · 双模式立题",
        title: "创建新战略研究问题 / 投文档自动立题",
        crumb: "新建深研议题",
        newTrackMode: "question",
        deepResearch: true,
        attachedDocs: [],
      });
      return;
    }
    if (el.hasAttribute("data-open-new-topic")) {
      SROS.replaceOverlay({ type: "new_topic", kicker: "编辑态 · 议题树管理", title: "在当前议题新增子问题", crumb: "新增子题", trackId: el.getAttribute("data-open-new-topic") });
      return;
    }
    if (el.hasAttribute("data-open-export")) {
      SROS.replaceOverlay({ type: "export", kicker: "离线交付与会议传阅", title: "导出满血全量 HLG 离线包或 Word 战略简报", crumb: "导出" });
      return;
    }
    if (el.hasAttribute("data-run-export")) {
      const kind = el.getAttribute("data-run-export");
      const res = await SROS.api.exportSnapshot(kind);
      SROS.toast(`已成功生成：${res.filename}`);
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top) { top.lastExport = res; SROS.renderOverlay(); }
      return;
    }
  });

  async function launchDeepResearchFlow(payload, overlayOpts) {
    const o = overlayOpts || {};
    const topCur = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
    let ov;
    if (topCur && topCur.type === "new_track") {
      ov = topCur;
      Object.assign(ov, o);
    } else {
      ov = {
        type: "new_track",
        kicker: "全流程深研 · 5 步实时流水线",
        title: "全流程深度研究与自动立题",
        crumb: "深研流水线",
        newTrackMode: o.newTrackMode || (payload.mode === "question" ? "question" : "document"),
        deepResearch: true,
        attachedDocs: o.attachedDocs || [],
        ...o,
      };
      SROS.replaceOverlay(ov);
    }
    ov.loading = true;
    ov.pipelineSteps = {};
    ov.pipelineResult = null;
    ov.pipelineError = "";
    SROS.renderOverlay();

    try {
      const res = await SROS.api.deepResearchTrack(payload, (ev) => {
        if (!ev) return;
        if (ev.stage === "step_start" && ev.step) {
          ov.pipelineSteps[ev.step] = { status: "running", label: ev.label, message: ev.message };
          SROS.renderOverlay();
        } else if (ev.stage === "step_done" && ev.step) {
          ov.pipelineSteps[ev.step] = { status: "done", label: ev.label, summary: ev.summary, duration_ms: ev.duration_ms, metrics: ev.metrics };
          SROS.renderOverlay();
        } else if (ev.stage === "error") {
          ov.pipelineError = ev.message || "执行失败";
          SROS.renderOverlay();
        }
      });
      ov.loading = false;
      ov.pipelineResult = res;
      if (res?.research_trace?.steps) {
        for (const st of res.research_trace.steps) {
          ov.pipelineSteps[st.step] = { status: "done", label: st.label, summary: st.summary, duration_ms: st.duration_ms, metrics: st.metrics };
        }
      }
      SROS.renderOverlay();
      SROS.toast(`✓ 深研完成：已抽取/召回 ${res.hlg_count || 0} 条 HLG 并生成 ${res.topic_count || 0} 道问+结子题！`);
      await refreshCurrentView();
      return res;
    } catch (err) {
      ov.loading = false;
      ov.pipelineError = err.message || "全流程深研执行失败";
      SROS.renderOverlay();
      return null;
    }
  }

  // ---- Form Submissions ----
  document.addEventListener("submit", async (ev) => {
    const form = ev.target;
    if (!(form instanceof HTMLFormElement)) return;
    ev.preventDefault();
    const fd = new FormData(form);

    if (form.hasAttribute("data-submit-unlock")) {
      const code = String(fd.get("code") || "").trim();
      const errEl = form.querySelector("[data-unlock-error]");
      if (errEl) errEl.textContent = "";
      try {
        await SROS.api.unlockAccess(code);
        await bootstrapApp();
      } catch (err) {
        if (errEl) errEl.textContent = err.message || "访问口令不正确，请重试";
      }
      return;
    }

    if (form.hasAttribute("data-save-agent-config")) {
      await SROS.api.saveAgentConfig({
        llm_api_base: fd.get("llm_api_base"),
        llm_api_key: fd.get("llm_api_key"),
        llm_model_heavy: fd.get("llm_model_heavy"),
        llm_model_light: fd.get("llm_model_light"),
        llm_daily_limit: Number(fd.get("llm_daily_limit") || 300),
        feishu_webhook_url: fd.get("feishu_webhook_url"),
      });
      SROS.toast("智能体配置已写入本机 .env 并即时热重载生效");
      await refreshCurrentView();
      await openAgentConfig();
      return;
    }

    if (form.hasAttribute("data-submit-copilot")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const question = String(fd.get("question") || "").trim();
      const mode = String(fd.get("mode") || "standard");
      const track_scope = String(fd.get("track_scope") || "all");
      if (top) {
        top.copilotQuestion = question;
        top.copilotMode = mode;
        top.copilotScope = track_scope;
        top.loading = true;
        SROS.renderOverlay();
      }
      try {
        const res = await SROS.api.askCopilot({ question, mode, track_scope });
        if (top) { top.loading = false; top.copilotResult = res; SROS.renderOverlay(); }
      } catch (_) { if (top) { top.loading = false; SROS.renderOverlay(); } }
      return;
    }

    if (form.hasAttribute("data-compare-orgs")) {
      const a = fd.get("a"), b = fd.get("b");
      const cmp = await SROS.api.compareOrgs(a, b);
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top && top.type === "corpus") {
        top.compareData = cmp; top.compareA = a; top.compareB = b;
        SROS.renderOverlay();
      }
      return;
    }

    if (form.hasAttribute("data-submit-manual-edit")) {
      const [trackId, targetType, targetId] = form.getAttribute("data-submit-manual-edit").split("|");
      const proposed = targetType === "hypothesis"
        ? { title: fd.get("title"), premise: fd.get("premise"), plan: fd.get("plan") }
        : { headline: fd.get("headline"), summary: fd.get("summary") };
      await SROS.api.submitManualEdit({
        track_id: trackId, target_type: targetType, target_id: targetId,
        proposed_snapshot: proposed, edit_reason: fd.get("edit_reason"),
      });
      SROS.state.editingTargetKey = null;
      SROS.toast("已生成待审修订草案，原文完整保留；请前往「变化提醒」确认升格");
      await refreshCurrentView();
      return;
    }

    if (form.hasAttribute("data-submit-intake")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const fTitle = String(fd.get("title") || "").trim();
      const fText = String(fd.get("text") || "").trim();
      if (top) {
        top.loading = true;
        top.lastIntakeDoc = fText
          ? { id: `in-${Date.now()}`, name: fTitle || `投入材料_${fText.slice(0, 14)}`, text: fText, evidence_grade: "B-机构自报" }
          : null;
        SROS.renderOverlay();
      }
      try {
        const res = await SROS.api.submitIntake(fd);
        if (top) {
          top.loading = false;
          top.result = res;
          if (res?.intake?.text) {
            top.lastIntakeDoc = { id: res.intake.doc_id || `in-${Date.now()}`, name: res.intake.title || fTitle || "投入文档", text: res.intake.text, evidence_grade: res.intake.evidence_grade || "B-机构自报" };
          } else if (res?.intake?.doc_id && top.lastIntakeDoc) {
            top.lastIntakeDoc.id = res.intake.doc_id;
          }
          SROS.renderOverlay();
        }
        await refreshCurrentView();
      } catch (_) { if (top) { top.loading = false; SROS.renderOverlay(); } }
      return;
    }

    if (form.hasAttribute("data-submit-rebuttal")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top) { top.loading = true; SROS.renderOverlay(); }
      try {
        const res = await SROS.api.submitRebuttal({
          track_id: fd.get("track_id"), target_type: fd.get("target_type"), target_id: fd.get("target_id"),
          rebuttal_type: fd.get("rebuttal_type"), user_argument: fd.get("user_argument"), attached_text: fd.get("attached_text") || "",
        });
        if (top) { top.loading = false; top.result = res; SROS.renderOverlay(); }
        await refreshCurrentView();
      } catch (_) { if (top) { top.loading = false; SROS.renderOverlay(); } }
      return;
    }

    if (form.hasAttribute("data-followup-rebuttal")) {
      const rid = form.getAttribute("data-followup-rebuttal");
      const res = await SROS.api.followUpRebuttal(rid, fd.get("message"));
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (top) { top.result = res; SROS.renderOverlay(); }
      await refreshCurrentView();
      return;
    }

    if (form.hasAttribute("data-search-pin-docs")) {
      const bid = form.getAttribute("data-search-pin-docs");
      const q = fd.get("q") || "";
      const res = await SROS.api.searchDocs(q, "");
      SROS.replaceOverlay({ type: "pin", kicker: "编辑态 · 全库文献挂载", title: "为当前结论挂载外部机构文献", crumb: "挂载依据", blockId: bid, q, docs: res.items || [], total: res.total });
      return;
    }

    if (form.hasAttribute("data-submit-pin")) {
      const bid = form.getAttribute("data-submit-pin");
      await SROS.api.pinEvidence(bid, { doc_id: fd.get("doc_id"), stance: fd.get("stance"), note: fd.get("note") });
      SROS.toast("已挂载新依据至 HLG 逻辑链");
      SROS.closeOverlays();
      await refreshCurrentView();
      return;
    }

    if (form.hasAttribute("data-filter-corpus")) {
      await openCorpus({ q: fd.get("q") || "", relation_type: fd.get("relation_type") || "", track_id: fd.get("track_id") || "" }, true);
      return;
    }

    if (form.hasAttribute("data-add-source")) {
      await SROS.api.upsertSource({
        name: fd.get("name"), source_type: fd.get("source_type"), url_or_query: fd.get("url_or_query"),
        tier: Number(fd.get("tier") || 1), track_ids: ["ai", "studio", "ai4m"], enabled: true,
      });
      SROS.toast("已添加指定优质信源");
      await openCorpus({}, true);
      return;
    }

    if (form.hasAttribute("data-global-search")) {
      const q = fd.get("q") || "";
      const results = await SROS.api.globalSearch(q);
      SROS.replaceOverlay({ type: "search", kicker: "全局检索", title: "搜索三大议题结论、全量 9,290 条 HLG 关系与标的公司", crumb: "检索", q, results });
      return;
    }

    if (form.hasAttribute("data-submit-decision")) {
      const res = await SROS.api.recordDecision({
        track_id: fd.get("track_id"),
        target_type: fd.get("target_type"),
        target_id: fd.get("target_id"),
        target_title: fd.get("target_title"),
        choice_key: fd.get("choice_key"),
        choice_label: fd.get("choice_label"),
        rationale: fd.get("rationale") || "",
        owner: fd.get("owner") || "战略负责人",
        review_trigger: fd.get("review_trigger") || "",
      });
      SROS.toast(`✓ 已拍板「${res.decision?.choice_label || fd.get("choice_label")}」并动态更新全链路`);
      SROS.closeOverlays();
      await refreshCurrentView();
      return;
    }

    if (form.hasAttribute("data-submit-new-subtopic")) {
      const pid = form.getAttribute("data-submit-new-subtopic");
      const wasMindMap = SROS.state.subtab === "treemap";
      const verdictTxt = String(fd.get("short_verdict") || "").trim();
      const titleTxt = String(fd.get("title") || "").trim();
      const created = await SROS.api.createSubTopic(pid, {
        title: titleTxt,
        split_dimension: fd.get("split_dimension") || "",
        short_verdict: verdictTxt || "待补多源证据验证",
        headline: verdictTxt || titleTxt,
        summary: fd.get("summary") || "",
        counter_headline: fd.get("counter_headline") || "",
      });
      SROS.toast(`✓ 已创建第 L${created.depth} 层子问题：${created.code}`);
      if (SROS.state.mmCollapsed) delete SROS.state.mmCollapsed[pid];
      await openTrack(created.track_id, created.stage_id, created.topic_id, false, wasMindMap ? "treemap" : "conclusions");
      return;
    }

    if (form.hasAttribute("data-submit-stop-drill")) {
      const tid = form.getAttribute("data-submit-stop-drill");
      await SROS.api.setTopicDrillStop(tid, true, fd.get("stop_reason") || "");
      SROS.toast("⏹ 已人为标记停止继续下钻（可执行终点）");
      SROS.closeOverlays();
      await refreshCurrentView();
      return;
    }

    if (form.hasAttribute("data-submit-new-track")) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      const mode = String(fd.get("mode") || (top && top.newTrackMode) || "question");
      const nameVal = String(fd.get("name") || "").trim();
      const qVal = String(fd.get("question") || "").trim();
      const tagVal = String(fd.get("tag") || "").trim();
      const verdictVal = String(fd.get("short_verdict") || "").trim();
      const decVal = String(fd.get("decision_line") || "").trim();
      const stopVal = String(fd.get("stop_condition") || "").trim();
      const pasteTitle = String(fd.get("paste_doc_title") || "").trim();
      const pasteText = String(fd.get("paste_doc_text") || "").trim();
      const pasteGrade = String(fd.get("paste_doc_grade") || "B-机构自报");
      const hlgSourceMode = String(fd.get("hlg_source_mode") || (top && top.hlgSourceMode) || "corpus_997_primary");
      const isDeep = mode === "document" || Boolean(fd.get("deep_research"));

      const docs = [...((top && top.attachedDocs) || [])];
      if (pasteText) {
        const pc = await SROS.api.precleanStage2(pasteTitle || nameVal || "粘贴文档", pasteText, pasteGrade);
        docs.push({ id: `nt-paste-${Date.now()}`, name: pasteTitle || nameVal || `粘贴材料_${pasteText.slice(0, 14)}`, text: pasteText, evidence_grade: pc.recommended_grade, preclean: pc });
      }
      if (mode === "document" && !docs.length) {
        SROS.toast("文档立题模式请先上传文件、粘贴正文或加载 1 篇试玩样文", true);
        return;
      }
      if (top) {
        top.draftName = nameVal;
        top.draftQuestion = qVal;
        top.draftTag = tagVal;
        top.draftVerdict = verdictVal;
        top.draftDecision = decVal;
        top.pasteDocTitle = pasteTitle;
        top.pasteDocText = pasteText;
        top.hlgSourceMode = hlgSourceMode;
        top.deepResearch = isDeep;
      }

      if (isDeep) {
        await launchDeepResearchFlow({
          mode: docs.length && !qVal ? "document" : mode,
          name: nameVal,
          question: qVal,
          tag: tagVal,
          short_verdict: verdictVal,
          decision_line: decVal,
          stop_condition: stopVal,
          hlg_source_mode: hlgSourceMode,
          documents: docs,
        });
        return;
      }

      // Lightweight non-deep mode (backward compatible)
      if (top) { top.loading = true; SROS.renderOverlay(); }
      try {
        const res = await SROS.api.createTrack({
          name: nameVal, tag: tagVal || "新研究问题", question: qVal,
          short_verdict: verdictVal, decision_line: decVal,
          stop_condition: stopVal, auto_scaffold: true,
        });
        SROS.toast("✓ 已创建新研究问题并搭建初始框架");
        await refreshCurrentView();
        await openTrack(res.track_id, res.stage_id, res.topic_id);
      } catch (_) { if (top) { top.loading = false; SROS.renderOverlay(); } }
      return;
    }

    if (form.hasAttribute("data-submit-deepen-track")) {
      const tid = form.getAttribute("data-submit-deepen-track");
      const mode = String(fd.get("deepen_mode") || "add_stage");
      const focusHint = String(fd.get("focus_hint") || "").trim();
      const pasteText = String(fd.get("paste_doc_text") || "").trim();
      SROS.state.deepenDraft = SROS.state.deepenDraft || { docs: [], loading: false, focusHint: "", mode: "add_stage" };
      const docs = [...(SROS.state.deepenDraft.docs || [])];
      if (pasteText) {
        const pc = await SROS.api.precleanStage2(focusHint || "补充深化材料", pasteText, "B-机构自报");
        docs.push({ id: `dp-paste-${Date.now()}`, name: focusHint ? `补充_${focusHint.slice(0, 14)}` : `补充材料_${pasteText.slice(0, 12)}`, text: pasteText, evidence_grade: pc.recommended_grade, preclean: pc });
      }
      SROS.state.deepenDraft.loading = true;
      SROS.state.deepenDraft.focusHint = focusHint;
      SROS.state.deepenDraft.mode = mode;
      SROS.renderApp();
      try {
        const res = await SROS.api.deepenTrack(tid, { deepen_mode: mode, focus_hint: focusHint, documents: docs });
        SROS.state.deepenDraft = { docs: [], loading: false, focusHint: "", mode: "add_stage" };
        SROS.toast(`✓ 深化完成：新增 ${res.added_hlg_count || 0} 条 HLG 逻辑边并追加新研究阶段！`);
        await refreshCurrentView();
        await openTrack(tid, res.stage_id || null, res.topic_id || null, false, "trace");
      } catch (err) {
        SROS.state.deepenDraft.loading = false;
        SROS.toast(`深化失败：${err.message}`, true);
        SROS.renderApp();
      }
      return;
    }

    if (form.id === "s2-add-doc-form") {
      const name = String(fd.get("name") || "").trim() || `手工投入文档_${SROS.state.stage2.docQueue.length + 1}`;
      const text = String(fd.get("text") || "").trim();
      const grade = String(fd.get("evidence_grade") || "B-机构自报");
      if (!text) { SROS.toast("请先粘贴文档正文再加入队列", true); return; }
      const pc = await SROS.api.precleanStage2(name, text, grade);
      SROS.state.stage2.docQueue.push({ id: `s2-doc-${Date.now()}`, name, text, evidence_grade: grade, preclean: pc });
      SROS.toast(`✓ 已加入 Stage 2 队列（预检 ${pc.quality_score} 分）`);
      SROS.renderApp();
      return;
    }

    if (form.hasAttribute("data-submit-new-topic")) {
      const tid = form.getAttribute("data-submit-new-topic");
      const wasMindMap = SROS.state.subtab === "treemap";
      const hl = String(fd.get("headline") || "").trim();
      const res = await SROS.api.createTopic(tid, {
        stage_id: fd.get("stage_id"),
        title: fd.get("title"),
        split_dimension: fd.get("split_dimension"),
        short_verdict: hl || "待多源证据验证",
        headline: hl,
      });
      SROS.toast("✓ 已在该阶段添加新一级子问题");
      SROS.closeOverlays();
      if (SROS.state.mmCollapsed) delete SROS.state.mmCollapsed[fd.get("stage_id")];
      await openTrack(tid, fd.get("stage_id"), res.topic_id, false, wasMindMap ? "treemap" : "conclusions");
      return;
    }
  });

  // ---- Stage 2 Filter / Range / File-Upload Change Listeners ----
  document.addEventListener("change", async (ev) => {
    const t = ev.target;
    if (!t) return;
    if (t.matches("[data-s2-filter]")) {
      SROS.state.stage2[t.getAttribute("data-s2-filter")] = t.value;
      SROS.state.stage2.selectedNodeKey = null;
      await reloadStage2Explorer();
      return;
    }
    if (t.matches("[data-s2-range]")) {
      const key = t.getAttribute("data-s2-range");
      SROS.state.stage2[key] = Number(t.value);
      await reloadStage2Explorer();
      return;
    }
    if (t.matches("[data-s2-rel-toggle]")) {
      const rt = t.getAttribute("data-s2-rel-toggle");
      const cur = new Set(SROS.state.stage2.relTypes || []);
      if (t.checked) cur.add(rt); else cur.delete(rt);
      SROS.state.stage2.relTypes = [...cur];
      await reloadStage2Explorer();
      return;
    }
    if (t.matches("[data-s2-schema-level]")) {
      const idx = Number(t.getAttribute("data-s2-schema-level"));
      const pr = (SROS.state.stage2.presets || []).find((p) => p.schema_id === SROS.state.stage2.schemaId);
      if (pr) {
        if (!SROS.state.stage2.customLevels) SROS.state.stage2.customLevels = pr.hierarchy_levels.map((x) => ({ ...x }));
        if (SROS.state.stage2.customLevels[idx]) SROS.state.stage2.customLevels[idx].description = t.value;
      }
      return;
    }
    if (t.id === "s2-file-input" && t.files && t.files.length) {
      let added = 0;
      for (const f of [...t.files].slice(0, 6)) {
        try {
          const parsed = await SROS.api.parseStage2File(f);
          if (!String(parsed.text || "").trim()) {
            SROS.toast(parsed.warning || `未能从 ${f.name} 中提取有效文本`, true);
            continue;
          }
          SROS.state.stage2.docQueue.push({
            id: `s2-up-${Date.now()}-${added}`,
            name: parsed.name || f.name,
            text: parsed.text || "",
            evidence_grade: parsed.preclean?.recommended_grade || "B-机构自报",
            preclean: parsed.preclean,
          });
          added++;
        } catch (err) {
          SROS.toast(`解析 ${f.name} 失败：${err.message}`, true);
        }
      }
      if (added) SROS.toast(`✓ 已解析并加入 ${added} 篇文档至 Stage 2 队列`);
      SROS.renderApp();
      return;
    }
    if (t.id === "sros-nt-file-input" && t.files && t.files.length) {
      const top = SROS.state.overlayStack[SROS.state.overlayStack.length - 1];
      if (!top || top.type !== "new_track") return;
      const ntForm = document.querySelector("form[data-submit-new-track]");
      if (ntForm) {
        const gv = (nm) => { const inp = ntForm.querySelector(`[name="${nm}"]`); return inp ? String(inp.value || "") : null; };
        const nv = gv("name"); if (nv !== null) top.draftName = nv;
        const qv = gv("question"); if (qv !== null) top.draftQuestion = qv;
        const pt = gv("paste_doc_title"); if (pt !== null) top.pasteDocTitle = pt;
        const px = gv("paste_doc_text"); if (px !== null) top.pasteDocText = px;
      }
      top.attachedDocs = top.attachedDocs || [];
      let added = 0;
      for (const f of [...t.files].slice(0, 5)) {
        try {
          const parsed = await SROS.api.parseStage2File(f);
          if (!String(parsed.text || "").trim()) {
            SROS.toast(parsed.warning || `未能从 ${f.name} 中提取有效正文内容`, true);
            continue;
          }
          top.attachedDocs.push({
            id: `nt-up-${Date.now()}-${added}`,
            name: parsed.name || f.name,
            doc_format: parsed.doc_format || (f.name.split(".").pop() || "txt").toLowerCase(),
            text: parsed.text || "",
            evidence_grade: parsed.preclean?.recommended_grade || "B-机构自报",
            preclean: parsed.preclean,
          });
          added++;
        } catch (err) {
          SROS.toast(`解析 ${f.name} 失败：${err.message}`, true);
        }
      }
      if (added) {
        // Zero-typing UX: if user dropped a file while on blank Question tab, auto-switch to Document Auto-Research mode!
        if (top.newTrackMode !== "document" && !String(top.draftName || "").trim() && !String(top.draftQuestion || "").trim()) {
          top.newTrackMode = "document";
          SROS.toast(`✓ 已解析 ${added} 篇文档并切换至免输入自动立题模式 — 点下方按钮一键生成！`);
        } else {
          SROS.toast(`✓ 已解析并附带 ${added} 篇文档（预清洗门禁已完成）`);
        }
      }
      SROS.renderOverlay();
      return;
    }
    if (t.id === "sros-deepen-file-input" && t.files && t.files.length) {
      SROS.state.deepenDraft = SROS.state.deepenDraft || { docs: [], loading: false, focusHint: "", mode: "add_stage", pasteText: "" };
      const dpForm = document.querySelector("form[data-submit-deepen-track]");
      if (dpForm) {
        SROS.state.deepenDraft.focusHint = String(dpForm.querySelector('[name="focus_hint"]')?.value || "");
        SROS.state.deepenDraft.mode = String(dpForm.querySelector('[name="deepen_mode"]')?.value || "add_stage");
        SROS.state.deepenDraft.pasteText = String(dpForm.querySelector('[name="paste_doc_text"]')?.value || "");
      }
      let added = 0;
      for (const f of [...t.files].slice(0, 4)) {
        try {
          const parsed = await SROS.api.parseStage2File(f);
          if (!String(parsed.text || "").trim()) {
            SROS.toast(parsed.warning || `未能从 ${f.name} 中提取有效正文内容`, true);
            continue;
          }
          SROS.state.deepenDraft.docs.push({
            id: `dp-up-${Date.now()}-${added}`,
            name: parsed.name || f.name,
            text: parsed.text || "",
            evidence_grade: parsed.preclean?.recommended_grade || "B-机构自报",
            preclean: parsed.preclean,
          });
          added++;
        } catch (err) {
          SROS.toast(`解析 ${f.name} 失败：${err.message}`, true);
        }
      }
      if (added) SROS.toast(`✓ 已附带 ${added} 篇深化补充文档`);
      SROS.renderApp();
    }
  });

  // ---- Global Drag-and-Drop File Upload Support (Word .docx / PDF / TXT / Markdown) ----
  document.addEventListener("dragover", (ev) => {
    const zone = ev.target && ev.target.closest ? ev.target.closest(".s2-file-drop") : null;
    if (!zone) return;
    ev.preventDefault();
    zone.classList.add("drag-over");
  });
  document.addEventListener("dragleave", (ev) => {
    const zone = ev.target && ev.target.closest ? ev.target.closest(".s2-file-drop") : null;
    if (zone && !zone.contains(ev.relatedTarget)) zone.classList.remove("drag-over");
  });
  document.addEventListener("drop", (ev) => {
    const zone = ev.target && ev.target.closest ? ev.target.closest(".s2-file-drop") : null;
    if (!zone) return;
    ev.preventDefault();
    zone.classList.remove("drag-over");
    const files = ev.dataTransfer && ev.dataTransfer.files;
    if (!files || !files.length) return;
    const targetId = zone.getAttribute("data-drop-target");
    const inp = (targetId && document.getElementById(targetId)) || zone.querySelector('input[type="file"]');
    if (!inp) return;
    try {
      const dt = new DataTransfer();
      for (const f of files) dt.items.add(f);
      inp.files = dt.files;
      inp.dispatchEvent(new Event("change", { bubbles: true }));
    } catch (err) {
      SROS.toast(`拖拽读取失败，请点击上传按钮选择文件：${err.message}`, true);
    }
  });

  // ---- Keyboard Shortcuts ----
  document.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      SROS.replaceOverlay({ type: "search", kicker: "全局检索", title: "搜索三大议题结论、全量 9,290 条 HLG 关系与标的公司", crumb: "检索", q: "", results: { blocks: [], relations: [], documents: [], entities: [] } });
    } else if (ev.key === "Escape" && SROS.state.overlayStack.length) {
      SROS.closeOverlays();
    }
  });

  function renderAuthLockScreen(notice) {
    const root = document.getElementById("app");
    if (!root) return;
    root.innerHTML = `
      <main style="min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px;background:var(--bg);">
        <section class="c-block" style="max-width:440px;width:100%;padding:32px 28px;box-shadow:0 16px 48px rgba(24,39,34,.08);">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;">
            <span class="brand-mark">SR</span>
            <div>
              <div style="font-size:11.5px;color:var(--subtle);letter-spacing:.06em;text-transform:uppercase;">Strategic Research OS · 云端在线版</div>
              <h1 style="margin:2px 0 0;font-size:20px;color:var(--ink);">团队访问口令验证</h1>
            </div>
          </div>
          <p style="margin:0 0 18px;font-size:13.5px;line-height:1.65;color:var(--muted);">
            当前站点已接通全量 9,290 条 HLG 图谱与 DeepSeek 6 大战略智能体。为保护研究资产与模型额度，请输入团队访问口令进入。
          </p>
          ${notice ? `<div class="gap-banner" style="margin-bottom:14px;">${esc(notice)}</div>` : ""}
          <form class="form-stack" data-submit-unlock>
            <label>访问口令
              <input type="password" name="code" required autofocus autocomplete="current-password" placeholder="输入团队访问口令…" />
            </label>
            <div data-unlock-error style="color:var(--red);font-size:12.5px;min-height:18px;"></div>
            <button type="submit" class="btn-pine" style="width:100%;justify-content:center;padding:11px 16px;">验证并进入战略研究工作台 →</button>
          </form>
        </section>
      </main>`;
  }

  // ---- Bootstrap ----
  async function bootstrapApp() {
    try {
      const auth = await SROS.api.getAuthStatus();
      if (auth && auth.auth_required && !auth.authenticated) {
        renderAuthLockScreen("");
        return;
      }
      const [ov, health] = await Promise.all([SROS.api.getOverview(), SROS.api.getHealth()]);
      SROS.state.overview = ov;
      SROS.state.agentHealth = health || {};
      const hNow = window.location.hash || "";
      const m = hNow.match(/^#\/track\/([^/]+)(?:\/topic\/([^/]*))?/);
      if (hNow === "#/hlg-stage2") {
        await openStage2Studio("explorer", "all", true);
      } else if (m) {
        await openTrack(decodeURIComponent(m[1]), null, m[2] ? decodeURIComponent(m[2]) : null, true);
      } else {
        SROS.renderApp();
      }
    } catch (err) {
      document.getElementById("app").innerHTML = `<div class="page-shell"><h2>启动失败</h2><p>${esc(err.message)}</p></div>`;
    }
  }
  window.addEventListener("hashchange", async () => {
    const hNow = window.location.hash || "";
    const m = hNow.match(/^#\/track\/([^/]+)(?:\/topic\/([^/]*))?/);
    if (hNow === "#/hlg-stage2") {
      await openStage2Studio(SROS.state.stage2.subtab || "explorer", SROS.state.stage2.trackId || "all", true);
    } else if (m) {
      await openTrack(decodeURIComponent(m[1]), null, m[2] ? decodeURIComponent(m[2]) : null, true);
    } else if (SROS.state.page !== "overview") {
      SROS.state.page = "overview";
      SROS.closeOverlays();
      await refreshCurrentView();
    }
  });
  window.addEventListener("resize", () => {
    if (SROS.state.page === "track" && SROS.state.subtab === "treemap" && SROS.drawMindMapEdges) {
      requestAnimationFrame(() => SROS.drawMindMapEdges());
    }
  });
  bootstrapApp();
})();
