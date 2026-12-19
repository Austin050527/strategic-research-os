/* Central Reactive Store & HTML Escape Helpers */
(function () {
  const SROS = (window.SROS = window.SROS || {});

  SROS.esc = function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  SROS.statusLabel = function statusLabel(st) {
    return {
      supported: "多源实证",
      contested: "存在分歧",
      challenged: "关键反证",
      gap: "待补一手数据",
    }[st] || "研究中";
  };

  SROS.impactLabel = function impactLabel(imp) {
    return {
      refutes: "反驳 / 动摇前提",
      supplements: "补充边界",
      emerges: "新增视角",
      supports: "进一步支持",
      no_impact: "无实质影响",
      manual_edit: "手工修订草案",
    }[imp] || imp;
  };

  SROS.state = {
    page: "overview", // overview | track
    mode: "view", // view | edit
    overview: null,
    trackId: null,
    trackData: null,
    stageId: null,
    topicId: null,
    subtab: "conclusions", // conclusions | hypotheses | graph | companies
    showStopCondition: false,
    editingTargetKey: null, // conclusion_block:<id> | hypothesis:<id>
    overlayStack: [], // multi-hop drawer stack (up to 10 hops)
    inboxTab: "pending", // pending | silent
    intakeTab: "text", // text | file | url | note
    corpusTab: "domains", // domains | compare | signals | sources
    agentHealth: { llm_live: false, isophany_live: false },
    hlgLayout: "swimlane", // swimlane | circular (inline HLG widget layout)
    stage2: {
      subtab: "explorer", // explorer | builder
      layout: "circular", // circular | swimlane | ego
      clusterMode: "clustered", // clustered | raw
      trackId: "all",
      orgGroup: "all",
      entityId: "all",
      query: "",
      minConfidence: 0.7,
      maxPerLayer: 8,
      relTypes: ["Validates", "Challenges", "Shifts-Constraint", "Operationalizes", "Couples-With", "Signals", "Emerges-From", "Anchors"],
      graphData: null,
      loadingGraph: false,
      selectedNodeKey: null,
      selectedEdgeId: null,
      zoom: 1,
      panX: 0,
      panY: 0,
      presets: null,
      sampleDocs: [],
      schemaId: "v22_strategic",
      customSchemaOpen: false,
      customLevels: null,
      customRels: null,
      docQueue: [],
      runningBatch: false,
      batchResult: null,
      batchLayout: "circular",
      batchSelectedNode: null,
      batchSelectedEdge: null,
      batchTargetTracks: ["ai", "studio", "ai4m"],
    },
  };

  SROS.pushOverlay = function pushOverlay(ov) {
    if (SROS.state.overlayStack.length >= 10) SROS.state.overlayStack.shift();
    SROS.state.overlayStack.push(ov);
    SROS.renderOverlay();
  };

  SROS.replaceOverlay = function replaceOverlay(ov) {
    SROS.state.overlayStack = [ov];
    SROS.renderOverlay();
  };

  SROS.popOverlayTo = function popOverlayTo(index) {
    SROS.state.overlayStack = SROS.state.overlayStack.slice(0, index + 1);
    SROS.renderOverlay();
  };

  SROS.closeOverlays = function closeOverlays() {
    SROS.state.overlayStack = [];
    SROS.renderOverlay();
  };
})();
