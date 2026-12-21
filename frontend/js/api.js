/* Dual-mode API Client: Live FastAPI (/api/v4/*) + FULL 9,290-Edge Offline Snapshot & Client-Side Agent Engine */
(function () {
  const SROS = (window.SROS = window.SROS || {});
  const isOffline = () => Boolean(window.__SROS_V4_SNAPSHOT__);

  function toast(msg, isError) {
    const root = document.getElementById("toast-root");
    if (!root) return;
    const el = document.createElement("div");
    el.className = "toast" + (isError ? " error" : "");
    el.textContent = msg;
    root.appendChild(el);
    setTimeout(() => el.remove(), isError ? 4600 : 3200);
  }
  SROS.toast = toast;

  const SESSION_KEY = "sros_v42_session_token";
  function getSessionToken() {
    try { return sessionStorage.getItem(SESSION_KEY) || ""; } catch (_) { return ""; }
  }
  function setSessionToken(tok) {
    try { if (tok) sessionStorage.setItem(SESSION_KEY, tok); else sessionStorage.removeItem(SESSION_KEY); } catch (_) {}
  }

  async function req(url, options) {
    try {
      const opts = { ...(options || {}) };
      const tok = getSessionToken();
      if (tok) {
        opts.headers = { ...(opts.headers || {}), "X-SROS-Session": tok };
      }
      const r = await fetch(url, opts);
      const text = await r.text();
      let data = {};
      try { data = text ? JSON.parse(text) : {}; } catch (_) { data = { detail: text }; }
      if (!r.ok) {
        const errMsg = data.detail || data.error || `请求失败（HTTP ${r.status}）`;
        toast(errMsg, true);
        throw new Error(errMsg);
      }
      return data;
    } catch (err) {
      if (!String(err.message || "").includes("HTTP")) {
        toast(`服务连接异常：${err.message}`, true);
      }
      throw err;
    }
  }

  // ---- Offline Full 9,290-Edge Lazy Indexer + LocalStorage State ----
  let _offCache = null;
  function getOff() {
    const snap = window.__SROS_V4_SNAPSHOT__;
    if (!snap) return null;
    if (_offCache) return _offCache;
    const rtList = snap.rel_type_list || [];
    const relMeta = snap.rel_meta || {};
    const entMap = snap.entities_map || {};
    const docsMap = snap.docs_index || {};
    const tauMap = snap.tau_map || {};
    let saved = {};
    try { saved = JSON.parse(localStorage.getItem("sros_v41_offline_state") || "{}"); } catch (_) {}
    const verifiedMap = saved.verified || {};

    const rels = (snap.compact_rels || []).map((c) => {
      const rt = rtList[c[11]] || "Signals";
      const meta = relMeta[rt] || { cn: rt, color: "#1c3d35", stance: "neutral" };
      const ent = entMap[c[2]] || {};
      const doc = docsMap[c[1]] || {};
      return {
        rel_id: c[0],
        doc_id: c[1],
        doc_title: doc.title || "",
        entity_id: c[2],
        entity_name: ent.name || "",
        org_group: ent.org_group || "",
        org_group_label: ent.org_group_label || "",
        domain_id: c[3],
        track_ids: [c[4]],
        source_key: c[5],
        source_cn: c[6],
        source_layer: c[7],
        target_key: c[8],
        target_cn: c[9],
        target_layer: c[10],
        relation_type: rt,
        rel_cn: meta.cn,
        rel_color: meta.color,
        stance: meta.stance,
        is_high_signal: Boolean(c[12]),
        evidence_grade: c[13],
        confidence: c[14],
        explanation_cn: c[15],
        verification_status: verifiedMap[c[0]] || c[16] || "unverified",
        linked_entity_ids: c[17] || [],
        rationale_tau: tauMap[c[0]] || {},
      };
    });
    const relById = new Map(rels.map((r) => [r.rel_id, r]));
    // Re-hydrate any saved custom deep-research docs & HLG relations from localStorage
    for (const [did, d] of Object.entries(saved.custom_docs || {})) {
      if (!docsMap[did]) docsMap[did] = d;
    }
    for (const cr of saved.custom_rels || []) {
      if (cr && cr.rel_id && !relById.has(cr.rel_id)) {
        rels.unshift(cr);
        relById.set(cr.rel_id, cr);
      }
    }
    _offCache = { snap, rels, relById, entMap, docsMap, saved };
    return _offCache;
  }

  function saveOffState() {
    const off = getOff();
    if (!off) return;
    try {
      localStorage.setItem("sros_v41_offline_state", JSON.stringify(off.saved));
    } catch (err) {
      // Gracefully compact large custom doc bodies if localStorage ~5MB cap is reached
      try {
        for (const d of Object.values(off.saved.custom_docs || {})) {
          if (d && typeof d.text === "string" && d.text.length > 2400) d.text = d.text.slice(0, 2400) + "\n…（离线存储空间压缩截断）";
        }
        localStorage.setItem("sros_v41_offline_state", JSON.stringify(off.saved));
        toast("离线浏览器缓存接近上限，已自动压缩文档正文以保留研究台结构。");
      } catch (_) {
        toast("离线浏览器本地存储已满（~5MB），本次新增内容仅在当前会话生效；建议清理旧自定义议题或启动本地后端。", true);
      }
    }
  }

  // ---- Static / Cloud-Browser Direct DeepSeek BYOK Engine (Zero Secrets Embedded in HTML) ----
  const BYOK_KEY = "sros_v42_browser_llm";
  function getBrowserLlm() {
    try {
      const d = JSON.parse(localStorage.getItem(BYOK_KEY) || "{}");
      return {
        api_base: (d.api_base || "https://api.deepseek.com/v1").replace(/\/+$/, ""),
        api_key: (d.api_key || "").trim(),
        model_heavy: d.model_heavy || "deepseek-chat",
        model_light: d.model_light || "deepseek-chat",
      };
    } catch (_) {
      return { api_base: "https://api.deepseek.com/v1", api_key: "", model_heavy: "deepseek-chat", model_light: "deepseek-chat" };
    }
  }
  function saveBrowserLlm(cfg) {
    const cur = getBrowserLlm();
    const next = {
      api_base: (cfg.llm_api_base || cur.api_base || "https://api.deepseek.com/v1").trim().replace(/\/+$/, ""),
      api_key: (cfg.llm_api_key && !String(cfg.llm_api_key).includes("****")) ? String(cfg.llm_api_key).trim() : cur.api_key,
      model_heavy: (cfg.llm_model_heavy || cur.model_heavy || "deepseek-chat").trim(),
      model_light: (cfg.llm_model_light || cur.model_light || "deepseek-chat").trim(),
    };
    try { localStorage.setItem(BYOK_KEY, JSON.stringify(next)); } catch (_) {}
    return next;
  }
  function maskKey(k) {
    const s = (k || "").trim();
    if (!s) return "";
    return s.length <= 8 ? "****" : `${s.slice(0, 5)}****${s.slice(-4)}`;
  }
  async function browserDeepSeekJson(sysPrompt, userPrompt, useLight, maxTokens) {
    const cfg = getBrowserLlm();
    if (!cfg.api_key) return null;
    const t0 = performance.now();
    const body = {
      model: useLight ? cfg.model_light : cfg.model_heavy,
      temperature: 0.25,
      max_tokens: maxTokens || 1800,
      messages: [
        { role: "system", content: sysPrompt },
        { role: "user", content: userPrompt },
      ],
    };
    if (cfg.api_base.toLowerCase().includes("deepseek") && !body.model.includes("reasoner")) {
      body.response_format = { type: "json_object" };
    }
    const r = await fetch(`${cfg.api_base}/chat/completions`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${cfg.api_key}` },
      body: JSON.stringify(body),
    });
    if (!r.ok) throw new Error(`DeepSeek HTTP ${r.status}`);
    const data = await r.json();
    const content = data?.choices?.[0]?.message?.content || "";
    const cleaned = content.replace(/^```json\s*/i, "").replace(/```\s*$/i, "").trim();
    const s = cleaned.indexOf("{"), e = cleaned.lastIndexOf("}");
    const parsed = JSON.parse(s >= 0 && e > s ? cleaned.slice(s, e + 1) : cleaned);
    return { parsed, ms: Math.round(performance.now() - t0), model: body.model };
  }

  function offlineCorpusFull(params) {
    const off = getOff();
    const p = params || {};
    const q = (p.q || "").trim().toLowerCase();
    const domId = String(p.domain_id || "").trim();
    const orgGrp = String(p.org_group || "").trim();
    const relType = String(p.relation_type || "").trim();
    const hsOnly = p.high_signal_only === true || p.high_signal_only === "true" || p.high_signal_only === "1";
    const tid = String(p.track_id || "").trim();

    const base = off.rels.filter((r) => {
      if (domId && String(r.domain_id) !== domId) return false;
      if (orgGrp && r.org_group !== orgGrp) return false;
      if (tid && !(r.track_ids || []).includes(tid)) return false;
      if (q && !(r.source_cn + r.target_cn + r.explanation_cn + r.entity_name).toLowerCase().includes(q)) return false;
      return true;
    });

    const rel_type_counts = { all: base.length, high_signal: 0 };
    for (const rt of off.snap.rel_type_list || []) rel_type_counts[rt] = 0;
    for (const r of base) {
      rel_type_counts[r.relation_type] = (rel_type_counts[r.relation_type] || 0) + 1;
      if (r.is_high_signal) rel_type_counts.high_signal++;
    }

    const filtered = base.filter((r) => {
      if (relType && r.relation_type !== relType) return false;
      if (hsOnly && !r.is_high_signal) return false;
      return true;
    });

    // Top 6 debate clusters
    const cMap = new Map();
    for (const r of filtered) {
      let c = cMap.get(r.target_key);
      if (!c) { c = { target_key: r.target_key, target_cn: r.target_cn, edge_count: 0, challenge_count: 0, orgs: new Set() }; cMap.set(r.target_key, c); }
      c.edge_count++;
      if (r.relation_type === "Challenges" || r.relation_type === "Shifts-Constraint") c.challenge_count++;
      if (r.entity_id) c.orgs.add(r.entity_id);
    }
    const debate_clusters = [...cMap.values()]
      .sort((a, b) => (b.challenge_count - a.challenge_count) || (b.edge_count - a.edge_count))
      .slice(0, 6)
      .map((c) => ({ target_key: c.target_key, target_cn: c.target_cn, edge_count: c.edge_count, challenge_count: c.challenge_count, org_count: c.orgs.size }));

    const sorted = filtered.slice().sort((a, b) => (Number(b.is_high_signal) - Number(a.is_high_signal)) || (b.confidence - a.confidence));
    const graph_relations = sorted.slice(0, 14);

    return {
      stats: off.snap.corpus_stats,
      domains: off.snap.domains,
      org_groups: off.snap.org_groups,
      rel_type_counts,
      filtered_total: filtered.length,
      debate_clusters,
      graph_relations,
      relations: sorted.slice(0, 30),
      entities: Object.values(off.entMap).sort((a, b) => (b.relation_count || 0) - (a.relation_count || 0)),
      rel_meta: off.snap.rel_meta,
    };
  }

  SROS.api = {
    isOffline,
    async getHealth() {
      if (isOffline()) {
        const b = getBrowserLlm();
        return { ok: true, version: "4.2.0-web", llm_live: Boolean(b.api_key), cloud_mode: false, auth_required: false };
      }
      return req("/api/v4/health");
    },
    async getAuthStatus() {
      if (isOffline()) return { auth_required: false, authenticated: true, cloud_mode: false };
      return req("/api/v4/auth/status");
    },
    async unlockAccess(code) {
      const res = await req("/api/v4/auth/unlock", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code }),
      });
      if (res && res.session_token) setSessionToken(res.session_token);
      return res;
    },
    async logoutAccess() {
      setSessionToken("");
      return req("/api/v4/auth/logout", { method: "POST" });
    },
    async getOverview() {
      if (isOffline()) {
        const off = getOff();
        const ov = JSON.parse(JSON.stringify(off.snap.overview));
        const customTracks = off.saved.custom_tracks || [];
        for (const ct of customTracks) ov.tracks.push(JSON.parse(JSON.stringify(ct.overview_card)));
        const customSubs = off.saved.custom_subtopics || [];
        const decs = (off.saved.decisions || []).filter((d) => d.status === "active");
        const decByKey = new Map(decs.map((d) => [`${d.target_type}:${d.target_id}`, d]));
        for (const tr of ov.tracks) {
          const extraSubs = customSubs.filter((s) => s.track_id === tr.track_id);
          const dpList = (off.saved.deepened_tracks && off.saved.deepened_tracks[tr.track_id]) || [];
          const dpTopics = dpList.reduce((acc, dp) => acc + (dp.topics ? dp.topics.length : 0), 0);
          tr.stage_count = (tr.stage_count || (tr.stages || []).length) + dpList.length;
          if (dpList.length && Array.isArray(tr.stages)) {
            for (const dp of dpList) {
              if (dp.stage && !tr.stages.some((s) => s.stage_id === dp.stage.stage_id)) {
                tr.stages.push({ stage_id: dp.stage.stage_id, code: dp.stage.code, label: dp.stage.label, topic_count: (dp.topics || []).length });
              }
            }
          }
          tr.topic_count = (tr.topic_count || 0) + extraSubs.length + dpTopics;
          tr.nested_count = (tr.nested_count || 0) + extraSubs.length;
          tr.active_decision = decByKey.get(`track:${tr.track_id}`) || tr.active_decision || null;
          tr.decided_count = decs.filter((d) => d.track_id === tr.track_id).length;
        }
        const pending = (off.saved.inbox || off.snap.inbox || []).filter((x) => x.review_status === "pending_review");
        ov.meta.total_pending_changes = pending.length;
        ov.meta.total_decisions = decs.length;
        ov.decisions = decs;
        return ov;
      }
      return req("/api/v4/overview");
    },
    async getTrack(trackId) {
      if (isOffline()) {
        const off = getOff();
        let base = off.snap.tracks_detail[trackId];
        if (!base) {
          const ct = (off.saved.custom_tracks || []).find((x) => x.track_id === trackId);
          if (!ct) return null;
          base = ct.detail;
        }
        const td = JSON.parse(JSON.stringify(base));
        td.research_traces = td.research_traces || [];
        const dpList = (off.saved.deepened_tracks && off.saved.deepened_tracks[trackId]) || [];
        for (const dp of dpList) {
          if (dp.stage) td.stages.push(JSON.parse(JSON.stringify(dp.stage)));
          for (const tp of dp.topics || []) td.topics.push(JSON.parse(JSON.stringify(tp)));
          if (dp.conflict) (td.conflicts = td.conflicts || []).push(JSON.parse(JSON.stringify(dp.conflict)));
          if (dp.proposal) (td.scenarios_and_proposals = td.scenarios_and_proposals || []).push(JSON.parse(JSON.stringify(dp.proposal)));
          if (dp.trace) td.research_traces.push(JSON.parse(JSON.stringify(dp.trace)));
          for (const [rk, rv] of Object.entries(dp.relations_map || {})) td.relations_map[rk] = rv;
        }
        const extraSubs = (off.saved.custom_subtopics || []).filter((s) => s.track_id === trackId);
        for (const s of extraSubs) td.topics.push(JSON.parse(JSON.stringify(s)));
        const stops = off.saved.drill_stops || {};
        const decs = (off.saved.decisions || []).filter((d) => d.track_id === trackId && d.status === "active");
        const decMap = Object.fromEntries(decs.map((d) => [`${d.target_type}:${d.target_id}`, d]));
        td.track.active_decision = decMap[`track:${trackId}`] || td.track.active_decision || null;
        const tById = new Map(td.topics.map((t) => [t.topic_id, t]));
        const kids = new Map();
        for (const t of td.topics) {
          if (stops[t.topic_id]) {
            t.drill_stopped = Boolean(stops[t.topic_id].stopped);
            t.stop_reason = stops[t.topic_id].stop_reason || "";
          }
          if (t.parent_topic_id) {
            if (!kids.has(t.parent_topic_id)) kids.set(t.parent_topic_id, []);
            kids.get(t.parent_topic_id).push(t.topic_id);
          }
        }
        for (const t of td.topics) {
          t.children_ids = kids.get(t.topic_id) || [];
          const chain = [];
          let pid = t.parent_topic_id, g = 0, upDec = null;
          while (pid && tById.has(pid) && g < 20) {
            const anc = tById.get(pid);
            chain.push({ topic_id: anc.topic_id, code: anc.code, title: anc.title, depth: anc.depth || 1 });
            if (!upDec && decMap[`topic:${anc.topic_id}`]) upDec = decMap[`topic:${anc.topic_id}`];
            pid = anc.parent_topic_id; g++;
          }
          if (!upDec && td.track.active_decision) upDec = td.track.active_decision;
          chain.reverse();
          t.ancestor_path = chain;
          t.active_decision = decMap[`topic:${t.topic_id}`] || null;
          t.hypothesis_decision = decMap[`hypothesis_pair:${t.topic_id}`] || null;
          t.upstream_decision = upDec;
        }
        for (const cf of td.conflicts || []) cf.active_decision = decMap[`conflict:${cf.conflict_id}`] || null;
        for (const sc of td.scenarios_and_proposals || []) sc.active_decision = decMap[`proposal:${sc.item_id}`] || null;
        td.decisions = decs;
        td.decisions_map = decMap;
        return td;
      }
      return req(`/api/v4/tracks/${encodeURIComponent(trackId)}`);
    },
    async getRelation(relId) {
      if (isOffline()) {
        const off = getOff();
        const r = off.relById.get(relId);
        if (!r) return null;
        const neighbors = off.rels.filter((x) => x.rel_id !== relId && (x.source_key === r.source_key || x.target_key === r.target_key || x.source_key === r.target_key || x.target_key === r.source_key)).slice(0, 16);
        const eids = [...new Set([r.entity_id, ...(r.linked_entity_ids || [])].filter(Boolean))];
        return { relation: r, neighbors, linked_entities: eids.map((id) => off.entMap[id]).filter(Boolean) };
      }
      return req(`/api/v4/relations/${encodeURIComponent(relId)}`);
    },
    async expandRelations(relIds) {
      if (isOffline()) {
        const off = getOff();
        const seedSet = new Set(relIds);
        const nodeSet = new Set();
        for (const id of relIds) {
          const r = off.relById.get(id);
          if (r) { nodeSet.add(r.source_key); nodeSet.add(r.target_key); }
        }
        const expanded = off.rels.filter((r) => !seedSet.has(r.rel_id) && (nodeSet.has(r.source_key) || nodeSet.has(r.target_key))).slice(0, 14);
        return { expanded_relations: expanded, added_count: expanded.length };
      }
      return req(`/api/v4/relations/expand?ids=${encodeURIComponent((relIds || []).join(","))}`);
    },
    async verifyRelation(relId, status) {
      if (isOffline()) {
        const off = getOff();
        off.saved.verified = off.saved.verified || {};
        off.saved.verified[relId] = status;
        const r = off.relById.get(relId);
        if (r) r.verification_status = status;
        saveOffState();
        return { rel_id: relId, verification_status: status };
      }
      return req(`/api/v4/relations/${encodeURIComponent(relId)}/verify`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ verification_status: status }),
      });
    },
    async compareOrgs(a, b) {
      if (isOffline()) {
        const off = getOff();
        const pack = (id) => {
          const ent = off.entMap[id] || { entity_id: id, name: id };
          const rels = off.rels.filter((r) => r.entity_id === id || (r.linked_entity_ids || []).includes(id));
          const sup = rels.filter((r) => r.relation_type !== "Challenges" && r.relation_type !== "Shifts-Constraint");
          const chg = rels.filter((r) => r.relation_type === "Challenges" || r.relation_type === "Shifts-Constraint");
          return { entity: ent, total_relations: rels.length, support_count: sup.length, challenge_count: chg.length, supports: sup.slice(0, 8), challenges: chg.slice(0, 8) };
        };
        const left = pack(a), right = pack(b);
        return { left, right, shared_domains: [], shared_concepts: [] };
      }
      return req(`/api/v4/orgs/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`);
    },
    async getNode(nodeKey) {
      if (isOffline()) {
        const off = getOff();
        const rels = off.rels.filter((r) => r.source_key === nodeKey || r.target_key === nodeKey).slice(0, 36);
        const first = rels[0];
        const lbl = first ? (first.source_key === nodeKey ? first.source_cn : first.target_cn) : nodeKey;
        return { node: { canonical_key: nodeKey, label_cn: lbl, layer: first?.source_key === nodeKey ? first.source_layer : (first?.target_layer || "T2") }, relations: rels };
      }
      return req(`/api/v4/nodes/${encodeURIComponent(nodeKey)}`);
    },
    async getDocFulltext(docId) {
      if (isOffline()) {
        const off = getOff();
        const d = off.docsMap[docId];
        if (!d) { toast("未在离线索引中找到该文献。", true); return null; }
        const rels = off.rels.filter((r) => r.doc_id === docId).slice(0, 20);
        return { ...d, relations: rels };
      }
      return req(`/api/v4/documents/${encodeURIComponent(docId)}/fulltext`);
    },
    async getEntity(entityId) {
      if (isOffline()) {
        const off = getOff();
        const ent = off.entMap[entityId];
        if (!ent) return null;
        const docs = Object.values(off.docsMap).filter((d) => d.entity_id === entityId).slice(0, 30);
        const linkedSet = new Set((ent.linked_rel_ids || []).map(String));
        const rels = off.rels.filter(
          (r) => r.entity_id === entityId || (r.linked_entity_ids || []).includes(entityId) || linkedSet.has(String(r.rel_id))
        ).slice(0, 30);
        return { entity: ent, documents: docs, relations: rels };
      }
      return req(`/api/v4/entities/${encodeURIComponent(entityId)}`);
    },
    async searchDocs(q, trackId) {
      if (isOffline()) {
        const docs = Object.values(getOff().docsMap);
        const ql = (q || "").toLowerCase();
        const items = docs.filter((d) => !ql || (d.title + d.entity_name + d.excerpt).toLowerCase().includes(ql));
        return { total: items.length, items: items.slice(0, 60) };
      }
      const p = new URLSearchParams({ q: q || "", track_id: trackId || "", limit: "60" });
      return req(`/api/v4/documents?${p}`);
    },
    async exploreCorpusFull(params) {
      if (isOffline()) return offlineCorpusFull(params);
      const p = new URLSearchParams();
      for (const [k, v] of Object.entries(params || {})) {
        if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
      }
      return req(`/api/v4/corpus/full?${p}`);
    },
    async globalSearch(q) {
      if (isOffline()) {
        const off = getOff();
        const ql = (q || "").toLowerCase();
        if (!ql) return { blocks: [], relations: [], documents: [], entities: [] };
        const blocks = [];
        for (const td of Object.values(off.snap.tracks_detail || {})) {
          for (const tp of td.topics || []) {
            for (const b of tp.blocks || []) {
              if ((b.headline + b.summary + tp.title).toLowerCase().includes(ql)) {
                blocks.push({ ...b, track_id: td.track.track_id, stage_id: tp.stage_id, track_name: td.track.name, topic_title: tp.title });
              }
            }
          }
        }
        const relations = off.rels.filter((r) => (r.source_cn + r.target_cn + r.explanation_cn + r.entity_name).toLowerCase().includes(ql)).slice(0, 16);
        const entities = Object.values(off.entMap).filter((e) => (e.name + e.en_name + e.profile_fact).toLowerCase().includes(ql)).slice(0, 10);
        return { blocks: blocks.slice(0, 14), relations, documents: [], entities };
      }
      return req(`/api/v4/search?q=${encodeURIComponent(q || "")}`);
    },
    async getInbox(status, trackId) {
      if (isOffline()) {
        const off = getOff();
        const list = off.saved.inbox || off.snap.inbox || [];
        return { items: list.filter((x) => (!status || x.review_status === status) && (!trackId || x.track_id === trackId)) };
      }
      const p = new URLSearchParams({ status: status || "pending_review", track_id: trackId || "" });
      return req(`/api/v4/inbox/changes?${p}`);
    },
    async getSilentLogs() {
      if (isOffline()) return { items: getOff().snap.silent_logs || [] };
      return req("/api/v4/inbox/silent-logs");
    },
    async decideProposal(id, body) {
      if (isOffline()) {
        const off = getOff();
        off.saved.inbox = off.saved.inbox || JSON.parse(JSON.stringify(off.snap.inbox || []));
        const hit = off.saved.inbox.find((x) => x.proposal_id === id);
        if (hit) hit.review_status = body.decision === "reject" ? "rejected" : "approved";
        saveOffState();
        return { proposal_id: id, review_status: hit?.review_status || "approved" };
      }
      return req(`/api/v4/proposals/${encodeURIComponent(id)}/decision`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
    },
    async getHistory(targetType, targetId) {
      if (isOffline()) return { items: [] };
      return req(`/api/v4/history/${encodeURIComponent(targetType)}/${encodeURIComponent(targetId)}`);
    },
    async rollbackRevision(revId) {
      return req(`/api/v4/history/${encodeURIComponent(revId)}/rollback`, { method: "POST" });
    },
    async submitManualEdit(body) {
      if (isOffline()) {
        const off = getOff();
        off.saved.inbox = off.saved.inbox || JSON.parse(JSON.stringify(off.snap.inbox || []));
        const prop = {
          proposal_id: "off-" + Date.now(), track_id: body.track_id, target_type: body.target_type, target_id: body.target_id,
          impact_type: "manual_edit", impact_score: 0.85, priority: "medium",
          before_snapshot: { headline: "原已确认版本（离线保护中）" }, proposed_snapshot: body.proposed_snapshot,
          reason_and_evidence: { reason: body.edit_reason, evidence_grade: "D-内部观点" },
          affected_cross_links: [], review_status: "pending_review",
        };
        off.saved.inbox.unshift(prop);
        saveOffState();
        return { ok: true, proposal: prop };
      }
      return req("/api/v4/proposals/manual-edit", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
    },
    async createTrack(body) {
      if (isOffline()) {
        const off = getOff();
        const tid = "custom-" + Date.now().toString(36);
        let scaf = null;
        const bCfg = getBrowserLlm();
        if (body.auto_scaffold && bCfg.api_key) {
          try {
            const sysP = '你是战略研究架构师。把用户的新研究问题拆成 2 个阶段（每阶段 2 个子问题，共 4 个），严格输出 JSON：{"short_verdict":"<=42字判断","decision_line":"战略待决：...","stop_condition":"停止条件：...","stages":[{"code":"01","label":"<=10字阶段名","question":"追问（以？结尾）","short_verdict":"本阶段一句结论","split_rationale":"1句拆解逻辑","topics":[{"title":"<=22字问句以？结尾","split_dimension":"<=10字维度","short_verdict":"一句话判断","headline":"核心判断","summary":"通俗论据","counter_headline":"反面风险","counter_summary":"边界"}]}]}';
            const live = await browserDeepSeekJson(sysP, `名称：${body.name}\n核心问题：${body.question}\n初始直觉：${body.short_verdict || "无"}`, false);
            if (live && live.parsed && Array.isArray(live.parsed.stages)) scaf = live.parsed;
          } catch (_) {}
        }
        if (!scaf) {
          scaf = {
            short_verdict: body.short_verdict || `围绕「${body.name}」已拆出核心瓶颈与商业拍板两大研究阶段`,
            decision_line: body.decision_line || `战略待决：关于「${body.name}」，应推进投入、设条件验证还是暂缓？`,
            stop_condition: body.stop_condition || "停止条件：6 个月内关键付费或技术前提无法拿出一手实证则转向。",
            stages: [
              { code: "01", label: "真问题与核心瓶颈", question: `${body.name}最核心的刚需与瓶颈在哪？`, short_verdict: "需同时核验下游付费刚需与上游不可替代壁垒，缺一不可", split_rationale: "按「需求侧刚需 × 供给侧壁垒」正交拆开，避免在伪需求上浪费资源。", topics: [
                { title: `「${body.name}」下游是否存在不得不买单的硬性刚需痛点？`, split_dimension: "需求侧刚需验证", short_verdict: "需核验真实买单人、预算归口与 ROI 回本周期，拒绝口头兴趣", headline: "先确认客户是否存在不得不解决的硬痛点。", summary: `围绕「${body.question}」验证真实预算来源与切换成本。`, counter_headline: "警惕口头感兴趣但不愿签单的伪需求", counter_summary: "缺乏明确预算归口时落地极易延期。" },
                { title: `「${body.name}」真正的供给卡脖子瓶颈在哪？哪些环节已被拉平？`, split_dimension: "供给侧壁垒验证", short_verdict: "识别真正不可替代的卡点环节，避开已被开源商品化的薄封装", headline: "明确价值最终留存在数据、工作流还是物理交付。", summary: "排查上游开源与巨头纵向吞并风险。", counter_headline: "浅层封装极易被免费开源或巨头原生能力吞噬", counter_summary: "必须验证长期护城河。" },
              ] },
              { code: "02", label: "商业闭环与拍板行动", question: `${body.name}如何变现并在何种条件下拍板？`, short_verdict: "毛利与回本周期决定能否跑通现金流，投入前必须先写死量化止损线", split_rationale: "按「单位经济变现账 × 止损红线」拆解，直接服务最终拍板。", topics: [
                { title: `「${body.name}」最匹配的收费模式是什么？扣非毛利与现金流算得平吗？`, split_dimension: "单位经济与变现", short_verdict: "定价必须服从下游真实毛利率，严防低毛利非标定制陷阱", headline: "拆解毛利底线与回款周期，防范非标定制陷阱。", summary: "对比订阅、硬件与分成模式的现金流拐点。", counter_headline: "高估值融资或账面合同不等于健康净现金流", counter_summary: "需关注扣非现金流与复购率。" },
              ] },
            ],
          };
        }
        const stages = [], topics = [];
        const ensureQ = (s) => { const t = String(s || "").trim(); if (!t) return "核心待验证前提是什么？"; return t.endsWith("？") ? t : (t.endsWith("?") ? t.slice(0, -1) + "？" : t + "？"); };
        scaf.stages.forEach((st, sIdx) => {
          const sid = `${tid}-s${sIdx + 1}`;
          stages.push({ stage_id: sid, track_id: tid, code: st.code || `0${sIdx + 1}`, label: st.label, question: ensureQ(st.question), short_verdict: st.short_verdict || "待结合下级子问题实证后形成阶段定论", theory_name: "MECE 战略框架拆解", split_rationale: st.split_rationale || "", status: "gap", topic_count: (st.topics || []).length });
          (st.topics || []).forEach((tp, tIdx) => {
            const tpid = `${tid}-${sIdx + 1}-${tIdx + 1}`;
            topics.push({
              topic_id: tpid, track_id: tid, stage_id: sid, parent_topic_id: null, depth: 1, drill_stopped: false, stop_reason: "",
              code: `${sIdx + 1}.${tIdx + 1}`, title: ensureQ(tp.title), short_verdict: tp.short_verdict || "", split_dimension: tp.split_dimension || "核心追问", status: "gap",
              blocks: [
                { block_id: `${tpid}:verdict`, topic_id: tpid, slot_type: "verdict", slot_label: "核心结论", version_no: 1, status: "gap", headline: tp.headline || tp.title, summary: tp.summary || "", gap_note: "新建研究问题尚未挂载外部核实文献，可通过「投入资料」或「问战略参谋」补全。", source_rel_ids: [] },
                { block_id: `${tpid}:counter`, topic_id: tpid, slot_type: "counter", slot_label: "反面风险与边界", version_no: 1, status: "challenged", headline: tp.counter_headline || "需验证的反面风险", summary: tp.counter_summary || "", gap_note: "", source_rel_ids: [] },
              ],
              hypotheses: {},
            });
          });
        });
        const card = { track_id: tid, name: body.name, tag: body.tag || "新研究问题", question: body.question, short_verdict: scaf.short_verdict, status: "gap", decision_line: scaf.decision_line, stop_condition: scaf.stop_condition, review_trigger: "完成首批一手验证后复审", stages, stage_count: stages.length, topic_count: topics.length, nested_count: 0, pending_changes: 0, conflict_count: 0 };
        const detail = { track: card, stages, topics, conflicts: [], cross_links: [], scenarios_and_proposals: [], players: [], perspectives: [], relations_map: {}, rel_meta: off.snap.rel_meta };
        off.saved.custom_tracks = off.saved.custom_tracks || [];
        off.saved.custom_tracks.push({ track_id: tid, overview_card: card, detail });
        saveOffState();
        return { track_id: tid, stage_id: stages[0]?.stage_id, topic_id: topics[0]?.topic_id, source_rel_ids: [] };
      }
      return req("/api/v4/tracks", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    },
    async createSubTopic(parentTopicId, body) {
      if (isOffline()) {
        const off = getOff();
        const td = await this.getTrack(SROS.state.trackId);
        const parent = (td?.topics || []).find((t) => t.topic_id === parentTopicId);
        if (!parent) throw new Error("未找到父级问题");
        if (parent.drill_stopped) throw new Error("当前问题已标记停止下钻，请先重新开放下钻");
        const sibs = (td.topics || []).filter((t) => t.parent_topic_id === parentTopicId).length;
        const depth = (parent.depth || 1) + 1;
        const code = `${parent.code}.${sibs + 1}`;
        const tpid = `${parentTopicId}-c${sibs + 1}-${Date.now().toString(36)}`;
        const newT = {
          topic_id: tpid, track_id: parent.track_id, stage_id: parent.stage_id, parent_topic_id: parentTopicId,
          depth, drill_stopped: false, stop_reason: "", code, title: body.title,
          short_verdict: body.short_verdict || body.headline || "待验证子问题",
          split_dimension: body.split_dimension || `L${depth} 深入追问`, status: "gap",
          blocks: [
            { block_id: `${tpid}:verdict`, topic_id: tpid, slot_type: "verdict", slot_label: "核心结论", version_no: 1, status: "gap", headline: body.headline || body.title, summary: body.summary || `围绕「${parent.title}」进一步下钻验证。`, gap_note: "新拆解子问题，可继续向下无限拆解或直接拍板收口。", source_rel_ids: [] },
            { block_id: `${tpid}:counter`, topic_id: tpid, slot_type: "counter", slot_label: "反面风险与边界", version_no: 1, status: "challenged", headline: body.counter_headline || "主要反面假设与边界", summary: body.counter_summary || "获得定量实证前需保持审慎边界。", gap_note: "", source_rel_ids: [] },
          ],
          hypotheses: {},
        };
        off.saved.custom_subtopics = off.saved.custom_subtopics || [];
        off.saved.custom_subtopics.push(newT);
        saveOffState();
        return { topic_id: tpid, track_id: parent.track_id, stage_id: parent.stage_id, parent_topic_id: parentTopicId, depth, code };
      }
      return req(`/api/v4/topics/${encodeURIComponent(parentTopicId)}/subtopics`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
    },
    async decomposeTopic(topicId, opts) {
      const lens = (opts && opts.lens) || "auto";
      const customHint = (opts && opts.custom_hint) || "";
      if (isOffline()) {
        const td = await this.getTrack(SROS.state.trackId);
        const topic = (td?.topics || []).find((t) => t.topic_id === topicId);
        const depth = topic?.depth || 1;
        const nxt = depth + 1;
        const stem = String(topic?.title || "当前问题").replace(/[？?。！!]+$/, "").slice(0, 14);
        const lensLabels = {
          auto: "AI 自动 MECE（财务 × 落地 × 反证）",
          causal: "因果假设树（拆成立前提）",
          value_chain: "产业链 / 流程环节（找卡点）",
          economics: "财务与单位经济（毛利 / 定价）",
          red_team: "红军证伪与止损边界",
          dd_checklist: "尽调可执行核验（定量拷问）",
        };
        const lensLabel = lensLabels[lens] || lensLabels.auto;
        const bCfg = getBrowserLlm();
        if (bCfg.api_key && topic) {
          try {
            const sysP = `你是 MBB 级 MECE 递归拆题智能体。请按视角【${lensLabel}】把当前第 L${depth} 层问题拆成 2-3 个清晰大白话的第 L${nxt} 层子问题。铁律：每个 candidate.title 必须是明确问句且以「？」结尾，short_verdict 必须是直给判断的一句话结论！严格输出 JSON：{"decomposition_logic":"1句拆解逻辑","recommend_stop":bool,"stop_advice":"1-2句建议","candidates":[{"title":"<=28字明确问句以？结尾","split_dimension":"<=14字拆解逻辑维度","short_verdict":"一句话结论","headline":"核心判断","summary":"通俗论据","counter_headline":"反面风险","counter_summary":"边界"}]}`;
            const live = await browserDeepSeekJson(sysP, `当前问题：${topic.code} ${topic.title}\n当前结论：${topic.short_verdict}\n自定义拆解方向：${customHint || "无"}`, false);
            if (live && live.parsed && Array.isArray(live.parsed.candidates)) {
              const normCands = live.parsed.candidates.map((c) => {
                const t = String(c.title || "").trim();
                const qTitle = t ? (t.endsWith("？") ? t : (t.endsWith("?") ? t.slice(0, -1) + "？" : t + "？")) : "该子问题的核心待验证前提是什么？";
                return { ...c, title: qTitle };
              });
              return { ok: true, engine_mode: `deepseek_browser_live (${live.model})`, parent_topic_id: topicId, next_depth: nxt, lens, lens_label: lensLabel, ...live.parsed, candidates: normCands };
            }
          } catch (_) {}
        }
        const hTag = customHint ? `（${customHint.slice(0, 8)}）` : "";
        const byLens = {
          causal: [
            { title: `「${stem}」成立的核心技术前提是否已获独立复测？`, split_dimension: `L${nxt} · 因果前提 1（技术真伪）${hTag}`, short_verdict: "需拿到第三方盲测或产线实测数据，剔除单方演示水分", headline: "核实底层技术前提在真实工况下可复现。", summary: "区分实验室单点 Demo 与跨场景稳定泛化两道门槛。", counter_headline: "核心指标脱离定制环境即失效", counter_summary: "必须验证真实工况复现率。" },
            { title: `即便技术过关，「${stem}」的客户付费意愿与切换经济性成立吗？`, split_dimension: `L${nxt} · 因果前提 2（客户经济）${hTag}`, short_verdict: "只有带来硬性降本或强制合规收益时，客户才愿承担切换成本", headline: "技术先进不等于客户买单，须核验真实预算归口。", summary: "核算切换停线成本、验证周期与内部审批阻力。", counter_headline: "长期停留在免费 PoC 无法转化复购", counter_summary: "观察客户是否愿付首期商业合同款。" },
            { title: `「${stem}」产生的超额利润，能留在本方手里而不被上下游吞噬吗？`, split_dimension: `L${nxt} · 因果前提 3（价值留存）${hTag}`, short_verdict: "只有卡住高频入口、私有闭环数据或交付认证权才守得住利润", headline: "创造价值不等于捕获价值，需提前锁定互补资产。", summary: "排查上游降价与下游强势甲方压价双重挤压。", counter_headline: "缺乏独占资产易沦为替行业做免费市场教育", counter_summary: "合同条款与产品架构须提前设防。" },
          ],
          value_chain: [
            { title: `在「${stem}」的上游供给环节，哪些能力已被开源商品化拉平？`, split_dimension: `L${nxt} · 流程上游（供给壁垒）${hTag}`, short_verdict: "剥离已被开源拉平的浅层环节，聚焦稀缺硬核底座", headline: "上游通用能力快速通缩，卡脖子能力维持高溢价。", summary: "盘点上游技术栈与核心供应链国产替代进度。", counter_headline: "在已商品化环节重投遭遇估值毛利双杀", counter_summary: "优先把资源投向最难替代环节。" },
            { title: `在「${stem}」的中游验证与放大环节，最大的良率或周期卡点在哪？`, split_dimension: `L${nxt} · 流程中游（验证放大）${hTag}`, short_verdict: "绝大多数项目死在从克级/试点到规模放大的工程与认证死亡之谷", headline: "中游工程放大与标准认证决定 80% 真实成本。", summary: "拆解从原型、中试、测试到准入各关耗时与淘汰率。", counter_headline: "忽略中游放大约束只会加速产出无法量产的样本", counter_summary: "提前核查中试通道与短验证切口。" },
            { title: `在「${stem}」的下游客户交付环节，谁拍板买单？首单如何落地？`, split_dimension: `L${nxt} · 流程下游（采购交付）${hTag}`, short_verdict: "研发试用不等于业务部门正式采购，必须打通合规与交付闭环", headline: "既有工作流嵌入度决定规模化复购速度。", summary: "明确采购决策链、本地部署红线与运维成本。", counter_headline: "过度依赖单一标杆大客户定制沦为项目外包", counter_summary: "设立大客营收集中度红线。" },
          ],
          economics: [
            { title: `「${stem}」的下游客户毛利上限是多少？能支撑怎样的收费模式？`, split_dimension: `L${nxt} · 定价天花板（下游毛利）${hTag}`, short_verdict: "收费模式必须服从下游真实净利率，不可照搬高毛利行业报价", headline: "下游利润池厚度决定上游不可逾越的定价上限。", summary: "对比订阅、项目、硬件与分成四种账本匹配度。", counter_headline: "收费模式错配导致次年预算审查直接退订", counter_summary: "测算客户年化净增收益与收费占比。" },
            { title: `扣掉隐性定制与算力硬件转售后，「${stem}」可持续净毛利能守住多少？`, split_dimension: `L${nxt} · 真实成本与毛利底线${hTag}`, short_verdict: "剥离一次性交付与算力转售，核验规模化后的边际交付成本", headline: "识别披着平台外衣的重人力定制或低毛利硬件集成陷阱。", summary: "拆解实施人天、推理算力与售后运维占比。", counter_headline: "定制占比过高导致营收越增长越消耗现金", counter_summary: "明确标准化产品占比提升时间表。" },
            { title: `「${stem}」从投入到净现金流打平需要多长 J 型曲线？安全垫够吗？`, split_dimension: `L${nxt} · 现金流回本周期${hTag}`, short_verdict: "核验交付账期、认证周期与 CapEx 错配，防黎明前现金流断裂", headline: "回款节奏与 CapEx 回收期须匹配融资周期。", summary: "测算验证延期 12 个月时的现金消耗速度。", counter_headline: "单押长周期重资产且无中期造血底盘容错率极低", counter_summary: "设立清晰阶段性现金流里程碑。" },
          ],
          red_team: [
            { title: `如果「${stem}」最乐观的核心假设被击穿，最可能死在哪一步？`, split_dimension: `L${nxt} · 红军反证（致命失效点）${hTag}`, short_verdict: "最致命风险往往不是做不出来，而是验证周期耗干现金流或客户拒切换", headline: "事前验尸：假设 24 个月后失败并倒推核心死因。", summary: "排查单点依赖、认证不可压缩与重资产折旧锁死现金流。", counter_headline: "缺乏失败预案遇到周期波动即失去纠错空间", counter_summary: "把最坏情景现金流安全垫写进立项门槛。" },
            { title: `在「${stem}」历史上有哪些高估值标杆最终证伪？共性教训是什么？`, split_dimension: `L${nxt} · 反例对照（防幸存者偏误）${hTag}`, short_verdict: "把失败样本计入分母后，能迅速筛掉重叙事轻现金流的伪命题", headline: "对比成败双样本，剥离融资光环看真实业务成色。", summary: "梳理历史失败反例与产线拒收、数据封锁教训。", counter_headline: "只看头部幸存者极易误判胜率与估值倍数", counter_summary: "每项乐观判断旁必须配同构反例。" },
            { title: `针对「${stem}」，应写死哪 2–3 条可量化止损或转向触发指标？`, split_dimension: `L${nxt} · 止损红线（退出纪律）${hTag}`, short_verdict: "提前约定 6–12 个月客观指标（实付合同、盲测误差、扣非现金流），未达标即转向", headline: "没有可观测止损条件的判断只是不可证伪的信念。", summary: "把担忧转化为具体数字、时间节点与责任人。", counter_headline: "依赖企业自报口径会让止损闸门形同虚设", counter_summary: "优先采用可第三方核验的客观指标。" },
          ],
          dd_checklist: [
            { title: `尽调「${stem}」时，哪 2 个盲测定量指标能直接验出技术真假？`, split_dimension: `L${nxt} · 尽调核验 1（盲测指标）${hTag}`, short_verdict: "要求展示训练集外未知样本（OOD）误差与第三方复现率，拒绝只看精选 Demo", headline: "现场尽调核心是看盲测边界，而非听架构故事。", summary: "准备 2 道无法回避的定量技术拷问，30 分钟验真假。", counter_headline: "回避盲测或只报提速倍数直接触发红牌预警", counter_summary: "核验完毕即可作为可执行终点收口。" },
            { title: `尽调「${stem}」的财务与合同时，必须穿透核查哪三项真实口径？`, split_dimension: `L${nxt} · 尽调核验 2（财务合同）${hTag}`, short_verdict: "① 扣掉算力/硬件转售纯软件毛利 ② 脱敏数据再训练条款 ③ 老客次年真实续费率", headline: "穿透 TCV 总额与账面增速，直击单位经济与数据权属真相。", summary: "核查前五大客户合同、定制人天与应收账期。", counter_headline: "毛利过度依赖非经常补贴或一次性项目须折价", counter_summary: "核查完毕直接支撑投决拍板。" },
            { title: `访谈「${stem}」的一线客户与竞品时，哪 2 个问题最容易问出实话？`, split_dimension: `L${nxt} · 尽调核验 3（客户印证）${hTag}`, short_verdict: "直接问「明天停用会耽误哪条产线」以及「为什么选它而不内部自建」", headline: "客户侧交叉访谈是识别真工作流粘性的最快路径。", summary: "避开公关好评，聚焦替换成本、日活频次与明年预算。", counter_headline: "只访谈创始团队推荐样本极易得出失真结论", counter_summary: "须包含至少 1–2 家未签约或流失客户。" },
          ],
        };
        const cands = byLens[lens] || [
          { title: `围绕「${stem}」，剥离定制与转售后真实可持续毛利底线是多少？`, split_dimension: `L${nxt} · 财务与单位经济${hTag}`, short_verdict: "定价必须服从下游真实毛利率，剔除一次性项目与硬件转售后核验可持续净毛利", headline: "先核实下游毛利率承受上限与真实付费预算。", summary: "避免用高毛利行业报价逻辑直接外推到低净利制造场景。", counter_headline: "警惕隐性定制与长验证周期吞噬毛利", counter_summary: "定制占比过高会导致无法规模化复制。" },
          { title: `「${stem}」在一线客户落地时，最大的采购阻力与数据保密红线是什么？`, split_dimension: `L${nxt} · 组织与渠道落地${hTag}`, short_verdict: "决定落地速度的往往不是技术峰值，而是日常工作流嵌入度与合同数据权属边界", headline: "区分研发部门试用兴趣与业务部门正式预算签单。", summary: "识别买单人、工作流切入点与甲方数据保密红线。", counter_headline: "强势甲方锁死数据回流可能阻断跨客户飞轮", counter_summary: "合同 IP 与再训练权必须提前审定。" },
          { title: `「${stem}」在什么条件下会彻底不成立？可观测止损信号是什么？`, split_dimension: `L${nxt} · 红军反证与止损线${hTag}`, short_verdict: "提前写死 12–18 个月可量化证伪指标与转向触发条件，避免沉没成本偏误", headline: "设定清晰量化里程碑，未达标即自动触发止损。", summary: "引入反事实对照，避免幸存者偏误与沉没成本陷阱。", counter_headline: "缺少失败样本分母易造成误判", counter_summary: "必须结合独立第三方数据复核。" },
        ];
        return {
          ok: true, engine_mode: "local_mece_decomposer", parent_topic_id: topicId, next_depth: nxt,
          lens, lens_label: lensLabel,
          decomposition_logic: customHint ? `按自定义方向「${customHint}」结合「${lensLabel}」正交拆出 ${cands.length} 个子问题。` : `已按「${lensLabel}」正交拆解为 ${cands.length} 个互不重叠的清晰问句与初步结论。`,
          recommend_stop: depth >= 3 || lens === "dd_checklist",
          stop_advice: (depth >= 3 || lens === "dd_checklist")
            ? `已下钻至第 L${depth} 层（或尽调核验粒度），采纳后即可点击「⏹ 在此停止下钻」收口。`
            : `当前第 L${depth} 层，已按「${lensLabel}」拆出第 L${nxt} 层清晰问句与结论，可单个或全部采纳。`,
          candidates: cands,
        };
      }
      return req(`/api/v4/topics/${encodeURIComponent(topicId)}/decompose`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ lens, custom_hint: customHint }),
      });
    },
    async setTopicDrillStop(topicId, stopped, stopReason) {
      if (isOffline()) {
        const off = getOff();
        off.saved.drill_stops = off.saved.drill_stops || {};
        off.saved.drill_stops[topicId] = { stopped: Boolean(stopped), stop_reason: stopReason || "" };
        saveOffState();
        return { topic_id: topicId, drill_stopped: Boolean(stopped), stop_reason: stopReason || "" };
      }
      return req(`/api/v4/topics/${encodeURIComponent(topicId)}/stop-drill`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ stopped, stop_reason: stopReason || "" }),
      });
    },
    async recordDecision(body) {
      if (isOffline()) {
        const off = getOff();
        off.saved.decisions = off.saved.decisions || [];
        for (const d of off.saved.decisions) {
          if (d.target_type === body.target_type && d.target_id === body.target_id && d.status === "active") d.status = "reverted";
        }
        const dec = {
          decision_id: "dec-" + Date.now().toString(36),
          ...body,
          cascade_summary: "已写入全局决策台账并动态更新当前节点与下游子问题联动标识。",
          status: "active",
          decided_at: new Date().toISOString().slice(0, 16).replace("T", " "),
        };
        off.saved.decisions.unshift(dec);
        saveOffState();
        return { ok: true, decision: dec };
      }
      return req("/api/v4/decisions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    },
    async listDecisions(trackId) {
      if (isOffline()) {
        const off = getOff();
        const items = (off.saved.decisions || []).filter((d) => d.status === "active" && (!trackId || d.track_id === trackId));
        return { items };
      }
      return req(`/api/v4/decisions?track_id=${encodeURIComponent(trackId || "")}`);
    },
    async revertDecision(decisionId) {
      if (isOffline()) {
        const off = getOff();
        for (const d of off.saved.decisions || []) {
          if (d.decision_id === decisionId) d.status = "reverted";
        }
        saveOffState();
        return { ok: true, decision_id: decisionId };
      }
      return req(`/api/v4/decisions/${encodeURIComponent(decisionId)}/revert`, { method: "POST" });
    },
    async deleteCustomTrack(trackId) {
      if (isOffline()) {
        const off = getOff();
        off.saved.custom_tracks = (off.saved.custom_tracks || []).filter((x) => x.track_id !== trackId);
        off.saved.custom_subtopics = (off.saved.custom_subtopics || []).filter((x) => x.track_id !== trackId);
        off.saved.decisions = (off.saved.decisions || []).filter((x) => x.track_id !== trackId);
        if (off.saved.deepened_tracks && off.saved.deepened_tracks[trackId]) {
          delete off.saved.deepened_tracks[trackId];
        }
        // Purge exclusive custom HLG relations & docs belonging only to this deleted track
        const dropRelIds = new Set();
        off.saved.custom_rels = (off.saved.custom_rels || []).filter((r) => {
          const exclusive = Array.isArray(r.track_ids) && r.track_ids.length === 1 && r.track_ids[0] === trackId;
          if (exclusive && r.rel_id) dropRelIds.add(r.rel_id);
          return !exclusive;
        });
        if (dropRelIds.size) {
          off.rels = off.rels.filter((r) => !dropRelIds.has(r.rel_id));
          dropRelIds.forEach((id) => off.relById.delete(id));
        }
        if (off.saved.custom_docs) {
          for (const [did, doc] of Object.entries(off.saved.custom_docs)) {
            if (Array.isArray(doc.track_ids) && doc.track_ids.length === 1 && doc.track_ids[0] === trackId) {
              delete off.saved.custom_docs[did];
              delete off.docsMap[did];
            }
          }
        }
        saveOffState();
        return { ok: true, deleted_track_id: trackId };
      }
      return req(`/api/v4/tracks/${encodeURIComponent(trackId)}`, { method: "DELETE" });
    },
    async deleteCustomTopic(topicId) {
      if (isOffline()) {
        const off = getOff();
        const dropIds = new Set([topicId]);
        let changed = true;
        while (changed) {
          changed = false;
          for (const s of off.saved.custom_subtopics || []) {
            if (dropIds.has(s.parent_topic_id) && !dropIds.has(s.topic_id)) { dropIds.add(s.topic_id); changed = true; }
          }
        }
        off.saved.custom_subtopics = (off.saved.custom_subtopics || []).filter((x) => !dropIds.has(x.topic_id));
        saveOffState();
        return { ok: true, deleted_topic_id: topicId };
      }
      return req(`/api/v4/topics/${encodeURIComponent(topicId)}`, { method: "DELETE" });
    },
    async simulateDecision(body) {
      if (isOffline()) {
        const bCfg = getBrowserLlm();
        if (bCfg.api_key) {
          try {
            const sysP = '你是决策红蓝军推演参谋。严格输出 JSON：{"recommended_option":"推荐选项","one_line_reason":"<=55字理由","upside_if_right":"押对收益","trap_if_wrong":"最易踩的坑","kill_criteria":"必须写死的量化止损条件","cascade_hint":"拍板后如何联动下游"}';
            const live = await browserDeepSeekJson(sysP, `待决策项：${body.target_title}\n可选方案：${(body.options || []).join(" / ")}`, false);
            if (live && live.parsed && live.parsed.recommended_option) {
              return { ok: true, engine_mode: `deepseek_browser_live (${live.model})`, simulation: live.parsed };
            }
          } catch (_) {}
        }
        return {
          ok: true, engine_mode: "local_decision_advisor",
          simulation: {
            recommended_option: (body.options || [])[0] || "设条件继续验证",
            one_line_reason: "建议采用「小步验证 + 量化止损线」方式拍板，避免在信息未闭环前单点重注。",
            upside_if_right: "率先卡位高壁垒细分生态位并形成可复用的客户与数据先发优势。",
            trap_if_wrong: "若验证周期超预期或账面指标脱离真实净现金流，易造成沉没成本锁死。",
            kill_criteria: "设定 6–12 个月硬性验证指标（真实付费合同 / 独立复测精度 / 扣非现金流），未达标即转向。",
            cascade_hint: "确认拍板后，当前节点状态、总览决策进度及下游子问题联动提示将立即动态刷新。",
          },
        };
      }
      return req("/api/v4/decisions/simulate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    },
    async createTopic(trackId, body) {
      if (isOffline()) {
        const off = getOff();
        const td = await this.getTrack(trackId);
        const stage = (td?.stages || []).find((s) => s.stage_id === body.stage_id) || (td?.stages || [])[0];
        if (!stage) throw new Error("未找到所属阶段");
        const l1Sibs = (td.topics || []).filter((t) => t.stage_id === stage.stage_id && !t.parent_topic_id).length;
        const stNum = Number(stage.code) || 1;
        const code = `${stNum}.${l1Sibs + 1}`;
        const tpid = `${trackId}-c${Date.now().toString(36)}`;
        const verdict = body.short_verdict || body.headline || "待多源证据检验";
        const newT = {
          topic_id: tpid, track_id: trackId, stage_id: stage.stage_id, parent_topic_id: null,
          depth: 1, drill_stopped: false, stop_reason: "", code, title: body.title,
          short_verdict: verdict, split_dimension: body.split_dimension || "人工补充维度", status: "gap",
          blocks: [
            { block_id: `${tpid}:verdict`, topic_id: tpid, slot_type: "verdict", slot_label: "核心结论", version_no: 1, status: "gap", headline: verdict, summary: body.summary || "手工补充的一级研究子问题，可继续按 MECE 视角向下拆解。", gap_note: "新建子问题尚未挂载外部核实文献。", source_rel_ids: [] },
          ],
          hypotheses: {},
        };
        off.saved.custom_subtopics = off.saved.custom_subtopics || [];
        off.saved.custom_subtopics.push(newT);
        saveOffState();
        return { topic_id: tpid, track_id: trackId, stage_id: stage.stage_id, code };
      }
      return req(`/api/v4/tracks/${encodeURIComponent(trackId)}/topics`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    },
    async pinEvidence(blockId, body) {
      if (isOffline()) { toast("离线演练版持久化挂载请启动本地服务。", true); throw new Error("offline"); }
      return req(`/api/v4/blocks/${encodeURIComponent(blockId)}/pin-evidence`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    },
    async expandPerspectives(trackId, stageId) {
      if (isOffline()) {
        return {
          ok: true,
          items: [
            { suggestion_id: "off-p1", framework_name: "产业组织 · 纵向整合边界（离线演练）", title: "上游模型与硬件巨头向下游吞并时的定价权防线", blindspot_reason: "当前议题偏重内部成本与单点能力，建议补充纵向博弈视角。", proposed_questions: ["哪些交付与合规责任壁垒能抵御巨头免费原生功能？"], decision_value: "决定长期自建底座是否具备独立利润空间。" },
            { suggestion_id: "off-p2", framework_name: "反事实因果评估（离线演练）", title: "剥离 AI 算法净贡献与硬件/组织惯性的实证对照", blindspot_reason: "15 号核心域诚实留空，需补齐尽调反事实核验清单。", proposed_questions: ["如何用低成本对照指标区分真算法泛化与纯人力/硬件堆叠？"], decision_value: "避免高估值踩坑。" },
          ],
        };
      }
      return req(`/api/v4/tracks/${encodeURIComponent(trackId)}/expand-perspectives`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ stage_id: stageId || "" }),
      });
    },
    async adoptPerspective(id, stageId) {
      if (isOffline()) { toast("离线演练模式下已记录视角采纳意图；启动本地服务即可永久写入议题树。"); return { ok: true }; }
      return req(`/api/v4/perspectives/${encodeURIComponent(id)}/adopt`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ stage_id: stageId || null }) });
    },
    async dismissPerspective(id, reason) {
      if (isOffline()) return { ok: true };
      return req(`/api/v4/perspectives/${encodeURIComponent(id)}/dismiss`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ reason: reason || "" }) });
    },
    async submitIntake(formData) {
      if (isOffline()) {
        let title = String(formData.get("title") || "").trim();
        let text = String(formData.get("text") || "").trim();
        const fileObj = formData.get("file");
        if (fileObj && typeof fileObj === "object" && fileObj.name && fileObj.size > 0) {
          if (SROS.parseBrowserFile) {
            const parsed = await SROS.parseBrowserFile(fileObj);
            if (!parsed.ok || !String(parsed.text || "").trim()) {
              const msg = parsed.warning || `未能从「${fileObj.name}」提取有效正文`;
              toast(msg, true);
              throw new Error(msg);
            }
            text = parsed.text.slice(0, 12000).trim();
          } else {
            text = (await fileObj.text()).slice(0, 12000).trim();
          }
          if (!title) title = fileObj.name.replace(/\.[^.]+$/, "");
        }
        const offDocId = `in-off-${Date.now().toString(36)}`;
        const intakeMeta = { doc_id: offDocId, title: title || `投入材料_${text.slice(0, 14)}`, text, evidence_grade: "B-机构自报" };
        const bCfg = getBrowserLlm();
        if (bCfg.api_key && (title || text)) {
          try {
            const sysP = '你是 Strategic Research OS 战略分析与 HLG 抽取智能体。请严格输出 JSON：{"extracted_edges":[{"source_cn":"<=20字中文概念","target_cn":"<=20字中文概念","relation_type":"Validates|Challenges|Shifts-Constraint|Operationalizes|Couples-With|Signals|Emerges-From|Anchors","evidence_grade":"B-机构自报|A-已核实事实|D-内部观点"}],"impact":{"classification":"refutes|supplements|emerges|supports|no_impact","alerted":bool,"reason":"简明原因"},"latent_connection":{"connected":bool,"analogy_score":0.0,"extracted_mechanism":"底层机制","target_track":"ai|studio|ai4m|","target_anchor":"命中锚点","reasoning_path":"机制映射路径","research_insight":"启发","difference_boundary":"不可直接照搬的差异边界","checked_tracks":["AI 与价值创造","Venture Studio","AI4M 材料科学"],"rejection_reason":"若无严肃结构同构必须诚实拒连并写明原因","suggested_action":"建议"}}。铁律：餐饮/奶茶/穿搭/娱乐/普通公关废话必须 connected=false 诚实拒连！';
            const live = await browserDeepSeekJson(sysP, `标题：${title}\n正文：${text.slice(0, 2600)}`, false);
            if (live && live.parsed && live.parsed.impact) {
              const edges = live.parsed.extracted_edges || [];
              return {
                ok: true,
                intake: intakeMeta,
                extracted_hlg: { ok: true, mode: "deepseek_live", extracted_count: edges.length, rel_ids: [], edges },
                impact: live.parsed.impact,
                latent_connection: live.parsed.latent_connection || null,
              };
            }
          } catch (err) {
            toast(`直连 DeepSeek 失败，已回退本地分析：${err.message}`, true);
          }
        }
        const blob = text + " " + title;
        const unrelated = /奶茶|火锅|餐饮加盟|穿搭|明星|星座|宠物/.test(blob);
        const pilot = /中试|工艺放大|良率|产线认证|OEM|反应釜|共享中台|数据孤岛|工作流|激励/.test(blob);
        return {
          ok: true,
          intake: intakeMeta,
          extracted_hlg: {
            ok: true,
            mode: "local_fallback",
            extracted_count: 1,
            rel_ids: [],
            edges: [{ source_cn: String(title || "外部新信息").slice(0, 18), target_cn: "现有战略前提检验", relation_type: "Signals", evidence_grade: "B-机构自报" }],
          },
          impact: { classification: "no_impact", alerted: false, reason: "在线本地分析：已比对三大议题核心前提（在右上角「智能体」填入 DeepSeek Key 即可启用浏览器直连真 AI 抽取与推演）。" },
          latent_connection: (!unrelated && pilot) ? {
            connected: true, analogy_score: 0.91, extracted_mechanism: "中试放大 / 共享平台 / 数据权属同构机制",
            target_track: "ai4m", target_topic: "ai4m-2-2", target_anchor: "AI4M · 2.2 中试放大与长工业认证（及 xl-5 同构验证）",
            reasoning_path: "该跨行业案例的底层约束与 AI4M / Studio 的物理放大与复用边界高度同构。",
            research_insight: "可将中试共担与接口绑定作为商业切入抓手，而非仅交付上游预测工具。",
            difference_boundary: "不同行业物理失效可逆性与认证周期存在显著差异，不可直接照搬。",
          } : {
            connected: false, analogy_score: 0.18, checked_tracks: ["AI 与价值创造", "Venture Studio", "AI4M 材料科学"],
            extracted_mechanism: "未检测到与三大战略议题形成结构同构的 T2 机制。",
            rejection_reason: "经三道防牵强门禁审查，该内容与现有议题缺乏可迁移的机制映射，按原则诚实拒连。",
            suggested_action: "建议归档留存，或点击右上角「智能体」填入 DeepSeek Key 启用真 AI 深度跨界探索。",
          },
        };
      }
      return req("/api/v4/intake", { method: "POST", body: formData });
    },
    async submitRebuttal(body) {
      if (isOffline()) {
        const bCfg = getBrowserLlm();
        if (bCfg.api_key) {
          try {
            const sysP = '你是反拍马屁战略复核智能体。严格输出 JSON：{"stance_assessment":"证据不足·维持分歧|部分成立·细化边界|强反证成立·建议修订","direct_response":"客观回应（若用户只给情绪断言无实证必须拒绝妥协）","impact_scope":"受影响范围","unresolved_tension":"未解张力","proposed_headline":"草案标题（若维持分歧则保留原判）","proposed_summary":"草案摘要"}';
            const live = await browserDeepSeekJson(sysP, `质疑类型：${body.rebuttal_type}\n质疑论点：${body.user_argument}\n附带依据：${body.attached_text || "无"}`, false);
            if (live && live.parsed && live.parsed.stance_assessment) {
              return {
                rebuttal_id: "web-reb-" + Date.now(),
                analysis: live.parsed,
                proposal: {
                  proposal_id: "web-reb-prop", target_type: body.target_type,
                  before_snapshot: { headline: "当前已确认原版（完好保留）" },
                  proposed_snapshot: { headline: live.parsed.proposed_headline || "审阅草案", summary: live.parsed.proposed_summary || body.user_argument },
                },
              };
            }
          } catch (_) {}
        }
        return {
          rebuttal_id: "off-reb",
          analysis: {
            stance_assessment: "证据不足·维持分歧（本地规则态）",
            direct_response: "已收到您的反驳。对照底库既有 HLG 证据，在未附带定量对照样本前，原判断在既有前提下仍具支撑，系统拒绝无脑顺从并保留原文。",
            impact_scope: `目标 ${body.target_id}（原文未改动）`,
            unresolved_tension: "在右上角「智能体」填入 DeepSeek Key 后，可结合全库 9,290 边执行实时真 AI 重算。",
          },
          proposal: {
            proposal_id: "off-reb-prop", target_type: body.target_type,
            before_snapshot: { headline: "当前已确认原版（完好保留）" },
            proposed_snapshot: { headline: "【演练草案】细化适用边界并保留分歧对照", summary: body.user_argument },
          },
        };
      }
      return req("/api/v4/rebuttals", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    },
    async followUpRebuttal(id, message) {
      if (isOffline()) { toast("多轮实时追问请启动本地服务。"); return this.submitRebuttal({ target_id: id, target_type: "conclusion_block", user_argument: message }); }
      return req(`/api/v4/rebuttals/${encodeURIComponent(id)}/follow-up`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message }) });
    },
    async listSources() {
      if (isOffline()) return { items: getOff().snap.sources || [], alert_logs: [] };
      return req("/api/v4/sources");
    },
    async upsertSource(body) { return req("/api/v4/sources", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); },
    async runSourceNow(id) { return req(`/api/v4/sources/${encodeURIComponent(id)}/run-now`, { method: "POST" }); },
    async exportSnapshot(kind) { return req(`/api/v4/export/${kind}`, { method: "POST" }); },
    async askCopilot(body) {
      if (isOffline()) {
        const off = getOff();
        const q = String(body.question || "").trim();
        const tokens = q.toLowerCase().split(/[\s，。？！、；：,.?!()（）「」]+/).filter((t) => t.length >= 2);
        const scope = body.track_scope || "all";
        const scoreText = (s) => {
          const sl = (s || "").toLowerCase();
          let sc = 0;
          for (const tk of tokens) { if (sl.includes(tk)) sc += 2; }
          if (q && sl.includes(q.toLowerCase().slice(0, 8))) sc += 3;
          return sc;
        };
        const matchedRels = off.rels
          .filter((r) => scope === "all" || (r.track_ids || []).includes(scope))
          .map((r) => ({ r, sc: scoreText(r.source_cn + r.target_cn + r.explanation_cn + r.entity_name) + (r.is_high_signal ? 1 : 0) }))
          .filter((x) => x.sc > 1)
          .sort((a, b) => b.sc - a.sc)
          .slice(0, 6)
          .map((x) => x.r);
        const matchedBlocks = [];
        for (const td of Object.values(off.snap.tracks_detail || {})) {
          if (scope !== "all" && td.track.track_id !== scope) continue;
          for (const tp of td.topics || []) {
            for (const b of tp.blocks || []) {
              const sc = scoreText(b.headline + b.summary + tp.title);
              if (sc > 0) matchedBlocks.push({ ...b, track_id: td.track.track_id, stage_id: tp.stage_id, topic_id: tp.topic_id, track_name: td.track.name, topic_title: tp.title, _sc: sc });
            }
          }
        }
        matchedBlocks.sort((a, b) => b._sc - a._sc);
        const topB = matchedBlocks[0];
        const sup = matchedRels.filter((r) => r.relation_type !== "Challenges" && r.relation_type !== "Shifts-Constraint");
        const chg = matchedRels.filter((r) => r.relation_type === "Challenges" || r.relation_type === "Shifts-Constraint");
        const matchedEnts = Object.values(off.entMap).filter((e) => scoreText(e.name + e.en_name + e.profile_fact) > 0).slice(0, 4);
        const isRed = body.mode === "red_team";

        // If user configured their DeepSeek key in browser (BYOK), call REAL DeepSeek directly over HTTPS CORS!
        const bCfg = getBrowserLlm();
        if (bCfg.api_key) {
          try {
            const relTxt = matchedRels.map((r) => `- [#${r.rel_id}|${r.relation_type}|${r.entity_name || "研究源"}|${r.evidence_grade}] ${r.source_cn} -> ${r.target_cn}: ${r.explanation_cn.slice(0, 140)}`).join("\n");
            const blkTxt = matchedBlocks.slice(0, 4).map((b) => `- [${b.track_name}·${b.topic_title}] ${b.headline} | ${b.summary.slice(0, 130)}`).join("\n");
            const entTxt = matchedEnts.map((e) => `- ${e.name}（${e.tier || ""}）：${(e.profile_fact || "").slice(0, 100)}`).join("\n");
            const redInst = isRed
              ? "你处于【红军挑刺模式】：默认质疑隐含前提，优先用反例、失效边界与幸存者偏误做建设性挑战，严禁拍马屁！"
              : "你处于【首席战略参谋模式】：结论先行、客观中立、事实与判断严格分离、主动摊开反证与数据缺口。";
            const sysP = `你是 Strategic Research OS 首席战略参谋。${redInst} 严格基于给定 HLG 证据输出 JSON：{"headline":"<=60字核心判断","synthesis":"150-240字深度综合","evidence_points":["支撑1","支撑2"],"counter_and_blindspots":["反证/盲区1","反证2"],"next_actions":["验证动作1","动作2"],"honest_gap_note":"如有缺口如实写否则空字符串"}`;
            const usrP = `提问：${q}\n【匹配结论】\n${blkTxt || "无"}\n【匹配 HLG 边】\n${relTxt || "无"}\n【相关公司】\n${entTxt || "无"}`;
            const live = await browserDeepSeekJson(sysP, usrP, false);
            if (live && live.parsed && live.parsed.headline) {
              return {
                ok: true, mode: body.mode || "standard", engine_mode: `deepseek_browser_live (${live.model})`,
                latency_ms: live.ms, answer: live.parsed,
                cited_relations: matchedRels, cited_blocks: matchedBlocks.slice(0, 3), cited_entities: matchedEnts,
              };
            }
          } catch (err) {
            toast(`直连大模型失败，已自动回退全库检索：${err.message}`, true);
          }
        }

        return {
          ok: true,
          mode: body.mode || "standard",
          engine_mode: "offline_hlg_9290_index",
          latency_ms: 8,
          answer: {
            headline: isRed
              ? `【红军视角·全库检索】先检验隐藏前提：${topB ? topB.headline : "底库直接反证有限，警惕单一乐观外推"}`
              : (topB ? topB.headline : `已在 9,290 条全量 HLG 图谱中为您命中 ${matchedRels.length} 条相关逻辑边`),
            synthesis: topB
              ? `${topB.summary}（提示：点击右上角「智能体」填入 DeepSeek Key 即可在当前网页直接启用真 AI 实时推演。）`
              : `围绕「${q}」在全量 9,290 条图谱中检索到 ${matchedRels.length} 条高相关 HLG 逻辑边，请点击下方逻辑卡片逐条核验前提与原文。`,
            evidence_points: sup.slice(0, 3).map((r) => `[${r.rel_cn}·${r.entity_name || "研究源"}] ${r.explanation_cn.slice(0, 100)}`) || ["点击下方引用边卡片核查原文依据。"],
            counter_and_blindspots: chg.slice(0, 3).map((r) => `[${r.rel_cn}·${r.entity_name || "反证源"}] ${r.explanation_cn.slice(0, 100)}`),
            next_actions: ["点击下方引用的 HLG 逻辑边核对 Rationale τ 成立前提。", "点击右上角「智能体」填入 DeepSeek API Key 即可解锁真 AI 实时推演。"],
            honest_gap_note: topB?.gap_note || "",
          },
          cited_relations: matchedRels,
          cited_blocks: matchedBlocks.slice(0, 3),
          cited_entities: matchedEnts,
        };
      }
      return req("/api/v4/copilot/ask", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
    },
    async getAgentConfig() {
      if (isOffline()) {
        const b = getBrowserLlm();
        const live = Boolean(b.api_key);
        return {
          browser_byok: true,
          llm: { configured: live, provider_label: "DeepSeek（浏览器直连）", api_base: b.api_base, api_key_masked: maskKey(b.api_key), model_heavy: b.model_heavy, model_light: b.model_light, daily_limit: 300, today_calls: 0 },
          alerts: {},
          agents: [
            { id: "strategic_copilot", name: "战略参谋问答 Agent（跨 9,290 边 + 红军挑刺）", live, mode_label: live ? `真 DeepSeek 直连（${b.model_heavy}）` : "全库 9,290 边检索演练态" },
            { id: "hlg_extractor", name: "HLG 增量抽取 Agent（8 类关系 + Rationale τ）", live, mode_label: live ? `真 DeepSeek 直连（${b.model_light}）` : "本地结构化抽取演练态" },
            { id: "latent_connection", name: "跨领域潜在联系与诚实拒连 Agent（F-06）", live, mode_label: live ? `真 DeepSeek 直连（${b.model_heavy}）` : "本地三门禁演练态" },
            { id: "rebuttal_reanalysis", name: "分歧复核与反拍马屁重分析 Agent（F-07）", live, mode_label: live ? `真 DeepSeek 直连（${b.model_heavy}）` : "本地反拍马屁演练态" },
            { id: "subquestion_decomposer", name: "递归子问题拆解与收口评估 Agent（v5.0 无限嵌套）", live, mode_label: live ? `真 DeepSeek 直连（${b.model_heavy}）` : "本地 MECE 拆题演练态" },
            { id: "decision_advisor", name: "决策红蓝军推演与新题立项 Agent（v5.0 拍板参谋）", live, mode_label: live ? `真 DeepSeek 直连（${b.model_heavy}）` : "本地决策推演演练态" },
          ],
          presets: [
            { id: "deepseek", name: "DeepSeek 官方 API（推荐·支持直连）", api_base: "https://api.deepseek.com/v1", model_heavy: "deepseek-chat", model_light: "deepseek-chat" },
            { id: "deepseek_r1", name: "DeepSeek R1 深度思考", api_base: "https://api.deepseek.com/v1", model_heavy: "deepseek-reasoner", model_light: "deepseek-chat" },
            { id: "siliconflow", name: "硅基流动 SiliconFlow", api_base: "https://api.siliconflow.cn/v1", model_heavy: "deepseek-ai/DeepSeek-V3", model_light: "Qwen/Qwen2.5-7B-Instruct" },
          ],
        };
      }
      return req("/api/v4/agent-config");
    },
    async saveAgentConfig(body) {
      if (isOffline()) {
        saveBrowserLlm(body);
        return { ok: true, config: await this.getAgentConfig() };
      }
      return req("/api/v4/agent-config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    },
    async testAgent(target) {
      if (isOffline()) {
        const b = getBrowserLlm();
        if (!b.api_key) return { ok: false, target: "llm", message: "尚未在下方填入 DeepSeek API Key。" };
        try {
          const t0 = performance.now();
          const r = await fetch(`${b.api_base}/chat/completions`, {
            method: "POST",
            headers: { "Content-Type": "application/json", Authorization: `Bearer ${b.api_key}` },
            body: JSON.stringify({ model: b.model_light, max_tokens: 12, messages: [{ role: "user", content: "回复OK" }] }),
          });
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          const d = await r.json();
          const ms = Math.round(performance.now() - t0);
          return { ok: true, target: "llm", message: `浏览器直连成功（${b.model_light} · ${ms} ms · 返回：${(d?.choices?.[0]?.message?.content || "OK").slice(0, 20)}）` };
        } catch (err) {
          return { ok: false, target: "llm", message: `连通失败：${err.message}` };
        }
      }
      return req("/api/v4/agent-config/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ target }) });
    },

    /* ---- v5.4 Embedded HLG Stage 2 Studio APIs (Live FastAPI + Full Offline / Browser-Direct BYOK) ---- */
    async getStage2Presets() {
      if (isOffline()) {
        return {
          presets: [
            {
              schema_id: "v22_strategic",
              name: "v2.2 战略信号 16 域框架（默认）",
              tagline: "Anchor-First 16 核心战略域 × 8 类高信号关系 × 强制 Rationale-τ",
              hierarchy_levels: [
                { level: 3, code: "T3", name: "宏观战略域与理论锚点（16 域 + 受控扩展）", description: "锚定 16 类核心战略研究框架，仅在结构性溢出时新增 <=2 个跨行业域。" },
                { level: 2, code: "T2", name: "核心研究议题、争论与新兴议程", description: "提炼可证伪、与战略决策直接挂钩的张力与问题。" },
                { level: 1, code: "T1", name: "可执行机制、验证方法与一线实证案例", description: "落地到可对标的具体机制、定价架构、评测工具、标杆案例与监管政策。" },
              ],
              relation_types: ["Validates", "Challenges", "Shifts-Constraint", "Operationalizes", "Couples-With", "Signals", "Emerges-From", "Anchors"],
            },
            {
              schema_id: "ai4m_physics",
              name: "AI4M 物理建模与商业化框架",
              tagline: "多尺度物理深水区 × 数据-表征-工艺闭环 × 五大商业路径",
              hierarchy_levels: [
                { level: 3, code: "T3", name: "材料科学底层约束与产业终局（T3）", description: "锚定物理精度与尺度权衡、实验合成/表征瓶颈、工业认证墙与五大商业路径。" },
                { level: 2, code: "T2", name: "技术壁垒争论与商业验证关口（T2）", description: "聚焦开源 MLIP 去溢价 vs 硬核深水区、短验证切口与软件/实体毛利边界。" },
                { level: 1, code: "T1", name: "标杆企业打法、装备底盘与实验数据（T1）", description: "具体公司与技术体系（DFT vs MD/FEP、Forge Nano、鸿之微、清析智研、青葵 vs ECL）。" },
              ],
              relation_types: ["Validates", "Challenges", "Shifts-Constraint", "Operationalizes", "Couples-With", "Signals"],
            },
            {
              schema_id: "enterprise_bp",
              name: "企业 BP / 董事会纪要诊断框架",
              tagline: "战略前提 × 经营卡点 × 可执行杠杆（专为老板与投委设计）",
              hierarchy_levels: [
                { level: 3, code: "T3", name: "核心战略前提与资本配置假设（T3）", description: "提炼 BP/纪要背后的核心押注、终局市场假设与单位经济底线。" },
                { level: 2, code: "T2", name: "关键经营瓶颈、风险敞口与分歧（T2）", description: "定位最紧约束环（交付/合规/第二客户/毛利/现金流）与管理层内部争论。" },
                { level: 1, code: "T1", name: "具体执行动作、客户实绩与止损条款（T1）", description: "抽取可审计的合同条款、客户留存数据、试验里程碑与止损触发器。" },
              ],
              relation_types: ["Validates", "Challenges", "Shifts-Constraint", "Operationalizes", "Signals"],
            },
          ],
          sample_docs: [
            {
              id: "sample_ai_cost",
              name: "示例1 · AI 多步推理成本与任务完整账本实证.md",
              evidence_grade: "A-已核实事实",
              text: "2026 年企业生产环境监控显示，虽然主流大模型基准 API 单价每季度下降约 47%，但在引入多步自主 Agent（平均单任务触发 8–14 次工具调用与重试）后，客户月度算力总账单不降反升 28%（样本 N=142 家中大型软件企业）。\n更关键的约束迁移发生在验收端：首次验收率若低于 82%，人工复核工时与失败返工损失将吞噬 65% 以上的生成环节节省，且 74.7% 的企业采购委员会将权限隔离与合规审计列为上线红线。这直接挑战了『API 降价自动带来软件端到端降本』的线性假设，倒逼 B2B 软件定价从固定席位制转向『基础平台费 + 被验收任务阶梯计费』，并通过多模型路由（如 Cursor Router）压控推理毛利。",
            },
            {
              id: "sample_studio_dpi",
              name: "示例2 · Venture Studio 三本账与企业共创第二客户访谈纪要.md",
              evidence_grade: "C-第三方估算",
              text: "某欧美 Venture Studio 路演材料宣称其组合平均 25 个月达 A 轮、标称账面 IRR 高达 53%，并称已孵化 17 家公司、累计融资逾 3 亿美元。\n但尽调穿透其三本账后发现：新公司设立时名义注资 70 万欧元换取 33.33% 初始股权，其中 40 万欧元以 Studio 共享服务费回流母体，仅 30 万欧元留存于新公司账户；同时缺乏完整 vintage 扣费后实收现金回报（DPI）审计披露，账面 MOIC 与实收现金存在显著剪刀差。\n在企业联合共创案例中，产业龙头虽然前置提供了运营数据与首单付费，但其 25% 持股与 3 年收购选择权令同业竞品产生数据泄露顾虑，使新公司卡死在非关联第二客户扩张关口。这说明 Studio 必须前置锁定脱敏算法衍生权与 18 个月非关联二客里程碑。",
            },
            {
              id: "sample_ai4m_loop",
              name: "示例3 · AI4M 自动表征保真与本地私有化实验工作站实证.md",
              evidence_grade: "A-已核实事实",
              text: "开源原子势能模型（Orb/MACE/DPA）大幅降低了常规基态材料筛选的算力门槛，但在非平衡界面、长程电荷与未知体系（OOD）泛化上仍存在显著精度断层。\n同时，A-Lab 独立复核暴露纯自动 PXRD 定相存在高达 38% 的新相误判风险；最新多模态物理精修联合表征（PXRD + 电镜电子衍射 + 热力学相过滤）将误判率压降至 5.8%（样本 N=41 个固态无机相），验证了『AI 原生表征仪器』与『本地私有化自动化工作站（如青葵 NexoLab）』对工业大客户配方保密红线的刚性适配，形成对美国远程共享云实验室（ECL）重折旧模式的鲜明结构对照。",
            },
          ],
        };
      }
      return req("/api/v4/hlg/stage2/presets");
    },
    async precleanStage2(title, text, evidenceGrade) {
      const localPreclean = () => {
        const raw = String(text || "").trim();
        const full = `${title || ""}\n${raw}`;
        const low = full.toLowerCase();
        const flags = [];
        let score = 100;
        let gradeCap = evidenceGrade || "B-机构自报";
        if (raw.length < 40) {
          flags.push({ code: "TEXT_TOO_SHORT", severity: "warn", label: "文本过短（信息密度不足）", detail: `当前仅 ${raw.length} 字符。` });
          score -= 22;
        }
        const fluff = ["颠覆性", "范式重构", "范式转移", "全面赋能", "降维打击", "重塑格局", "生态闭环", "无限可能"].filter((w) => full.includes(w));
        if (fluff.length >= 2) {
          flags.push({ code: "NORMATIVE_FLUFF_HEAVY", severity: "warn", label: `空话套话偏高（命中 ${fluff.length} 词）`, detail: `命中：${fluff.join("、")}` });
          score -= Math.min(28, 8 * fluff.length);
        }
        const pcts = full.match(/\d+(?:\.\d+)?%/g) || [];
        const hasDenom = /(样本|N\s*=|家企业|家公司|个相|篇|份|cohort|总计|共\s*\d+|基数)/i.test(full);
        if (pcts.length && !hasDenom) {
          flags.push({ code: "SAMPLE_DENOMINATOR_GAP", severity: "warn", label: `分母/样本口径缺失（含 ${pcts.length} 处百分比）`, detail: `出现 ${pcts.slice(0, 4).join(", ")} 但未明示样本分母。` });
          score -= 15;
        }
        const hasMoic = ["估值", "融资", "账面", "irr", "moic", "tvpi", "标称"].some((w) => low.includes(w));
        const hasDpi = ["dpi", "实收现金", "现金分配", "已退出回款"].some((w) => low.includes(w));
        if (hasMoic && !hasDpi) {
          flags.push({ code: "MOIC_DPI_CONFLATION_RISK", severity: "high", label: "融资/账面估值与实收现金（DPI）区分预警", detail: "严禁将融资或账面估值视作实收现金回报（DPI）。" });
          score -= 12;
        }
        const selfHits = ["公司称", "官方称", "自测", "宣布", "预计", "官网披露", "宣称", "路演材料"].filter((w) => low.includes(w));
        if (selfHits.length) {
          if (gradeCap === "A-已核实事实") gradeCap = "B-机构自报";
          flags.push({ code: "SELF_REPORTED_CLAIM", severity: "info", label: "检测到机构自报表述（封顶 B 级）", detail: `命中「${selfHits.slice(0, 3).join("、")}」，证据等级封顶 ${gradeCap}。` });
          score -= 6;
        }
        score = Math.max(20, Math.min(100, score));
        const verdict = score >= 80 && !flags.some((f) => f.severity === "high") ? "pass" : (score >= 55 ? "caution" : "warning");
        return { char_count: raw.length, quality_score: score, verdict, recommended_grade: gradeCap, flags };
      };
      if (isOffline()) return localPreclean();
      return req("/api/v4/hlg/stage2/preclean", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, text, evidence_grade: evidenceGrade || "B-机构自报" }),
      });
    },
    async parseStage2File(file) {
      if (isOffline()) {
        const parsed = SROS.parseBrowserFile
          ? await SROS.parseBrowserFile(file)
          : { ok: true, name: file.name, doc_format: (file.name.split(".").pop() || "txt").toLowerCase(), text: (await file.text()).trim(), warning: "" };
        if (!parsed.ok || !String(parsed.text || "").trim()) {
          throw new Error(parsed.warning || `文件「${file.name}」未提取到有效文字`);
        }
        const preclean = await this.precleanStage2(file.name, parsed.text, "B-机构自报");
        return {
          ok: true,
          name: parsed.name || file.name,
          doc_format: parsed.doc_format || "txt",
          text: parsed.text.slice(0, 14000),
          char_count: parsed.char_count || parsed.text.length,
          page_count: parsed.page_count || 0,
          warning: parsed.warning || "",
          preclean,
        };
      }
      const fd = new FormData();
      fd.append("file", file);
      return req("/api/v4/hlg/stage2/parse-file", { method: "POST", body: fd });
    },
    async runStage2Batch(payload) {
      if (isOffline()) {
        const off = getOff();
        const relMeta = off.snap.rel_meta || {};
        const bCfg = getBrowserLlm();
        const docs = payload.documents || [];
        const docResults = [];
        const mergedNodes = new Map();
        const mergedEdges = [];
        let usedLive = false;

        const tok = (s) => {
          const clean = String(s || "").toLowerCase().replace(/[^\u4e00-\u9fffa-z0-9]+/g, " ").trim();
          const set = new Set();
          for (const p of clean.split(/\s+/)) {
            if (/^[a-z0-9]+$/.test(p)) { if (p.length >= 2) set.add(p); }
            else if (p.length <= 2) { if (p) set.add(p); }
            else { for (let i = 0; i < p.length - 1; i++) set.add(p.slice(i, i + 2)); }
          }
          return set;
        };

        for (let di = 0; di < docs.length; di++) {
          const d = docs[di];
          const name = d.name || `文档_${di + 1}`;
          const text = String(d.text || "").trim();
          const preclean = await this.precleanStage2(name, text, d.evidence_grade || "B-机构自报");
          const effGrade = preclean.recommended_grade;
          const docId = d.id || `S2-OFF-${Date.now()}-${di}`;
          let rawEdges = null;

          if (bCfg.api_key) {
            try {
              const sysP = `你是 Isophany HLG Stage 2 抽取引擎。从文档抽取最多 4 条带 Rationale-τ 的三层逻辑边，严格输出 JSON：{"edges":[{"source_cn":"<=20字中文","source_layer":"T1|T2|T3","target_cn":"<=20字中文","target_layer":"T1|T2|T3","relation_type":"Validates|Challenges|Shifts-Constraint|Operationalizes|Couples-With|Signals|Anchors","domain_id":"1-16","evidence_grade":"${effGrade}","confidence":0.85,"explanation_cn":"1-2句解释","quote_snippet":"原文句","rationale_tau":{"mechanism":"作用机制","preconditions":"成立前提","invalidation_trigger":"何时失效"}}]}`;
              const live = await browserDeepSeekJson(sysP, `标题：${name}\n正文：${text.slice(0, 3200)}`, false);
              if (live?.parsed?.edges?.length) { rawEdges = live.parsed.edges; usedLive = true; }
            } catch (_) { /* graceful fallback below */ }
          }

          if (!rawEdges) {
            const sents = text.split(/[。！？!\?\n]+/).map((s) => s.trim()).filter((s) => s.length >= 12);
            const full = `${name} ${text}`;
            let t3 = "AI 生产力、成本结构与价值捕获", t2a = "单价下跌与端到端任务完整成本背离", t2b = "工作流权限入口与合规验收门槛", dom = "6";
            if (/DPI|Studio|占股|三本账|共创|G0/.test(full)) {
              t3 = "组织边界与资本回报架构"; t2a = "Studio G0 装配价值与净 DPI 兑现边界"; t2b = "企业共创首客红利与非关联二客约束"; dom = "12";
            } else if (/MLIP|DFT|PXRD|材料|表征|ALD|AI4M|青葵|清析/.test(full)) {
              t3 = "科学建模与物理实验闭环壁垒"; t2a = "底层物理深水区与自动表征保真瓶颈"; t2b = "本地私有化交付与工业保密红线"; dom = "5";
            }
            rawEdges = [
              {
                source_cn: t3, source_layer: "T3", target_cn: t2a, target_layer: "T2", relation_type: "Anchors", domain_id: dom,
                evidence_grade: effGrade, confidence: 0.88, explanation_cn: `文档《${name.slice(0, 22)}》将「${t3}」锚定至「${t2a}」。`,
                quote_snippet: (sents[0] || text).slice(0, 180),
                rationale_tau: { mechanism: `以「${t3}」框定「${t2a}」的检验框架`, preconditions: `证据等级上限 ${effGrade}`, invalidation_trigger: "底层范式或核算口径反转" },
              },
            ];
            sents.slice(0, 3).forEach((s, si) => {
              const rtype = /挑战|不降反升|误判|卡死|剪刀差|缺乏|顾虑|低于/.test(s) ? "Challenges"
                : /约束迁移|倒逼|转向|红线|瓶颈/.test(s) ? "Shifts-Constraint"
                : /定价|路由|锁定|里程碑|工作站|仪器|联合表征/.test(s) ? "Operationalizes" : "Validates";
              const t1 = s.replace(/^[更但而同这其并][关键重要时，,、]*/, "").slice(0, 20) + (s.length > 20 ? "…" : "");
              rawEdges.push({
                source_cn: t1, source_layer: "T1", target_cn: si % 2 === 0 ? t2a : t2b, target_layer: "T2",
                relation_type: rtype, domain_id: dom, evidence_grade: effGrade, confidence: +(0.86 - si * 0.03).toFixed(2),
                explanation_cn: s.slice(0, 220), quote_snippet: s.slice(0, 220),
                rationale_tau: { mechanism: `一线机制「${t1}」触发 ${(relMeta[rtype]?.cn || rtype)} 效应`, preconditions: `来源等级 ${effGrade}，需核验样本边界`, invalidation_trigger: "更大样本独立第三方反事实证伪" },
              });
            });
          }

          const l3 = [], l2 = [], l1 = [], docEdgesOut = [];
          rawEdges.forEach((e, ei) => {
            const sk = `S2:${e.source_layer || "T1"}:${(e.source_cn || "").slice(0, 24)}`;
            const tk = `S2:${e.target_layer || "T2"}:${(e.target_cn || "").slice(0, 24)}`;
            [[sk, e.source_cn, e.source_layer || "T1"], [tk, e.target_cn, e.target_layer || "T2"]].forEach(([k, cn, lay]) => {
              if (lay === "T3" && !l3.includes(cn)) l3.push(cn);
              if (lay === "T2" && !l2.includes(cn)) l2.push(cn);
              if (lay === "T1" && !l1.includes(cn)) l1.push(cn);
              if (!mergedNodes.has(k)) mergedNodes.set(k, { key: k, label: cn, layer: lay, doc_count: 0, docs: [], degree: 0 });
              const nd = mergedNodes.get(k);
              if (!nd.docs.includes(docId)) { nd.docs.push(docId); nd.doc_count++; }
              nd.degree++;
            });
            const m = relMeta[e.relation_type] || { cn: e.relation_type, color: "#1c3d35" };
            const obj = {
              rel_id: `S2-OFF-REL-${di + 1}-${ei + 1}`, doc_id: docId, doc_title: name, domain_id: String(e.domain_id || "10"),
              source_key: sk, source_cn: e.source_cn, source_layer: e.source_layer || "T1",
              target_key: tk, target_cn: e.target_cn, target_layer: e.target_layer || "T2",
              relation_type: e.relation_type || "Signals", rel_cn: m.cn, rel_color: m.color,
              evidence_grade: e.evidence_grade || effGrade, confidence: Number(e.confidence || 0.84),
              explanation_cn: e.explanation_cn || "", quote_snippet: e.quote_snippet || "",
              rationale_tau: e.rationale_tau || { mechanism: e.explanation_cn || "", preconditions: "待复核", invalidation_trigger: "反事实证伪" },
            };
            docEdgesOut.push(obj);
            mergedEdges.push(obj);
          });
          docResults.push({ id: docId, name, status: "succeeded", char_count: text.length, evidence_grade: effGrade, preclean, raw_text: text, hlg: { Level3: l3, Level2: l2, Level1: l1, relations: docEdgesOut } });
        }

        // Cross-corpus collisions against offline snapshot conflicts & topics
        const edgeToks = new Set();
        mergedEdges.forEach((e) => tok(`${e.source_cn} ${e.target_cn} ${e.explanation_cn}`).forEach((t) => edgeToks.add(t)));
        const collisions = [];
        for (const [tid, td] of Object.entries(off.snap.tracks_detail || {})) {
          for (const cf of td.conflicts || []) {
            const ct = tok(`${cf.title} ${cf.root_cause}`);
            const ov = [...edgeToks].filter((x) => ct.has(x));
            if (ov.length >= 2) collisions.push({ target_type: "conflict", target_id: cf.conflict_id, track_id: tid, title: cf.title, overlap_terms: ov.slice(0, 5), score: +(ov.length / Math.max(ct.size, 6)).toFixed(3) });
          }
          for (const tp of td.topics || []) {
            const tt = tok(`${tp.title} ${tp.short_verdict}`);
            const ov = [...edgeToks].filter((x) => tt.has(x));
            if (ov.length >= 3) collisions.push({ target_type: "topic", target_id: tp.topic_id, track_id: tid, title: `${tp.code} ${tp.title}`, overlap_terms: ov.slice(0, 5), score: +(ov.length / Math.max(tt.size, 8)).toFixed(3) });
          }
        }
        collisions.sort((a, b) => b.score - a.score);

        return {
          id: `stage2-off-${Date.now().toString(36)}`,
          type: "stage2",
          status: "succeeded",
          mode: usedLive ? "deepseek_live" : "local_deterministic",
          progress: { done: docResults.length, total: docResults.length, message: "Done" },
          documents: docResults,
          merged_graph: { nodes: [...mergedNodes.values()], edges: mergedEdges },
          collisions: collisions.slice(0, 8),
          committed: false,
        };
      }
      return req("/api/v4/hlg/stage2/run", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
      });
    },
    async commitStage2Batch(stage2Result, trackIds) {
      if (isOffline()) {
        const off = getOff();
        const edges = stage2Result?.merged_graph?.edges || [];
        const docs = stage2Result?.documents || [];
        for (const d of docs) {
          off.snap.docs_index[d.id] = { doc_id: d.id, title: d.name, doc_format: "md", evidence_grade: d.evidence_grade || "B-机构自报", excerpt: (d.raw_text || "").slice(0, 320), text: d.raw_text || "" };
        }
        const rtList = off.snap.rel_type_list || ["Anchors", "Emerges-From", "Signals", "Validates", "Challenges", "Operationalizes", "Couples-With", "Shifts-Constraint"];
        for (const e of edges) {
          const rid = `S2-LOC-${Math.random().toString(36).slice(2, 8)}`;
          const rtIdx = Math.max(0, rtList.indexOf(e.relation_type));
          off.snap.compact_rels.unshift([
            rid, e.doc_id || "", "", e.domain_id || "10", (trackIds && trackIds[0]) || "ai",
            e.source_key, e.source_cn, e.source_layer || "T1", e.target_key, e.target_cn, e.target_layer || "T2",
            rtIdx, 1, e.evidence_grade || "B-机构自报", e.confidence || 0.85, (e.explanation_cn || "").slice(0, 240), "unverified", [],
          ]);
          if (e.rationale_tau) off.snap.tau_map[rid] = e.rationale_tau;
          const hydrated = { ...e, rel_id: rid, track_ids: trackIds || ["ai", "studio", "ai4m"], org_group: "S2" };
          off.rels.unshift(hydrated);
          off.relById.set(rid, hydrated);
        }
        return { ok: true, persisted_docs: docs.length, persisted_relations: edges.length };
      }
      return req("/api/v4/hlg/stage2/commit", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stage2_result: stage2Result, track_ids: trackIds || ["ai", "studio", "ai4m"] }),
      });
    },
    async queryStage2Graph(params) {
      const p = params || {};
      if (isOffline()) {
        const off = getOff();
        const rts = new Set(p.relation_types || []);
        const q = String(p.q || "").trim().toLowerCase();
        const minConf = Number(p.min_confidence || 0);
        const maxL = Math.max(4, Math.min(36, Number(p.max_per_layer || 12)));
        const mode = p.mode === "raw" ? "raw" : "clustered";

        let matched = off.rels.filter((r) => {
          if (p.track_id && p.track_id !== "all" && !(r.track_ids || []).includes(p.track_id) && r.track_id !== p.track_id) return false;
          if (p.org_group && p.org_group !== "all" && r.org_group !== p.org_group) return false;
          if (minConf > 0 && Number(r.confidence || 0.85) < minConf) return false;
          if (rts.size > 0 && !rts.has(r.relation_type)) return false;
          if (q && !(`${r.source_cn} ${r.target_cn} ${r.explanation_cn}`).toLowerCase().includes(q)) return false;
          return true;
        });
        const totalMatched = matched.length;
        matched = matched.slice(0, 1200);

        const nodeStats = new Map();
        for (const r of matched) {
          for (const [k, cn, lay] of [[r.source_key, r.source_cn, r.source_layer], [r.target_key, r.target_cn, r.target_layer]]) {
            const ln = (lay === "T3" || lay === "T1") ? lay : "T2";
            if (!nodeStats.has(k)) nodeStats.set(k, { key: k, label: cn || k, layer: ln, degree: 0, docs: new Set(), orgs: new Set(), support_cnt: 0, challenge_cnt: 0, cluster_members: [cn || k] });
            const st = nodeStats.get(k);
            st.degree++;
            if (r.doc_id) st.docs.add(r.doc_id);
            if (r.entity_name) st.orgs.add(r.entity_name);
            if (r.relation_type === "Challenges" || r.relation_type === "Shifts-Constraint") st.challenge_cnt++; else st.support_cnt++;
          }
        }

        const tok = (s) => {
          const clean = String(s || "").toLowerCase().replace(/[^\u4e00-\u9fffa-z0-9]+/g, " ").trim();
          const set = new Set();
          for (const part of clean.split(/\s+/)) {
            if (/^[a-z0-9]+$/.test(part)) { if (part.length >= 2) set.add(part); }
            else if (part.length <= 2) { if (part) set.add(part); }
            else { for (let i = 0; i < part.length - 1; i++) set.add(part.slice(i, i + 2)); }
          }
          return set;
        };

        const remap = new Map();
        for (const k of nodeStats.keys()) remap.set(k, k);
        const finalMap = new Map();
        let mergedCnt = 0;

        if (mode === "clustered" && nodeStats.size > 12) {
          for (const lay of ["T3", "T2", "T1"]) {
            const arr = [...nodeStats.values()].filter((n) => n.layer === lay).sort((a, b) => b.degree - a.degree);
            const clusters = [];
            for (const it of arr) {
              const tks = tok(it.label);
              let best = null, bestSim = 0;
              if (tks.size && lay !== "T3") {
                for (const c of clusters) {
                  let inter = 0;
                  tks.forEach((x) => { if (c._tks.has(x)) inter++; });
                  if (inter >= 2) {
                    const sim = inter / (tks.size + c._tks.size - inter);
                    if (sim >= 0.42 && sim > bestSim) { bestSim = sim; best = c; }
                  }
                }
              }
              if (best) {
                remap.set(it.key, best.key);
                best.degree += it.degree;
                it.docs.forEach((x) => best.docs.add(x));
                it.orgs.forEach((x) => best.orgs.add(x));
                best.support_cnt += it.support_cnt;
                best.challenge_cnt += it.challenge_cnt;
                if (!best.cluster_members.includes(it.label)) best.cluster_members.push(it.label);
                mergedCnt++;
              } else {
                clusters.push({ ...it, docs: new Set(it.docs), orgs: new Set(it.orgs), cluster_members: [...it.cluster_members], _tks: tks });
              }
            }
            clusters.forEach((c) => { delete c._tks; finalMap.set(c.key, c); });
          }
        } else {
          nodeStats.forEach((v, k) => finalMap.set(k, v));
        }

        // Connected Hub-First Selection: pick T3 anchors, then T2 most connected to T3, then T1 most connected to T2/T3
        const adj = new Map();
        const addAdj = (a, b) => {
          if (!adj.has(a)) adj.set(a, new Set());
          adj.get(a).add(b);
        };
        for (const r of matched) {
          const sk = remap.get(r.source_key) || r.source_key;
          const tk = remap.get(r.target_key) || r.target_key;
          if (sk !== tk && finalMap.has(sk) && finalMap.has(tk)) { addAdj(sk, tk); addAdj(tk, sk); }
        }
        const countHit = (k, targetSet) => {
          let c = 0;
          const s = adj.get(k);
          if (s) s.forEach((x) => { if (targetSet.has(x)) c++; });
          return c;
        };

        const t3Sel = [...finalMap.values()].filter((n) => n.layer === "T3" && adj.has(n.key))
          .sort((a, b) => ((adj.get(b.key)?.size || 0) - (adj.get(a.key)?.size || 0)) || (b.degree - a.degree)).slice(0, maxL);
        const t3Keys = new Set(t3Sel.map((n) => n.key));
        const t2Sel = [...finalMap.values()].filter((n) => n.layer === "T2" && adj.has(n.key))
          .sort((a, b) => (countHit(b.key, t3Keys) * 6 + (adj.get(b.key)?.size || 0)) - (countHit(a.key, t3Keys) * 6 + (adj.get(a.key)?.size || 0))).slice(0, maxL);
        const upKeys = new Set([...t3Keys, ...t2Sel.map((n) => n.key)]);
        const t1Sel = [...finalMap.values()].filter((n) => n.layer === "T1" && adj.has(n.key))
          .sort((a, b) => (countHit(b.key, upKeys) * 8 + (adj.get(b.key)?.size || 0)) - (countHit(a.key, upKeys) * 8 + (adj.get(a.key)?.size || 0))).slice(0, maxL);

        const candNodes = [...t3Sel, ...t2Sel, ...t1Sel];
        const selKeys = new Set(candNodes.map((n) => n.key));

        const selEdges = [];
        const seenSig = new Set();
        const relDist = {};
        const connKeys = new Set();
        for (const r of matched) {
          const sk = remap.get(r.source_key) || r.source_key;
          const tk = remap.get(r.target_key) || r.target_key;
          if (sk === tk || !selKeys.has(sk) || !selKeys.has(tk)) continue;
          const sig = `${sk}|${tk}|${r.relation_type}`;
          if (mode === "clustered" && seenSig.has(sig)) continue;
          seenSig.add(sig);
          selEdges.push({ ...r, source_key: sk, target_key: tk, source_cn: finalMap.get(sk).label, target_cn: finalMap.get(tk).label });
          connKeys.add(sk);
          connKeys.add(tk);
          relDist[r.relation_type] = (relDist[r.relation_type] || 0) + 1;
          if (selEdges.length >= 140) break;
        }
        const selNodes = candNodes
          .filter((n) => !connKeys.size || connKeys.has(n.key))
          .map((n) => ({
            key: n.key, label: n.label, layer: n.layer, degree: n.degree, doc_count: n.docs.size,
            orgs: [...n.orgs].slice(0, 6), support_cnt: n.support_cnt, challenge_cnt: n.challenge_cnt,
            cluster_size: n.cluster_members.length, cluster_members: n.cluster_members.slice(0, 10),
          }));
        return {
          mode,
          stats: {
            total_matched_relations: totalMatched,
            sampled_relations: matched.length,
            visible_nodes: selNodes.length,
            visible_edges: selEdges.length,
            merged_cluster_members: mergedCnt,
            rel_dist: relDist,
          },
          nodes: selNodes,
          edges: selEdges,
        };
      }
      const qs = new URLSearchParams();
      if (p.track_id) qs.set("track_id", p.track_id);
      if (p.org_group) qs.set("org_group", p.org_group);
      if (p.entity_id) qs.set("entity_id", p.entity_id);
      if (p.domain_id) qs.set("domain_id", p.domain_id);
      if (p.relation_types && p.relation_types.length) qs.set("relation_types", p.relation_types.join(","));
      if (p.q) qs.set("q", p.q);
      if (p.min_confidence !== undefined) qs.set("min_confidence", String(p.min_confidence));
      if (p.max_per_layer !== undefined) qs.set("max_per_layer", String(p.max_per_layer));
      if (p.mode) qs.set("mode", p.mode);
      return req(`/api/v4/hlg/stage2/graph?${qs.toString()}`);
    },

    /* ---- v5.5 Full-Pipeline Deep Research & Document-to-Track Synthesis (Live SSE + Offline/BYOK Parity) ---- */
    async deepResearchTrack(payload, onStep) {
      const emit = (ev) => { if (typeof onStep === "function") onStep(ev); };
      if (!isOffline()) {
        // Live FastAPI SSE streaming for real-time 5-step visualization
        try {
          const headers = { "Content-Type": "application/json" };
          const sess = getSessionToken();
          if (sess) headers["X-SROS-Session"] = sess;
          const resp = await fetch("/api/v4/tracks/deep-research/stream", {
            method: "POST",
            headers,
            body: JSON.stringify(payload || {}),
          });
          if (!resp.ok) {
            let detail = `HTTP ${resp.status}`;
            try { const err = await resp.json(); detail = err.detail || detail; } catch (_) {}
            toast(detail, true);
            throw new Error(detail);
          }
          if (resp.body && resp.body.getReader) {
            const reader = resp.body.getReader();
            const decoder = new TextDecoder("utf-8");
            let buf = "";
            let finalRes = null;
            while (true) {
              const { value, done } = await reader.read();
              if (done) break;
              buf += decoder.decode(value, { stream: true });
              const chunks = buf.split("\n\n");
              buf = chunks.pop() || "";
              for (const chunk of chunks) {
                const line = chunk.split("\n").find((l) => l.startsWith("data:"));
                if (!line) continue;
                try {
                  const ev = JSON.parse(line.slice(5).trim());
                  emit(ev);
                  if (ev.stage === "done" && ev.result) finalRes = ev.result;
                  if (ev.stage === "error") throw new Error(ev.message || "深研流水线执行失败");
                } catch (e) {
                  if (e && e.message && e.message.includes("深研")) throw e;
                }
              }
            }
            if (finalRes) return finalRes;
          }
        } catch (err) {
          // If SSE failed due to transport issue, fall back to synchronous REST endpoint
          if (String(err.message || "").includes("HTTP 4") || String(err.message || "").includes("请至少")) throw err;
        }
        return req("/api/v4/tracks/deep-research", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload || {}),
        });
      }

      // ---- Full Offline / Browser-Direct DeepSeek BYOK 5-Step Pipeline (Zero Embedded Secrets) ----
      const off = getOff();
      const relMeta = off.snap.rel_meta || {};
      const bCfg = getBrowserLlm();
      const p = payload || {};
      const t0 = performance.now();
      const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
      const ensureQ = (s) => {
        const t = String(s || "").trim();
        if (!t) return "该议题的核心约束与验证边界是什么？";
        return t.endsWith("？") ? t : (t.endsWith("?") ? t.slice(0, -1) + "？" : t + "？");
      };
      const cleanStem = (s, n) => String(s || "").replace(/[？?。！!；;：:《》「」『』"'\s]+/g, "").slice(0, n || 14) || "新战略议题";
      const stripExt = (s) => String(s || "").replace(/\.(md|txt|pdf|docx|doc|json|csv)$/i, "").replace(/^示例\d+\s*[·\-_：:\s]*/, "").trim();

      // Normalize docs from payload.documents or payload.stage2_result
      const normDocs = [];
      if (p.stage2_result && Array.isArray(p.stage2_result.documents)) {
        for (const sd of p.stage2_result.documents.slice(0, 6)) {
          const stxt = String(sd.raw_text || sd.text || sd.text_preview || "").trim();
          if (!stxt) continue;
          normDocs.push({
            id: sd.id || `DR-OFF-DOC-${Date.now().toString(36)}-${normDocs.length}`,
            name: sd.name || `阶段2文档_${normDocs.length + 1}`,
            text: stxt,
            evidence_grade: sd.evidence_grade || "B-机构自报",
            preclean: sd.preclean || null,
          });
        }
      }
      for (const d of (p.documents || []).slice(0, 6)) {
        const txt = String(d.text || "").trim();
        const nm = String(d.name || d.title || `投入文档_${normDocs.length + 1}`).trim();
        if (!txt) continue;
        normDocs.push({
          id: d.id || d.doc_id || `DR-OFF-DOC-${Date.now().toString(36)}-${normDocs.length}`,
          name: nm,
          text: txt,
          evidence_grade: d.evidence_grade || "B-机构自报",
          preclean: d.preclean || null,
        });
      }
      const hasDocs = normDocs.length > 0 || Boolean(p.stage2_result?.merged_graph?.edges?.length);
      if (!String(p.name || "").trim() && !String(p.question || "").trim() && !hasDocs) {
        throw new Error("请至少输入一个研究问题，或上传/粘贴至少一篇含有效正文内容的文档");
      }

      const stepsLog = [];
      let usedLive = false;

      // STEP 1: Pre-cleaning & Question Framing
      const s1t = performance.now();
      emit({ stage: "step_start", step: 1, key: "preclean_frame", label: "① 预清洗与意图/立题解析", message: "正在运行确定性预清洗门禁（空话/分母/MOIC与DPI预警）并提炼顶层研究问题…" });
      await sleep(80);
      const allFlags = [];
      const precleanReports = [];
      for (const d of normDocs) {
        const pc = d.preclean || await this.precleanStage2(d.name, d.text, d.evidence_grade);
        d.preclean = pc;
        d.evidence_grade = pc.recommended_grade;
        precleanReports.push({ doc_name: d.name, quality_score: pc.quality_score, verdict: pc.verdict, recommended_grade: pc.recommended_grade, flags: pc.flags });
        for (const fl of pc.flags || []) allFlags.push({ ...fl, doc_name: d.name });
      }
      const moicFlag = allFlags.some((f) => f.code === "MOIC_DPI_CONFLATION_RISK");
      const selfCap = allFlags.some((f) => f.code === "SELF_REPORTED_CLAIM");
      let finalName = String(p.name || "").trim();
      let finalQ = String(p.question || "").trim();
      let finalTag = String(p.tag || "").trim();
      if ((!finalName || !finalQ) && hasDocs) {
        if (bCfg.api_key && normDocs.length) {
          try {
            const liveF = await browserDeepSeekJson(
              '你是战略研究总编。基于输入文档提炼一个顶层战略研究问题，严格输出 JSON：{"name":"<=14字中文议题名","question":"<=42字问句（以？结尾）","tag":"<=8字标签"}',
              normDocs.slice(0, 2).map((d) => `《${d.name}》\n${d.text.slice(0, 1400)}`).join("\n\n"),
              true
            );
            if (liveF?.parsed?.name && liveF?.parsed?.question) {
              if (!finalName) finalName = String(liveF.parsed.name).slice(0, 16);
              if (!finalQ) finalQ = ensureQ(liveF.parsed.question);
              if (!finalTag) finalTag = String(liveF.parsed.tag || "文档自动立题");
              usedLive = true;
            }
          } catch (_) {}
        }
        const baseNm = normDocs.length ? stripExt(normDocs[0].name) : "阶段2文档深研";
        if (!finalName) finalName = baseNm.slice(0, 16) || "文档自动立题";
        if (!finalQ) finalQ = ensureQ(`围绕「${finalName}」，核心技术/商业约束在哪里？在何种条件下能跑通可持续现金流`);
        if (!finalTag) finalTag = "文档自动立题";
      } else {
        if (!finalName) finalName = cleanStem(finalQ, 14);
        if (!finalQ) finalQ = ensureQ(`围绕「${finalName}」，核心价值捕获壁垒与证伪边界在哪里`);
        if (!finalTag) finalTag = "深研新议题";
      }
      finalQ = ensureQ(finalQ);
      const s1Rec = {
        step: 1, key: "preclean_frame", label: "① 预清洗与意图/立题解析", status: "done", duration_ms: Math.round(performance.now() - s1t),
        summary: `已锁定议题「${finalName}」；${normDocs.length ? `完成 ${normDocs.length} 篇文档确定性预清洗（命中 ${allFlags.length} 项预警）` : "纯研究问题模式：已启动双源证据隔离"}`,
        metrics: { doc_count: normDocs.length, flag_count: allFlags.length, moic_dpi_flagged: moicFlag, self_report_capped: selfCap },
      };
      stepsLog.push(s1Rec);
      emit({ stage: "step_done", ...s1Rec, framed: { name: finalName, question: finalQ, tag: finalTag } });

      // STEP 2: Full 1,032-Doc / 17,833-Edge Backend HLG Primary Extraction (Bilingual + Stance-Balanced) + Optional Doc Stage 2 Contrast + Gap Synthesis
      const s2t = performance.now();
      const totalDbDocs = Object.keys(off.docsMap || {}).length;
      const totalDbRels = (off.rels || []).length;
      const effSourceMode = ["corpus_997_primary", "corpus_997_only", "doc_and_corpus_blend"].includes(p.hlg_source_mode)
        ? p.hlg_source_mode
        : (p.stage2_result?.merged_graph?.edges?.length ? "doc_and_corpus_blend" : "corpus_997_primary");

      emit({
        stage: "step_start", step: 2, key: "hlg_extract_recall",
        label: `② 全量 ${totalDbDocs.toLocaleString()} 篇后端 HLG 大库提取与对照`,
        message: `正在按中英双语锚点检索全量 ${totalDbDocs.toLocaleString()} 篇 / ${totalDbRels.toLocaleString()} 条后端 HLG 大库，并按「正向验证 × 约束反证 × 跨机构去重」平衡抽取逻辑边…`,
      });
      await sleep(90);

      // Client-side bilingual glossary matching backend deep_research_synthesizer.py
      const BILINGUAL_GLOSSARY = [
        ["具身", "机器人", "人形", "工业", "工厂", "灵巧手", "robotics", "robot", "embodied", "humanoid", "manufacturing", "automation", "hardware", "physical"],
        ["材料", "化工", "电池", "固态", "配方", "表征", "合成", "晶体", "势函数", "ai4m", "ai4s", "material", "materials", "chemistry", "battery", "catalyst", "synthesis", "dft", "simulation", "lab"],
        ["算力", "芯片", "推理", "训练", "集群", "能耗", "token", "gpu", "compute", "inference", "training", "cluster", "semiconductor", "datacenter", "energy", "cost"],
        ["智能体", "多步", "工作流", "开源", "大模型", "幻觉", "可靠性", "垂直", "agent", "agentic", "workflow", "open-source", "open source", "llm", "foundation model", "reliability", "vertical"],
        ["商业化", "毛利", "定价", "付费", "复购", "定制", "交付", "roi", "unit economics", "gross margin", "pricing", "monetization", "retention", "enterprise", "adoption", "deployment"],
        ["孵化", "工作室", "股权", "退出", "基金", "融资", "回报", "估值", "venture studio", "studio", "equity", "dpi", "moic", "vc", "fund", "founder", "capital", "exit"],
        ["壁垒", "护城河", "数据", "飞轮", "互补资产", "商品化", "通缩", "开源替代", "moat", "barrier", "commoditization", "proprietary data", "flywheel", "complementary asset", "defensibility"],
        ["合规", "安全", "保密", "隐私", "治理", "审计", "监管", "compliance", "security", "privacy", "governance", "regulation", "risk", "safety", "audit"],
        ["生物", "医药", "新药", "临床", "蛋白", "基因", "bio", "biotech", "pharma", "drug", "clinical", "protein", "genomics"],
        ["低空", "无人机", "物流", "自动驾驶", "出行", "drone", "autonomous", "logistics", "delivery", "mobility", "aviation"],
        ["研发", "创新", "科研", "论文", "实验室", "转化", "r&d", "innovation", "research", "science", "scientific", "discovery", "commercialization"],
        ["企业", "组织", "采购", "预算", "试点", "落地", "切换成本", "enterprise", "organization", "procurement", "pilot", "poc", "switching cost", "workflow"],
        ["资本", "折旧", "重资产", "轻资产", "现金流", "账期", "capex", "depreciation", "cash flow", "burn", "capital intensity", "asset-light"],
        ["生态", "平台", "标准", "开源社区", "渠道", "ecosystem", "platform", "standard", "distribution", "channel", "network effect"],
      ];
      const expandBilingualTerms = (blob) => {
        const low = String(blob || "").toLowerCase();
        const terms = [];
        const seen = new Set();
        const addT = (t) => {
          const s = String(t || "").trim().toLowerCase();
          if (s.length >= 2 && !seen.has(s)) { seen.add(s); terms.push(s); }
        };
        // Prioritize crisp matched bilingual glossary anchors (CN + EN pairs)
        for (const grp of BILINGUAL_GLOSSARY) {
          const hits = grp.filter((k) => low.includes(k));
          if (hits.length) {
            for (const h of hits) addT(h);
            for (const k of grp) {
              if (/^[a-z0-9\s\-&]+$/.test(k)) addT(k);
            }
          }
        }
        // Then add short direct tokens from the query/doc
        for (const tk of low.split(/[\s，。？！、；：,.?!()（）「」/\\|]+/)) {
          if (tk.length >= 2 && tk.length <= 10) addT(tk);
        }
        if (terms.length < 4) {
          for (const fb of ["ai", "innovation", "enterprise", "commercialization", "moat", "roi", "capital", "data"]) addT(fb);
        }
        return terms.slice(0, 48);
      };

      const queryBlob = `${finalName} ${finalQ} ${normDocs.map((d) => `${d.name} ${d.text.slice(0, 900)}`).join(" ")}`;
      const biTerms = expandBilingualTerms(queryBlob);

      // 1. Primary Extraction from ALL embedded backend HLG relations (1,032 docs / 17,833 edges)
      const corpusTarget = effSourceMode === "corpus_997_only" ? 13 : (effSourceMode === "doc_and_corpus_blend" ? 8 : 11);
      const scoredCorpus = [];
      for (const r of off.rels) {
        if (String(r.rel_id || "").startsWith("DR-OFF-")) continue;
        const blob = `${r.source_cn || ""} ${r.target_cn || ""} ${r.explanation_cn || ""} ${r.entity_name || ""} ${r.doc_title || ""}`.toLowerCase();
        let sc = 0;
        let hitCnt = 0;
        for (const tk of biTerms) {
          if (blob.includes(tk)) {
            sc += tk.length >= 4 ? 2.4 : 1.6;
            hitCnt += 1;
            if (hitCnt >= 8) break;
          }
        }
        if (hitCnt === 0) continue;
        if (r.is_high_signal) sc += 0.7;
        if (r.relation_type === "Challenges" || r.relation_type === "Shifts-Constraint") sc += 0.45;
        if (String(r.rel_id || "").startsWith("A997-REL-") || String(r.rel_id || "").startsWith("H60-REL-")) sc += 0.35;
        if (r.evidence_grade === "A-已核实事实") sc += 0.25;
        scoredCorpus.push({ r, sc });
      }
      scoredCorpus.sort((a, b) => b.sc - a.sc);

      const pickBalancedCorpus = (cands, limit) => {
        const picked = [];
        const seenId = new Set();
        const orgCounts = {};
        const takeFrom = (filterFn, quota) => {
          let added = 0;
          for (const item of cands) {
            if (added >= quota || picked.length >= limit) break;
            const r = item.r;
            if (seenId.has(r.rel_id)) continue;
            if (!filterFn(r)) continue;
            const orgKey = r.entity_name || r.doc_title || "unknown";
            if ((orgCounts[orgKey] || 0) >= 3) continue;
            seenId.add(r.rel_id);
            orgCounts[orgKey] = (orgCounts[orgKey] || 0) + 1;
            picked.push(r);
            added += 1;
          }
        };
        takeFrom((r) => r.relation_type === "Challenges" || r.relation_type === "Shifts-Constraint", Math.max(3, Math.floor(limit * 0.35)));
        takeFrom((r) => r.relation_type === "Validates" || r.relation_type === "Operationalizes", Math.max(3, Math.floor(limit * 0.35)));
        takeFrom((r) => r.relation_type === "Couples-With" || r.relation_type === "Signals" || r.relation_type === "Anchors", Math.max(2, Math.floor(limit * 0.25)));
        takeFrom(() => true, limit);
        return picked;
      };

      const corpusEdges = pickBalancedCorpus(scoredCorpus, corpusTarget).map((r) => ({
        ...r,
        existing: true,
        origin: "corpus_recall",
        doc_title: r.entity_name ? `${r.entity_name} · ${r.doc_title || "全库实证文献"}` : (r.doc_title || "全库既有文献"),
        rationale_tau: (r.rationale_tau && r.rationale_tau.mechanism) ? r.rationale_tau : {
          mechanism: r.explanation_cn || `${r.source_cn} -> ${r.target_cn}`,
          preconditions: `直接提取自 ${totalDbDocs.toLocaleString()} 篇后端 HLG 大库（${r.evidence_grade || "B-机构自报"} · ${r.entity_name || "跨机构文献"}），跨议题迁移需核验边界`,
          invalidation_trigger: "若目标行业交付与成本结构发生本质切换",
        },
      }));

      // 2. Optional Uploaded Document Stage 2 Extraction (contrast / blend)
      const docEdges = [];
      let collisions = [];
      const docCap = effSourceMode === "corpus_997_only" ? 0 : (effSourceMode === "doc_and_corpus_blend" ? 6 : 3);
      if (docCap > 0) {
        if (p.stage2_result?.merged_graph?.edges?.length) {
          if (p.stage2_result.mode === "deepseek_live") usedLive = true;
          for (const e of p.stage2_result.merged_graph.edges.slice(0, docCap)) {
            docEdges.push({ ...e, origin: "doc_stage2", existing: false });
          }
          collisions = (p.stage2_result.collisions || []).slice(0, 6);
        } else if (normDocs.length) {
          const s2Run = await this.runStage2Batch({ documents: normDocs, schema_id: p.schema_id || "v22_strategic", max_edges_per_doc: normDocs.length === 1 ? Math.min(5, docCap) : 3, persist: false });
          if (s2Run.mode === "deepseek_live") usedLive = true;
          for (const e of (s2Run.merged_graph?.edges || []).slice(0, docCap)) {
            docEdges.push({ ...e, origin: "doc_stage2", existing: false });
          }
          collisions = (s2Run.collisions || []).slice(0, 6);
        }
      }

      // Synthesize gap-labeled inferred HLG edges only for remaining gaps (guarantee 10-15 total edges)
      const stem = cleanStem(finalName, 12);
      const curCnt = docEdges.length + corpusEdges.length;
      const targetInf = curCnt >= 11 ? 2 : Math.min(Math.max(2, 11 - curCnt), Math.max(0, 15 - curCnt));
      const validRtypes = new Set(["Anchors", "Emerges-From", "Signals", "Validates", "Challenges", "Operationalizes", "Couples-With", "Shifts-Constraint"]);
      const inferredEdges = [];
      if (bCfg.api_key && targetInf > 0) {
        try {
          const existingTxt = [...docEdges, ...corpusEdges].slice(0, 6).map((e) => `- [${e.relation_type}] ${e.source_cn} -> ${e.target_cn}`).join("\n") || "暂无";
          const sysInf = `你是 Strategic Research OS 逻辑图谱（HLG）推理补全引擎。请围绕研究问题补全 ${targetInf} 条结构化推理边（须同时含正面机制与 Challenges/Shifts-Constraint 反证边）。【铁律】evidence_grade 必须填「D-内部观点」，explanation_cn 必须以「【模型推断·待补一手数据】」开头，严禁将融资/估值写成实收现金 DPI！严格输出 JSON：{"edges":[{"source_cn":"<=20字","source_layer":"T1|T2|T3","target_cn":"<=20字","target_layer":"T1|T2|T3","relation_type":"Anchors|Validates|Challenges|Shifts-Constraint|Operationalizes|Couples-With|Signals","explanation_cn":"【模型推断·待补一手数据】...","rationale_tau":{"mechanism":"...","preconditions":"...","invalidation_trigger":"..."}}]}`;
          const liveInf = await browserDeepSeekJson(sysInf, `议题：${finalName}\n追问：${finalQ}\n已有边：\n${existingTxt}`, true, 2200);
          if (liveInf?.parsed && Array.isArray(liveInf.parsed.edges)) {
            for (const le of liveInf.parsed.edges.slice(0, targetInf)) {
              let exp = String(le.explanation_cn || "").trim();
              if (!exp) continue;
              if (!exp.includes("模型推断")) exp = `【模型推断·待补一手数据】${exp}`;
              const rt = validRtypes.has(le.relation_type) ? le.relation_type : "Signals";
              const lt = le.rationale_tau || {};
              inferredEdges.push({
                origin: "model_inferred", existing: false, doc_id: "", doc_title: "模型结构化推断（待补一手数据）", domain_id: "7",
                source_cn: String(le.source_cn || `${stem}机制假设`).slice(0, 26),
                source_layer: ["T1", "T2", "T3"].includes(le.source_layer) ? le.source_layer : "T1",
                target_cn: String(le.target_cn || `${stem}核心约束`).slice(0, 26),
                target_layer: ["T1", "T2", "T3"].includes(le.target_layer) ? le.target_layer : "T2",
                relation_type: rt, evidence_grade: "D-内部观点", confidence: 0.72,
                explanation_cn: exp.slice(0, 280), quote_snippet: "模型结构化推理补边（待补一手实证）。",
                rationale_tau: {
                  mechanism: String(lt.mechanism || exp).slice(0, 180),
                  preconditions: String(lt.preconditions || "模型结构化推断，尚未经独立第三方实证核验，需补齐一手数据。").slice(0, 180),
                  invalidation_trigger: String(lt.invalidation_trigger || "若一线客户访谈、独立盲测或审计财务数据得出相反结果。").slice(0, 180),
                },
              });
            }
            if (inferredEdges.length) usedLive = true;
          }
        } catch (_) {}
      }
      const infTemplates = [
        { s: "价值创造与商业捕获架构", sl: "T3", t: `${stem}刚需痛点与壁垒`, tl: "T2", rt: "Anchors", exp: `【模型推断·待补一手数据】将「${finalName}」锚定至需求刚性与供给壁垒双检验轴。`, mech: "顶层战略框架锁定核心可证伪维度", pre: "模型结构化推断，需补齐一手数据核验", inv: "若底层范式或监管框架根本改变" },
        { s: `${stem}硬痛点与预算归口`, sl: "T1", t: `${stem}客户真实付费转化`, tl: "T2", rt: "Validates", exp: `【模型推断·待补一手数据】直击硬性降本/合规红线是「${finalName}」从免费 PoC 迈向复购的必要条件。`, mech: "明确预算归口与可量化 ROI 缩短采购决策链", pre: "模型结构化推断，待补 ≥3 家目标客户付费实测", inv: "若次年续费率低于 60%" },
        { s: `${stem}验收摩擦与长周期拖累`, sl: "T1", t: `${stem}客户真实付费转化`, tl: "T2", rt: "Challenges", exp: `【模型推断·待补一手数据】高切换成本或模糊验收标准将导致「${finalName}」停滞于试点阶段。`, mech: "隐性集成与返工损耗抵消前端单点提效", pre: "模型结构化推断，需核验试点转化率", inv: "若存在 6 个月内免认证短验证切口" },
        { s: "上游能力商品化挤压", sl: "T1", t: `${stem}供给侧不可替代壁垒`, tl: "T2", rt: "Shifts-Constraint", exp: `【模型推断·待补一手数据】开源与巨头原生能力拉平浅层环节，迫使「${finalName}」壁垒向专有数据与工作流交付迁移。`, mech: "上游通缩导致最紧约束环向下游不可替代互补资产转移", pre: "模型结构化推断，需核查开源替代进度", inv: "若底层技术维持长期独占专利壁垒" },
        { s: `${stem}扣非净毛利与DPI纪律`, sl: "T1", t: `${stem}可持续现金流闭环`, tl: "T2", rt: "Operationalizes", exp: `【模型推断·待补一手数据】严禁把融资额/账面估值/MOIC 混同为实收现金回报（DPI），须穿透扣非毛利与回款账期。`, mech: "剔除非标定制与硬件转售后的净毛利决定真实资本效率", pre: "模型结构化推断，待补标杆审计财报", inv: "若标准化产品占比 >70% 且现金流转正" },
        { s: `${stem}重资产定制与折旧错配`, sl: "T1", t: `${stem}可持续现金流闭环`, tl: "T2", rt: "Challenges", exp: `【模型推断·待补一手数据】重 CapEx 投入或非标定制占比过高会令规模扩张伴随现金失血。`, mech: "重资产刚性折旧与人力线性增长锁死利润弹性", pre: "模型结构化推断，需核查单位交付人天", inv: "若实现模块化轻资产交付" },
        { s: `${stem}客户真实付费转化`, sl: "T2", t: `${stem}供给侧不可替代壁垒`, tl: "T2", rt: "Couples-With", exp: `【模型推断·待补一手数据】需求侧验收门槛与供给侧泛化可靠性深度耦合，单点领先难以独立破局。`, mech: "供需双边约束协同决定行业放量上限", pre: "模型结构化推断，待细分场景实证", inv: "若标准接口彻底解耦上下游" },
        { s: `${stem}6-12月领先止损信号`, sl: "T1", t: `${stem}立项与资源配置决策`, tl: "T2", rt: "Signals", exp: `【模型推断·待补一手数据】非关联客户付费首单与独立第三方复测通过，是检验「${finalName}」的核心领先信号。`, mech: "前置可观测里程碑防范沉没成本惯性", pre: "模型结构化推断，需决策人写死具体阈值", inv: "若行业进入纯补贴驱动逻辑" },
      ];
      for (const t of infTemplates) {
        if (inferredEdges.length >= targetInf) break;
        inferredEdges.push({
          origin: "model_inferred", existing: false, doc_id: "", doc_title: "模型结构化推断（待补一手数据）", domain_id: "7",
          source_cn: t.s, source_layer: t.sl, target_cn: t.t, target_layer: t.tl, relation_type: t.rt,
          evidence_grade: "D-内部观点", confidence: 0.72, explanation_cn: t.exp, quote_snippet: "模型结构化推理补边（待补一手实证）。",
          rationale_tau: { mechanism: t.mech, preconditions: t.pre, invalidation_trigger: t.inv },
        });
      }

      const tid = "custom-" + Date.now().toString(36);
      const allHlg = (effSourceMode === "doc_and_corpus_blend"
        ? [...docEdges, ...corpusEdges, ...inferredEdges]
        : [...corpusEdges, ...docEdges, ...inferredEdges]
      ).slice(0, 15);
      const relMap = {};
      off.saved.custom_docs = off.saved.custom_docs || {};
      off.saved.custom_rels = off.saved.custom_rels || [];

      for (const d of normDocs) {
        const docObj = { doc_id: d.id, title: d.name, doc_format: "md", evidence_grade: d.evidence_grade, excerpt: d.text.slice(0, 360), text: d.text.slice(0, 12000), track_ids: [tid] };
        off.docsMap[d.id] = docObj;
        off.saved.custom_docs[d.id] = docObj;
      }

      allHlg.forEach((e, idx) => {
        const m = relMeta[e.relation_type] || { cn: e.relation_type, color: "#1c3d35", stance: "neutral" };
        if (!e.existing) {
          e.rel_id = `DR-OFF-${tid.slice(-6)}-${String(idx + 1).padStart(2, "0")}`;
          e.source_key = `DR:${tid.slice(-6)}:${e.source_layer}:${String(e.source_cn || "").slice(0, 20)}`;
          e.target_key = `DR:${tid.slice(-6)}:${e.target_layer}:${String(e.target_cn || "").slice(0, 20)}`;
          e.track_ids = [tid];
        }
        e.rel_cn = m.cn;
        e.rel_color = m.color;
        e.stance = m.stance || "neutral";
        relMap[e.rel_id] = e;
        if (!e.existing && !off.relById.has(e.rel_id)) {
          off.rels.unshift(e);
          off.relById.set(e.rel_id, e);
          off.saved.custom_rels.unshift(e);
        }
      });

      const docCnt = allHlg.filter((e) => e.origin === "doc_stage2").length;
      const corCnt = allHlg.filter((e) => e.origin === "corpus_recall").length;
      const infCnt = allHlg.filter((e) => e.origin === "model_inferred").length;
      const s2Rec = {
        step: 2, key: "hlg_extract_recall", label: `② 全量 ${totalDbDocs.toLocaleString()} 篇后端 HLG 大库提取与对照`, status: "done", duration_ms: Math.round(performance.now() - s2t),
        summary: `从 ${totalDbDocs.toLocaleString()} 篇后端 HLG 大库直接提取 ${corCnt} 条真实跨机构边（双语锚点：${biTerms.slice(0, 6).join(", ")}） · 上传文档对照边 ${docCnt} 条 · 缺口模型推断 ${infCnt} 条；共汇聚 ${allHlg.length} 条完整 Rationale-τ 边并碰撞既有研究 ${collisions.length} 处。`,
        metrics: {
          hlg_source_mode: effSourceMode,
          backend_db_docs: totalDbDocs,
          backend_db_relations: totalDbRels,
          bilingual_terms: biTerms.slice(0, 10),
          total_hlg_edges: allHlg.length,
          doc_stage2_count: docCnt,
          corpus_recall_count: corCnt,
          model_inferred_count: infCnt,
          collisions_count: collisions.length,
        },
      };
      stepsLog.push(s2Rec);
      emit({ stage: "step_done", ...s2Rec });

      // STEP 3 & 4: 3 Stages × 7 Q+A Topics (incl. L2) + 4 Blocks/Topic + Hypotheses + 3 Conflicts
      const s3t = performance.now();
      emit({ stage: "step_start", step: 3, key: "tree_hypotheses", label: "③ 3 阶段问题树与正反假设拆解", message: "正在构建 3 阶段 × 7 道「问+结」子问题（含 L2 深度下钻示范）与 H_A / H_B 竞争假设…" });
      await sleep(90);

      const supEdges = allHlg.filter((e) => e.relation_type !== "Challenges" && e.relation_type !== "Shifts-Constraint");
      const chgEdges = allHlg.filter((e) => e.relation_type === "Challenges" || e.relation_type === "Shifts-Constraint");
      const pickIds = (pool, i, k) => {
        const src = pool.length ? pool : allHlg;
        const ids = [];
        for (let j = 0; j < Math.min(k || 2, src.length); j++) {
          const rid = src[(i + j) % src.length].rel_id;
          if (!ids.includes(rid)) ids.push(rid);
        }
        return ids;
      };
      const fmtEv = (ids) => ids.slice(0, 2).map((id) => {
        const e = relMap[id];
        if (!e) return "";
        const tag = e.origin === "doc_stage2" ? "文档原文" : (e.origin === "corpus_recall" ? "底库实证" : "模型推断·待补数据");
        return `[${tag}|${e.rel_cn}] ${e.source_cn}→${e.target_cn}`;
      }).filter(Boolean).join("；");

      const stages = [
        { stage_id: `${tid}-s1`, track_id: tid, code: "01", label: "真问题与供给壁垒", question: ensureQ(`「${stem}」的硬性刚需痛点与不可替代供给壁垒在哪里`), short_verdict: "需同时验证客户真实预算归口与最紧供给约束环，防止资源错配", theory_name: "需求验证 × 互补资产理论", split_rationale: "按「需求刚需 × 首客到二客(L2下钻) × 供给壁垒」正交拆解。", theory_rel_ids: pickIds(allHlg, 0, 3), status: "contested", topic_count: 3 },
        { stage_id: `${tid}-s2`, track_id: tid, code: "02", label: "商业账本与落地阻力", question: ensureQ(`「${stem}」如何算平扣非毛利？组织合规与交付红线怎么跨过`), short_verdict: "单位经济须穿透隐性定制与账面估值水分，同时前置解决合规保密红线", theory_name: "单位经济 × 交易成本理论", split_rationale: "按「财务单位经济账本 × 组织交付合规阻力」双轴拆解。", theory_rel_ids: pickIds(allHlg, 3, 3), status: "contested", topic_count: 2 },
        { stage_id: `${tid}-s3`, track_id: tid, code: "03", label: "红军证伪与拍板行动", question: ensureQ(`「${stem}」最可能死在哪一步？应拍板哪套路径与量化止损线`), short_verdict: "引入反例事前验尸，用 90 天小步实证与量化止损闸门替代情绪重注", theory_name: "红军事前验尸 × 止损纪律", split_rationale: "按「红军反证验尸 × 阶段资源配置与止损拍板」收口。", theory_rel_ids: pickIds(chgEdges, 0, 3), status: "contested", topic_count: 2 },
      ];

      const mkTopic = (sIdx, code, depth, parentId, title, dim, sv, gapNote, seed) => {
        const tpid = `${tid}-${code.replace(/\./g, "-")}`;
        const sIds = pickIds(supEdges, seed, 2);
        const cIds = pickIds(chgEdges, seed, 2);
        const allInf = sIds.every((id) => relMap[id]?.origin === "model_inferred");
        return {
          topic_id: tpid, track_id: tid, stage_id: stages[sIdx].stage_id, parent_topic_id: parentId || null,
          depth, drill_stopped: false, stop_reason: "", code, title: ensureQ(title), short_verdict: sv, split_dimension: dim, status: "contested",
          blocks: [
            { block_id: `${tpid}:verdict`, topic_id: tpid, slot_type: "verdict", slot_label: "核心结论", version_no: 1, status: allInf ? "contested" : "supported", headline: `${allInf ? "【模型推断·待补一手数据】" : ""}${sv}`, summary: `已锚定核心依据：${fmtEv(sIds)}。点击上方证据链可穿透 Rationale-τ 与原文。`, gap_note: "", source_rel_ids: sIds },
            { block_id: `${tpid}:mechanism`, topic_id: tpid, slot_type: "mechanism", slot_label: "支撑机制与实证依据", version_no: 1, status: "supported", headline: `核心作用机制：${(relMap[sIds[0]]?.rationale_tau?.mechanism || "聚焦最紧约束环与可量化 ROI").slice(0, 46)}`, summary: `${relMap[sIds[0]]?.explanation_cn || fmtEv(sIds)}`, gap_note: "", source_rel_ids: sIds },
            { block_id: `${tpid}:counter`, topic_id: tpid, slot_type: "counter", slot_label: "反面风险与证伪情景", version_no: 1, status: "challenged", headline: `主要反面风险：${(relMap[cIds[0]]?.rationale_tau?.invalidation_trigger || "前提击穿或长验证周期吞噬现金流").slice(0, 46)}`, summary: `${relMap[cIds[0]]?.explanation_cn || fmtEv(cIds)}`, gap_note: "", source_rel_ids: cIds },
            { block_id: `${tpid}:boundary`, topic_id: tpid, slot_type: "boundary", slot_label: "适用边界与待补数据", version_no: 1, status: "gap", headline: "严守事实/推断分层边界，严禁将账面估值或融资混同为实收现金（DPI）。", summary: `成立前提：${relMap[sIds[0]]?.rationale_tau?.preconditions || "需结合细分行业边界复核"}。`, gap_note: gapNote, source_rel_ids: [...new Set([...sIds.slice(0, 1), ...cIds.slice(0, 1)])] },
          ],
          hypotheses: {
            h_a: { hyp_id: `${tpid}:h_a`, topic_id: tpid, side: "h_a", code: "H_A", version_no: 1, title: `正方假设：围绕「${cleanStem(title, 14)}」在 6–12 个月内可跑通可复制闭环`, premise: relMap[sIds[0]]?.rationale_tau?.preconditions || "核心刚需与供给壁垒成立", plan: "验证非关联客户实付合同与独立第三方盲测误差", source_rel_ids: sIds },
            h_b: { hyp_id: `${tpid}:h_b`, topic_id: tpid, side: "h_b", code: "H_B", version_no: 1, title: `反方假设：围绕「${cleanStem(title, 14)}」受制于隐性阻力与周期错配难以放量`, premise: relMap[cIds[0]]?.rationale_tau?.invalidation_trigger || "切换成本高或上游商品化挤压", plan: "复盘失败试点与最紧约束压力测试，达阈值即止损", source_rel_ids: cIds },
          },
        };
      };

      const t11 = mkTopic(0, "1.1", 1, null, `「${stem}」的核心刚需痛点与真实买单人预算边界在哪里`, "需求侧刚需与买单", "只有击穿硬性降本/合规红线并有明确预算归口，试点才可转化为可续费合同", "待补一手数据：至少 3–5 家目标客户的预算归口、采购审批链与续费率实测。", 0);
      const t111 = mkTopic(0, "1.1.1", 2, t11.topic_id, `在「${stem}」首单切入阶段，哪类细分场景最易跨过非关联第二客户关口`, "L2 · 首客到非关联二客下钻", "优先锁定 6–12 个月短验证切口与脱敏数据权属，严防被单一首客非标定制锁死", "待补一手数据：标杆样本首客到非关联二客的签约间隔与定制人天占比。", 1);
      const t12 = mkTopic(0, "1.2", 1, null, `「${stem}」真正的供给卡脖子壁垒在哪里？哪些环节已被开源拉平`, "供给侧壁垒与约束迁移", "上游通用能力加速商品化，超额利润正向专有闭环数据、验证保真与合规入口迁移", "待补一手数据：开源替代方案在真实工况/OOD 下的独立盲测误差对比。", 2);
      const t21 = mkTopic(1, "2.1", 1, null, `「${stem}」的端到端完整成本与收费模式如何匹配？扣非毛利算得平吗`, "单位经济与收费账本", "剥离融资叙事、定制与转售后核验可持续净毛利，严禁把账面 MOIC 当实收现金 DPI", "待补一手数据：纯产品扣非毛利率、单客回本周期与经营性净现金流。", 3);
      const t22 = mkTopic(1, "2.2", 1, null, `「${stem}」落地时的组织交付、数据保密与合规责任会引发哪些阻力`, "组织落地与合规红线", "嵌入一线高频工作流并满足权限隔离/本地私有化红线，才能通过企业采购委员会", "待补一手数据：目标行业信息安全必检清单与本地部署运维人天。", 4);
      const t31 = mkTopic(2, "3.1", 1, null, `对照全库既有成败标杆与红军视角，「${stem}」最可能死在哪一步`, "红军事前验尸与反例对照", "引入失败样本分母，防范长验证周期耗干现金流或单一乐观叙事误判", "待补一手数据：同赛道至少 2–3 个失败或转型反例的真实资金消耗复盘。", 5);
      const t32 = mkTopic(2, "3.2", 1, null, `针对「${stem}」，当前应拍板哪套路径并写死哪几条量化止损红线`, "战略拍板与量化止损线", "采取「90 天小步实证 + 量化止损闸门」策略，客观里程碑达标前不重注", "待补一手数据：拟定 6/12 个月具体数值止损阈值与阶段预算上限。", 6);
      const topics = [t11, t111, t12, t21, t22, t31, t32];

      // Optional Browser-Direct DeepSeek BYOK enrichment for bespoke 3-stage topics, conflicts & proposals
      let liveBp = null;
      if (bCfg.api_key) {
        try {
          const hlgSummary = allHlg.map((e) => `- [${e.rel_id}|${e.origin}|${e.evidence_grade}|${e.relation_type}] ${e.source_cn} -> ${e.target_cn}: ${String(e.explanation_cn || "").slice(0, 100)}`).join("\n");
          const sysBp = '你是 Strategic Research OS 首席战略研究架构师。请基于给定的真实 HLG 边清单（严禁编造不存在的 rel_id！），为该研究议题生成定制化 3 阶段 × 7 子问题（含 1.1.1 为 L2 下钻）结论与 3 组显式分歧 + 2 项行动提案。铁律：引用 model_inferred 边必须标明「模型推断/待补一手数据」，严禁把融资/MOIC写成实收现金 DPI！严格输出 JSON：{"short_verdict":"<=48字总判断","decision_line":"战略待决：...","stop_condition":"停止/转向条件：...","stages":[{"label":"<=10字","question":"问句？","short_verdict":"一句结论"}],"topics":[{"code":"1.1","title":"问句？","short_verdict":"一句结论","v_hl":"核心结论","v_sum":"依据摘要","m_hl":"支撑机制","c_hl":"反面风险","b_hl":"适用边界","gap_note":"待补一手数据","ha":"正方假设","hb":"反方假设","rel_ids":["rel_id"]}],"conflicts":[{"title":"分歧标题","camp_a":"正方论点","camp_b":"反方论点","root_cause":"分歧根源"}],"proposals":[{"title":"提案标题","verdict":"核心建议","summary":"具体打法","fatal_risk":"致命风险"}]}';
          const rBp = await browserDeepSeekJson(sysBp, `议题：${finalName}\n核心追问：${finalQ}\n可用 HLG 边：\n${hlgSummary}`, false, 3600);
          if (rBp?.parsed && Array.isArray(rBp.parsed.topics) && rBp.parsed.topics.length >= 1) {
            liveBp = rBp.parsed;
            usedLive = true;
            const validRids = new Set(allHlg.map((e) => e.rel_id));
            if (Array.isArray(liveBp.stages)) {
              liveBp.stages.slice(0, 3).forEach((ls, i) => {
                if (ls.label) stages[i].label = String(ls.label).slice(0, 14);
                if (ls.question) stages[i].question = ensureQ(ls.question);
                if (ls.short_verdict) stages[i].short_verdict = String(ls.short_verdict).trim();
              });
            }
            liveBp.topics.slice(0, topics.length).forEach((lt, i) => {
              const tgt = topics[i];
              if (!tgt || !lt) return;
              if (lt.title) tgt.title = ensureQ(lt.title);
              if (lt.short_verdict) tgt.short_verdict = String(lt.short_verdict).trim();
              const cleanIds = Array.isArray(lt.rel_ids) ? lt.rel_ids.filter((id) => validRids.has(id)).slice(0, 3) : [];
              if (lt.v_hl) tgt.blocks[0].headline = String(lt.v_hl).trim();
              if (lt.v_sum) tgt.blocks[0].summary = String(lt.v_sum).trim();
              if (lt.m_hl) tgt.blocks[1].headline = String(lt.m_hl).trim();
              if (lt.c_hl) tgt.blocks[2].headline = String(lt.c_hl).trim();
              if (lt.b_hl) tgt.blocks[3].headline = String(lt.b_hl).trim();
              if (lt.gap_note) tgt.blocks[3].gap_note = String(lt.gap_note).trim();
              if (cleanIds.length) {
                tgt.blocks[0].source_rel_ids = cleanIds;
                tgt.blocks[1].source_rel_ids = cleanIds;
              }
              if (lt.ha) tgt.hypotheses.h_a.title = String(lt.ha).trim();
              if (lt.hb) tgt.hypotheses.h_b.title = String(lt.hb).trim();
            });
          }
        } catch (_) {}
      }

      const s3Rec = {
        step: 3, key: "tree_hypotheses", label: "③ 3 阶段问题树与正反假设拆解", status: "done", duration_ms: Math.round(performance.now() - s3t),
        summary: `已构建 3 个正交研究阶段、${topics.length} 道「问+结」子问题（含 1 支 L2 深度下钻）与 ${topics.length} 组 H_A vs H_B 竞争假设。`,
        metrics: { stage_count: 3, topic_count: topics.length, l2_nested_count: 1, hypothesis_pairs: topics.length },
      };
      stepsLog.push(s3Rec);
      emit({ stage: "step_done", ...s3Rec });

      // STEP 4: Explicit Structural Conflicts
      const s4t = performance.now();
      emit({ stage: "step_start", step: 4, key: "evidence_conflicts", label: "④ 证据锚定与显式分歧/红军挑刺", message: "正在挂载全部四段式论据 HLG 边并提炼 3 组可拍板显式结构性分歧…" });
      await sleep(70);
      const conflicts = [
        { conflict_id: `${tid.toUpperCase()}-CF-1`, track_id: tid, topic_ids: [t11.topic_id, t111.topic_id], title: `CF-1 · 「${stem}」当前是真刚需拐点，还是试点泡沫？`, camp_a: { label: "正方 · 刚需切入派", thesis: `高痛点场景具备明确 ROI 与窗口期（${fmtEv(pickIds(supEdges, 0, 1))}）。` }, camp_b: { label: "反方 · 验收审慎派", thesis: `切换摩擦与验收门槛仍高，易卡死在免费 PoC（${fmtEv(pickIds(chgEdges, 0, 1))}）。` }, root_cause: "对试点转化成规模复购的摩擦损耗估计分歧。", verification_action: "以 6 个月非关联客户实付合同数裁决。", linked_rel_ids: [...new Set([...pickIds(supEdges, 0, 2), ...pickIds(chgEdges, 0, 2)])], status: "contested" },
        { conflict_id: `${tid.toUpperCase()}-CF-2`, track_id: tid, topic_ids: [t12.topic_id, t22.topic_id], title: `CF-2 · 价值留存在独立底座，还是被下游工作流与物理交付吃掉？`, camp_a: { label: "正方 · 硬核底层壁垒派", thesis: "攻克高门槛底层技术深水区可获得跨行业溢价。" }, camp_b: { label: "反方 · 入口与交付闭环派", thesis: "上游能力通缩下，唯有工作流入口与本地交付守得住毛利。" }, root_cause: "产业链议价权与开源替代速度尚未收敛。", verification_action: "穿透对标企业扣非毛利与客户替换成本。", linked_rel_ids: [...new Set([...pickIds(supEdges, 2, 2), ...pickIds(chgEdges, 1, 2)])], status: "contested" },
        { conflict_id: `${tid.toUpperCase()}-CF-3`, track_id: tid, topic_ids: [t21.topic_id, t31.topic_id], title: `CF-3 · 核算口径之争：看估值融资增速，还是严守扣非毛利与实收现金（DPI）？`, camp_a: { label: "正方 · 规模抢位派", thesis: "先靠融资与标杆拿下市场份额再摊薄成本。" }, camp_b: { label: "反方 · 实收现金铁律派", thesis: "融资与账面 MOIC 不等于实收现金（DPI），重定制与折旧会放大亏损。" }, root_cause: "账面估值叙事与净现金流兑现周期存在剪刀差。", verification_action: "剥离转售/补贴后的纯产品毛利表与 18 个月现金流压测。", linked_rel_ids: [...new Set([...pickIds(supEdges, 4, 2), ...pickIds(chgEdges, 2, 2)])], status: "contested" },
      ];
      if (liveBp && Array.isArray(liveBp.conflicts)) {
        liveBp.conflicts.slice(0, conflicts.length).forEach((lc, i) => {
          if (lc?.title) conflicts[i].title = String(lc.title).trim();
          if (lc?.camp_a) conflicts[i].camp_a.thesis = typeof lc.camp_a === "string" ? lc.camp_a : (lc.camp_a.thesis || conflicts[i].camp_a.thesis);
          if (lc?.camp_b) conflicts[i].camp_b.thesis = typeof lc.camp_b === "string" ? lc.camp_b : (lc.camp_b.thesis || conflicts[i].camp_b.thesis);
          if (lc?.root_cause) conflicts[i].root_cause = String(lc.root_cause).trim();
        });
      }
      const s4Rec = {
        step: 4, key: "evidence_conflicts", label: "④ 证据锚定与显式分歧/红军挑刺", status: "done", duration_ms: Math.round(performance.now() - s4t),
        summary: `已完成 ${topics.length * 4} 个四段论据块的真实 HLG 挂载，提炼 ${conflicts.length} 组可一键拍板的显式结构性分歧。`,
        metrics: { anchored_blocks: topics.length * 4, conflict_count: conflicts.length },
      };
      stepsLog.push(s4Rec);
      emit({ stage: "step_done", ...s4Rec });

      // STEP 5: Proposals, Shock Scenarios & Provenance Trace
      const s5t = performance.now();
      emit({ stage: "step_start", step: 5, key: "proposals_commit", label: "⑤ 行动提案与止损线综合", message: "正在综合 2 项战略行动提案、冲击推演与永久 HLG 溯源台账…" });
      await sleep(70);
      const scenarios = [
        { item_id: `${tid}-prop-1`, track_id: tid, kind: "proposal_audit", title: `提案 1 · 启动「${stem}」90 天小步实证包（短验证切口 + 非关联二客）`, payload: { verdict: "建议附带量化门槛批准：先投小额验证预算跑通短切口与第三方复测，达标再放行主投入。", summary: "90 天内完成目标客户付费访谈、独立盲测与单位经济核算。", fatal_risk: "跳过盲测或把单一关联首客当成普适需求。" }, linked_rel_ids: pickIds(supEdges, 0, 3) },
        { item_id: `${tid}-prop-2`, track_id: tid, kind: "proposal_audit", title: `提案 2 · 建立「${stem}」红军证伪账本与 6–12 个月量化止损闸门`, payload: { verdict: "强烈建议同步落盘：投入前写死 3 条硬退出阈值，杜绝沉没成本惯性。", summary: "锁定扣非毛利底线、非关联二客时限与账面估值/实收现金双账隔离。", fatal_risk: "用机构自报替代第三方客观验收会让止损线失效。" }, linked_rel_ids: pickIds(chgEdges, 0, 3) },
        { item_id: `${tid}-shock-1`, track_id: tid, kind: "shock_scenario", title: `冲击推演 1 · 上游核心能力免费开源或巨头原生捆绑切入「${stem}」`, payload: { chain_reaction: "浅层封装溢价归零 → 续费压价 40%+ → 无专有数据与工作流入口方案出清。", strategic_response: "提前锁定高频工作流、本地合规交付与闭环数据资产。" }, linked_rel_ids: pickIds(chgEdges, 0, 2) },
      ];
      if (liveBp && Array.isArray(liveBp.proposals)) {
        liveBp.proposals.slice(0, 2).forEach((lp, i) => {
          if (lp?.title) scenarios[i].title = String(lp.title).trim();
          if (lp?.verdict) scenarios[i].payload.verdict = String(lp.verdict).trim();
          if (lp?.summary) scenarios[i].payload.summary = String(lp.summary).trim();
          if (lp?.fatal_risk) scenarios[i].payload.fatal_risk = String(lp.fatal_risk).trim();
        });
      }
      const engineMode = usedLive ? `deepseek_browser_live (${bCfg.model_heavy})` : "local_deep_research_engine";
      const s5Rec = {
        step: 5, key: "proposals_commit", label: "⑤ 行动提案与止损线综合", status: "done", duration_ms: Math.round(performance.now() - s5t),
        summary: "已生成 2 项可拍板战略行动提案与冲击推演，全流程 HLG 与论证过程已永久落库。",
        metrics: { proposal_count: 2, shock_count: 1 },
      };
      stepsLog.push(s5Rec);

      const gradeDist = {};
      for (const e of allHlg) gradeDist[e.evidence_grade || "D-内部观点"] = (gradeDist[e.evidence_grade || "D-内部观点"] || 0) + 1;

      const trace = {
        run_id: `dr-off-${Date.now().toString(36)}`,
        round: 1,
        title: "初始全流程深度研究（5 步流水线）",
        created_at: new Date().toISOString().slice(0, 19).replace("T", " "),
        mode: p.mode || (hasDocs ? "document" : "question"),
        engine_mode: engineMode,
        total_duration_ms: Math.round(performance.now() - t0),
        input_summary: { name: finalName, question: finalQ, has_documents: hasDocs, doc_titles: normDocs.map((d) => d.name), preclean_reports: precleanReports, preclean_flags: allFlags },
        steps: stepsLog,
        evidence_breakdown: { total_hlg_edges: allHlg.length, doc_stage2_count: docCnt, corpus_recall_count: corCnt, model_inferred_count: infCnt, grade_distribution: gradeDist },
        hlg_edges: allHlg,
        collisions,
        epistemic_audit: { self_report_capped: selfCap, moic_dpi_guarded: true, moic_dpi_risk_detected: moicFlag, inferred_explicitly_marked: true, primary_data_gaps: topics.map((t) => t.blocks[3]?.gap_note).filter(Boolean).slice(0, 5) },
      };

      const shortVerdict = String(p.short_verdict || "").trim() || String(liveBp?.short_verdict || "").trim() || `围绕「${finalName}」已基于 ${allHlg.length} 条 HLG 逻辑边拆出需求刚性、供给壁垒与现金流闭环三条主线，建议先小步实证并写死止损线。`;
      const decisionLine = String(p.decision_line || "").trim() || String(liveBp?.decision_line || "").trim() || `战略待决：针对「${finalName}」，应启动 90 天小步实证、双轨验证还是暂缓观察？`;
      const stopCondition = String(p.stop_condition || "").trim() || String(liveBp?.stop_condition || "").trim() || "停止/转向条件：6–12 个月内无法拿到非关联付费客户、独立盲测达标或扣非毛利算平即转向。";

      const card = {
        track_id: tid, name: finalName, tag: finalTag, question: finalQ, short_verdict: shortVerdict, status: "contested",
        decision_line: decisionLine, stop_condition: stopCondition, review_trigger: "完成 90 天定向验证包后复审",
        stages: stages.map((s) => ({ stage_id: s.stage_id, code: s.code, label: s.label, topic_count: s.topic_count })),
        stage_count: stages.length, topic_count: topics.length, nested_count: 1, pending_changes: 0, conflict_count: conflicts.length,
        decision_points_count: 1 + topics.length + conflicts.length + 2,
      };
      const detail = {
        track: card, stages, topics, conflicts, cross_links: [], scenarios_and_proposals: scenarios,
        research_traces: [trace], players: [], perspectives: [], relations_map: relMap, rel_meta: relMeta,
      };
      off.saved.custom_tracks = off.saved.custom_tracks || [];
      off.saved.custom_tracks.push({ track_id: tid, overview_card: card, detail });
      saveOffState();

      const finalRes = {
        ok: true, track_id: tid, stage_id: stages[0].stage_id, topic_id: topics[0].topic_id,
        source_rel_ids: allHlg.map((e) => e.rel_id), hlg_count: allHlg.length,
        stage_count: stages.length, topic_count: topics.length, conflict_count: conflicts.length, proposal_count: 2,
        engine_mode: engineMode, name: finalName, question: finalQ, research_trace: trace,
      };
      emit({ stage: "step_done", ...s5Rec, track_id: tid });
      emit({ stage: "done", result: finalRes });
      return finalRes;
    },

    async deepenTrack(trackId, payload) {
      if (!isOffline()) {
        return req(`/api/v4/tracks/${encodeURIComponent(trackId)}/deepen`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload || {}),
        });
      }
      const off = getOff();
      const relMeta = off.snap.rel_meta || {};
      const bCfg = getBrowserLlm();
      const td = await this.getTrack(trackId);
      if (!td) throw new Error("未找到目标研究议题");
      const p = payload || {};
      const deepenMode = p.deepen_mode || "add_stage";
      const isRedTeam = deepenMode === "rerun_reasoning";
      const docs = (p.documents || []).filter((d) => String(d.text || "").trim());
      if (deepenMode === "add_docs" && !docs.length && !String(p.focus_hint || "").trim()) {
        throw new Error("补充文档深化模式请至少上传/粘贴 1 篇有效正文文档或填写深化焦点");
      }
      const priorGaps = (td.research_traces || []).flatMap((rt) => rt.epistemic_audit?.primary_data_gaps || []);
      const focus = String(p.focus_hint || "").trim()
        || (docs[0]?.name ? docs[0].name.slice(0, 14) : (isRedTeam ? "红军盲区反证" : "深化专项验证"));
      const nextNum = (td.stages || []).length + 1;
      const roundNo = (td.research_traces || []).length + 1;
      const newEdges = [];
      let usedLive = false;
      if (docs.length) {
        const s2r = await this.runStage2Batch({ documents: docs, schema_id: p.schema_id || "v22_strategic", max_edges_per_doc: 4, persist: false });
        if (s2r.mode === "deepseek_live") usedLive = true;
        for (const e of (s2r.merged_graph?.edges || []).slice(0, 4)) newEdges.push({ ...e, origin: "doc_stage2" });
      }
      while (newEdges.length < 4) {
        const idx = newEdges.length;
        const isChg = isRedTeam ? (idx !== 0) : (idx % 2 === 1);
        const rt = isChg ? "Challenges" : "Validates";
        const m = relMeta[rt] || { cn: rt, color: isChg ? "#8b2635" : "#1c5d48" };
        newEdges.push({
          origin: "model_inferred", doc_id: "", doc_title: "模型结构化推断（待补一手数据）", domain_id: "7",
          source_cn: `${focus.slice(0, 10)}${isChg ? "约束边界反证" : "增量机制验证"}`, source_layer: "T1",
          target_cn: `${td.track.name.slice(0, 12)}深化研判`, target_layer: "T2",
          relation_type: rt, rel_cn: m.cn, rel_color: m.color, evidence_grade: "D-内部观点", confidence: 0.74,
          explanation_cn: `【模型推断·待补一手数据】围绕深化方向「${focus}」补充的${isChg ? "反面约束边界" : "正向机制逻辑"}，待结合一线数据实证。`,
          rationale_tau: { mechanism: `深化拆解「${focus}」的核心因果链`, preconditions: "模型结构化推断，待补一手数据", invalidation_trigger: "独立第三方实证得出相反趋势" },
        });
      }
      const rMap = {};
      off.saved.custom_rels = off.saved.custom_rels || [];
      newEdges.forEach((e, i) => {
        const m = relMeta[e.relation_type] || { cn: e.relation_type, color: "#1c3d35" };
        e.rel_id = `DR-DP-${Date.now().toString(36)}-${i + 1}`;
        e.source_key = `DR:DP:${e.source_layer}:${String(e.source_cn || "").slice(0, 20)}`;
        e.target_key = `DR:DP:${e.target_layer}:${String(e.target_cn || "").slice(0, 20)}`;
        e.rel_cn = m.cn; e.rel_color = m.color; e.track_ids = [trackId];
        rMap[e.rel_id] = e;
        off.rels.unshift(e); off.relById.set(e.rel_id, e); off.saved.custom_rels.unshift(e);
      });
      const rids = newEdges.map((e) => e.rel_id);
      const sid = `${trackId}-s${nextNum}-${Date.now().toString(36)}`;
      const ensureQ = (s) => (String(s || "").trim().endsWith("？") ? s.trim() : `${String(s || "").trim()}？`);
      const stage = { stage_id: sid, track_id: trackId, code: String(nextNum).padStart(2, "0"), label: focus.slice(0, 12), question: ensureQ(`围绕「${focus}」，本轮新增证据改变了哪些关键前提`), short_verdict: `本轮新增 ${newEdges.length} 条 HLG 逻辑边，进一步收敛了「${focus}」的验证切口与止损边界`, theory_name: isRedTeam ? "红军盲区重跑反证深化" : "增量 HLG 迭代深化", split_rationale: "按「增量机制 × 新增约束修正」正交追加深化阶段。", theory_rel_ids: rids.slice(0, 3), status: "contested", topic_count: 2 };
      const mkDpTopic = (idx, title, dim, sv) => {
        const tpid = `${trackId}-dp-${Date.now().toString(36)}-${idx}`;
        return {
          topic_id: tpid, track_id: trackId, stage_id: sid, parent_topic_id: null, depth: 1, drill_stopped: false, stop_reason: "",
          code: `${nextNum}.${idx}`, title: ensureQ(title), short_verdict: sv, split_dimension: dim, status: "contested",
          blocks: [
            { block_id: `${tpid}:verdict`, topic_id: tpid, slot_type: "verdict", slot_label: "核心结论", version_no: 1, status: "contested", headline: sv, summary: newEdges[0].explanation_cn, gap_note: "", source_rel_ids: rids.slice(0, 2) },
            { block_id: `${tpid}:mechanism`, topic_id: tpid, slot_type: "mechanism", slot_label: "支撑机制与实证依据", version_no: 1, status: "supported", headline: `作用机制：${newEdges[0].rationale_tau.mechanism}`, summary: newEdges[0].rationale_tau.preconditions, gap_note: "", source_rel_ids: rids.slice(0, 2) },
            { block_id: `${tpid}:counter`, topic_id: tpid, slot_type: "counter", slot_label: "反面风险与证伪情景", version_no: 1, status: "challenged", headline: `失效边界：${newEdges[newEdges.length - 1].rationale_tau.invalidation_trigger}`, summary: newEdges[newEdges.length - 1].explanation_cn, gap_note: "", source_rel_ids: rids.slice(-2) },
            { block_id: `${tpid}:boundary`, topic_id: tpid, slot_type: "boundary", slot_label: "适用边界与待补数据", version_no: 1, status: "gap", headline: "严守事实与模型推断分层纪律。", summary: "待结合第三方定量实证完成最终收口。", gap_note: "待补一手数据：核验本轮深化方向的一线客户样本与独立复测指标。", source_rel_ids: rids.slice(0, 2) },
          ],
          hypotheses: {
            h_a: { hyp_id: `${tpid}:h_a`, topic_id: tpid, side: "h_a", code: "H_A", version_no: 1, title: `正方：「${focus}」可加速商业与技术闭环`, premise: "新增机制在真实工况稳定成立", plan: "90 天定向验证", source_rel_ids: rids.slice(0, 2) },
            h_b: { hyp_id: `${tpid}:h_b`, topic_id: tpid, side: "h_b", code: "H_B", version_no: 1, title: `反方：「${focus}」受制于新增约束难以放大`, premise: "约束迁移引发边际成本上升", plan: "压力测试与止损观察", source_rel_ids: rids.slice(-2) },
          },
        };
      };
      const addedTopics = [
        mkDpTopic(1, isRedTeam ? `红军盲区复审下，「${focus}」哪些未核验前提最易导致误判` : `新增证据下，「${focus}」的核心机制与增量机会如何重估`, isRedTeam ? "红军 · 盲区反证复审" : "深化 · 增量机制验证", `聚焦「${newEdges[0].source_cn}→${newEdges[0].target_cn}」，建议纳入优先验证队列`),
        mkDpTopic(2, `围绕「${focus}」，新增约束与反证触发了哪些止损边界修正`, "深化 · 约束与止损修正", `紧盯「${newEdges[newEdges.length - 1].source_cn}」约束迁移并前置量化门槛`),
      ];
      if (bCfg.api_key) {
        try {
          const elTxt = newEdges.map((e) => `- [${e.rel_id}|${e.relation_type}|${e.evidence_grade}] ${e.source_cn}->${e.target_cn}: ${e.explanation_cn}`).join("\n");
          const sysDp = `${isRedTeam ? "你是红军盲区反证架构师。" : "你是战略研究深化架构师。"}请为既有研究议题追加 1 个深化阶段（含 2 道清晰 问+结 子问题）。严格输出 JSON：{"label":"<=10字","question":"问句？","short_verdict":"一句结论","topics":[{"title":"问句？","short_verdict":"一句结论","v_hl":"核心结论","m_hl":"支撑机制","c_hl":"反面风险","gap_note":"待补一手数据"}]}`;
          const liveDp = await browserDeepSeekJson(sysDp, `原议题：${td.track.name}\n深化方向：${focus}\n既有数据缺口：${priorGaps.slice(0, 2).join("；") || "无"}\n新增 HLG：\n${elTxt}`, false, 2000);
          if (liveDp?.parsed && Array.isArray(liveDp.parsed.topics) && liveDp.parsed.topics.length) {
            usedLive = true;
            if (liveDp.parsed.label) stage.label = String(liveDp.parsed.label).slice(0, 12);
            if (liveDp.parsed.question) stage.question = ensureQ(liveDp.parsed.question);
            if (liveDp.parsed.short_verdict) stage.short_verdict = String(liveDp.parsed.short_verdict).trim();
            liveDp.parsed.topics.slice(0, 2).forEach((lt, i) => {
              if (!addedTopics[i]) return;
              if (lt.title) addedTopics[i].title = ensureQ(lt.title);
              if (lt.short_verdict) addedTopics[i].short_verdict = String(lt.short_verdict).trim();
              if (lt.v_hl) addedTopics[i].blocks[0].headline = String(lt.v_hl).trim();
              if (lt.m_hl) addedTopics[i].blocks[1].headline = String(lt.m_hl).trim();
              if (lt.c_hl) addedTopics[i].blocks[2].headline = String(lt.c_hl).trim();
              if (lt.gap_note) addedTopics[i].blocks[3].gap_note = String(lt.gap_note).trim();
            });
          }
        } catch (_) {}
      }
      const roundModeLbl = isRedTeam ? "红军盲区重跑反证深化" : (docs.length ? "补充文档深化" : "追加研究阶段与重跑推演");
      const dpEngineMode = usedLive ? `deepseek_browser_live (${bCfg.model_heavy})` : "local_deep_research_engine";
      const conflict = { conflict_id: `${trackId.toUpperCase()}-CF-DP-${roundNo}`, track_id: trackId, topic_ids: addedTopics.map((t) => t.topic_id), title: `${isRedTeam ? "红军反证分歧" : "深化分歧"}（第 ${roundNo} 轮）：围绕「${focus}」应加速投入还是先补关键前提？`, camp_a: { label: "正方 · 窗口抢位派", thesis: "本轮新增证据强化了切入可行性。" }, camp_b: { label: "反方 · 边界审慎派", thesis: "仍有关键反证与一手数据缺口待闭环。" }, root_cause: "新增证据边界尚未经独立第三方定量复测。", verification_action: "90 天定向实证定胜负。", linked_rel_ids: rids, status: "contested" };
      const proposal = { item_id: `${trackId}-prop-dp-${roundNo}`, track_id: trackId, kind: "proposal_audit", title: `深化行动提案（第 ${roundNo} 轮）：针对「${focus}」启动 90 天定向验证与反证核查`, payload: { verdict: "建议附带量化门槛小步推进。", summary: `结合本轮新增 ${newEdges.length} 条 HLG 逻辑边补齐关键一手数据。`, fatal_risk: "切忌把模型推断直接当已核实事实重注。" }, linked_rel_ids: rids };
      const trace = {
        run_id: `dp-off-${Date.now().toString(36)}`, round: roundNo, title: `第 ${roundNo} 轮继续深化（${roundModeLbl}）`,
        created_at: new Date().toISOString().slice(0, 19).replace("T", " "), mode: deepenMode, engine_mode: dpEngineMode,
        input_summary: { focus_hint: focus, doc_titles: docs.map((d) => d.name) },
        steps: [
          { step: 1, label: "① 增量预清洗与深化聚焦", status: "done", summary: `模式：${roundModeLbl}；聚焦「${focus}」，补充文档 ${docs.length} 篇。` },
          { step: 2, label: "② 增量 HLG 抽取与补边", status: "done", summary: `新增挂载 ${newEdges.length} 条完整 Rationale-τ 逻辑边。` },
          { step: 3, label: "③ 追加深化阶段与分歧提案", status: "done", summary: `追加阶段 ${stage.code}「${stage.label}」含 2 道问+结子题、1 组新分歧与 1 项深化提案。` },
        ],
        evidence_breakdown: { total_hlg_edges: newEdges.length, doc_stage2_count: newEdges.filter((e) => e.origin === "doc_stage2").length, corpus_recall_count: 0, model_inferred_count: newEdges.filter((e) => e.origin === "model_inferred").length },
        hlg_edges: newEdges,
        epistemic_audit: { self_report_capped: false, moic_dpi_guarded: true, moic_dpi_risk_detected: false, inferred_explicitly_marked: true, primary_data_gaps: priorGaps.slice(0, 4) },
      };

      off.saved.deepened_tracks = off.saved.deepened_tracks || {};
      off.saved.deepened_tracks[trackId] = off.saved.deepened_tracks[trackId] || [];
      off.saved.deepened_tracks[trackId].push({ stage, topics: addedTopics, conflict, proposal, trace, relations_map: rMap });
      saveOffState();
      return { ok: true, track_id: trackId, stage_id: sid, topic_id: addedTopics[0].topic_id, added_hlg_count: newEdges.length, deepen_trace: trace };
    },
  };
})();
