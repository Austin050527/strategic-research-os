"use strict";

const byId = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, char =>
  ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
const href = path => /^https?:\/\//i.test(path || "") ? esc(path) : "";
const panel = byId("panel");
const dialog = byId("detail");
const detail = byId("detail-body");
const base = "/api/v4";
const state = {view:"coverage", registry:null, coverage:null, selectedTopic:6, sourceGroup:"", currentSource:null,
  query:{}, offset:0};
const relations = {Validates:"支持主张",Challenges:"挑战主张",Signals:"限定或信号"};
const reviewLabels = {needs_analysis:"待提炼",pending:"待审核",approved:"已入图",rejected:"已驳回",rolled_back:"已回滚"};
const cadence = {"0 8 * * *":"每天 08:00","0 8 * * 1-5":"工作日 08:00",
  "0 9 * * 1,4":"周一、周四 09:00","0 9 * * 1,3,5":"周一、周三、周五 09:00",
  "0 9 * * 2":"周二 09:00","0 9 * * 3":"周三 09:00","0 9 * * 4":"周四 09:00","0 9 * * 5":"周五 09:00"};
const frequency = s => s.source_type==="manual" ? (s.group_key==="patent" ? "每月首个工作日人工核查" :
  (cadence[s.cron_expr] ? cadence[s.cron_expr]+" 人工核查" : "按需人工核查")) : (cadence[s.cron_expr] || s.cron_expr || "按需");
const localTime = value => {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value :
    date.toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",hour12:false});
};

async function api(path, opts = {}) {
  const response = await fetch(base + path, {
    ...opts,
    headers:{...(opts.body ? {"Content-Type":"application/json"} : {}), ...(opts.headers || {})},
  });
  if (response.status === 401) throw Error("请先在 SR-OS 首页输入访问口令，再刷新此页。");
  const data = await response.json();
  if (!response.ok) throw Error(typeof data.detail === "string" ? data.detail : "请求未完成，请检查表单内容。");
  return data;
}

const post = (path, data={}) => api(path,{method:"POST",body:JSON.stringify(data)});
const options = (entries, selected="") => entries.map(([value,label]) =>
  '<option'+(String(value)===String(selected) ? ' selected' : '')+' value="'+esc(value)+'">'+esc(label)+'</option>').join("");
const groups = () => Object.entries(state.registry.groups);
const roles = () => Object.entries(state.registry.roles).map(([key,item])=>[key,item.label]);
const topics = () => state.registry.topics.map((t,i)=>[i+1,String(i+1).padStart(2,"0")+" "+t]);
const button = (key,value,label,secondary=true) =>
  '<button type="button" '+(secondary?'class="secondary" ':'')+'data-'+key+'="'+esc(value)+'">'+esc(label)+'</button>';
const pill = value => '<span class="tag">'+esc(value)+'</span>';
const banner = text => {
  byId("feedback").textContent = text;
  const notice = byId("dialog-feedback");
  if (dialog.open && notice) notice.textContent = text;
};

function documentLink(url, label="打开来源") {
  return href(url) ? '<a href="'+href(url)+'" target="_blank" rel="noopener">'+esc(label)+' ↗</a>' : "";
}

function metrics() {
  const s = state.registry.summary;
  byId("schedule-state").textContent = state.registry.scheduler_enabled ? "后台调度运行中 · 北京时间" : "后台调度暂停 · 北京时间";
  byId("metrics").innerHTML = [[state.registry.items.length,"登记入口"],[s.archived_files,"已导入历史文件"],
    [s.new_versions,"近 7 日新增版本"],[s.pending,"待提炼或审核"],[s.unhealthy,"异常入口"]].map(
      ([n,title])=>'<div class="metric"><b>'+esc(n || 0)+'</b><span>'+title+'</span></div>').join("");
}

async function refresh() {
  state.registry = await api("/sources");
  metrics();
  if (state.view==="coverage") {
    state.coverage = await api("/source-coverage");
    renderCoverage();
  }
  if (state.view==="sources") renderSources();
  if (state.view==="library") await renderLibrary();
  if (state.view==="reviews") await renderReviews();
}

