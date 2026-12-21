/* Full v3.2 + AI4M Glass-Floor Evidence Drawer (+1 Hop & Cross-Org Matrix), 26-Domain Corpus Explorer, Dual-Org Compare & Entity/Doc Drawers */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const esc = SROS.esc;

  function renderTauBlock(tau) {
    if (!tau || (!tau.mechanism && !tau.preconditions && !tau.invalidation_trigger)) return "";
    return `
      <div class="tau-grid">
        <div class="tau-item"><small>作用机制</small><p>${esc(tau.mechanism || "—")}</p></div>
        <div class="tau-item"><small>成立前提</small><p>${esc(tau.preconditions || "—")}</p></div>
        <div class="tau-item"><small>何时失效</small><p>${esc(tau.invalidation_trigger || "—")}</p></div>
      </div>`;
  }
  SROS.renderTauBlock = renderTauBlock;

  function renderRelCard(r) {
    const ver = r.verification_status || "unverified";
    return `
      <article class="c-block" style="padding:12px 14px;margin-bottom:10px;">
        <div class="c-block-head" style="margin-bottom:6px;">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="status-pill" style="background:${r.rel_color || "#1c3d35"}18;color:${r.rel_color || "#1c3d35"};">
              ${esc(r.rel_cn || r.relation_type)} · ${esc(r.evidence_grade || "已核实事实")}
            </span>
            ${ver === "verified" ? `<span class="status-pill supported">✓ 已复核</span>` : ver === "flagged" ? `<span class="status-pill challenged">⚑ 存疑</span>` : ""}
          </div>
          <div class="c-actions">
            ${r.entity_id ? `<button type="button" class="act-chip" data-open-entity="${esc(r.entity_id)}">${esc(r.entity_name || r.entity_id)} ↗</button>` : ""}
            ${r.doc_id ? `<button type="button" class="act-chip" data-open-doc="${esc(r.doc_id)}">看原文 ↗</button>` : ""}
            <button type="button" class="act-chip" data-open-rel="${esc(r.rel_id)}">逻辑详情 ↗</button>
          </div>
        </div>
        <div style="font-size:13px;font-weight:700;color:var(--pine);margin-bottom:4px;">
          <button type="button" class="trail-btn" data-open-node="${esc(r.source_key)}">${esc(r.source_cn)}</button>
          <span style="color:var(--gold);margin:0 4px;">—[${esc(r.rel_cn || r.relation_type)}]→</span>
          <button type="button" class="trail-btn" data-open-node="${esc(r.target_key)}">${esc(r.target_cn)}</button>
        </div>
        <p class="c-summary" style="font-size:12.5px;">${esc(r.explanation_cn)}</p>
        ${renderTauBlock(r.rationale_tau)}
        <div class="btn-row" style="margin-top:8px;">
          <button type="button" class="act-chip ${ver === "verified" ? "is-verified" : ""}" data-verify-rel="${esc(r.rel_id)}|verified">${ver === "verified" ? "✓ 已复核" : "✓ 标记已复核"}</button>
          <button type="button" class="act-chip ${ver === "flagged" ? "is-flagged" : ""}" data-verify-rel="${esc(r.rel_id)}|flagged">${ver === "flagged" ? "⚑ 已标存疑" : "标为存疑"}</button>
        </div>
      </article>`;
  }
  SROS.renderRelCard = renderRelCard;

  /* ---- 1. Conclusion Evidence Drawer (+1 Hop Extension + Cross-Org Support vs. Challenge Matrix) ---- */
  SROS.renderEvidenceDrawer = function (ov) {
    const baseRels = ov.relations || [];
    const extRels = ov.expandedRelations || [];
    const allRels = [...baseRels, ...extRels];
    const sup = allRels.filter((r) => r.relation_type !== "Challenges" && r.relation_type !== "Shifts-Constraint");
    const chg = allRels.filter((r) => r.relation_type === "Challenges" || r.relation_type === "Shifts-Constraint");
    const supOrgs = new Set(sup.map((r) => r.entity_name || r.entity_id || "研究来源"));
    const chgOrgs = new Set(chg.map((r) => r.entity_name || r.entity_id || "研究来源"));

    return `
      <p style="margin:0 0 12px;color:var(--muted);font-size:13px;">${esc(ov.subtitle || "")}</p>
      <div class="section-head">
        <h2>一、结论依托的 HLG 三层逻辑图谱（${allRels.length} 边）</h2>
        <div class="btn-row">
          ${!ov.expandedLoaded ? `<button type="button" class="act-chip" data-expand-ev-onehop>+ 展开一跳关联延伸</button>` : `<span class="status-pill supported">已展开 +${extRels.length} 条一跳延伸边</span>`}
        </div>
      </div>
      ${SROS.renderHlgSvg(allRels, { width: 840, fullLegend: true, maxEdges: 18, graphId: "ev-drawer" })}

      <div class="section-head" style="margin-top:18px;">
        <h2>二、跨机构正反矩阵（拒绝多数决 · 点击机构继续钻取）</h2>
      </div>
      <div class="org-matrix">
        <div class="org-matrix-col sup">
          <div class="org-matrix-head"><strong>支撑与机制侧</strong><span>${sup.length} 条 · ${supOrgs.size} 机构</span></div>
          ${sup.length ? sup.slice(0, 8).map((r) => `
            <div class="org-matrix-item">
              <button type="button" class="trail-btn" style="padding:0;" data-open-entity="${esc(r.entity_id || "")}">${esc(r.entity_name || "实证来源")} ↗</button>：
              <span>${esc((r.explanation_cn || "").slice(0, 120))}</span>
            </div>`).join("") : `<p style="font-size:12px;color:var(--subtle);margin:0;">当前无正向支撑边</p>`}
        </div>
        <div class="org-matrix-col chg">
          <div class="org-matrix-head"><strong>反例与约束侧</strong><span>${chg.length} 条 · ${chgOrgs.size} 机构</span></div>
          ${chg.length ? chg.slice(0, 8).map((r) => `
            <div class="org-matrix-item">
              <button type="button" class="trail-btn" style="padding:0;color:var(--red);" data-open-entity="${esc(r.entity_id || "")}">${esc(r.entity_name || "反证来源")} ↗</button>：
              <span>${esc((r.explanation_cn || "").slice(0, 120))}</span>
            </div>`).join("") : `<p style="font-size:12px;color:var(--subtle);margin:0;">暂无反例证伪边，建议警惕确认偏误</p>`}
        </div>
      </div>

      <div class="section-head" style="margin-top:18px;">
        <h2>三、锁定 HLG 逻辑链明细与人工复核</h2>
        <span>点击概念、机构或「看原文」继续多跳核验</span>
      </div>
      ${allRels.length ? allRels.map(renderRelCard).join("") : `<p style="color:var(--subtle);">当前判断尚未挂载外部依据，可在编辑态点击「+ 挂载依据」补齐。</p>`}`;
  };

  SROS.renderRelationDrawer = function (ov) {
    const d = ov.data;
    if (!d || !d.relation) return `<p>未找到该逻辑边。</p>`;
    const r = d.relation;
    const ents = d.linked_entities || [];
    return `
      ${renderRelCard(r)}
      ${r.quote_snippet ? `<div class="theory-card"><h4>原文摘录</h4><p>${esc(r.quote_snippet)}</p></div>` : ""}
      ${ents.length ? `
        <div class="section-head" style="margin-top:14px;"><h2>关联机构与标的公司</h2></div>
        <div class="btn-row" style="margin-bottom:14px;">
          ${ents.map((e) => `<button type="button" class="ev-chip" data-open-entity="${esc(e.entity_id)}">${esc(e.name)} ${e.tier ? "· " + esc(e.tier) : ""} ↗</button>`).join("")}
        </div>` : ""}
      ${d.neighbors && d.neighbors.length ? `
        <div class="section-head" style="margin-top:14px;"><h2>1-Hop 相邻逻辑延伸（${d.neighbors.length}）</h2></div>
        ${SROS.renderHlgSvg([r, ...d.neighbors.slice(0, 10)], { width: 820, maxEdges: 12 })}
        <div style="margin-top:12px;">${d.neighbors.slice(0, 8).map(renderRelCard).join("")}</div>` : ""}`;
  };

  SROS.renderNodeDrawer = function (ov) {
    const d = ov.data;
    const nd = d?.node || {};
    const rels = d?.relations || [];
    return `
      <div class="theory-card">
        <h4>概念节点：${esc(nd.label_cn || nd.canonical_key)}（层级 ${esc(nd.layer || "T2")}）</h4>
        <p>${esc(nd.label_en || "通过三层 HLG 关系网络多跳聚合全部关联证据边。")}</p>
      </div>
      ${SROS.renderHlgSvg(rels, { width: 820, maxEdges: 14, graphId: "node-drawer" })}
      <div class="section-head" style="margin-top:14px;"><h2>直连逻辑边（${rels.length}）</h2></div>
      ${rels.slice(0, 14).map(renderRelCard).join("")}`;
  };

  SROS.renderEntityDrawer = function (ov) {
    const d = ov.data;
    if (!d || !d.entity) return `<p>未找到该机构或公司档案。</p>`;
    const e = d.entity;
    const enr = e.enriched || {};
    const has5D = Boolean(enr.dna_name || enr.material_system_core || enr.monetization);
    return `
      <div class="theory-card">
        <h4>${esc(e.name)} ${e.en_name ? `(${esc(e.en_name)})` : ""} · ${esc(e.tier || e.org_group_label || "研究机构")}</h4>
        <p>${esc(e.profile_fact || enr.one_liner || "")}</p>
      </div>
      ${has5D ? (() => {
        const sc = enr.track_scope || "ai4m";
        const isAi = sc === "ai";
        const isSt = sc === "studio";
        const isOl = sc === "outlook";
        const heading = isOl
          ? "机构档案（立场 / 2027 核心预测 / 去年预测打分 / 采信权重）"
          : isSt
          ? "五维深度解剖（组织基因 / 三本账与权利 / 有效边界 / 核心机制与风险）"
          : isAi
            ? "五维深度解剖（组织与六类资产 / 商业账本 / 验证环与边界 / 机制与风险）"
            : "五维深度解剖（基因 / 材料 / 算法 / 场景 / 收费账本）";
        const lbl1 = isOl ? "机构类型与利益立场" : isSt ? "组织形态与核心形成机制" : isAi ? "公司类型与六类创新资产" : "公司基因与盲区";
        const lbl2 = isOl ? "2027 核心预测（B-机构自报）" : isSt ? "三本账结构与未公开缺口" : isAi ? "商业账本与组织启示" : "收费账本与合同条款";
        const lbl3 = isOl ? "去年对 2026 的预测打分" : isSt ? "研究总评与有效/失效边界" : isAi ? "验证环瓶颈与实证边界" : "材料体系与有效边界";
        const lbl4 = isOl ? "采信权重与盲区" : isSt ? "关键资产与结构风险" : isAi ? "资产配置与核心风险" : "算法特点与应用领域";
        const okLabel = isOl ? "命中：" : isSt || isAi ? "已核实亮点：" : "有效域：";
        const badLabel = isOl ? "未中/偏差：" : isSt || isAi ? "风险/缺口：" : "失效域：";
        return `
        <div class="section-head"><h2>${esc(heading)}</h2></div>
        <div class="diff-grid">
          <div class="diff-col before"><h5>${esc(lbl1)}</h5><div><strong>${esc(enr.dna_name || "")}</strong><br/>${esc(enr.founder_dna_note || e.gene_diff || "")}</div></div>
          <div class="diff-col after"><h5>${esc(lbl2)}</h5><div><strong>${esc(enr.primary_billing_name || "")}</strong><br/>${esc(enr.monetization || e.pricing_ledger || "")}<br/><em>${esc(enr.contract_anatomy || "")}</em></div></div>
          <div class="diff-col before"><h5>${esc(lbl3)}</h5><div>${esc(enr.material_system_core || "")}<br/><span style="color:var(--pine);">${okLabel}${esc(enr.where_it_works || "")}</span><br/><span style="color:var(--red);">${badLabel}${esc(enr.where_it_breaks || "")}</span></div></div>
          <div class="diff-col after"><h5>${esc(lbl4)}</h5><div>${esc(enr.algo_tech_core || "")}<br/>${esc(enr.app_domains_core || "")}<br/><strong>核心风险：</strong>${esc(enr.risks || "")}</div></div>
        </div>`;
      })() : ""}
      ${d.documents && d.documents.length ? `
        <div class="section-head" style="margin-top:14px;"><h2>收录原始文献（${d.documents.length}）</h2></div>
        ${d.documents.slice(0, 12).map((doc) => `
          <div class="c-block" style="padding:10px 14px;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;gap:10px;">
            <div><strong style="font-size:13px;">${esc(doc.title)}</strong><div style="font-size:11.5px;color:var(--subtle);">${esc(doc.evidence_grade)} · ${esc(doc.doc_format || "").toUpperCase()}</div></div>
            <button type="button" class="act-chip" data-open-doc="${esc(doc.doc_id)}">看原文 ↗</button>
          </div>`).join("")}` : ""}
      ${d.relations && d.relations.length ? `
        <div class="section-head" style="margin-top:14px;"><h2>关联 HLG 逻辑边（${d.relations.length}）</h2></div>
        ${SROS.renderHlgSvg(d.relations.slice(0, 12), { width: 820, maxEdges: 12 })}
        <div style="margin-top:12px;">${d.relations.slice(0, 10).map(renderRelCard).join("")}</div>` : ""}`;
  };

  SROS.renderDocDrawer = function (ov) {
    const d = ov.data;
    if (!d) return `<p>无法读取该文献。</p>`;
    return `
      <div class="c-block-head">
        <span class="status-pill supported">${esc(d.evidence_grade || "已核实事实")} · ${esc((d.doc_format || "md").toUpperCase())}</span>
        ${d.entity_id ? `<button type="button" class="act-chip" data-open-entity="${esc(d.entity_id)}">${esc(d.entity_name)} ↗</button>` : ""}
      </div>
      ${d.warning ? `<div class="gap-banner" style="margin-bottom:10px;">${esc(d.warning)}</div>` : ""}
      ${d.source_url ? `<p style="font-size:12px;margin:0 0 10px;"><a href="${esc(d.source_url)}" target="_blank" rel="noopener">打开原始来源链接 ↗</a></p>` : ""}
      <pre class="fulltext-pre">${esc(d.text || d.excerpt || "暂无全文")}</pre>
      ${d.relations && d.relations.length ? `
        <div class="section-head" style="margin-top:16px;"><h2>本文抽取的 HLG 逻辑关系（${d.relations.length}）</h2></div>
        ${d.relations.slice(0, 8).map(renderRelCard).join("")}` : ""}`;
  };

  SROS.renderCrossValDrawer = function (ov) {
    const xl = ov.xlink;
    const rels = ov.relations || [];
    const trA = (SROS.state.overview?.tracks || []).find((t) => t.track_id === xl.from_track);
    const trB = (SROS.state.overview?.tracks || []).find((t) => t.track_id === xl.to_track);
    return `
      <div class="theory-card">
        <h4>${esc(xl.kind_label)} · 跨议题验证逻辑</h4>
        <p>${esc(xl.rationale)}</p>
      </div>
      <div class="diff-grid" style="margin-bottom:16px;">
        <div class="diff-col before">
          <h5>议题 A · ${esc(trA?.name || xl.from_track)}</h5>
          <p style="margin:0 0 8px;">${esc(trA?.short_verdict || "")}</p>
          <button type="button" class="act-chip" data-jump-track-topic="${esc(xl.from_track)}|${esc(xl.from_stage)}|${esc(xl.from_topic)}">进入该议题 ↗</button>
        </div>
        <div class="diff-col after">
          <h5>议题 B · ${esc(trB?.name || xl.to_track)}</h5>
          <p style="margin:0 0 8px;">${esc(trB?.short_verdict || "")}</p>
          <button type="button" class="act-chip" data-jump-track-topic="${esc(xl.to_track)}|${esc(xl.to_stage)}|${esc(xl.to_topic)}">进入该议题 ↗</button>
        </div>
      </div>
      <div class="section-head"><h2>跨议题 HLG 三层桥接逻辑图谱</h2><span>8 类完整语义关系 · 点击节点或连线多跳</span></div>
      ${SROS.renderHlgSvg(rels, { width: 880, fullLegend: true, maxEdges: 14, graphId: "xval-drawer" })}
      <div class="section-head" style="margin-top:16px;"><h2>底层交叉印证逻辑链（${rels.length}）</h2></div>
      ${rels.map(renderRelCard).join("")}`;
  };

  /* ---- 2. FULL v3.2 + AI4M Corpus Explorer Drawer (4 KPI + 26-Domain Heatmap + Dual-Org Compare + Signals + Sources) ---- */
  SROS.renderCorpusDrawer = function (ov) {
    const tab = SROS.state.corpusTab || "domains";
    const full = ov.corpusFull || {};
    const stats = full.stats || { doc_count: 3480, org_count: 400, relation_count: 53048, domain_count: 26, core_covered: 16 };
    const domains = full.domains || [];
    const relCounts = full.rel_type_counts || {};
    const relMeta = full.rel_meta || {};
    const entities = full.entities || [];
    const clusters = full.debate_clusters || [];
    const sources = ov.sources || [];
    const logs = ov.alert_logs || [];
    const activeDomId = ov.domain_id || "";
    const activeDom = domains.find((d) => String(d.domain_id) === String(activeDomId));
    const activeGroup = ov.org_group || "";
    const activeRelType = ov.relation_type || "";
    const hsOnly = Boolean(ov.high_signal_only);
    const offline = SROS.api.isOffline();

    return `
      <div class="kpi-strip">
        <div class="kpi-box"><strong>${stats.doc_count}</strong><span>独立去重文献</span></div>
        <div class="kpi-box"><strong>${stats.org_count}</strong><span>跨类型机构与公司</span></div>
        <div class="kpi-box"><strong>${stats.relation_count}</strong><span>抽取 HLG 逻辑边</span></div>
        <div class="kpi-box"><strong>${stats.core_covered}/16 + ${Math.max(stats.domain_count - 16, 0)}</strong><span>核心域 + 专属扩展域</span></div>
      </div>

      <div class="subtabs">
        <button type="button" class="subtab-btn ${tab === "domains" ? "active" : ""}" data-switch-corpus-tab="domains">战略域图谱（${stats.domain_count}）</button>
        <button type="button" class="subtab-btn ${tab === "compare" ? "active" : ""}" data-switch-corpus-tab="compare">机构双栏对标</button>
        <button type="button" class="subtab-btn ${tab === "signals" ? "active" : ""}" data-switch-corpus-tab="signals">全库信号检索</button>
        <button type="button" class="subtab-btn ${tab === "sources" ? "active" : ""}" data-switch-corpus-tab="sources">指定优质信源（${sources.length}）</button>
      </div>

      ${tab === "domains" ? renderDomainsTab(domains, activeDomId, activeDom, activeGroup, activeRelType, hsOnly, full, relCounts, relMeta, clusters) : ""}
      ${tab === "compare" ? renderCompareTab(entities, ov.compareData, ov.compareA, ov.compareB) : ""}
      ${tab === "signals" ? renderSignalsTab(ov, full, relMeta) : ""}
      ${tab === "sources" ? renderSourcesTab(sources, logs, offline) : ""}`;
  };

  function renderDomainsTab(domains, activeDomId, activeDom, activeGroup, activeRelType, hsOnly, full, relCounts, relMeta, clusters) {
    const groupButtons = [
      ["", "全部机构组"],
      ["A", "A·学术实证"],
      ["C", "C·科技公司"],
      ["F", "F·投资与Studio"],
      ["D", "D·数据核验"],
      ["R", "R·核心精读"],
      ["G", "G·政府政策"],
      ["S", "S·标准专利"],
      ["P", "P·买方采购"],
      ["AI4M", "AI4M 生态"],
    ];
    const relOrder = ["Challenges", "Shifts-Constraint", "Validates", "Signals", "Emerges-From", "Operationalizes", "Couples-With", "Anchors"];

    return `
      <div class="section-head" style="margin-bottom:8px;">
        <h2>核心战略域与扩展域热力矩阵（16 核心 + 通用扩展 + AI4M 材料专属域）</h2>
        <button type="button" class="act-chip ${!activeDomId ? "is-verified" : ""}" data-corpus-filter="domain_id|">全库总览（${full.stats?.relation_count || 53048} 边）</button>
      </div>
      <div class="domain-heatmap">
        ${domains.map((d) => {
          const isAct = String(d.domain_id) === String(activeDomId);
          const total = Math.max(d.rel_count || 0, 1);
          const chgPct = Math.round(((d.challenge_count || 0) / total) * 100);
          const supPct = Math.max(100 - chgPct, 0);
          return `
            <button type="button" class="dom-card ${isAct ? "active" : ""}" data-corpus-filter="domain_id|${esc(d.domain_id)}">
              <div class="dom-name">${d.is_extended ? "扩展·" : esc(String(d.domain_id).padStart(2, "0")) + " "}${esc(d.name)}</div>
              <div class="dom-meta">${d.doc_count || 0} 篇 · ${d.rel_count || 0} 边 · ${d.challenge_count || 0} 反例</div>
              <div class="dom-bar"><i class="bar-sup" style="width:${supPct}%"></i><i class="bar-chg" style="width:${chgPct}%"></i></div>
            </button>`;
        }).join("")}
      </div>

      <div class="filter-row" style="margin-top:12px;">
        ${groupButtons.map(([k, lbl]) => `<button type="button" class="filter-pill ${activeGroup === k ? "active" : ""}" data-corpus-filter="org_group|${esc(k)}">${esc(lbl)}</button>`).join("")}
      </div>
      <div class="filter-row" style="margin-top:6px;">
        <button type="button" class="filter-pill ${!activeRelType && !hsOnly ? "active" : ""}" data-corpus-filter="rel_reset|">全部边 (${relCounts.all || 0})</button>
        <button type="button" class="filter-pill ${hsOnly ? "active" : ""}" data-corpus-filter="high_signal_only|1">高价值信号 (${relCounts.high_signal || 0})</button>
        ${relOrder.map((rt) => `<button type="button" class="filter-pill ${activeRelType === rt ? "active" : ""}" data-corpus-filter="relation_type|${rt}">${esc((relMeta[rt] && relMeta[rt].cn) || rt)} (${relCounts[rt] || 0})</button>`).join("")}
      </div>

      <div class="section-head" style="margin-top:14px;">
        <h2>${activeDom ? `${esc(activeDom.name)} · ` : "全库 "}8 类关系连通逻辑主干（当前匹配 ${full.filtered_total || 0} 条边）</h2>
        <span>点击节点、曲线或下方争论卡片继续多跳穿透</span>
      </div>
      ${SROS.renderHlgSvg(full.graph_relations || [], { width: 880, fullLegend: true, maxEdges: 14, graphId: "corpus-backbone" })}

      <div class="corpus-bottom-grid">
        <div>
          <div class="section-head"><h2>本域核心争论聚类（Top ${clusters.length}）</h2></div>
          ${clusters.length ? clusters.map((c) => `
            <button type="button" class="cluster-card" data-open-node="${esc(c.target_key)}">
              <strong>${esc(c.target_cn)}</strong>
              <span>${c.edge_count} 条边 · ${c.challenge_count} 反例/约束 · ${c.org_count} 机构 ↗</span>
            </button>`).join("") : `<p style="font-size:12.5px;color:var(--subtle);">当前筛选下暂无争论聚类。</p>`}
        </div>
        <div>
          <div class="section-head"><h2>高价值逻辑链明细（显示 ${(full.relations || []).length} / ${full.filtered_total || 0}）</h2></div>
          ${(full.relations || []).slice(0, 12).map(renderRelCard).join("")}
        </div>
      </div>`;
  }

  function renderCompareTab(entities, cmp, aId, bId) {
    const opts = entities.map((e) => `<option value="${esc(e.entity_id)}">${esc(e.name)} (${e.relation_count || 0}边)</option>`).join("");
    const defA = aId || (entities[0]?.entity_id || "");
    const defB = bId || (entities[1]?.entity_id || "");
    return `
      <form class="btn-row" data-compare-orgs style="margin-bottom:14px;">
        <select name="a" style="flex:1;padding:7px 10px;border:1px solid var(--border-strong);border-radius:8px;">
          ${entities.map((e) => `<option value="${esc(e.entity_id)}" ${e.entity_id === defA ? "selected" : ""}>[机构 A] ${esc(e.name)} (${e.relation_count || 0}边)</option>`).join("")}
        </select>
        <span style="font-weight:700;color:var(--gold);">VS</span>
        <select name="b" style="flex:1;padding:7px 10px;border:1px solid var(--border-strong);border-radius:8px;">
          ${entities.map((e) => `<option value="${esc(e.entity_id)}" ${e.entity_id === defB ? "selected" : ""}>[机构 B] ${esc(e.name)} (${e.relation_count || 0}边)</option>`).join("")}
        </select>
        <button type="submit" class="btn-pine">开始双栏对标</button>
      </form>
      ${cmp ? `
        <div class="theory-card" style="margin-bottom:14px;">
          <h4>共同覆盖战略域：${cmp.shared_domains.length ? cmp.shared_domains.join("、") : "暂无直接重叠域"}</h4>
          <p>共同关注概念：${cmp.shared_concepts.length ? cmp.shared_concepts.join(" · ") : "两机构聚焦不同细分层次，形成互补视角"}</p>
        </div>
        <div class="diff-grid">
          <div class="diff-col before">
            <h5>${esc(cmp.left.entity.name)}（共 ${cmp.left.total_relations} 边 · 支持 ${cmp.left.support_count} / 反例 ${cmp.left.challenge_count}）</h5>
            <p style="font-size:12px;margin:0 0 8px;">${esc(cmp.left.entity.profile_fact || "")}</p>
            ${cmp.left.challenges.slice(0, 3).map((r) => `<div class="org-matrix-item"><strong style="color:var(--red);">[反例]</strong> ${esc(r.explanation_cn)}</div>`).join("")}
            ${cmp.left.supports.slice(0, 3).map((r) => `<div class="org-matrix-item"><strong style="color:var(--pine);">[实证]</strong> ${esc(r.explanation_cn)}</div>`).join("")}
          </div>
          <div class="diff-col after">
            <h5>${esc(cmp.right.entity.name)}（共 ${cmp.right.total_relations} 边 · 支持 ${cmp.right.support_count} / 反例 ${cmp.right.challenge_count}）</h5>
            <p style="font-size:12px;margin:0 0 8px;">${esc(cmp.right.entity.profile_fact || "")}</p>
            ${cmp.right.challenges.slice(0, 3).map((r) => `<div class="org-matrix-item"><strong style="color:var(--red);">[反例]</strong> ${esc(r.explanation_cn)}</div>`).join("")}
            ${cmp.right.supports.slice(0, 3).map((r) => `<div class="org-matrix-item"><strong style="color:var(--pine);">[实证]</strong> ${esc(r.explanation_cn)}</div>`).join("")}
          </div>
        </div>` : `<p style="color:var(--muted);font-size:13px;">选择任意两家研究机构或 AI4M 标的公司，点击「开始双栏对标」即可并列对比双方支撑主张与核心反例。</p>`}`;
  }

  function renderSignalsTab(ov, full, relMeta) {
    return `
      <form class="btn-row" data-filter-corpus style="margin-bottom:14px;">
        <input name="q" value="${esc(ov.q || "")}" placeholder="在全量 53,048 条 HLG 逻辑边中检索概念、机构、反例或机制…" style="flex:1;min-width:180px;padding:7px 10px;border:1px solid var(--border-strong);border-radius:8px;" />
        <select name="relation_type" style="padding:7px 10px;border:1px solid var(--border-strong);border-radius:8px;">
          <option value="">全部 8 类关系</option>
          ${Object.entries(relMeta || {}).map(([k, v]) => `<option value="${k}" ${ov.relation_type === k ? "selected" : ""}>${esc(v.cn)}</option>`).join("")}
        </select>
        <select name="track_id" style="padding:7px 10px;border:1px solid var(--border-strong);border-radius:8px;">
          <option value="">全部三大议题</option>
          <option value="ai" ${ov.track_id === "ai" ? "selected" : ""}>AI 与价值创造</option>
          <option value="studio" ${ov.track_id === "studio" ? "selected" : ""}>Venture Studio</option>
          <option value="ai4m" ${ov.track_id === "ai4m" ? "selected" : ""}>AI4M 材料科学</option>
        </select>
        <button type="submit" class="btn-pine">全库检索</button>
      </form>
      <div class="section-head"><h2>匹配逻辑关系（命中 ${full.filtered_total || 0} 条）</h2></div>
      ${(full.relations || []).slice(0, 24).map(renderRelCard).join("")}`;
  }

  function renderSourcesTab(sources, logs, offline) {
    return `
      ${offline ? "" : '<p><a class="btn-pine" href="/source-center">打开信息源与 HLG 更新工作台 ↗</a></p>'}
      <p style="margin:0 0 12px;font-size:13px;color:var(--muted);">仅对您指定的优质信息源执行定时采集与静默降噪；默认暂停，可随时启用或点击「立即采集一次」。</p>
      ${sources.map((s) => `
        <div class="c-block" style="padding:12px 14px;margin-bottom:10px;">
          <div class="c-block-head">
            <strong>${esc(s.name)} <span class="tc-tag">Tier-${s.tier} · ${esc(s.source_type.toUpperCase())}</span></strong>
            <div class="c-actions">
              <span class="status-pill ${s.enabled ? "supported" : "contested"}">${s.enabled ? "已启用定时" : "已暂停"}</span>
              ${offline ? `<span style="font-size:11.5px;color:var(--subtle);">启动本地服务后可实时拉取</span>` : `
                <button type="button" class="act-chip" data-toggle-source="${esc(s.source_id)}">${s.enabled ? "暂停" : "启用"}</button>
                <button type="button" class="act-chip" data-run-source="${esc(s.source_id)}">立即采集 ↻</button>`}
            </div>
          </div>
          <div style="font-size:12px;color:var(--muted);">地址/查询：<code>${esc(s.url_or_query)}</code> ｜ 周期：${esc(s.cron_expr)} ｜ 状态：${esc(s.last_status || "就绪")}</div>
        </div>`).join("")}
      ${offline ? "" : `
        <form class="form-stack c-block" data-add-source style="margin-top:14px;">
          <strong style="color:var(--pine);">+ 新增指定优质信源</strong>
          <label>信源名称<input name="name" required placeholder="例如：Nature Energy / 行业头部研究专栏" /></label>
          <div class="diff-grid">
            <label>类型<select name="source_type"><option value="rss">RSS / Atom</option><option value="url">机构专栏 URL</option><option value="arxiv">ArXiv 检索</option></select></label>
            <label>权重等级<select name="tier"><option value="1">Tier-1 顶级一手源</option><option value="2">Tier-2 头部行业观察</option></select></label>
          </div>
          <label>订阅地址或查询词<input name="url_or_query" required placeholder="https://..." /></label>
          <div class="btn-row"><button type="submit" class="btn-pine">保存信源</button></div>
        </form>`}
      ${logs.length ? `<div class="section-head" style="margin-top:16px;"><h2>外部主动推送投递日志</h2></div>${logs.map((l) => `<div style="font-size:12px;padding:6px 0;border-bottom:1px solid var(--border);">${esc(l.created_at)} · [${esc(l.delivery_status)}] ${esc(l.payload_summary)}</div>`).join("")}` : ""}`;
  }

  SROS.renderPinDrawer = function (ov) {
    const docs = ov.docs || [];
    return `
      <form class="btn-row" data-search-pin-docs="${esc(ov.blockId)}" style="margin-bottom:12px;">
        <input name="q" value="${esc(ov.q || "")}" placeholder="实时检索全库 3,480 篇文献（支持机构名、Studio、AI4M…）" style="flex:1;padding:8px 10px;border:1px solid var(--border-strong);border-radius:8px;" />
        <button type="submit" class="btn-secondary">搜索全库</button>
      </form>
      <p style="font-size:12px;color:var(--subtle);margin:0 0 10px;">当前匹配共 ${ov.total ?? docs.length} 篇（覆盖全量三议题底库）</p>
      <form class="form-stack" data-submit-pin="${esc(ov.blockId)}">
        <label>选择文献来源
          <select name="doc_id" required>
            ${docs.map((d) => `<option value="${esc(d.doc_id)}">[${esc(d.entity_name || "外部文献")}] ${esc((d.title || "").slice(0, 68))}</option>`).join("")}
          </select>
        </label>
        <label>证据立场
          <select name="stance">
            <option value="supports">实证支撑（强化该结论）</option>
            <option value="challenges">反例证伪（挑战或限制该结论）</option>
            <option value="supplements">补充适用边界</option>
          </select>
        </label>
        <label>挂载说明（一句话说明如何支撑或反驳）<textarea name="note" required placeholder="例如：该研究提供了独立样本对照，印证了…"></textarea></label>
        <div class="btn-row"><button type="submit" class="btn-pine">确认挂载依据</button><button type="button" class="btn-secondary" data-close-overlay>取消</button></div>
      </form>`;
  };

  SROS.renderSearchModal = function (ov) {
    const res = ov.results || { blocks: [], relations: [], documents: [], entities: [] };
    return `
      <form class="btn-row" data-global-search style="margin-bottom:14px;">
        <input name="q" value="${esc(ov.q || "")}" autofocus placeholder="输入关键词搜索四大议题结论、全量 53,048 条 HLG 逻辑边、机构/公司或文献…" style="flex:1;padding:9px 12px;border:1px solid var(--pine);border-radius:8px;" />
        <button type="submit" class="btn-pine">检索</button>
      </form>
      ${res.blocks.length ? `<div class="section-head"><h2>匹配研究结论（${res.blocks.length}）</h2></div>
        ${res.blocks.map((b) => `<div class="c-block" style="padding:10px 14px;margin-bottom:8px;cursor:pointer;" data-jump-track-topic="${esc(b.track_id)}|${esc(b.stage_id)}|${esc(b.topic_id)}">
          <div style="font-size:11.5px;color:var(--gold);font-weight:600;">${esc(b.track_name)} · ${esc(b.topic_title)} · ${esc(b.slot_label)}</div>
          <div style="font-size:13.5px;font-weight:700;">${esc(b.headline)}</div>
        </div>`).join("")}` : ""}
      ${res.entities.length ? `<div class="section-head" style="margin-top:12px;"><h2>匹配机构与公司（${res.entities.length}）</h2></div>
        <div class="btn-row">${res.entities.map((e) => `<button type="button" class="ev-chip" data-open-entity="${esc(e.entity_id)}">${esc(e.name)} ↗</button>`).join("")}</div>` : ""}
      ${res.relations.length ? `<div class="section-head" style="margin-top:12px;"><h2>匹配 HLG 逻辑边（${res.relations.length}）</h2></div>${res.relations.slice(0, 8).map(renderRelCard).join("")}` : ""}
      ${ov.q && !res.blocks.length && !res.relations.length && !res.entities.length ? `<p style="color:var(--subtle);">未找到与「${esc(ov.q)}」匹配的结果，请尝试更简短的关键词。</p>` : ""}`;
  };
})();
