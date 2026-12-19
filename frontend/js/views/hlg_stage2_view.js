/* Embedded HLG Stage 2 Studio v5.4 — Interactive 9,290-Edge Clustered Explorer + Single/Batch Stage 2 HLG Builder */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  const ALL_REL_TYPES = [
    "Validates", "Challenges", "Shifts-Constraint", "Operationalizes",
    "Couples-With", "Signals", "Emerges-From", "Anchors",
  ];

  function getRelMeta() {
    return (SROS.state.overview && SROS.state.overview.rel_meta) || {
      Validates: { cn: "实证支撑", color: "#1c5d48" },
      Challenges: { cn: "反例证伪", color: "#8b2635" },
      "Shifts-Constraint": { cn: "约束迁移", color: "#b45309" },
      Operationalizes: { cn: "实践落地", color: "#8c6a2b" },
      "Couples-With": { cn: "机制耦合", color: "#0f766e" },
      Signals: { cn: "前置信号", color: "#0284c7" },
      "Emerges-From": { cn: "议题涌现", color: "#7c3aed" },
      Anchors: { cn: "框架锚定", color: "#5b6be1" },
    };
  }

  function layerLabel(l) {
    return l === "T3" ? "T3 · 宏观战略域" : l === "T1" ? "T1 · 实证机制" : "T2 · 研究议题";
  }

  /* ---- Interactive Multi-Layout Stage 2 Graph Renderer (Circular / Swimlane / Ego-Radial) ---- */
  function renderInteractiveStage2Svg(nodes, edges, opts) {
    const o = opts || {};
    const layout = o.layout || "circular";
    const selNode = o.selectedNodeKey || null;
    const selEdge = o.selectedEdgeId || null;
    const scope = o.scope || "explorer"; // explorer | builder
    const relMeta = getRelMeta();
    const wrap = SROS.wrapSvgLabel || ((t) => [String(t || "").slice(0, 14)]);
    const shortRel = SROS.SHORT_REL || {};
    const dashedRel = SROS.DASHED_REL || new Set();

    if (!nodes || !nodes.length) {
      return `
        <div class="s2-empty-canvas">
          <div style="font-size:28px;margin-bottom:8px;">🕸️</div>
          <strong>当前筛选条件下暂无可渲染的 HLG 节点</strong>
          <p>请放宽左侧筛选条件（如调低置信度或勾选更多信号关系），或在「实时建图工坊」中抽取新文档。</p>
        </div>`;
    }

    // 1-hop highlight set when a node or edge is focused
    const focusNodes = new Set();
    const focusEdges = new Set();
    if (selNode) {
      focusNodes.add(selNode);
      for (const e of edges) {
        if (e.source_key === selNode || e.target_key === selNode) {
          focusEdges.add(e.rel_id);
          focusNodes.add(e.source_key);
          focusNodes.add(e.target_key);
        }
      }
    } else if (selEdge) {
      for (const e of edges) {
        if (e.rel_id === selEdge) {
          focusEdges.add(e.rel_id);
          focusNodes.add(e.source_key);
          focusNodes.add(e.target_key);
        }
      }
    }
    const hasFocus = focusNodes.size > 0;

    // Decide visible subset for Ego-Radial mode
    let workNodes = nodes;
    let workEdges = edges;
    let centerKey = selNode;
    if (layout === "ego") {
      if (!centerKey) {
        const sorted = [...nodes].sort((a, b) => (b.degree || 0) - (a.degree || 0));
        centerKey = sorted[0]?.key;
      }
      const egoSet = new Set([centerKey]);
      const egoEdges = [];
      for (const e of edges) {
        if (e.source_key === centerKey || e.target_key === centerKey) {
          egoEdges.push(e);
          egoSet.add(e.source_key);
          egoSet.add(e.target_key);
        }
      }
      if (egoSet.size > 1) {
        workNodes = nodes.filter((n) => egoSet.has(n.key));
        workEdges = egoEdges;
      }
    }

    let W = 980;
    let H = 640;
    const pos = new Map();
    let backdropSvg = "";

    if (layout === "circular") {
      const byL = { T3: [], T2: [], T1: [] };
      for (const nd of workNodes) {
        byL[nd.layer === "T3" || nd.layer === "T1" ? nd.layer : "T2"].push(nd);
      }

      // Dynamic collision-free concentric ring radii scaled by node count on each ring
      const rT1 = byL.T1.length <= 1 ? 0 : Math.max(108, Math.ceil((byL.T1.length * 116) / (2 * Math.PI)));
      const rT2 = Math.max(rT1 + 108, Math.ceil((Math.max(byL.T2.length, 4) * 124) / (2 * Math.PI)));
      const rT3 = Math.max(rT2 + 106, Math.ceil((Math.max(byL.T3.length, 4) * 130) / (2 * Math.PI)));
      const cx = rT3 + 104;
      const cy = rT3 + 66;
      W = Math.round(cx * 2);
      H = Math.round(cy * 2);

      const placeRing = (arr, rad, offset, bw) => {
        const n = arr.length;
        if (!n) return;
        arr.forEach((nd, i) => {
          const ang = (2 * Math.PI * i) / n + offset;
          const x = cx + (n === 1 && rad === 0 ? 0 : Math.cos(ang) * rad);
          const y = cy + (n === 1 && rad === 0 ? 0 : Math.sin(ang) * rad);
          const lines = wrap(nd.label, Math.max(7, Math.floor((bw - 16) / 10.4)), 2);
          const bh = lines.length === 1 ? 28 : 40;
          pos.set(nd.key, { ...nd, x, y, w: bw, h: bh, lines });
        });
      };

      placeRing(byL.T3, rT3, -Math.PI / 2, 128);
      placeRing(byL.T2, rT2, -Math.PI / 2 + 0.3, 120);
      placeRing(byL.T1, rT1, -Math.PI / 2 + 0.6, 112);

      backdropSvg = `
        <g pointer-events="none">
          <circle cx="${cx}" cy="${cy}" r="${rT3}" fill="rgba(28,61,53,0.022)" stroke="#1c3d35" stroke-opacity="0.2" stroke-width="1.3" stroke-dasharray="6 5" />
          <circle cx="${cx}" cy="${cy}" r="${rT2}" fill="rgba(58,90,82,0.024)" stroke="#3a5a52" stroke-opacity="0.24" stroke-width="1.3" stroke-dasharray="4 4" />
          ${rT1 > 0 ? `<circle cx="${cx}" cy="${cy}" r="${rT1}" fill="rgba(176,137,68,0.045)" stroke="#b08944" stroke-opacity="0.34" stroke-width="1.3" stroke-dasharray="3 3" />` : ""}
          <text x="${cx}" y="${cy - rT3 - 26}" text-anchor="middle" font-size="12" font-weight="700" fill="#1c3d35">外环 T3 · 宏观战略域 (${byL.T3.length})</text>
          <text x="${cx}" y="${cy - rT2 - 24}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#3a5a52">中环 T2 · 研究议题与争论 (${byL.T2.length})</text>
          ${rT1 > 0 ? `<text x="${cx}" y="${cy - rT1 - 24}" text-anchor="middle" font-size="11" font-weight="700" fill="#8c621c">内环 T1 · 实证机制 (${byL.T1.length})</text>` : ""}
        </g>`;
    } else if (layout === "ego") {
      H = 620;
      const cx = W / 2;
      const cy = H / 2;
      const centerNd = workNodes.find((n) => n.key === centerKey) || workNodes[0];
      const others = workNodes.filter((n) => n.key !== centerNd.key);
      const cLines = wrap(centerNd.label, 14, 2);
      pos.set(centerNd.key, { ...centerNd, x: cx, y: cy, w: 176, h: cLines.length === 1 ? 46 : 58, lines: cLines, isEgoCenter: true });
      const rad = Math.min(248, 175 + others.length * 5);
      others.forEach((nd, i) => {
        const ang = (2 * Math.PI * i) / Math.max(others.length, 1) - Math.PI / 2;
        const x = cx + Math.cos(ang) * rad;
        const y = cy + Math.sin(ang) * rad;
        const lines = wrap(nd.label, 11, 2);
        pos.set(nd.key, { ...nd, x, y, w: 140, h: lines.length === 1 ? 34 : 46, lines });
      });
      backdropSvg = `
        <g pointer-events="none">
          <circle cx="${cx}" cy="${cy}" r="${rad}" fill="none" stroke="#1c3d35" stroke-opacity="0.16" stroke-dasharray="5 5" />
          <text x="${cx}" y="24" text-anchor="middle" font-size="11.5" font-weight="700" fill="#1c3d35">中心星图（1-Hop 自我中心网）· 点击任意外围节点切换聚焦中心</text>
        </g>`;
    } else {
      // Swimlane (Linear 3-tier)
      const laneMeta = [
        { key: "T3", title: "HLG-T3 · 宏观战略域与理论锚点", nodes: [] },
        { key: "T2", title: "HLG-T2 · 核心研究议题与争论", nodes: [] },
        { key: "T1", title: "HLG-T1 · 可执行机制、方法与一线案例", nodes: [] },
      ];
      const byK = { T3: laneMeta[0], T2: laneMeta[1], T1: laneMeta[2] };
      for (const nd of workNodes) byK[nd.layer === "T3" || nd.layer === "T1" ? nd.layer : "T2"].nodes.push(nd);
      const activeLanes = laneMeta.filter((l) => l.nodes.length > 0);
      let curY = 14;
      const padX = 24;
      const boxes = [];
      for (const lane of activeLanes) {
        const maxCols = 6;
        const rows = Math.ceil(lane.nodes.length / maxCols);
        const lh = 34 + rows * 66 + 14;
        boxes.push({ y: curY, h: lh, title: `${lane.title} (${lane.nodes.length})`, key: lane.key });
        for (let r = 0; r < rows; r++) {
          const sl = lane.nodes.slice(r * maxCols, (r + 1) * maxCols);
          const slotW = (W - padX * 2) / Math.max(sl.length, 1);
          const bw = Math.min(Math.max(slotW - 14, 118), 178);
          const maxCh = Math.max(7, Math.floor((bw - 18) / 10.8));
          const cy = curY + 34 + r * 66 + 26;
          sl.forEach((nd, i) => {
            const cx = padX + slotW * (i + 0.5);
            const lines = wrap(nd.label, maxCh, 2);
            const bh = lines.length === 1 ? 36 : 48;
            const stag = sl.length >= 4 ? (i % 2 === 0 ? -4 : 6) : 0;
            pos.set(nd.key, { ...nd, x: cx, y: cy + stag, w: bw, h: bh, lines });
          });
        }
        curY += lh + 14;
      }
      H = Math.max(curY + 12, 420);
      backdropSvg = boxes.map((lb) => `
        <g pointer-events="none">
          <rect x="10" y="${lb.y}" width="${W - 20}" height="${lb.h}" rx="11"
                fill="${lb.key === "T3" ? "#f3f6f4" : lb.key === "T1" ? "#fcf9f2" : "#f9faf9"}"
                stroke="#e3ddd0" stroke-width="1" />
          <text x="22" y="${lb.y + 20}" font-size="11" font-weight="700" fill="#6f7d78">${esc(lb.title)}</text>
        </g>`).join("");
    }

    const prefix = `s2-${scope}-${layout}`;
    const defsParts = [];
    const edgePaths = [];
    const edgePills = [];
    const cxMid = W / 2;
    const cyMid = H / 2;

    workEdges.forEach((e, idx) => {
      const a = pos.get(e.source_key);
      const b = pos.get(e.target_key);
      if (!a || !b || a.key === b.key) return;
      const color = (relMeta[e.relation_type] && relMeta[e.relation_type].color) || e.rel_color || "#1c3d35";
      const isFocused = !hasFocus || focusEdges.has(e.rel_id);
      const isSelected = selEdge === e.rel_id;
      const opacity = isSelected ? 1 : isFocused ? 0.82 : 0.12;
      const sw = isSelected ? 3.2 : isFocused ? 1.85 : 1.1;
      const dashed = dashedRel.has(e.relation_type);
      const shortCn = shortRel[e.relation_type] || e.rel_cn || e.relation_type;

      let cpx = (a.x + b.x) / 2;
      let cpy = (a.y + b.y) / 2;
      if (layout === "circular") {
        cpx = cpx * 0.82 + cxMid * 0.18 + ((idx % 2 === 0 ? 1 : -1) * 14);
        cpy = cpy * 0.82 + cyMid * 0.18 + ((idx % 2 === 0 ? -1 : 1) * 12);
      } else {
        const bend = (idx % 2 === 0 ? 1 : -1) * 20;
        cpx += Math.abs(b.y - a.y) > 30 ? bend : 0;
        cpy += Math.abs(b.y - a.y) <= 30 ? -24 : 0;
      }

      defsParts.push(`<marker id="${prefix}-a-${idx}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="${color}" /></marker>`);
      edgePaths.push(`
        <path d="M ${a.x.toFixed(1)} ${a.y.toFixed(1)} Q ${cpx.toFixed(1)} ${cpy.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}"
              fill="none" stroke="${color}" stroke-width="${sw}" stroke-opacity="${opacity}"
              ${dashed ? 'stroke-dasharray="5 3.5"' : ""}
              marker-end="url(#${prefix}-a-${idx})"
              data-s2-pick-edge="${esc(scope)}|${esc(e.rel_id)}" style="cursor:pointer;" />`);

      // Show edge label pill when focused, selected, or sparse graph (<=28 edges) to keep canvas ultra-clean
      if (isSelected || (hasFocus && isFocused) || workEdges.length <= 28) {
        const t = idx % 2 === 0 ? 0.46 : 0.56;
        const lx = (1 - t) * (1 - t) * a.x + 2 * (1 - t) * t * cpx + t * t * b.x;
        const ly = (1 - t) * (1 - t) * a.y + 2 * (1 - t) * t * cpy + t * t * b.y;
        edgePills.push(`
          <g data-s2-pick-edge="${esc(scope)}|${esc(e.rel_id)}" style="cursor:pointer;opacity:${opacity};">
            <rect x="${(lx - 18).toFixed(1)}" y="${(ly - 8.5).toFixed(1)}" width="36" height="16" rx="8" fill="#fff" stroke="${color}" stroke-width="${isSelected ? 1.8 : 1}" />
            <text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" font-size="9" fill="${color}" font-weight="700">${esc(shortCn)}</text>
          </g>`);
      }
    });

    const nodesSvg = [...pos.values()].map((nd) => {
      const isSel = selNode === nd.key;
      const isFocused = !hasFocus || focusNodes.has(nd.key);
      const opacity = isSel ? 1 : isFocused ? 0.98 : 0.22;
      const fill = nd.layer === "T3" ? "#1c3d35" : nd.layer === "T1" ? "#faf4e8" : "#eef4f1";
      const stroke = isSel ? "#b45309" : nd.layer === "T3" ? "#1c3d35" : nd.layer === "T1" ? "#b08944" : "#3a5a52";
      const textFill = nd.layer === "T3" ? "#faf7f0" : "#18201e";
      const lineH = 13.5;
      const startY = nd.y - ((nd.lines.length - 1) * lineH) / 2 + 3.5;
      const tspans = nd.lines.map((ln, i) => `<tspan x="${nd.x.toFixed(1)}" y="${(startY + i * lineH).toFixed(1)}">${esc(ln)}</tspan>`).join("");
      const cluBadge = (nd.cluster_size && nd.cluster_size > 1)
        ? `<g transform="translate(${(nd.x + nd.w / 2 - 14).toFixed(1)},${(nd.y - nd.h / 2 - 6).toFixed(1)})">
             <rect x="-11" y="-8" width="24" height="15" rx="7.5" fill="#b45309" />
             <text x="1" y="2.5" text-anchor="middle" font-size="8.5" font-weight="700" fill="#fff">×${nd.cluster_size}</text>
           </g>`
        : "";
      return `
        <g data-s2-pick-node="${esc(scope)}|${esc(nd.key)}" style="cursor:pointer;opacity:${opacity};">
          <rect x="${(nd.x - nd.w / 2).toFixed(1)}" y="${(nd.y - nd.h / 2).toFixed(1)}" width="${nd.w.toFixed(1)}" height="${nd.h}" rx="${layout === "circular" || nd.isEgoCenter ? 13 : 8}"
                fill="${fill}" stroke="${stroke}" stroke-width="${isSel || nd.isEgoCenter ? 2.6 : 1.3}" />
          <text text-anchor="middle" font-size="${nd.isEgoCenter ? 11.2 : 10.2}" fill="${textFill}" font-weight="${isSel || nd.isEgoCenter ? 700 : 600}">${tspans}</text>
          ${cluBadge}
        </g>`;
    }).join("");

    return `
      <svg id="s2-svg-${esc(scope)}" class="s2-graph-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="HLG Stage 2 交互图谱">
        <defs>${defsParts.join("")}</defs>
        ${backdropSvg}
        ${edgePaths.join("")}
        ${nodesSvg}
        ${edgePills.join("")}
      </svg>`;
  }

  /* ---- Right Inspector Panel for Explorer & Builder ---- */
  function renderInspector(nodes, edges, selNodeKey, selEdgeId, scope) {
    const relMeta = getRelMeta();
    if (selEdgeId) {
      const e = edges.find((x) => x.rel_id === selEdgeId);
      if (e) {
        const tau = e.rationale_tau || {};
        const col = (relMeta[e.relation_type] && relMeta[e.relation_type].color) || "#1c3d35";
        const cn = (relMeta[e.relation_type] && relMeta[e.relation_type].cn) || e.relation_type;
        return `
          <div class="s2-insp-head">
            <span class="status-pill" style="background:${col}18;color:${col};">${esc(cn)} · ${esc(e.evidence_grade || "B-机构自报")}</span>
            <button type="button" class="act-chip" data-s2-clear-focus="${esc(scope)}">返回总览</button>
          </div>
          <div class="s2-insp-triple">
            <button type="button" class="trail-btn" data-s2-pick-node="${esc(scope)}|${esc(e.source_key)}">${esc(e.source_cn)}</button>
            <span style="color:${col};font-weight:700;">—[${esc(cn)}]→</span>
            <button type="button" class="trail-btn" data-s2-pick-node="${esc(scope)}|${esc(e.target_key)}">${esc(e.target_cn)}</button>
          </div>
          <p class="s2-insp-exp">${esc(e.explanation_cn || "")}</p>
          <div class="s2-tau-stack">
            <div class="tau-item"><small>作用机制（Mechanism）</small><p>${esc(tau.mechanism || "—")}</p></div>
            <div class="tau-item"><small>成立前提（Preconditions）</small><p>${esc(tau.preconditions || "—")}</p></div>
            <div class="tau-item"><small>何时失效（Invalidation Trigger）</small><p>${esc(tau.invalidation_trigger || "—")}</p></div>
          </div>
          ${e.quote_snippet ? `<div class="s2-quote-box"><strong>原文摘录：</strong>${esc(e.quote_snippet)}</div>` : ""}
          <div class="btn-row" style="margin-top:10px;flex-wrap:wrap;">
            ${scope === "explorer" && e.doc_id ? `<button type="button" class="act-chip" data-open-doc="${esc(e.doc_id)}">看原文 ↗</button>` : ""}
            ${scope === "explorer" && e.entity_id ? `<button type="button" class="act-chip" data-open-entity="${esc(e.entity_id)}">${esc(e.entity_name || "机构档案")} ↗</button>` : ""}
            ${scope === "explorer" ? `<button type="button" class="act-chip" data-open-rel="${esc(e.rel_id)}">1-Hop 详情 ↗</button>` : ""}
          </div>`;
      }
    }

    if (selNodeKey) {
      const nd = nodes.find((x) => x.key === selNodeKey);
      if (nd) {
        const linked = edges.filter((e) => e.source_key === selNodeKey || e.target_key === selNodeKey);
        const sup = linked.filter((e) => e.relation_type !== "Challenges" && e.relation_type !== "Shifts-Constraint").length;
        const chg = linked.length - sup;
        const supPct = linked.length ? Math.round((sup / linked.length) * 100) : 50;
        return `
          <div class="s2-insp-head">
            <span class="depth-pill">${esc(layerLabel(nd.layer))}</span>
            <button type="button" class="act-chip" data-s2-clear-focus="${esc(scope)}">清除聚焦</button>
          </div>
          <h4 class="s2-insp-title">${esc(nd.label)}</h4>
          <div class="s2-insp-kpis">
            <span>直连 <strong>${linked.length}</strong> 边</span>
            <span>支持文档 <strong>${nd.doc_count || 1}</strong> 篇</span>
            ${nd.cluster_size > 1 ? `<span style="color:#b45309;">聚类合并 <strong>${nd.cluster_size}</strong> 概念</span>` : ""}
          </div>
          <div style="margin:8px 0 10px;">
            <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--muted);margin-bottom:3px;">
              <span>实证/机制侧 (${sup})</span><span>反例/约束侧 (${chg})</span>
            </div>
            <div class="dom-bar"><i class="bar-sup" style="width:${supPct}%"></i><i class="bar-chg" style="width:${100 - supPct}%"></i></div>
          </div>
          ${nd.cluster_members && nd.cluster_members.length > 1 ? `
            <div class="s2-cluster-box">
              <div style="font-size:11px;font-weight:700;color:#8c621c;margin-bottom:5px;">语义聚类合并成员（${nd.cluster_members.length}）：</div>
              <div class="s2-chip-wrap">
                ${nd.cluster_members.map((m) => `<span class="s2-mini-chip">${esc(m)}</span>`).join("")}
              </div>
            </div>` : ""}
          <div class="btn-row" style="margin:8px 0 10px;">
            <button type="button" class="act-chip" style="color:var(--pine);font-weight:600;" data-s2-set-layout="${esc(scope)}|ego">✦ 设为星图中心</button>
            ${scope === "explorer" ? `<button type="button" class="act-chip" data-open-node="${esc(nd.key)}">全库概念抽屉 ↗</button>` : ""}
          </div>
          <div style="font-size:11.5px;font-weight:700;color:var(--muted);margin-bottom:6px;">关联信号边（点击看 Rationale-τ）</div>
          <div class="s2-edge-list">
            ${linked.slice(0, 12).map((e) => {
              const col = (relMeta[e.relation_type] && relMeta[e.relation_type].color) || "#1c3d35";
              const cn = (relMeta[e.relation_type] && relMeta[e.relation_type].cn) || e.relation_type;
              const other = e.source_key === selNodeKey ? `→ ${e.target_cn}` : `← ${e.source_cn}`;
              return `
                <button type="button" class="s2-edge-item" data-s2-pick-edge="${esc(scope)}|${esc(e.rel_id)}">
                  <div style="display:flex;align-items:center;gap:6px;margin-bottom:3px;">
                    <span class="svg-dot" style="background:${col};flex:none;"></span>
                    <strong style="font-size:11.5px;color:${col};">${esc(cn)}</strong>
                    <span style="font-size:11px;color:var(--ink);font-weight:600;">${esc(other.slice(0, 26))}</span>
                  </div>
                  <div style="font-size:11px;color:var(--muted);line-height:1.45;">${esc((e.explanation_cn || "").slice(0, 86))}</div>
                </button>`;
            }).join("")}
          </div>`;
      }
    }

    // Default overview: Top high-signal edges
    return `
      <div class="s2-insp-head">
        <strong style="font-size:13px;color:var(--pine);">高信号逻辑边速览</strong>
        <span style="font-size:11px;color:var(--subtle);">${edges.length} 边可见</span>
      </div>
      <p style="font-size:11.5px;color:var(--muted);margin:0 0 10px;">点击画布任意节点高亮 1-Hop 自我中心网；点击连线展开三元组 <strong>Rationale-τ</strong>（机制 / 前提 / 失效触发器）。</p>
      <div class="s2-edge-list">
        ${edges.slice(0, 10).map((e) => {
          const col = (relMeta[e.relation_type] && relMeta[e.relation_type].color) || "#1c3d35";
          const cn = (relMeta[e.relation_type] && relMeta[e.relation_type].cn) || e.relation_type;
          return `
            <button type="button" class="s2-edge-item" data-s2-pick-edge="${esc(scope)}|${esc(e.rel_id)}">
              <div style="display:flex;align-items:center;gap:5px;margin-bottom:3px;">
                <span class="svg-dot" style="background:${col};flex:none;"></span>
                <strong style="font-size:11px;color:${col};">${esc(cn)}</strong>
                <span style="font-size:10.5px;color:var(--subtle);margin-left:auto;">${esc(e.evidence_grade || "")}</span>
              </div>
              <div style="font-size:11.5px;font-weight:600;color:var(--ink);margin-bottom:2px;">${esc(e.source_cn)} → ${esc(e.target_cn)}</div>
              <div style="font-size:11px;color:var(--muted);line-height:1.42;">${esc((e.explanation_cn || "").slice(0, 82))}</div>
            </button>`;
        }).join("")}
      </div>`;
  }

  /* ---- Tab 1: Full-Corpus 9,290-Edge Interactive Stage 2 Explorer ---- */
  function renderExplorerTab(s2) {
    const gd = s2.graphData || { nodes: [], edges: [], stats: {} };
    const st = gd.stats || {};
    const relMeta = getRelMeta();
    const ov = SROS.state.overview || { tracks: [], meta: {} };
    const tracks = ov.tracks || [];
    const activeRels = new Set(s2.relTypes || ALL_REL_TYPES);

    return `
      <div class="s2-toolbar-row">
        <div class="s2-pill-group" role="group" aria-label="图谱布局切换">
          <button type="button" class="s2-pill-btn ${s2.layout === "circular" ? "active" : ""}" data-s2-set-layout="explorer|circular">◎ 同心三环（Stage 2）</button>
          <button type="button" class="s2-pill-btn ${s2.layout === "swimlane" ? "active" : ""}" data-s2-set-layout="explorer|swimlane">☰ 三层泳道（Linear）</button>
          <button type="button" class="s2-pill-btn ${s2.layout === "ego" ? "active" : ""}" data-s2-set-layout="explorer|ego">✦ 中心星图（Ego）</button>
        </div>
        <div class="s2-pill-group" role="group" aria-label="语义聚类模式">
          <button type="button" class="s2-pill-btn ${s2.clusterMode === "clustered" ? "active" : ""}" data-s2-set-cluster="clustered">语义聚类优化</button>
          <button type="button" class="s2-pill-btn ${s2.clusterMode === "raw" ? "active" : ""}" data-s2-set-cluster="raw">原始精细节点</button>
        </div>
        <div class="s2-stat-strip">
          <span>匹配 <strong>${st.total_matched_relations || 0}</strong> 边</span>
          <span>当前 <strong>${st.visible_nodes || 0}</strong> 节点 / <strong>${st.visible_edges || 0}</strong> 边</span>
          ${s2.clusterMode === "clustered" && st.merged_cluster_members ? `<span style="color:#8c621c;">聚合同义节点 <strong>+${st.merged_cluster_members}</strong></span>` : ""}
        </div>
        <div style="margin-left:auto;display:flex;gap:5px;flex-wrap:wrap;">
          <button type="button" class="act-chip" data-s2-zoom="in" title="放大">＋</button>
          <button type="button" class="act-chip" data-s2-zoom="out" title="缩小">－</button>
          <button type="button" class="act-chip" data-s2-zoom="reset">重置视角</button>
          <button type="button" class="act-chip" data-s2-export="png|explorer">导出 PNG</button>
          <button type="button" class="act-chip" data-s2-export="csv|explorer">CSV</button>
          <button type="button" class="act-chip" data-s2-export="json|explorer">Stage 2 JSON</button>
        </div>
      </div>

      <div class="s2-explorer-grid">
        <aside class="s2-filter-panel">
          <div class="s2-filter-block">
            <label>研究议题切片</label>
            <select data-s2-filter="trackId">
              <option value="all" ${s2.trackId === "all" ? "selected" : ""}>全部议题（全库 17,833+ 边）</option>
              ${tracks.map((tr) => `<option value="${esc(tr.track_id)}" ${s2.trackId === tr.track_id ? "selected" : ""}>${esc(tr.name)}</option>`).join("")}
            </select>
          </div>
          <div class="s2-filter-block">
            <label>来源大类（A / C / D / F / R / AI4M）</label>
            <select data-s2-filter="orgGroup">
              <option value="all" ${s2.orgGroup === "all" ? "selected" : ""}>全部来源大类</option>
              <option value="A" ${s2.orgGroup === "A" ? "selected" : ""}>A · 理论与实证研究机构</option>
              <option value="C" ${s2.orgGroup === "C" ? "selected" : ""}>C · 科技公司实证</option>
              <option value="D" ${s2.orgGroup === "D" ? "selected" : ""}>D · 数据与核验机构</option>
              <option value="F" ${s2.orgGroup === "F" ? "selected" : ""}>F · 投资机构与共创平台</option>
              <option value="R" ${s2.orgGroup === "R" ? "selected" : ""}>R · 核心指定精读文献</option>
              <option value="AI4M" ${s2.orgGroup === "AI4M" ? "selected" : ""}>AI4M · 材料科学图谱</option>
            </select>
          </div>
          <div class="s2-filter-block">
            <label>节点 / 机制关键词搜索</label>
            <div style="display:flex;gap:5px;">
              <input type="text" id="s2-q-input" value="${esc(s2.query || "")}" placeholder="如：DPI、MLIP、路由、毛利…" />
              <button type="button" class="act-chip" data-s2-apply-search>搜</button>
            </div>
          </div>
          <div class="s2-filter-block">
            <label>每层最多显示节点：<strong>${s2.maxPerLayer}</strong></label>
            <input type="range" min="6" max="24" step="2" value="${s2.maxPerLayer}" data-s2-range="maxPerLayer" />
          </div>
          <div class="s2-filter-block">
            <label>最低置信度阈值：<strong>${Number(s2.minConfidence || 0).toFixed(2)}</strong></label>
            <input type="range" min="0" max="0.95" step="0.05" value="${s2.minConfidence}" data-s2-range="minConfidence" />
          </div>
          <div class="s2-filter-block">
            <label>8 类战略信号关系</label>
            <div class="s2-rel-checks">
              ${ALL_REL_TYPES.map((rt) => {
                const m = relMeta[rt] || { cn: rt, color: "#1c3d35" };
                const cnt = (st.rel_dist && st.rel_dist[rt]) || 0;
                return `
                  <label class="s2-rel-chk">
                    <input type="checkbox" value="${rt}" ${activeRels.has(rt) ? "checked" : ""} data-s2-rel-toggle="${rt}" />
                    <span class="svg-dot" style="background:${m.color}"></span>
                    <span>${esc(m.cn)}</span>
                    <em style="margin-left:auto;font-style:normal;color:var(--subtle);">${cnt}</em>
                  </label>`;
              }).join("")}
            </div>
          </div>
        </aside>

        <section class="s2-stage-wrap">
          ${s2.loadingGraph ? `<div class="s2-loading-badge">正在重算 HLG Stage 2 图谱…</div>` : ""}
          <div class="s2-viewport" id="s2-viewport-explorer">
            <div class="s2-pan-layer" id="s2-pan-explorer" style="transform:translate(${s2.panX}px,${s2.panY}px) scale(${s2.zoom});">
              ${renderInteractiveStage2Svg(gd.nodes || [], gd.edges || [], {
                layout: s2.layout,
                selectedNodeKey: s2.selectedNodeKey,
                selectedEdgeId: s2.selectedEdgeId,
                scope: "explorer",
              })}
            </div>
          </div>
          <div class="s2-stage-hint">提示：鼠标左键拖拽平移画布 · 点击节点高亮 1-Hop 关系网 · 点击连线看 Rationale-τ 三元组</div>
        </section>

        <aside class="s2-inspector-panel">
          ${renderInspector(gd.nodes || [], gd.edges || [], s2.selectedNodeKey, s2.selectedEdgeId, "explorer")}
        </aside>
      </div>`;
  }

  /* ---- Tab 2: Live Single / Batch HLG Stage 2 Builder ---- */
  function renderBuilderTab(s2) {
    const presets = s2.presets || [];
    const activeSchema = presets.find((p) => p.schema_id === s2.schemaId) || presets[0] || {
      schema_id: "v22_strategic", name: "v2.2 战略信号 16 域框架", hierarchy_levels: [], relation_types: ALL_REL_TYPES,
    };
    const levels = s2.customLevels || activeSchema.hierarchy_levels || [];
    const queue = s2.docQueue || [];
    const res = s2.batchResult;
    const relMeta = getRelMeta();
    const health = SROS.state.agentHealth || {};

    return `
      <div class="s2-builder-grid">
        <div class="s2-builder-left">
          <div class="s2-card">
            <div class="s2-card-head">
              <strong>Step 1 · 选择或自定义 Stage 1 三层 Schema</strong>
              <button type="button" class="act-chip" data-s2-toggle-schema-edit>${s2.customSchemaOpen ? "收起 Schema" : "编辑三层定义"}</button>
            </div>
            <div class="s2-preset-grid">
              ${presets.map((pr) => `
                <button type="button" class="s2-preset-btn ${pr.schema_id === s2.schemaId ? "active" : ""}" data-s2-pick-schema="${esc(pr.schema_id)}">
                  <strong>${esc(pr.name)}</strong>
                  <span>${esc(pr.tagline)}</span>
                </button>`).join("")}
            </div>
            ${s2.customSchemaOpen ? `
              <div class="s2-schema-editor">
                ${levels.map((lv, idx) => `
                  <label>
                    <span>${esc(lv.code || "T" + lv.level)} 层定义（${esc(lv.name)}）</span>
                    <textarea rows="2" data-s2-schema-level="${idx}">${esc(lv.description || "")}</textarea>
                  </label>`).join("")}
              </div>` : ""}
          </div>

          <div class="s2-card">
            <div class="s2-card-head">
              <strong>Step 2 · 单篇 / 批量文档队列 + 零 LLM 确定性预清洗门禁</strong>
              <button type="button" class="btn-pine" style="padding:5px 11px;font-size:12px;" data-s2-load-samples>✦ 加载 3 篇高信号示例试玩</button>
            </div>

            <div class="s2-upload-bar">
              <label class="s2-file-drop">
                <input type="file" id="s2-file-input" multiple accept=".md,.txt,.json,.csv,.pdf,.docx" style="display:none;" />
                <span>📎 拖入或点击上传多篇文档（MD / TXT / PDF / DOCX）</span>
              </label>
            </div>

            <form class="s2-paste-form" id="s2-add-doc-form">
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <input type="text" name="name" placeholder="文档标题（如：某 AI 公司 Q3 纪要 / 行业研究摘录）" style="flex:1;min-width:180px;" />
                <select name="evidence_grade" style="width:140px;">
                  <option value="B-机构自报">B-机构自报</option>
                  <option value="A-已核实事实">A-已核实事实</option>
                  <option value="C-第三方估算">C-第三方估算</option>
                  <option value="D-内部观点">D-内部观点</option>
                </select>
              </div>
              <textarea name="text" rows="3" placeholder="粘贴文章、BP、访谈纪要或行业案例文本… 加入队列时自动运行零 LLM 确定性预清洗门禁（空话密度 / 分母缺口 / MOIC与DPI口径预警）"></textarea>
              <div class="btn-row">
                <button type="submit" class="btn-secondary" style="padding:5px 12px;font-size:12px;">+ 加入 Stage 2 批处理队列</button>
                ${queue.length ? `<button type="button" class="act-chip" style="color:var(--red);" data-s2-clear-queue>清空队列</button>` : ""}
              </div>
            </form>

            ${queue.length ? `
              <div class="s2-queue-list">
                ${queue.map((d, i) => {
                  const pc = d.preclean || {};
                  const vCls = pc.verdict === "pass" ? "supported" : pc.verdict === "caution" ? "contested" : "challenged";
                  return `
                    <div class="s2-queue-item">
                      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                        <strong style="font-size:12.5px;color:var(--ink);">${i + 1}. ${esc(d.name)}</strong>
                        <span class="status-pill ${vCls}">预检 ${pc.quality_score ?? 85} 分 · 封顶 ${esc(pc.recommended_grade || d.evidence_grade)}</span>
                        <button type="button" class="act-chip" style="margin-left:auto;color:var(--red);" data-s2-rm-doc="${i}">移除</button>
                      </div>
                      ${(pc.flags || []).length ? `
                        <div class="s2-flag-list">
                          ${pc.flags.map((f) => `<span class="s2-flag ${esc(f.severity)}" title="${esc(f.detail)}">⚑ ${esc(f.label)}</span>`).join("")}
                        </div>` : `<div style="font-size:11px;color:var(--pine);margin-top:3px;">✓ 确定性预清洗门禁通过：无空话堆砌、无 MOIC/DPI 混写风险。</div>`}
                    </div>`;
                }).join("")}
              </div>` : `<p style="font-size:12px;color:var(--subtle);margin:10px 0 0;">队列为空：可直接点右上角「✦ 加载 3 篇高信号示例试玩」体验完整 Stage 2 批量建图与全库碰撞。</p>`}

            <div class="s2-run-footer">
              <div style="font-size:11.5px;color:var(--muted);">
                当前推理引擎：<strong>${health.llm_live ? "DeepSeek 实时抽取 + 确定性门禁" : "本地确定性多边引擎（可在顶栏「智能体」配 DeepSeek Key 解锁满血抽取）"}</strong>
              </div>
              <button type="button" class="btn-pine" style="padding:9px 18px;font-size:13.5px;font-weight:700;" data-s2-run-batch ${s2.runningBatch || !queue.length ? "disabled" : ""}>
                ${s2.runningBatch ? "⏳ 正在运行 Stage 2 批量建图…" : `🚀 运行 HLG Stage 2 建图（${queue.length} 篇）`}
              </button>
            </div>
          </div>
        </div>

        <div class="s2-builder-right">
          ${res ? `
            <div class="s2-card" style="padding-bottom:14px;">
              <div class="s2-card-head" style="flex-wrap:wrap;">
                <div>
                  <strong style="color:var(--pine);">Step 3 · Stage 2 建图结果实时游乐场</strong>
                  <span class="status-pill supported" style="margin-left:6px;">${res.mode === "deepseek_live" ? "DeepSeek 实时抽取" : "本地确定性抽取"} · ${res.progress?.done || 0}/${res.progress?.total || 0} 篇完成</span>
                  ${res.committed ? `<span class="decision-badge done" style="margin-left:6px;">✓ 已融合入库</span>` : ""}
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;">
                  <div class="s2-pill-group">
                    <button type="button" class="s2-pill-btn ${s2.batchLayout === "circular" ? "active" : ""}" data-s2-set-layout="builder|circular">◎ 同心三环</button>
                    <button type="button" class="s2-pill-btn ${s2.batchLayout === "swimlane" ? "active" : ""}" data-s2-set-layout="builder|swimlane">☰ 三层泳道</button>
                  </div>
                  ${!res.committed ? `<button type="button" class="btn-decide" style="padding:5px 12px;font-size:12px;" data-s2-commit-batch>✓ 融合入库至全库</button>` : ""}
                  <button type="button" class="btn-pine" style="padding:5px 12px;font-size:12px;" data-s2-to-deep-track>🚀 基于本次 Stage 2 HLG 生成新研究议题</button>
                  <button type="button" class="act-chip" data-s2-export="json|builder">导出 Stage 2 JSON</button>
                  <button type="button" class="act-chip" data-s2-export="csv|builder">CSV</button>
                  <button type="button" class="act-chip" data-s2-export="png|builder">PNG</button>
                </div>
              </div>

              <div class="s2-builder-canvas-split">
                <div class="s2-viewport compact">
                  ${renderInteractiveStage2Svg(res.merged_graph?.nodes || [], res.merged_graph?.edges || [], {
                    layout: s2.batchLayout || "circular",
                    selectedNodeKey: s2.batchSelectedNode,
                    selectedEdgeId: s2.batchSelectedEdge,
                    scope: "builder",
                  })}
                </div>
                <div class="s2-builder-insp">
                  ${renderInspector(res.merged_graph?.nodes || [], res.merged_graph?.edges || [], s2.batchSelectedNode, s2.batchSelectedEdge, "builder")}
                </div>
              </div>

              ${(res.collisions || []).length ? `
                <div class="s2-collision-box">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                    <strong style="font-size:13px;color:#8b2635;">⚡ 全库交叉碰撞检测（新抽 HLG 命中 ${res.collisions.length} 处既有分歧 / 子问题）</strong>
                    <span style="font-size:11px;color:var(--muted);">点击直接跳转核验原判断</span>
                  </div>
                  <div class="s2-collision-grid">
                    ${res.collisions.slice(0, 6).map((c) => `
                      <div class="s2-collision-card">
                        <div style="display:flex;justify-content:space-between;gap:6px;align-items:center;">
                          <span class="status-pill ${c.target_type === "conflict" ? "challenged" : "contested"}">${c.target_type === "conflict" ? "显式分歧" : "研究子题"} · ${esc(c.track_id.toUpperCase())}</span>
                          <button type="button" class="act-chip" data-enter-track="${esc(c.track_id)}">前往核验 ↗</button>
                        </div>
                        <div style="font-size:12.5px;font-weight:700;color:var(--ink);margin:5px 0 3px;">${esc(c.title)}</div>
                        <div style="font-size:11px;color:var(--muted);">命中关键词：${esc((c.overlap_terms || []).join(" · "))}</div>
                      </div>`).join("")}
                  </div>
                </div>` : ""}

              <div class="c-block" style="margin-top:12px;padding:12px 14px;background:#f3faf6;border-color:#b8d4c8;">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                  <div>
                    <strong style="font-size:13px;color:var(--pine);">一键转化为独立战略研究台（含论据、分歧与论证过程）</strong>
                    <div style="font-size:12px;color:var(--muted);margin-top:2px;">直接基于上方已抽取的 ${(res.merged_graph?.edges || []).length} 条 Stage 2 HLG 逻辑边 + 全库 1,032 篇 / 17,833 边召回，自动立题并生成 3 阶段完整研究台</div>
                  </div>
                  <button type="button" class="btn-pine" style="padding:7px 14px;font-size:12.5px;font-weight:700;" data-s2-to-deep-track>🚀 基于本次 Stage 2 HLG 生成新研究议题（含论据与论证过程）→</button>
                </div>
              </div>

              <details class="stage-fold" style="margin-top:12px;">
                <summary>▸ 查看标准 Stage 2 原生 JSON 结构（type: "stage2" · 含每篇 Level3/Level2/Level1 与 Rationale-τ）</summary>
                <pre class="s2-json-pre">${esc(JSON.stringify({
                  id: res.id,
                  type: res.type,
                  status: res.status,
                  progress: res.progress,
                  documents: (res.documents || []).map((d) => ({
                    id: d.id, name: d.name, evidence_grade: d.evidence_grade, preclean_score: d.preclean?.quality_score,
                    hlg: { Level3: d.hlg?.Level3, Level2: d.hlg?.Level2, Level1: d.hlg?.Level1, relation_count: (d.hlg?.relations || []).length },
                  })),
                }, null, 2))}</pre>
              </details>
            </div>` : `
            <div class="s2-card s2-builder-placeholder">
              <div style="font-size:36px;margin-bottom:10px;">🧬</div>
              <h3>内嵌 Isophany HLG Stage 2 实时建图台</h3>
              <p>把原本独立的 Stage 2 流水线直接搬进 Strategic Research OS：</p>
              <ul>
                <li><strong>Step 1 · 定制三层 Schema</strong>：一键套用 v2.2 战略信号 16 域、AI4M 物理建模或企业 BP 诊断模板。</li>
                <li><strong>Step 2 · 零 LLM 确定性预清洗门禁</strong>：入库前自动拦截空话套话、缺分母百分比、账面 MOIC 混写实收 DPI 与自报升格。</li>
                <li><strong>Step 3 · 实时建图 × 全库碰撞 × 一键入库</strong>：同心三环 / 三层泳道即时交互，自动对撞全库 17,833 边与 18 组显式分歧，一键融合进 SQLite / 离线快照。</li>
              </ul>
              <button type="button" class="btn-pine" style="margin-top:8px;" data-s2-load-and-run-demo>✦ 一键加载 3 篇示例并运行 Stage 2 建图</button>
            </div>`}
        </div>
      </div>`;
  }

  /* ---- Main Page Renderer ---- */
  SROS.renderHlgStage2Page = function renderHlgStage2Page() {
    const s2 = SROS.state.stage2;
    return `
      <main class="page-shell s2-page-shell">
        <section class="s2-hero-banner">
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
              <span class="depth-pill">HLG Stage 2 内嵌工坊 · v5.7</span>
              <span class="mm-logic-pill" style="max-width:none;">全量 1,032 篇 / 17,833 边战略逻辑大库 × 确定性预清洗门禁 × 语义聚类</span>
            </div>
            <h1>HLG Stage 2 交互图谱与实时建图工坊</h1>
            <p>一边在 <strong>1,032 篇 / 17,833+ 边全量战略逻辑图谱</strong> 里切换同心三环 / 三层泳道 / 中心星图与语义聚类玩转多跳溯源，一边直接投喂单篇或批量文档跑 <strong>Stage 2 建图 + 全库冲突碰撞 + 一键融合入库</strong>。</p>
          </div>
          <div class="s2-hero-tabs" role="tablist">
            <button type="button" class="s2-main-tab ${s2.subtab === "explorer" ? "active" : ""}" data-s2-subtab="explorer">🕸️ 全量 HLG 交互探索台</button>
            <button type="button" class="s2-main-tab ${s2.subtab === "builder" ? "active" : ""}" data-s2-subtab="builder">⚙️ Stage 2 实时建图工坊</button>
          </div>
        </section>

        ${s2.subtab === "explorer" ? renderExplorerTab(s2) : renderBuilderTab(s2)}
      </main>`;
  };

  /* ---- Pan/Zoom Mouse Binding & PNG/CSV/JSON Exports ---- */
  SROS.bindStage2PanZoom = function bindStage2PanZoom() {
    const vp = document.getElementById("s2-viewport-explorer");
    const layer = document.getElementById("s2-pan-explorer");
    if (!vp || !layer || vp.dataset.s2Bound) return;
    vp.dataset.s2Bound = "1";
    let dragging = false;
    let sx = 0, sy = 0, ox = 0, oy = 0;

    vp.addEventListener("mousedown", (e) => {
      if (e.target.closest("[data-s2-pick-node], [data-s2-pick-edge]")) return;
      dragging = true;
      sx = e.clientX; sy = e.clientY;
      ox = SROS.state.stage2.panX; oy = SROS.state.stage2.panY;
      vp.style.cursor = "grabbing";
    });
    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      SROS.state.stage2.panX = ox + (e.clientX - sx);
      SROS.state.stage2.panY = oy + (e.clientY - sy);
      layer.style.transform = `translate(${SROS.state.stage2.panX}px,${SROS.state.stage2.panY}px) scale(${SROS.state.stage2.zoom})`;
    });
    window.addEventListener("mouseup", () => {
      if (dragging) { dragging = false; vp.style.cursor = "grab"; }
    });
    vp.addEventListener("wheel", (e) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const delta = e.deltaY < 0 ? 1.12 : 0.89;
      SROS.state.stage2.zoom = Math.max(0.45, Math.min(2.4, +(SROS.state.stage2.zoom * delta).toFixed(2)));
      layer.style.transform = `translate(${SROS.state.stage2.panX}px,${SROS.state.stage2.panY}px) scale(${SROS.state.stage2.zoom})`;
    }, { passive: false });
  };

  SROS.exportStage2Artifact = function exportStage2Artifact(format, scope) {
    const s2 = SROS.state.stage2;
    const data = scope === "builder" ? (s2.batchResult || {}) : (s2.graphData || {});
    const edges = scope === "builder" ? (data.merged_graph?.edges || []) : (data.edges || []);
    const stamp = new Date().toISOString().slice(0, 10);

    if (format === "json") {
      const payload = scope === "builder" ? data : { type: "stage2_subgraph", exported_at: stamp, ...data };
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `SROS_HLG_Stage2_${scope}_${stamp}.json`;
      a.click();
      return;
    }
    if (format === "csv") {
      const header = ["rel_id", "source_layer", "source_cn", "relation_type", "target_layer", "target_cn", "evidence_grade", "confidence", "explanation_cn", "mechanism", "preconditions", "invalidation_trigger"];
      const rows = [header.join(",")].concat(edges.map((e) => {
        const tau = e.rationale_tau || {};
        return [
          e.rel_id, e.source_layer, e.source_cn, e.relation_type, e.target_layer, e.target_cn,
          e.evidence_grade, e.confidence, e.explanation_cn, tau.mechanism || "", tau.preconditions || "", tau.invalidation_trigger || "",
        ].map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`).join(",");
      }));
      const blob = new Blob(["\ufeff" + rows.join("\n")], { type: "text/csv;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `SROS_HLG_Stage2_${scope}_${stamp}.csv`;
      a.click();
      return;
    }
    if (format === "png") {
      const svgEl = document.getElementById(`s2-svg-${scope}`);
      if (!svgEl) return;
      const xml = new XMLSerializer().serializeToString(svgEl);
      const img = new Image();
      const svgBlob = new Blob([xml], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(svgBlob);
      img.onload = () => {
        const cv = document.createElement("canvas");
        cv.width = svgEl.viewBox.baseVal.width * 2;
        cv.height = svgEl.viewBox.baseVal.height * 2;
        const ctx = cv.getContext("2d");
        ctx.fillStyle = "#faf8f3";
        ctx.fillRect(0, 0, cv.width, cv.height);
        ctx.scale(2, 2);
        ctx.drawImage(img, 0, 0);
        URL.revokeObjectURL(url);
        const a = document.createElement("a");
        a.href = cv.toDataURL("image/png");
        a.download = `SROS_HLG_Stage2_${scope}_${stamp}.png`;
        a.click();
      };
      img.src = url;
    }
  };
})();