function renderCoverage() {
  const data=state.coverage;
  const topic=data.topics.find(item=>item.id===state.selectedTopic);
  const optionsHtml=data.topics.map(item=>'<button data-research-topic="'+item.id+'" aria-pressed="'+(item.id===topic.id)+
    '"><small>'+String(item.id).padStart(2,"0")+'</small> '+esc(item.name)+'</button>').join("");
  const rows=topic.roles.map(key=>{
    const role=data.roles[key];
    const count=topic.coverage[key];
    const status=count.body ? count.body+" 项有可读正文" : "待补正文";
    return '<tr><td><strong>'+esc(role.label)+'</strong></td><td>'+esc(role.purpose)+'<br><small>'+esc(role.cross_check)+
      '</small></td><td><span class="tag '+(count.body?"":"warn")+'">'+esc(status)+'</span> '+
      (count.lead ? pill(count.lead+" 项仅线索") : '')+'</td><td>'+
      button("browse-role",topic.id+":"+key,"查看相关材料")+'</td></tr>';
  });
  const suggested=topic.sources.map(id=>state.registry.items.find(s=>s.source_id===id)).filter(Boolean);
  panel.innerHTML='<div class="coverage-layout"><aside class="card research-list" aria-label="研究问题">'+optionsHtml+
    '</aside><article class="card research-guide"><div class="section-kicker">研究问题 '+String(topic.id).padStart(2,"0")+'</div><h2>'+
    esc(topic.question)+'</h2><p>'+esc(topic.acquire)+'</p><p class="limit">'+esc(topic.boundary)+'</p>'+
    '<div class="research-status">'+pill('已入图支持 '+topic.approved.Validates)+pill('已入图反例 '+topic.approved.Challenges)+
    pill('已入图限定或信号 '+topic.approved.Signals)+button("browse-topic",topic.id,"查看全部相关材料")+'</div>'+
    '<h3>优先补哪些材料</h3><div class="wrap"><table class="guide-table"><thead><tr><th>证据角色</th><th>用途与核查点</th><th>库内覆盖</th><th></th></tr></thead><tbody>'+
    rows.join("")+'</tbody></table></div><p class="sub">按独立文献统计，同一文献的多个版本只计一次。议题标签含规则候选，已入图数量单列。</p>'+
    '<h3>去哪找</h3><ul class="source-chips">'+suggested.map(s=>'<li>'+documentLink(s.url_or_query,s.name)+' <small>'+
      esc(frequency(s))+'</small></li>').join("")+'</ul></article></div>'+
    '<div class="card"><h2>哪些判断引用了旧版本</h2>'+impactList(data.impact)+'</div>';
}

function impactList(items) {
  if (!items.length) return '<p class="sub">当前没有已入图的材料出现更新版本。</p>';
  return '<ul class="impact-list">'+items.map(item=>'<li><strong>'+esc(item.title)+'</strong><p>曾用于「'+
    esc(item.claim)+'」。原引用 v'+esc(item.approved_version)+'，最新 v'+esc(item.version)+'。</p>'+
    button("compare",item.version_id+":"+item.approved_version_id,"核对正文变动")+'</li>').join("")+'</ul>';
}

