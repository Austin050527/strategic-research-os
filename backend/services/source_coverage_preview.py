"""Export a portable read-only view of the source strategy and coverage."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.db.repository import SrosRepository
from backend.services.source_system import SourceSystem

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SR-OS 信源体系与研究缺口</title>
<style>__STYLE__</style>
<div class="layout"><header><b>Strategic Research OS</b><span>离线预览 · 信源体系第二版</span></header>
<main><h1>信源体系与研究缺口</h1>
<p class="intro">点选研究问题，查看应该找什么资料、目前有哪些线索、怎样核对证据。</p>
<div id="metrics" class="metrics"></div>
<p class="sub">统计使用已导入的目录和规则标签。实际采集状态和人工确认以工作台为准。</p>
<section class="coverage-layout"><nav class="card research-list" id="topics" aria-label="16 类研究问题"></nav>
<article class="card research-guide" id="guide"></article></section>
<section class="card"><h2>从新材料到 HLG 更新</h2>
<div class="graph"><div><strong>T3 · 研究问题</strong>同一任务部署 AI 后，净产出怎样变化？</div>
<div><strong>T2 · 机制与判断</strong>把任务提速放进完整交付流程，核对质量、复核和返工，再判断净收益。</div>
<div><strong>T1 · 证据与边界</strong>客服每小时解决量、代码任务完成量和开源仓库任务用时分别核对，保留各自的任务、指标与比较组。</div></div>
<p>新版本涉及已引用材料时，工作台提示复核并提供正文差异。研究员确认后再更新图谱关系。</p></section>
</main></div>
<script type="application/json" id="snapshot">__DATA__</script>
<script>
const snapshot=JSON.parse(document.getElementById("snapshot").textContent);
const esc=value=>String(value??"").replace(/[&<>"']/g,char=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
const topicList=document.getElementById("topics");
const panel=document.getElementById("guide");
const styles={listing:"栏目监控",url:"页面监控",manual:"人工核查",edgar:"法定披露接口",releases:"正式版本接口",rss:"订阅"};
document.getElementById("metrics").innerHTML=[[snapshot.total,"登记来源"],[snapshot.files,"历史文件"],
  [snapshot.topics.length,"研究问题"],[Object.keys(snapshot.roles).length,"证据角色"]]
  .map(([n,label])=>'<div class="metric"><b>'+esc(n)+'</b><span>'+esc(label)+'</span></div>').join("");
topicList.innerHTML=snapshot.topics.map(t=>'<button type="button" data-topic="'+t.id+'">'+String(t.id).padStart(2,"0")+
  ' '+esc(t.name)+'</button>').join("");
function display(id){
  const t=snapshot.topics.find(item=>item.id===id);
  topicList.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.topic)===id)));
  const rows=t.roles.map(key=>{
    const role=snapshot.roles[key], c=t.coverage[key];
    return '<tr><td><b>'+esc(role.label)+'</b></td><td>'+esc(role.purpose)+'<br><small>'+esc(role.cross_check)+
      '</small></td><td><span class="tag '+(c.body?'':'warn')+'">'+(c.body?c.body+' 项可读正文':'待补正文')+
      '</span>'+(c.lead?' <span class="tag">'+c.lead+' 项仅线索</span>':'')+'</td></tr>';
  });
  const sources=t.sources.map(id=>snapshot.sources[id]).filter(Boolean)
    .map(s=>'<li><a href="'+esc(s.url)+'" target="_blank" rel="noopener">'+esc(s.name)+'</a> <small>'+
      esc(styles[s.type]||"按需")+'</small></li>');
  panel.innerHTML='<div class="section-kicker">研究问题 '+String(id).padStart(2,"0")+'</div><h2>'+esc(t.question)+'</h2>'+
    '<p>'+esc(t.acquire)+'</p><p class="limit">'+esc(t.boundary)+'</p><h3>优先补证</h3>'+
    '<div class="wrap"><table class="guide-table"><thead><tr><th>证据角色</th><th>用途与核查点</th><th>库内覆盖</th>'+
    '</tr></thead><tbody>'+rows.join("")+'</tbody></table></div><p class="sub">每组按独立文献计数，多个版本只计一次。</p>'+
    '<h3>推荐入口</h3><ul class="source-chips">'+sources.join("")+'</ul>';
}
topicList.onclick=event=>{const button=event.target.closest("[data-topic]"); if(button) display(Number(button.dataset.topic));};
display(6);
</script></html>
"""


def render(system):
    package = system.coverage()
    registry = system.dashboard()
    data = {key:package[key] for key in ("roles", "topics")}
    data["total"] = len(registry["items"])
    data["files"] = registry["summary"]["archived_files"]
    data["sources"] = {
        row["source_id"]: {"url": row["url_or_query"], "name": row["name"], "type": row["source_type"]}
        for row in registry["items"] if row["url_or_query"].startswith(("https://","http://"))
    }
    style = (ROOT/"frontend/styles/source-center.css").read_text(encoding="utf-8-sig")
    payload = json.dumps(data,ensure_ascii=False).replace("<","\\u003c")
    return TEMPLATE.replace("__STYLE__", style).replace("__DATA__",payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args=parser.parse_args()
    if not args.db.is_file():
        parser.error("须提供已有数据库")
    src=SourceSystem(SrosRepository(args.db))
    src.setup()
    args.output.write_text(render(src),encoding="utf-8")
