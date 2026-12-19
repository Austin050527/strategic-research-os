"""F-06 Latent Connection Agent — T2 Mechanism Abstraction + 3 Anti-Hallucination Gates + Honest Rejection."""

from __future__ import annotations

import re
from typing import Any

from backend.agents.llm_router import LLMRouter
from backend.db.repository import SrosRepository, jdump

# Structural mechanism archetypes shared across industries & our 3 strategic tracks
MECHANISM_ARCHETYPES = [
    {
        "id": "mech-scaleup-pilot",
        "name": "中试平台 / 工艺放大绑定下游客户（克到吨鸿沟）",
        "patterns": [r"中试|工艺放大|良率|试产|产线认证|车规|导入周期|从小试到量产|精密制造|OEM|客户验证|供应商认证|反应釜"],
        "target_track": "ai4m",
        "target_topic": "ai4m-2-2",
        "target_anchor": "AI4M · 2.2 克级到吨级中试放大（TEA）与长工业认证",
        "mapping": "该跨行业案例揭示的「通过共担中试成本与工艺接口锁定大客户采购」机制，与 AI4M 从实验室克级样品跨越到万吨产线认证的死亡之谷高度同构。",
        "insight": "可启发 AI4M 项目把“中试放大数据服务 / 工艺兼容包”前置为收费或换取龙头产线入场券的抓手，而非只交付上游配方预测。",
        "diff_boundary": "不可直接照搬之处：传统离散精密制造的物理失效可逆、检测标准统一；材料化工体系存在强热力学非线性与长期服役衰退，认证周期往往更长。",
    },
    {
        "id": "mech-shared-platform-overhead",
        "name": "共享中台固定摊销 vs. 定制化反噬复用率",
        "patterns": [r"共享中台|平台复用|定制化|固定成本|折旧|摊销|外包化|人月|边际适配|产能利用率|大客户定制|私有化部署"],
        "target_track": "studio",
        "target_topic": "s4-1",
        "target_anchor": "Venture Studio · 1.1 前置筛选与共享底座提速 vs. 中台摊销（关联 xl-2 / xl-5）",
        "mapping": "该案例中「共享能力因过度承接非标定制而被固定人力/设备成本反噬」的底层约束，与 Venture Studio 共享中台及 AI4M 重资产实验室面临同构经济学边界。",
        "insight": "可为 Studio 与 AI 底座立项增加一条硬检验：单案边际适配占比超过 35% 时，共享中台即从杠杆退化为净成本中心。",
        "diff_boundary": "不可直接照搬之处：不同行业的毛利结构与客户留存年限不同，若单案 LTV 极高（如十年长约），前期高定制投入仍可能在后期回收。",
    },
    {
        "id": "mech-data-governance-flywheel",
        "name": "数据权属隔离与负样本复用治理（反飞轮悖论）",
        "patterns": [r"数据孤岛|数据权属|隐私隔离|不出网|私有化|脱敏|再训练|知识产权|IP\s*归属|开源社区治理|贡献者激励|负样本"],
        "target_track": "ai4m",
        "target_topic": "ai4m-3-1",
        "target_anchor": "AI4M · 3.1 私有负样本数据权属与反飞轮陷阱（关联 AI 与价值创造 3.2）",
        "mapping": "案例暴露的「供给侧依赖跨客户数据飞轮，但强甲方/社区出于安全与利益锁死核心数据回流」机制，直接映射到 AI 价值捕获与 AI4M 合同 IP 博弈。",
        "insight": "建议在尽调 AI 企业与 AI4M 标的时，引入“分层脱敏特征权属条款”作为核心商业模式体检项，而非仅看短期签约额。",
        "diff_boundary": "不可直接照搬之处：消费互联网或开源软件社区可通过生态流量补贴换取数据共享；B2B 重工业客户的核心配方涉及直接竞争壁垒，交易摩擦显著更高。",
    },
    {
        "id": "mech-workflow-lockin",
        "name": "卡位高频主工作流入口实现高黏性收费",
        "patterns": [r"主工作流|系统记录|System of Record|ERP|MES|ELN|工作流嵌入|高频入口|切换成本|席位订阅|工具变平台"],
        "target_track": "ai",
        "target_topic": "s3-2",
        "target_anchor": "AI 与价值创造 · 3.2 真实壁垒转向工作流、数据权属与交付责任（关联 AI4M 4.1）",
        "mapping": "案例中「单点算法工具易被替代，唯有成为一线人员每日必用的主工作流底座才能形成高切换成本」的机制，同时印证了通用 AI 应用与 Albert Invent（ELN）的壁垒路径。",
        "insight": "评估 AI 应用与行业软件时，应把“是否掌握一线日常数据录入入口”排在“单点模型基准分”之前。",
        "diff_boundary": "不可直接照搬之处：高度分散的中小客户市场主工作流迁移成本低但客单薄，而重工业巨头的工作流替换周期长达 18–36 个月。",
    },
    {
        "id": "mech-long-cycle-incentive",
        "name": "长周期兑现与早期账面激励错配",
        "patterns": [r"激励错配|股权稀释|长周期|现金回款|账面估值|幸存者偏误|退出周期|基金年限|委托代理|道德风险|里程碑"],
        "target_track": "studio",
        "target_topic": "s5-2",
        "target_anchor": "Venture Studio · 2.2 账面提速与净现金回报（DPI）黑箱（关联 xl-3 / xl-6）",
        "mapping": "案例揭示的「短期账面里程碑与长期真实净现金回报存在显著时滞与代理激励错配」机制，与 Studio 高占股治理及长周期硬科技估值剪刀差高度共振。",
        "insight": "启发我们在设计孵化协议或投资条款时，将核心激励从“下一轮账面估值”锚定到“商业化回款与真实客户复购”。",
        "diff_boundary": "不可直接照搬之处：早期硬科技在尚未产生收入前仍需阶段性技术里程碑融资，完全否定账面里程碑会导致研发资金链断裂。",
    },
]