function renderSources() {
  const sources=state.registry.items.filter(item=>!state.sourceGroup || item.group_key===state.sourceGroup);
  const runRows=state.registry.runs.map(run=>'<tr><td>'+esc(run.source_id)+'</td><td>'+esc(localTime(run.started))+
    '</td><td>'+esc({ok:"成功",partial:"部分完成",unchanged:"无变更",running:"运行中",error:"失败",interrupted:"中断"}[run.status] || run.status)+
    '</td><td>'+esc(run.found)+' / '+esc(run.added)+' / '+esc(run.duplicate)+'</td><td>'+esc(run.detail)+'</td></tr>');
  panel.innerHTML = '<div class="card"><div class="filters"><label>来源分类<select id="source-group">'+
    options([["","全部来源"],...groups()],state.sourceGroup)+'</select></label>'+button("edit-source","new","新增入口",false)+
    '<span class="sub">先检查入口能否取得材料，再启用定时采集。频率按栏目设定。</span></div><div class="wrap"><table>'+
    '<thead><tr><th>发布方与栏目</th><th>更新节奏</th><th>状态</th><th>操作</th></tr></thead><tbody>'+
    sources.map(s=>'<tr><td><strong>'+esc(s.name)+'</strong><br>'+pill(s.source_id)+pill(state.registry.groups[s.group_key] || "自定义")+
      (s.core ? pill("核心"):"")+' '+documentLink(s.url_or_query,"入口")+'</td><td>'+
      esc(frequency(s))+'<br><small>上次成功 '+esc(localTime(s.last_success))+
      '<br>下次 '+esc(localTime(s.next_at))+'</small></td><td>'+pill(s.enabled?"定时启用":"已暂停")+
      '<br><small>'+esc(s.last_status)+'</small></td><td>'+
      button("edit-source",s.source_id,"设置")+(s.source_type==="manual" ? button("manual-check",s.source_id,"登记已检查") :
      button("probe",s.source_id,"检查")+button("run",s.source_id,"立即采集")+button("toggle",s.source_id,s.enabled?"暂停":"启用"))+
      (s.source_type==="manual" ? button("manual-intake",s.source_id,"录入材料") : "")+
      '</td></tr>').join("")+'</tbody></table></div></div>'+
    '<div class="card"><details><summary>各类信源适合核查什么</summary><dl class="role-guide">'+roles().map(([key,label])=>{
      const role=state.registry.roles[key];return '<div><dt>'+esc(label)+'</dt><dd>'+esc(role.purpose)+'。'+esc(role.cross_check)+'。</dd></div>';
    }).join("")+'</dl></details></div>'+
    '<div class="card"><h2>近期运行</h2><div class="wrap"><table><thead><tr><th>来源</th><th>开始时间</th><th>状态</th>'+
    '<th>发现 / 新增 / 去重</th><th>说明</th></tr></thead><tbody>'+
    (runRows.join("")||'<tr><td colspan="5">暂无采集运行。可先检查一个核心入口。</td></tr>')+'</tbody></table></div></div>';
}

function show(title, content) {
  detail.innerHTML = '<div class="detail-head"><h2>'+esc(title)+'</h2>'+button("close","1","关闭")+'</div><p id="dialog-feedback" role="status"></p>'+content;
  if (!dialog.open) dialog.showModal();
}

function field(name,label,value="",type="text") {
  return '<label>'+esc(label)+'<input name="'+name+'" type="'+type+'" value="'+esc(value)+'"></label>';
}

function chooser(name,label,values,selected) {
  return '<label>'+esc(label)+'<select name="'+name+'">'+options(values,selected)+'</select></label>';
}

function sourceForm(s={}) {
  state.currentSource=s;
  show(s.source_id ? "编辑信息源" : "新增信息源",'<form id="source-form"><div class="grid2">'+
    field("name","发布方与栏目",s.name)+chooser("group_key","来源分类",groups(),s.group_key||"other")+
    chooser("source_type","采集方式",[["listing","栏目页"],["rss","RSS / Atom"],["url","单页"],["arxiv","arXiv 检索"],
      ["releases","GitHub 发布接口"],["edgar","EDGAR 公司申报接口"],["manual","人工核查"]],s.source_type||"listing")+
    field("url_or_query","入口网址或查询词",s.url_or_query)+field("cron_expr","北京时间 Cron",s.cron_expr ?? "0 9 * * 5")+
    field("daily_cap","每日新增上限",s.daily_cap || 20,"number")+field("path_prefix","限制采集路径",s.path_prefix||"/")+
    field("keywords","关键词，逗号分隔",(s.keywords||[]).join("，"))+field("region","地区",s.region)+
    field("disclosure_until","财报密集披露期截止日",s.disclosure_until,"date")+'</div>'+
    '<p class="sub">核心投资机构示例：0 9 * * 1,4。留空仅用于不定时的人工来源。</p>'+
    '<label><span><input style="width:auto" name="enabled" type="checkbox" '+(s.enabled?"checked":"")+'> 启用后台更新</span></label>'+
    '<button type="submit">保存入口</button></form>');
}

