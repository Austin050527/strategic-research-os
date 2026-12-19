/* Dual-Mode HLG Semantic SVG Renderer v5.4 — 3-Tier Swimlane (Linear) + Stage 2 Concentric 3-Ring (Circular) */
(function () {
  const SROS = (window.SROS = window.SROS || {});

  const SHORT_REL = {
    Validates: "实证",
    Challenges: "反例",
    "Shifts-Constraint": "约束",
    Operationalizes: "落地",
    "Couples-With": "耦合",
    Signals: "信号",
    "Emerges-From": "涌现",
    Anchors: "锚定",
  };

  const DASHED_REL = new Set(["Couples-With", "Shifts-Constraint", "Emerges-From"]);

  function wrapSvgLabel(text, maxPerLine, maxLines) {
    const clean = String(text || "").trim().replace(/\s+/g, " ");
    if (!clean) return [""];
    const lines = [];
    let cur = "";
    let curWeight = 0;
    for (const ch of clean) {
      const w = /[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]/.test(ch) ? 1.0 : 0.56;
      if (curWeight + w > maxPerLine && cur.length > 0) {
        lines.push(cur);
        if (lines.length >= maxLines) break;
        cur = ch;
        curWeight = w;
      } else {
        cur += ch;
        curWeight += w;
      }
    }
    if (lines.length < maxLines && cur) lines.push(cur);
    if (lines.length === maxLines) {
      const consumed = lines.join("").length;
      if (consumed < clean.length) {
        const last = lines[maxLines - 1];
        lines[maxLines - 1] = last.slice(0, Math.max(1, last.length - 1)) + "…";
      }
    }
    return lines;
  }

  SROS.wrapSvgLabel = wrapSvgLabel;
  SROS.SHORT_REL = SHORT_REL;
  SROS.DASHED_REL = DASHED_REL;

  function renderCircularSvgBody(rels, nodeMap, relMeta, width, prefix) {
    const layers = { T3: [], T2: [], T1: [] };
    for (const nd of nodeMap.values()) {
      const l = nd.layer === "T3" || nd.layer === "T1" ? nd.layer : "T2";
      layers[l].push(nd);
    }

    const rT1 = layers.T1.length <= 1 ? 0 : Math.max(106, Math.ceil((layers.T1.length * 114) / (2 * Math.PI)));
    const rT2 = Math.max(rT1 + 98, Math.ceil((Math.max(layers.T2.length, 3) * 120) / (2 * Math.PI)));
    const rT3 = Math.max(rT2 + 96, Math.ceil((Math.max(layers.T3.length, 3) * 126) / (2 * Math.PI)));
    const w = Math.max(width, Math.round((rT3 + 96) * 2));
    const h = Math.max(520, Math.round((rT3 + 68) * 2));
    const cx = w / 2;
    const cy = h / 2;

    const pos = new Map();
    const placeRing = (arr, radius, angleOffset, boxW) => {
      const n = arr.length;
      if (!n) return;
      arr.forEach((nd, i) => {
        const ang = (2 * Math.PI * i) / n + angleOffset;
        const x = cx + (n === 1 && radius === 0 ? 0 : Math.cos(ang) * radius);
        const y = cy + (n === 1 && radius === 0 ? 0 : Math.sin(ang) * radius);
        const lines = wrapSvgLabel(nd.label, Math.max(7, Math.floor((boxW - 16) / 10.6)), 2);
        const boxH = lines.length === 1 ? 28 : 40;
        pos.set(nd.key, { ...nd, x, y, w: boxW, h: boxH, lines });
      });
    };

    placeRing(layers.T3, rT3, -Math.PI / 2, 128);
    placeRing(layers.T2, rT2, -Math.PI / 2 + 0.32, 120);
    placeRing(layers.T1, rT1, -Math.PI / 2 + 0.64, 112);

    const ringsSvg = `
      <g>
        <circle cx="${cx}" cy="${cy}" r="${rT3.toFixed(1)}" fill="none" stroke="#1c3d35" stroke-opacity="0.18" stroke-width="1.2" stroke-dasharray="6 5" />
        <circle cx="${cx}" cy="${cy}" r="${rT2.toFixed(1)}" fill="none" stroke="#3a5a52" stroke-opacity="0.22" stroke-width="1.2" stroke-dasharray="4 4" />
        ${rT1 > 0 ? `<circle cx="${cx}" cy="${cy}" r="${rT1.toFixed(1)}" fill="none" stroke="#b08944" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="3 3" />` : ""}
        <text x="${(cx + rT3 - 10).toFixed(1)}" y="${(cy - rT3 + 18).toFixed(1)}" font-size="11" font-weight="700" fill="#1c3d35" opacity="0.78">外环 T3 · 宏观域</text>
        <text x="${(cx + rT2 - 8).toFixed(1)}" y="${(cy - rT2 + 16).toFixed(1)}" font-size="10.5" font-weight="700" fill="#3a5a52" opacity="0.82">中环 T2 · 研究议题</text>
        ${rT1 > 0 ? `<text x="${cx.toFixed(1)}" y="${(cy - rT1 - 24).toFixed(1)}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#8c621c" opacity="0.88">内环 T1 · 实证机制</text>` : ""}
      </g>`;

    const usedTypes = new Set();
    const defsParts = [];
    const edgePaths = [];
    const edgeLabels = [];

    rels.forEach((r, idx) => {
      const a = pos.get(r.source_key);
      const b = pos.get(r.target_key);
      if (!a || !b || a.key === b.key) return;
      usedTypes.add(r.relation_type);
      const color = (relMeta[r.relation_type] && relMeta[r.relation_type].color) || r.rel_color || "#1c3d35";
      const shortCn = SHORT_REL[r.relation_type] || r.rel_cn || r.relation_type;
      const dashed = DASHED_REL.has(r.relation_type);

      // Gentle pull toward center for clean radial bundling
      const midX = (a.x + b.x) / 2;
      const midY = (a.y + b.y) / 2;
      const cpx = midX * 0.84 + cx * 0.16 + ((idx % 2 === 0 ? 1 : -1) * 14);
      const cpy = midY * 0.84 + cy * 0.16 + ((idx % 2 === 0 ? -1 : 1) * 10);

      const t = idx % 2 === 0 ? 0.48 : 0.56;
      const lx = (1 - t) * (1 - t) * a.x + 2 * (1 - t) * t * cpx + t * t * b.x;
      const ly = (1 - t) * (1 - t) * a.y + 2 * (1 - t) * t * cpy + t * t * b.y;

      defsParts.push(`<marker id="${prefix}-arr-${idx}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="${color}" /></marker>`);
      edgePaths.push(`
        <path d="M ${a.x.toFixed(1)} ${a.y.toFixed(1)} Q ${cpx.toFixed(1)} ${cpy.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}"
              fill="none" stroke="${color}" stroke-width="1.75" stroke-opacity="0.76"
              ${dashed ? 'stroke-dasharray="5 3.5"' : ""}
              marker-end="url(#${prefix}-arr-${idx})" data-pick-svg-rel="${SROS.esc(r.rel_id)}" style="cursor:pointer" />`);
      edgeLabels.push(`
        <g data-pick-svg-rel="${SROS.esc(r.rel_id)}" style="cursor:pointer">
          <rect x="${(lx - 18).toFixed(1)}" y="${(ly - 8.5).toFixed(1)}" width="36" height="16" rx="8" fill="#ffffff" stroke="${color}" stroke-width="1" />
          <text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" font-size="9" fill="${color}" font-weight="700">${SROS.esc(shortCn)}</text>
        </g>`);
    });

    const nodesSvg = [...pos.values()].map((nd) => {
      const fill = nd.layer === "T3" ? "#1c3d35" : nd.layer === "T1" ? "#faf4e8" : "#eef3f1";
      const stroke = nd.layer === "T3" ? "#1c3d35" : nd.layer === "T1" ? "#b08944" : "#3a5a52";
      const textFill = nd.layer === "T3" ? "#faf7f0" : "#18201e";
      const lineH = 13.5;
      const startY = nd.y - ((nd.lines.length - 1) * lineH) / 2 + 3.5;
      const tspans = nd.lines.map((ln, i) => `<tspan x="${nd.x.toFixed(1)}" y="${(startY + i * lineH).toFixed(1)}">${SROS.esc(ln)}</tspan>`).join("");
      return `
        <g data-pick-svg-node="${SROS.esc(nd.key)}" style="cursor:pointer">
          <rect x="${(nd.x - nd.w / 2).toFixed(1)}" y="${(nd.y - nd.h / 2).toFixed(1)}" width="${nd.w.toFixed(1)}" height="${nd.h}" rx="12" fill="${fill}" stroke="${stroke}" stroke-width="1.35" />
          <text text-anchor="middle" font-size="10.2" fill="${textFill}" font-weight="600">${tspans}</text>
        </g>`;
    }).join("");

    return {
      usedTypes,
      totalW: w,
      totalH: h,
      svgInner: `<defs>${defsParts.join("")}</defs>${ringsSvg}${edgePaths.join("")}${nodesSvg}${edgeLabels.join("")}`,
    };
  }

  SROS.renderHlgSvg = function renderHlgSvg(relations, opts) {
    const o = opts || {};
    let width = o.width || 900;
    const rels = (relations || []).filter(Boolean).slice(0, o.maxEdges || 16);
    if (!rels.length) {
      return `<div class="svg-box"><p style="margin:12px;color:#788480;font-size:13px;">当前筛选条件下暂无可渲染的逻辑关系图谱。</p></div>`;
    }

    const relMeta = (SROS.state.overview && SROS.state.overview.rel_meta) || {
      Validates: { cn: "实证支撑", color: "#1c5d48" },
      Challenges: { cn: "反例证伪", color: "#8b2635" },
      "Shifts-Constraint": { cn: "约束迁移", color: "#b45309" },
      Operationalizes: { cn: "实践落地", color: "#8c6a2b" },
      "Couples-With": { cn: "机制耦合", color: "#0f766e" },
      Signals: { cn: "前置信号", color: "#0284c7" },
      "Emerges-From": { cn: "议题涌现", color: "#7c3aed" },
      Anchors: { cn: "框架锚定", color: "#5b6be1" },
    };

    const nodeMap = new Map();
    for (const r of rels) {
      if (!nodeMap.has(r.source_key)) {
        nodeMap.set(r.source_key, { key: r.source_key, label: r.source_cn || r.source_key, layer: r.source_layer || "T2" });
      }
      if (!nodeMap.has(r.target_key)) {
        nodeMap.set(r.target_key, { key: r.target_key, label: r.target_cn || r.target_key, layer: r.target_layer || "T2" });
      }
    }

    const layout = o.layout || SROS.state.hlgLayout || "swimlane";
    const prefix = `sros-${(o.graphId || "g").replace(/[^a-zA-Z0-9]/g, "")}`;
    let usedTypes = new Set();
    let totalH = 260;
    let svgInner = "";

    if (layout === "circular") {
      const circ = renderCircularSvgBody(rels, nodeMap, relMeta, width, prefix);
      usedTypes = circ.usedTypes;
      width = circ.totalW || width;
      totalH = circ.totalH;
      svgInner = circ.svgInner;
    } else {
      // Group strictly into 3 horizontal swimlanes: T3 (top) -> T2 (middle) -> T1 (bottom)
      const laneMeta = [
        { key: "T3", title: "宏观战略域与理论锚点（HLG-T3）", nodes: [] },
        { key: "T2", title: "核心研究议题与争论（HLG-T2）", nodes: [] },
        { key: "T1", title: "实证机制与企业案例（HLG-T1）", nodes: [] },
      ];
      const byKey = { T3: laneMeta[0], T2: laneMeta[1], T1: laneMeta[2] };
      for (const nd of nodeMap.values()) {
        const l = nd.layer === "T3" || nd.layer === "T1" ? nd.layer : "T2";
        byKey[l].nodes.push(nd);
      }

      const activeLanes = laneMeta.filter((l) => l.nodes.length > 0);
      const padX = 24;
      const laneGap = 14;
      let curY = 12;
      const pos = new Map();
      const laneBoxes = [];

      for (const lane of activeLanes) {
        const count = lane.nodes.length;
        const maxCols = o.fullscreen ? 6 : 5;
        const rows = Math.ceil(count / maxCols);
        const laneH = 34 + rows * 68 + 14;
        laneBoxes.push({ y: curY, h: laneH, title: lane.title, key: lane.key });

        for (let rIdx = 0; rIdx < rows; rIdx++) {
          const slice = lane.nodes.slice(rIdx * maxCols, (rIdx + 1) * maxCols);
          const nInRow = slice.length;
          const availW = width - padX * 2;
          const slotW = availW / Math.max(nInRow, 1);
          const boxW = Math.min(Math.max(slotW - 18, 128), o.fullscreen ? 220 : 185);
          const maxChars = Math.max(8, Math.floor((boxW - 22) / 11.4));
          const cy = curY + 34 + rIdx * 68 + 28 + (rIdx % 2 === 1 ? 4 : 0);

          slice.forEach((nd, i) => {
            const cx = padX + slotW * (i + 0.5);
            const lines = wrapSvgLabel(nd.label, maxChars, 2);
            const boxH = lines.length === 1 ? 40 : 52;
            const staggerY = nInRow >= 4 ? (i % 2 === 0 ? -5 : 7) : 0;
            pos.set(nd.key, { ...nd, lines, x: cx, y: cy + staggerY, w: boxW, h: boxH });
          });
        }
        curY += laneH + laneGap;
      }

      totalH = Math.max(curY + 8, 220);

      const lanesSvg = laneBoxes.map((lb) => `
        <g>
          <rect x="10" y="${lb.y}" width="${width - 20}" height="${lb.h}" rx="10"
                fill="${lb.key === "T3" ? "#f4f6f5" : lb.key === "T1" ? "#fcf9f2" : "#f9faf9"}"
                stroke="#e5dfd2" stroke-width="1" />
          <text x="22" y="${lb.y + 19}" font-size="11" font-weight="600" fill="#788480">${SROS.esc(lb.title)}</text>
        </g>`).join("");

      const defsParts = [];
      const edgePaths = [];
      const edgeLabels = [];
      const pairHit = new Map();

      rels.forEach((r, idx) => {
        const a = pos.get(r.source_key);
        const b = pos.get(r.target_key);
        if (!a || !b || a.key === b.key) return;
        usedTypes.add(r.relation_type);
        const color = (relMeta[r.relation_type] && relMeta[r.relation_type].color) || r.rel_color || "#1c3d35";
        const shortCn = SHORT_REL[r.relation_type] || r.rel_cn || r.relation_type;
        const dashed = DASHED_REL.has(r.relation_type);
        const pairKey = [a.key, b.key].sort().join("|");
        const hitIdx = pairHit.get(pairKey) || 0;
        pairHit.set(pairKey, hitIdx + 1);

        let sx = a.x, sy = a.y, tx = b.x, ty = b.y;
        if (Math.abs(a.y - b.y) > 36) {
          sy = a.y > b.y ? a.y - a.h / 2 : a.y + a.h / 2;
          ty = b.y > a.y ? b.y - b.h / 2 : b.y + b.h / 2;
        } else {
          sx = a.x < b.x ? a.x + a.w / 2 : a.x - a.w / 2;
          tx = b.x < a.x ? b.x + b.w / 2 : b.x - b.w / 2;
        }

        const midX = (sx + tx) / 2;
        const midY = (sy + ty) / 2;
        const dy = ty - sy;
        const bend = (hitIdx % 2 === 0 ? 1 : -1) * (18 + hitIdx * 12);
        const cpx = midX + (Math.abs(dy) > 30 ? bend : 0);
        const cpy = midY + (Math.abs(dy) <= 30 ? -24 - hitIdx * 14 : 0);

        const t = idx % 2 === 0 ? 0.45 : 0.58;
        const lx = (1 - t) * (1 - t) * sx + 2 * (1 - t) * t * cpx + t * t * tx;
        const ly = (1 - t) * (1 - t) * sy + 2 * (1 - t) * t * cpy + t * t * ty;

        defsParts.push(`<marker id="${prefix}-arr-${idx}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="${color}" /></marker>`);
        edgePaths.push(`
          <path d="M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${cpx.toFixed(1)} ${cpy.toFixed(1)} ${tx.toFixed(1)} ${ty.toFixed(1)}"
                fill="none" stroke="${color}" stroke-width="1.75" stroke-opacity="0.78"
                ${dashed ? 'stroke-dasharray="5 3.5"' : ""}
                marker-end="url(#${prefix}-arr-${idx})" data-pick-svg-rel="${SROS.esc(r.rel_id)}" style="cursor:pointer" />`);
        edgeLabels.push(`
          <g data-pick-svg-rel="${SROS.esc(r.rel_id)}" style="cursor:pointer">
            <rect x="${(lx - 20).toFixed(1)}" y="${(ly - 9).toFixed(1)}" width="40" height="17" rx="8" fill="#ffffff" stroke="${color}" stroke-width="1" />
            <text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" font-size="9.5" fill="${color}" font-weight="700">${SROS.esc(shortCn)}</text>
          </g>`);
      });

      const nodesSvg = [...pos.values()].map((nd) => {
        const fill = nd.layer === "T3" ? "#1c3d35" : nd.layer === "T1" ? "#faf4e8" : "#eef3f1";
        const stroke = nd.layer === "T3" ? "#1c3d35" : nd.layer === "T1" ? "#b08944" : "#3a5a52";
        const textFill = nd.layer === "T3" ? "#faf7f0" : "#18201e";
        const lineH = 15;
        const startY = nd.y - ((nd.lines.length - 1) * lineH) / 2 + 4;
        const tspans = nd.lines.map((ln, i) => `<tspan x="${nd.x.toFixed(1)}" y="${(startY + i * lineH).toFixed(1)}">${SROS.esc(ln)}</tspan>`).join("");
        return `
          <g data-pick-svg-node="${SROS.esc(nd.key)}" style="cursor:pointer">
            <rect x="${(nd.x - nd.w / 2).toFixed(1)}" y="${(nd.y - nd.h / 2).toFixed(1)}" width="${nd.w.toFixed(1)}" height="${nd.h}" rx="8" fill="${fill}" stroke="${stroke}" stroke-width="1.25" />
            <text text-anchor="middle" font-size="11" fill="${textFill}" font-weight="600">${tspans}</text>
          </g>`;
      }).join("");

      svgInner = `<defs>${defsParts.join("")}</defs>${lanesSvg}${edgePaths.join("")}${nodesSvg}${edgeLabels.join("")}`;
    }

    const allLegendTypes = ["Challenges", "Shifts-Constraint", "Validates", "Signals", "Emerges-From", "Operationalizes", "Couples-With", "Anchors"];
    const legend = allLegendTypes.filter((t) => usedTypes.has(t) || o.fullLegend).map((t) => {
      const m = relMeta[t] || { cn: t, color: "#1c3d35" };
      return `<span><i class="svg-dot" style="background:${m.color}"></i>${SROS.esc(m.cn)}</span>`;
    }).join("");

    return `
      <div class="svg-box">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;flex-wrap:wrap;">
          <div class="svg-legend">${legend}</div>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <div class="s2-inline-toggle" role="group" aria-label="HLG 图谱布局切换">
              <button type="button" class="s2-tog-btn ${layout === "swimlane" ? "active" : ""}" data-set-hlg-layout="swimlane">三层泳道</button>
              <button type="button" class="s2-tog-btn ${layout === "circular" ? "active" : ""}" data-set-hlg-layout="circular">同心三环 (Stage 2)</button>
            </div>
            <button type="button" class="act-chip" style="color:var(--pine);border-color:#b8cfc5;background:#f2f8f5;font-weight:600;" data-open-stage2-studio="explorer|${SROS.esc(SROS.state.trackId || "all")}">HLG 工坊玩转 ↗</button>
            ${o.fullscreen ? "" : `<button type="button" class="act-chip" data-open-fullscreen-graph="${SROS.esc(o.graphId || "current")}">全屏放大 ⤢</button>`}
          </div>
        </div>
        <svg viewBox="0 0 ${width} ${totalH}" width="100%" style="min-width:${Math.min(width, 580)}px;display:block;" role="img" aria-label="三层 HLG 语义论证图谱">
          ${svgInner}
        </svg>
      </div>`;
  };
})();