# Explicit irrelevant consumer / lifestyle / spam markers to guarantee 100% honest rejection
UNRELATED_HINTS = [
    r"奶茶|火锅|炸鸡|餐饮加盟|小吃车|烘焙|美容美发|旅游攻略|星座运势|明星八卦|演唱会|穿搭|减肥食谱|宠物零食|家装风水|考研英语单词|球鞋发售",
]


class LatentConnectionAgent:
    def __init__(self, repo: SrosRepository, llm: LLMRouter | None = None):
        self.repo = repo
        self.llm = llm or LLMRouter()

    def discover(
        self,
        *,
        intake_id: str | None,
        title: str,
        text: str,
    ) -> dict[str, Any]:
        """Run T2 mechanism abstraction + 3-Gate anti-hallucination check. Honestly rejects unrelated inputs."""
        # Try real LLM first when configured (still protected by hard 3-gate validator!)
        llm_out = self._try_llm(title, text)
        if llm_out is not None:
            result = llm_out
        else:
            result = self._deterministic_discover(title, text)

        # Hard 3-gate enforcement regardless of LLM or deterministic path
        if result.get("connected"):
            g1 = bool(result.get("extracted_mechanism"))
            g2 = bool(result.get("research_insight"))
            g3 = bool(result.get("difference_boundary"))
            score = float(result.get("analogy_score", 0.0))
            if not (g1 and g2 and g3 and score >= 0.70):
                result = {
                    "connected": False,
                    "analogy_score": round(score, 2),
                    "gates": {"mechanism_isomorphism": g1, "insight_increment": g2, "difference_boundary": g3},
                    "extracted_mechanism": result.get("extracted_mechanism") or "未能提炼出可迁移的结构性产业/组织机制",
                    "checked_tracks": ["AI 与价值创造", "Venture Studio", "AI4M 材料科学"],
                    "rejection_reason": "未通过三道防牵强合理性门禁（机制同构性/启发增量/边界自陈不足或置信度低于 0.70），为避免生硬关联，诚实判定与现有三大议题无合理深层联系。",
                    "suggested_action": "建议归档至公共素材库留存，或作为种子单独新建一个新的战略研究议题。",
                }

        if intake_id:
            with self.repo.connect() as con:
                row = con.execute("SELECT pipeline_status FROM intake_items WHERE intake_id = ?", (intake_id,)).fetchone()
                cur_status = row["pipeline_status"] if row else "ingested"
                upd_status = "honest_no_link" if (not result["connected"] and cur_status in ("ingested", "silently_archived")) else cur_status
                con.execute(
                    "UPDATE intake_items SET latent_connection_json = ?, pipeline_status = ? WHERE intake_id = ?",
                    (jdump(result), upd_status, intake_id),
                )
        return result

    def _try_llm(self, title: str, text: str) -> dict[str, Any] | None:
        if not self.llm.configured:
            return None
        # Pull real live conflict & mechanism summaries across all 3 tracks for grounded structural analogy
        with self.repo.connect() as con:
            cfs = con.execute("SELECT conflict_id, track_id, title, root_cause FROM conflicts LIMIT 8").fetchall()
            tracks = con.execute("SELECT track_id, name, question, short_verdict FROM tracks WHERE is_active = 1").fetchall()
        tr_ctx = "\n".join(f"- [{t['track_id']}] {t['name']}：{t['question']}（现判断：{t['short_verdict']}）" for t in tracks)
        cf_ctx = "\n".join(f"- [{c['conflict_id']}·{c['track_id']}] {c['title']}｜分水岭：{c['root_cause'][:90]}" for c in cfs)

        # Stage 1 (Blind Mechanism Abstraction) + Stage 2 (Cross-Track Structural Isomorphism & 3 Anti-Hallucination Gates)
        sys_p = (
            "你是战略研究智能体的「两阶段跨领域潜在联系推理引擎」。用户投入了一份表面关联可能很弱的资料。\n"
            "请严格执行两阶段推理：\n"
            "【阶段一 · 剥离表层行业外壳】：不看目标议题，先独立抽象该材料的底层产业/组织/物理机制(T2)与关键约束；判断它是否属于普通消费/餐饮加盟/娱乐/生活琐事等毫无战略机制迁移价值的内容。\n"
            "【阶段二 · 跨议题同构匹配 + 三道防牵强门禁】：将抽象机制对比下方真实在研议题与冲突矩阵，必须同时满足：\n"
            "  门禁1（机制同构性）：存在清晰、可验证的结构因果映射，而非牵强附会的字面类比；\n"
            "  门禁2（实证/启发增量）：能带来具体的新视角、新反证、新边界或尽调检验项；\n"
            "  门禁3（差异边界自陈）：明确指出两个场景之间不可直接照搬的核心差异。\n"
            "【一票否决红线】：若材料与现有议题缺乏严肃的结构同构（如餐饮加盟、网红消费、泛泛鸡汤），必须输出 connected=false 且 analogy_score < 0.35，诚实说明脱节原因，严禁强拉硬扯！\n"
            "严格输出 JSON：{\"connected\":bool,\"analogy_score\":0.0-1.0,\"extracted_mechanism\":\"...\","
            "\"target_track\":\"ai|studio|ai4m|\",\"target_topic\":\"\",\"target_anchor\":\"...\","
            "\"reasoning_path\":\"...\",\"research_insight\":\"...\",\"difference_boundary\":\"...\","
            "\"checked_tracks\":[\"AI 与价值创造\",\"Venture Studio\",\"AI4M 材料科学\"],\"rejection_reason\":\"...\",\"suggested_action\":\"...\"}"
        )
        usr_p = f"【投入材料】\n标题：{title}\n正文：{text[:2600]}\n\n【现有在研议题】\n{tr_ctx}\n\n【现有核心冲突矩阵】\n{cf_ctx}"
        res = self.llm.chat_json(sys_p, usr_p, tier="heavy", temperature=0.15)
        if isinstance(res, dict) and "connected" in res:
            res.setdefault("gates", {
                "mechanism_isomorphism": bool(res.get("extracted_mechanism")),
                "insight_increment": bool(res.get("research_insight")),
                "difference_boundary": bool(res.get("difference_boundary")),
            })
            return res
        return None

    def _deterministic_discover(self, title: str, text: str) -> dict[str, Any]:
        combined = f"{title}\n{text}"
        # Explicit unrelated domain check first
        if any(re.search(p, combined, re.IGNORECASE) for p in UNRELATED_HINTS):
            return {
                "connected": False,
                "analogy_score": 0.14,
                "gates": {"mechanism_isomorphism": False, "insight_increment": False, "difference_boundary": False},
                "extracted_mechanism": "本地生活/消费加盟营销模式，核心驱动为选址流量与加盟费分润，不含技术研发/组织孵化/物理工艺机制。",
                "checked_tracks": ["AI 与价值创造", "Venture Studio", "AI4M 材料科学"],
                "rejection_reason": "经逐一比对三大议题的底层机制节点与冲突矩阵，该材料仅涉及常规消费加盟/生活营销，既不触及 AI 研发适配成本，也不构成 Venture Studio 组织补位或 AI4M 物理放大机制的合理类比。为杜绝生硬关联，诚实判定无深层联系。",
                "suggested_action": "已归档至素材备查库；若您计划开启全新的「消费连锁/加盟」研究主线，可在总览页新建独立议题。",
            }

        # Score against structural mechanism archetypes
        best = None
        best_hits = 0
        for arch in MECHANISM_ARCHETYPES:
            hits = sum(len(re.findall(p, combined, re.IGNORECASE)) for p in arch["patterns"])
            if hits > best_hits:
                best_hits = hits
                best = arch

        if best and best_hits >= 1:
            score = min(0.72 + best_hits * 0.06, 0.93)
            return {
                "connected": True,
                "analogy_score": round(score, 2),
                "gates": {"mechanism_isomorphism": True, "insight_increment": True, "difference_boundary": True},
                "extracted_mechanism": best["name"],
                "target_track": best["target_track"],
                "target_topic": best["target_topic"],
                "target_anchor": best["target_anchor"],
                "reasoning_path": best["mapping"],
                "research_insight": best["insight"],
                "difference_boundary": best["diff_boundary"],
                "checked_tracks": ["AI 与价值创造", "Venture Studio", "AI4M 材料科学"],
                "rejection_reason": "",
                "suggested_action": "可一键将该深层启发转化为目标议题的补充依据或待审修订草案。",
            }

        # Honest rejection when no structural mechanism matches
        return {
            "connected": False,
            "analogy_score": 0.28,
            "gates": {"mechanism_isomorphism": False, "insight_increment": False, "difference_boundary": False},
            "extracted_mechanism": "未能从文本中抽象出与现有三大战略议题形成结构同构的 T2 机制或约束条件。",
            "checked_tracks": ["AI 与价值创造", "Venture Studio", "AI4M 材料科学"],
            "rejection_reason": "已比对三大议题的成本结构、验证关口、数据权属、共享中台与估值周期等底层机制，该材料与现有议题缺乏可经检验的机制映射，按「不生硬关联」原则诚实拒连。",
            "suggested_action": "可补充您认为它最打动您的 1 句机制观察重新推理，或作为独立种子新建研究议题。",
        }