function manualForm(sourceId) {
  show("录入公开材料",'<form id="manual-form"><div class="grid2">'+
    chooser("source_id","来源入口",state.registry.items.map(item=>[item.source_id,item.name]),sourceId)+
    field("title","材料标题")+field("url","公开原文网址","","url")+field("published_at","发布日期（可空）","","date")+
    chooser("level","此次保存的内容",[["body","可定位的正文或正文摘录"],["metadata","摘要或待核线索"]],"body")+
    chooser("topic","研究问题",[[0,"由文库初筛"],...topics()],state.query.topic||state.selectedTopic)+'</div>'+
    '<label>可读内容<textarea name="text" rows="9" required></textarea></label><p class="sub">录入后保留原文链接和材料版本。正文可进入待提炼队列。</p>'+
    '<button>保存材料</button></form>');
}

function libraryFilters() {
  const q = state.query;
  return '<form class="filters" id="library-form">'+field("q","关键词",q.q)+
    chooser("group","来源类型",[["","全部"],...groups()],q.group)+
    chooser("role","证据角色",[["","全部"],...roles()],q.role)+
    chooser("topic","研究问题",[["","全部"],...topics()],q.topic)+
    chooser("state","材料状态",[["","全部"],["metadata","摘要或线索"],["body","正文"],...Object.entries(reviewLabels)],q.state)+
    chooser("asset","资产",[["","全部"],...["技术","人才","数据","渠道","资本","组织"].map(v=>[v,v])],q.asset)+
    chooser("phase","生命周期",[["","全部"],...["机会识别","技术构建","任务验证","商业化","扩张与复盘"].map(v=>[v,v])],q.phase)+
    field("region","地区",q.region)+field("start","起始日",q.start,"date")+field("end","截止日",q.end,"date")+
    '<button>筛选</button></form>';
}
const queryString = q => new URLSearchParams(Object.entries(q).filter(([,v])=>v!=="" && v!=null)).toString();

async function renderLibrary() {
  const items=await api("/source-library?"+queryString({...state.query,offset:state.offset}));
  const rows=items.items.map(row=>'<tr><td>'+button("doc",row.id,row.title)+'</td><td>'+
    esc(row.published_at||row.saved_at.slice(0,10))+'</td><td>'+esc("v"+row.version)+" · "+esc(row.format.toUpperCase())+'</td><td>'+
    pill(reviewLabels[row.state] || (row.kind==="body"?"可读正文":"摘要或线索"))+'</td><td>'+
    (row.details.topics||[]).map(n=>pill(state.registry.topics[n-1])).join("")+'</td></tr>');
  const exportURL=base+"/source-library/export?"+queryString(state.query);
  panel.innerHTML='<div class="card">'+libraryFilters()+'<div class="actions"><strong>匹配 '+esc(items.total)+' 项版本</strong>'+
    button("manual-intake","any","录入公开材料",false)+
    '<a class="button secondary" href="'+esc(exportURL)+'">导出当前筛选 ZIP</a></div><div class="wrap"><table>'+
    '<thead><tr><th>文献</th><th>日期</th><th>版本</th><th>状态</th><th>分类线索</th></tr></thead><tbody>'+
    (rows.join("")||'<tr><td colspan="5">当前筛选没有材料。</td></tr>')+'</tbody></table></div>'+
    '<div class="actions"><button class="secondary" data-page="previous" '+(state.offset?"":"disabled")+'>上一页</button>'+
    '<button class="secondary" data-page="next" '+(state.offset+30<items.total?"":"disabled")+'>下一页</button></div></div>';
}

const draftFields=[["question","具体问题"],["claim","主要论点"],["argument","论证与证据"],["mechanism","作用机制"],
  ["preconditions","成立前提"],["invalidation","失效条件"],["quote","逐字原文摘录"],["locator","章节或图表"],
  ["design","研究设计或资料类型（可选）"],["scope","样本、期间与指标（可选）"],["alternative","其他可能解释（可选）"]];

function graph(p) {
  if (!p.claim) return "";
  return '<div class="graph" aria-label="三层 HLG"><div><strong>T3 战略问题</strong>'+esc(p.question)+
    '</div><div><strong>T2 机制与论点</strong>'+esc(p.claim)+'<p class="sub">'+esc(p.mechanism)+
    '</p></div><div><strong>T1 · '+esc(relations[p.relation_type] || "一线证据")+
    '</strong><blockquote>'+esc(p.quote)+'</blockquote><small>'+esc(p.locator)+'</small></div></div>'+
    (p.anchor ? '<p><b>关联的已有结论</b>　'+esc(p.anchor.headline)+' · v'+esc(p.anchor.version_no)+'</p>' : '')+
    '<p><b>论证</b>　'+esc(p.argument)+'</p><p><b>前提</b>　'+esc(p.preconditions)+'</p><p><b>失效条件</b>　'+esc(p.invalidation)+'</p>'+
    [["材料怎样得出结论",p.design],["结论适用范围",p.scope],["其他解释",p.alternative]].filter(([,value])=>value)
      .map(([label,value])=>'<p><b>'+label+'</b>　'+esc(value)+'</p>').join("");
}

async function renderReviews() {
  const res=await api("/source-review");
  panel.innerHTML='<div class="card"><h2>本周变化</h2><p>新增 '+esc(state.registry.summary.new_versions)+
    ' 项，材料线索 '+esc(state.registry.summary.leads || 0)+' 项，反例候选 '+esc(state.registry.summary.challenges)+' 项。</p></div>'+
    '<div class="card"><h2>证据审阅</h2><div class="wrap"><table><thead><tr><th>材料</th><th>状态</th><th>候选立场</th><th>查看</th></tr></thead><tbody>'+
    (res.items.map(row=>'<tr><td>'+esc(row.title)+'</td><td>'+pill(reviewLabels[row.state])+'</td><td>'+
      esc(relations[row.payload.relation_type] || "待提炼")+'</td><td>'+button("doc",row.version_id,"原文与 HLG")+'</td></tr>').join("")||
      '<tr><td colspan="4">暂无待审材料。通过检查并采集到正文后，相关材料会进入队列。</td></tr>')+
    '</tbody></table></div></div><div class="card"><h2>图谱示例 · AI 任务生产率</h2>'+
    '<div class="graph"><div><strong>T3 战略问题</strong>哪些任务适合部署 AI 助手？</div>'+
    '<div><strong>T2 机制与论点</strong>任务、人员经验与复核条件可能改变收益。</div>'+
    '<div><strong>T1 一线证据</strong>'+button("find","Generative AI at Work","客服助手：每小时解决量")+
    ' '+button("find","Measuring the Impact","成熟开源仓库：完成用时")+'</div></div>'+
    '<p class="sub">两项研究的任务、人群和指标不同。点击材料继续读原文。</p></div>';
}

async function openDocument(id) {
  const row=await api("/source-library/"+encodeURIComponent(id));
  const review=row.review;
  let reviewHtml="";
  if (review) {
    const rid=review.id;
    const p=review.payload;
    reviewHtml='<h3>证据与 HLG '+pill(reviewLabels[review.state])+'</h3>'+graph(p);
    if (["needs_analysis","pending"].includes(review.state)) {
      const anchors=await api("/source-review/anchors");
      reviewHtml+='<div class="actions">'+button("review-action",rid+":analyze","提炼候选")+
        (review.state==="pending" ? button("review-action",rid+":approve","确认入图",false) : "")+
        button("review-action",rid+":reject","驳回")+'</div><details><summary>填写或修订候选证据</summary>'+
        '<form data-draft="'+esc(rid)+'"><div class="grid2">'+chooser("topic","研究问题",topics(),p.topic)+
        chooser("relation_type","证据立场",Object.entries(relations),p.relation_type)+
        chooser("anchor_block","关联已有结论（可选）",[["","暂不关联"],...anchors.items.map(item=>
          [item.block_id,item.topic+" · "+item.headline.slice(0,110)])],p.anchor?.block_id)+
        draftFields.map(([name,label])=>'<label>'+label+'<textarea name="'+name+'">'+esc(name==="locator" ? (p[name]||"").split(" · ").at(-1) : p[name])+
          '</textarea></label>').join("")+'</div><button>保存待审草案</button></form></details>';
    } else if (review.state==="approved") {
      reviewHtml+=button("review-action",rid+":rollback","回滚入图");
    } else if (review.state==="rolled_back") {
      reviewHtml+=button("review-action",rid+":approve","重新确认入图");
    }
    reviewHtml+=button("review-history",rid,"查看审阅记录");
  }
  const classification='<details class="doc-classification"><summary>校对研究分类 · '+esc(row.details.classification||"未核对")+
    '</summary><form data-topic-form="'+esc(id)+'"><fieldset><legend>这份资料与哪些研究问题相关？</legend><div class="topic-checks">'+
    topics().map(([value,name])=>'<label><input type="checkbox" name="topic" value="'+value+'" '+
      ((row.details.topics||[]).includes(value)?"checked":"")+'> '+esc(name)+'</label>').join("")+
    '</div></fieldset><button>确认分类</button></form></details>';
  show(row.title,'<div class="actions">'+pill("版本 "+row.version)+pill(row.details.source_type)+documentLink(row.url)+
    (row.raw_sha?'<a href="'+base+'/source-library/'+encodeURIComponent(id)+'/original">下载原件</a>':"")+
    '</div><p>同一材料版本 '+row.versions.map(v=>button("doc",v.id,"v"+v.version)).join(" ")+'</p>'+
    (row.versions.length>1 ? '<form class="filters" data-compare-form="'+esc(id)+'">'+
      chooser("previous","与当前 v"+row.version+" 比较",row.versions.filter(v=>v.id!==id).map(v=>
        [v.id,"v"+v.version+(v.published_at?" · "+v.published_at:"")]),row.versions.find(v=>v.version===row.version-1)?.id)+
      '<button type="submit" class="secondary">查看差异</button></form>' : '')+
    classification+reviewHtml+'<h3>可读文本</h3><pre class="snippet">'+esc(row.text_body || "当前材料仅保留来源入口。")+'</pre>');
  dialog.dataset.documentId=id;
}

async function openComparison(id, previous) {
  const result=await api('/source-library/'+encodeURIComponent(id)+'/compare?'+queryString({previous}));
  const diff=result.lines.map(line=>'<div class="'+(line.startsWith('+')?'added':line.startsWith('-')?'removed':'neutral')+
    '">'+esc(line)+'</div>').join("");
  show('正文对照 · v'+result.base+' → v'+result.target,
    '<div class="actions">'+pill('增加文本以 + 标示')+pill('删除文本以 − 标示')+button("doc",id,"打开目标版本")+'</div>'+
    (result.truncated?'<p class="sub">差异预览有长度限制。完整内容请打开两个版本核对。</p>':'')+
    '<div class="snippet differences">'+(diff || (result.body_equal?'两版可读正文相同。可继续核对原件、格式和出处。':'预览范围内未显示差异。'))+'</div>'+
    '<h3>已有判断</h3>'+(result.affected.length?'<ul class="impact-list">'+result.affected.map(item=>'<li>v'+
      esc(item.version)+' 曾用于判断「'+esc(item.claim)+'」</li>').join("")+'</ul>':'<p class="sub">未发现引用较早版本的已入图判断。</p>'));
}

async function routeClick(e) {
  const el=e.target.closest("button");
  if (!el) return;
  const d=el.dataset;
  if (el.id==="refresh") return refresh();
  if (d.view) {
    document.querySelectorAll("[data-view]").forEach(b=>b.setAttribute("aria-pressed",String(b===el)));
    state.view=d.view;
    return refresh();
  }
  if (d.close) return dialog.close();
  if (d.researchTopic) {
    state.selectedTopic=Number(d.researchTopic);
    renderCoverage();
    panel.querySelector('[data-research-topic="'+state.selectedTopic+'"]').focus();
    return;
  }
  if (d.browseTopic || d.browseRole) {
    const [topic,role]=(d.browseRole || d.browseTopic).split(":");
    state.query={topic,role}; state.offset=0;
    document.querySelector('[data-view="library"]').click();
    return;
  }
  if (d.compare) return openComparison(...d.compare.split(":"));
  if (d.manualIntake) return manualForm(d.manualIntake);
  if (d.editSource) return sourceForm(state.registry.items.find(s=>s.source_id===d.editSource));
  if (d.probe || d.run) {
    el.disabled=true;
    banner(d.probe?"正在检查来源…":"正在采集来源…");
    try {
      const res=await post("/sources/"+encodeURIComponent(d.probe || d.run)+(d.probe?"/probe":"/run-now"));
      banner(res.warning || "发现 "+res.fetched+" 项，新增 "+res.added+" 项，去重 "+res.duplicates+" 项。");
      await refresh();
    } finally { el.disabled=false; }
    return;
  }
  if (d.toggle) {
    const source=state.registry.items.find(s=>s.source_id===d.toggle);
    await post("/sources",{...source,enabled:!source.enabled});
    return refresh();
  }
  if (d.manualCheck) {
    await post("/sources/"+encodeURIComponent(d.manualCheck)+"/manual-review");
    banner("已登记人工核查。");
    return refresh();
  }
  if (d.doc) return openDocument(d.doc);
  if (d.find) {
    state.query={q:d.find}; state.offset=0;
    document.querySelector('[data-view="library"]').click();
    return;
  }
  if (d.page) {
    state.offset=Math.max(0,state.offset+(d.page==="next"?30:-30));
    return renderLibrary();
  }
  if (d.reviewAction) {
    const [rid,action]=d.reviewAction.split(":");
    await post("/source-review/"+encodeURIComponent(rid)+"/"+action);
    banner("已保存证据审阅状态。");
    await refresh();
    return openDocument(dialog.dataset.documentId);
  }
  if (d.reviewHistory) {
    const res=await api("/source-review/"+encodeURIComponent(d.reviewHistory)+"/history");
    const old=detail.querySelector(".history");
    if (old) old.remove();
    const list=document.createElement("div");
    list.className="history";
    list.innerHTML="<h3>审阅历史</h3>"+res.items.map(h=>"<p>"+esc(localTime(h.at))+" · "+
      esc({draft:"保存草案",approve:"确认入图",reject:"驳回",rollback:"回滚"}[h.action] || h.action)+" "+esc(h.note)+"</p>").join("");
    detail.prepend(list);
  }
}

document.addEventListener("click",e=>routeClick(e).catch(error=>banner(error.message)));
document.addEventListener("change",e=>{
  if (e.target.id==="source-group") {
    state.sourceGroup=e.target.value;
    renderSources();
  }
});
document.addEventListener("submit",async e=>{
  e.preventDefault();
  const form=e.target;
  const data=Object.fromEntries(new FormData(form));
  try {
    if (form.id==="source-form") {
      await post("/sources",{...state.currentSource,...data,enabled:Boolean(data.enabled),
        daily_cap:Number(data.daily_cap),keywords:data.keywords.split(/[,，]/).map(x=>x.trim()).filter(Boolean),
        track_ids:state.currentSource.track_ids || ["ai","studio","ai4m"]});
      dialog.close();
      await refresh();
    }
    if (form.id==="library-form") {
      state.query=data; state.offset=0;
      await renderLibrary();
    }
    if (form.id==="manual-form") {
      data.topic=Number(data.topic);
      data.published_at=data.published_at || null;
      const result=await post("/source-library/intake",data);
      banner(result.duplicate ? "已有相同内容，已关联这次来源。" : "已保存新材料。可在详情查看正文与论证草案。");
      await refresh();
      await openDocument(result.version_id);
    }
    if (form.dataset.compareForm) await openComparison(form.dataset.compareForm,data.previous);
    if (form.dataset.topicForm) {
      const selected=new FormData(form).getAll("topic").map(Number);
      await post("/source-library/"+encodeURIComponent(form.dataset.topicForm)+"/topics",{topics:selected});
      await refresh();
      await openDocument(form.dataset.topicForm);
      banner("分类已确认，研究覆盖统计已更新。");
    }
    if (form.dataset.draft) {
      data.topic=Number(data.topic);
      await post("/source-review/"+encodeURIComponent(form.dataset.draft)+"/draft",data);
      await refresh();
      await openDocument(dialog.dataset.documentId);
    }
  } catch(error) { banner(error.message); }
});
refresh().catch(error=>banner(error.message));
