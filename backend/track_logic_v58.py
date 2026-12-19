"""SR-OS v5.8 — Logic Restructure Overlay for Track #1 (AI 与价值创造) and Track #2 (Venture Studio).

目的：在不删除任何既有子题、论据块、假设与分歧的前提下，按「金字塔原理 + 议题树」重新梳理两大研究：
  1. 议题总问题改为单一、可证伪、带决策指向的问题；总结论直接回答它；
  2. 五个阶段改为有先后依赖的「必要条件链」（前一阶段不成立，后一阶段无需讨论）；
  3. 每个阶段写明唯一的拆分维度，子题互斥且合起来回答阶段问题；
  4. 修正子题与父题重复、子题挂错父题/阶段、阶段问题与子题不对应等逻辑问题；
  5. 用 v5.7 接入的 1,032 篇 / 17,833 边后端 HLG 大库（all997 新增边）为子题补充人工复核过的证据。

该模块幂等：可在 migrate_v4.run_migration() 末尾或对现有数据库重复执行。
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any


def _jl(s: str | None) -> list:
    try:
        v = json.loads(s or "[]")
        return v if isinstance(v, list) else []
    except Exception:
        return []


def _jd(v: list) -> str:
    return json.dumps(list(dict.fromkeys(v)), ensure_ascii=False)


# ==============================================================================
# 1. TRACK-LEVEL: governing question / governing answer / decision line
# ==============================================================================
TRACKS: dict[str, dict[str, str]] = {
    "ai": {
        "question": "AI 降低了生成成本，新增价值能否转化为可留存的现金流？由谁捕获？",
        "short_verdict": (
            "有条件成立：价值必须依次通过三道必要条件——①被验收任务的完整成本真降 ②能稳定交付并进入企业主预算 "
            "③由不被模型商品化的互补资产锁定。多数场景卡在前两道；能留存利润的是工作流入口、合法数据与评测、合规与交付责任的持有者"
        ),
        "decision_line": "战略待决：企业侧在「自建共用底座 / 逐场景定制 / 外部采购」中如何取舍？资本侧是否只投向同时通过三道条件的标的？",
    },
    "studio": {
        "question": "Venture Studio 作为一种公司形成组织，扣除治理代价与各层费用后，能否比 VC、加速器或企业内部孵化创造更高的净回报？什么条件下成立？",
        "short_verdict": (
            "机制成立、净回报未证实：Studio 在公司成立前（G0）解决多方资产的协调失败，并有统计显示能缩短到 A 轮的时间；"
            "但高占股激励摩擦、企业共创的第二客户瓶颈，以及缺少含失败项目与双层费用的审计净 DPI，使「净回报更高」仍是待证假设"
        ),
        "decision_line": "战略待决：推进科技孵化应选「独立垂直 Studio」「企业联合共创 Studio」「强平台 VC」还是「纯财务投资」？",
    },
}


# ==============================================================================
# 2. STAGE-LEVEL: each stage = one necessary condition in the chain
# ==============================================================================
STAGES: dict[str, dict[str, Any]] = {
    # ---------------- AI 与价值创造：创造 → 实现 → 捕获 → 检验 → 决策 ----------------
    "S1": {
        "label": "价值创造：任务成本是否真降",
        "question": "AI 压低调用单价后，「每项被验收任务的完整成本」真的下降了吗？",
        "short_verdict": "不必然：调用单价只是四个量之一；买方的适配、复核与返工，卖方的持续推理成本，常把局部节省抵消，复杂存量场景尚未普遍净降本",
        "theory_name": "通用目的技术（GPT）× 互补投资 J 曲线 × 四量分离",
        "split_rationale": (
            "按「成本由谁承担」拆成互斥的两本账：1.1 买方（采用企业）的任务完整成本账；1.2 卖方（AI 产品方）的推理成本与毛利账。"
            "两本账合起来覆盖四个量——调用单价、供应商成本归卖方，客户总账单、被验收任务完整成本归买方。"
            "本阶段是后续判断的前提：任务若不真降本，就谈不上交付与捕获。"
        ),
        "add_theory_rels": ["A997-REL-07715"],
    },
    "S2": {
        "label": "价值实现：能否交付并被采购",
        "question": "即便任务能降本，AI 产品能否稳定交付、并被企业规模化采购？",
        "short_verdict": "多数卡在两道关口：技术上「演示可跑 ≠ 生产可交付」，组织上「试点通过 ≠ 进入年度主预算」；可靠性解决后，瓶颈随即转移到采购信任",
        "theory_name": "创新三阶段（魔鬼河 / 死亡之谷 / 达尔文之海）× 结果环与进入环",
        "split_rationale": (
            "按卡点来源拆成互斥两类：2.1 来自产品本身的技术关口（结果环：可靠性、评测、护栏）；"
            "2.2 来自客户组织的采购关口（进入环：安全合规、审批链、预算归口）。经济环已在 01 处理，竞争（进化环）放到 03，避免重复。"
            "两关是串联关系：YC 案例显示可靠性加固后，瓶颈转移到试点转化与采购信任（A997-REL-06267）。"
        ),
        "add_theory_rels": ["A997-REL-06267"],
    },
    "S3": {
        "label": "价值捕获：利润最终归谁",
        "question": "基础模型持续降价、开源后，可留存的利润落在哪些资产的持有者手中？",
        "short_verdict": "模型能力本身（技术资产）在贬值，薄封装守不住；利润向三类互补资产集中：①高频工作流入口（渠道）②合法闭环数据与领域评测（数据）③承担合规与交付责任的组织能力（组织）",
        "theory_name": "Teece 独占性与互补资产 × 六类创新资产",
        "split_rationale": (
            "先证伪、后证立：3.1 回答「哪里守不住」——可被模型升级直接复制的技术资产；3.2 回答「守得住的在哪」——渠道、数据、组织三类难复制的共专用资产；"
            "3.2.1 再检验这一判断的失效条件。对应六类资产框架：技术资产贬值，渠道 / 数据 / 组织资产升值。"
        ),
        "add_theory_rels": ["A997-REL-06385"],
    },
    "AI-S4": {
        "label": "实证检验：商业路径的现金流",
        "question": "按「谁拥有客户与工作流」划分的商业路径中，现金流表现是否印证 03 的判断？",
        "short_verdict": "方向上印证：持有工作流入口或责任边界的路径（平台捆绑、强合规垂直工作流、高频开发者工具）起量最扎实，缺独占资产的消费对话与 AI 硬件率先出清；但多数标的没有产品级净毛利披露，印证强度只算中等",
        "theory_name": "对照案例矩阵 × 商业路径单位经济",
        "split_rationale": (
            "按「是否已有客户入口」拆成两组：4.1 企业工作流内的入口之争（存量平台捆绑 vs 独立垂直工作流）；"
            "4.2 没有存量入口时的突围与失败（开发者工具 vs 消费应用与 AI 硬件）。深科技长验证路径归 AI4M 议题，不在此重复。本阶段只做检验，不引入新理论。"
        ),
        "add_theory_rels": [],
    },
    "AI-S5": {
        "label": "行动决策：企业怎么投、资本怎么选",
        "question": "基于前四阶段，企业应如何在自建、定制与外采间取舍？资本应以什么标尺筛选 AI 标的？",
        "short_verdict": "企业：只有跨场景真实复用且单场净贡献为正才自建底座，否则外采优先（53.2% 企业已选成熟产品）；资本：只投同时通过三道条件（可验收降本、可规模采购、持有互补资产）的标的，以可分配现金流而非 ARR 定价",
        "theory_name": "三层复用 F+n×K 决策模型 × 内在价值（现金流）四驱动",
        "split_rationale": "按决策者拆成互斥两类：5.1 企业（采用方）的投入决策，直接使用 01 的任务账；5.2 资本（投资方）的筛选标尺，把 02–04 的三道条件与实证转成尽调清单。",
        "add_theory_rels": ["A997-REL-05480"],
    },
    # ---------------- Venture Studio：存在理由 → 收益与代价 → 形态 → 账本 → 净回报 ----------------
    "ST-S1": {
        "label": "存在理由：G0 协调失败与替代边界",
        "question": "公司成立前存在什么问题，是 VC、加速器和企业内部孵化解决不了、必须由 Studio 来解决的？",
        "short_verdict": "存在，但范围窄：当命题、IP/数据权利、团队与首客分散在多方，且无人愿先承担创办与止损责任时（G0 协调失败），Studio 才不可替代；a16z Speedrun 已推翻「VC 只在成立后介入」，边界不在服务清单，而在发起与装配责任",
        "theory_name": "公司形成门（G0）× 互补资产装配 × 替代组织比较",
        "split_rationale": (
            "先证立、后划界：1.1 Studio 的增量是否发生在 G0——成立前存在什么协调失败；"
            "1.2 同样做早期支持的强平台 VC、加速器与企业内部，为何替代不了——边界在哪。本阶段回答「为什么需要 Studio」，是后续讨论机制、形态与回报的前提。"
        ),
        "add_theory_rels": [],
    },
    "S4": {
        "label": "机制收益与代价：提速 vs 激励摩擦",
        "question": "Studio 的前置筛选与共享底座带来多少提速？换来的高占股代价有多大？",
        "short_verdict": "提速有统计支持（约 25 个月达 A 轮，对照传统 56 个月），但重中台摊销侵蚀单案经济性，组织机制也消除不了科学与临床风险；20%–47.5% 初始占股正引发顶尖创始人逆向选择与一线 VC 拒投",
        "theory_name": "交易成本理论（TCE）× 组织边界与激励相容",
        "split_rationale": "组织形式能否成立，取决于「内部化协同收益 − 治理与激励成本」：2.1 收益侧（提速多少，2.1.1 提速的边界）；2.2 成本侧（高占股带来的创始人与外部 VC 摩擦）。",
        "add_theory_rels": [],
    },
    "ST-S3": {
        "label": "形态选择：四类 Studio 的适用条件",
        "question": "四类 Studio 分别适合补哪种资产缺口？风险最隐蔽的企业联合创建会在哪里失败？",
        "short_verdict": "形态应按「谁主导命题与资产装配」选择，而非按行业标签；企业联合创建能前移首客与数据，但持股、排他与收购选择权设计不当，会卡死在非关联第二客户",
        "theory_name": "四类组织谱系 × Chesbrough 开放创新 × Adner 生态互赖",
        "split_rationale": "先横向、后纵深：3.1 横向比较四类形态的划分依据与适用条件；3.2 纵深剖析企业联合创建——首客红利最大、失败也最隐蔽，且直接对应决策项中的「企业联合共创 Studio」选项。",
        "add_theory_rels": [],
    },
    "ST-S4": {
        "label": "账本与架构：钱怎么算、怎么分",
        "question": "评估 Studio 时，三本账为什么必须分开？哪种法律与基金架构能减少利益错位？",
        "short_verdict": "必须拆开运营服务、工作室股权、关联基金三本账，否则服务费会掩盖失败开销；单基金 Bill-Back 易诱发「多设公司多收费」，双实体与永续控股各解不同约束",
        "theory_name": "Studio 三本账核算 × 基金治理与代理冲突",
        "split_rationale": "先算清、再分好：4.1 测量口径（三本账）——它是 05 计算净 DPI 的前提；4.2 制度安排（单基金 Bill-Back / 双实体 / 永续控股）——它决定激励是否错位。",
        "add_theory_rels": [],
    },
    "S5": {
        "label": "净回报检验：剔除偏误与费用后是否成立",
        "question": "剔除选择偏误、失败项目与双层费用后，Studio 的实收净现金回报（DPI）是否高于替代方案？",
        "short_verdict": "目前无法证实：53% 标称 IRR 混杂选择偏误与年化放大，覆盖 3,000+ 交易的公开库仍缺审计净 DPI；拿到完整 cohort 数据前，只能审慎试点、不扩张中台",
        "theory_name": "反事实因果推断（Treatment vs Selection）× 实收现金（DPI）核算",
        "split_rationale": "两道检验串联、缺一不可：5.1 归因——增量来自组织处理，还是来自筛选资深创始人；5.2 结果——扣除失败与费用后的实收净现金。5.2.1 与 5.2.1.1 把结果检验落成尽调口径与签约红线。",
        "add_theory_rels": ["A997-REL-06451"],
    },
}


# ==============================================================================
# 3. TOPIC-LEVEL: question titles / short verdicts / split dimension / re-parenting
#    (None = keep existing value)
# ==============================================================================
TOPICS: dict[str, dict[str, Any]] = {
    # ---------------- AI ----------------
    "s1-1": {"title": "买方：局部提效为什么常被适配、复核与返工抵消？", "split_dimension": "买方任务账（GPT × 互补投资）"},
    "s1-1-1": {"title": "单价每季降约 47%，为什么买方的任务完整成本仍可能上升？", "split_dimension": "下钻：单价与任务成本的背离机制"},
    "s1-1-1-1": {"split_dimension": "落地：立项审批四道账本考题（L3 终点）"},
    "s1-2": {
        "title": "卖方：成本从一次性训练转向持续推理后，AI 产品的毛利与定价如何变化？",
        "short_verdict": "调用量随多步 Agent 放大、推理与训练成本比约 6:1，按席位定价的毛利承压；定价正向「席位 + 用量 / 按结果」迁移",
        "split_dimension": "卖方推理账（四量分离）",
    },
    "s2-1": {"title": "技术关口：原型一天成型，为什么常卡在生产级可靠性？", "split_dimension": "结果环（评测 × 护栏）"},
    "s2-2": {
        "title": "采购关口：技术达标后，试点为什么难转成规模化付费？",
        "short_verdict": "74.7% 企业把数据安全合规列为核心障碍，重合规行业销售周期 18–24 个月；小额 PoC 难以转入年度主预算",
        "split_dimension": "进入环（信任 × 采购 × 预算）",
    },
    "s3-1": {"title": "为什么薄封装应用守不住利润？", "split_dimension": "证伪：技术资产贬值"},
    "s3-2": {
        "title": "利润迁移到了哪三类互补资产？",
        "short_verdict": "高频工作流入口（System of Record）、合法闭环数据与评测基准、行业合规与交付责任——都难以被模型升级直接复制",
        "split_dimension": "证立：渠道 / 数据 / 组织资产",
    },
    "s3-2-1": {
        "title": "持有这三类资产，什么情况下仍留不住利润？",
        "short_verdict": "跨行业同构成立（企业软件与 AI4M 均可见），但两种情况会失效：过度非标定制反噬毛利；依赖单一上游内容许可被抽成或反向竞争",
        "split_dimension": "检验：失效条件",
    },
    "ai-4-1": {"title": "有入口之争：存量平台捆绑与独立垂直工作流，谁能留住高毛利？", "split_dimension": "路径①平台捆绑 vs ②垂直工作流"},
    "ai-4-2": {
        "title": "无入口突围：开发者工具与消费应用、AI 硬件，谁在复利、谁在流血？",
        "short_verdict": "开发者工具靠高频工作流与路由降本起量；缺独占资产的消费对话（Character.AI 重整）与 AI 硬件（Humane 出售资产）最先被证伪",
        "split_dimension": "路径③开发者工具 vs ④消费与硬件",
    },
    "ai-4-2-1": {
        "title": "控制变量对照：同样拥有顶级团队，为何 Harvey、Cursor 起量，而 Character.AI 重整、Humane 出售资产？",
        "split_dimension": "跨路径对照（检验 03 的三类资产）",
    },
    "ai-5-1": {"title": "企业侧：自建共用底座、逐场景定制还是外部采购，怎样用 F+n×K 账本决策？", "split_dimension": "采用方决策（承接 01）"},
    "ai-5-2": {"title": "资本侧：用什么标尺筛选 AI 标的，避开伪繁荣？", "split_dimension": "投资方决策（承接 02–04）"},
    # ---------------- Venture Studio (with stage moves) ----------------
    "st-1-1": {"stage_id": "ST-S1", "code": "1.1", "sort_order": 1, "split_dimension": "证立：G0 协调失败"},
    "st-3-1": {
        "stage_id": "ST-S1", "code": "1.2", "sort_order": 2,
        "title": "当强平台 VC 也能支持未注册团队时，哪些事仍只能由 Studio 来做？",
        "split_dimension": "划界：与 VC / 加速器 / 企业内部的边界",
    },
    "s4-1": {"stage_id": "S4", "code": "2.1", "sort_order": 3, "title": "前置筛选与共享底座，真的能显著加速项目跑通吗？", "split_dimension": "收益侧：提速"},
    "st-1-2-1": {
        "stage_id": "S4", "parent_topic_id": "s4-1", "depth": 2, "code": "2.1.1", "sort_order": 99,
        "title": "提速的边界：同出 Flagship 体系，为何 Moderna 登顶而 Rubius 清算？",
        "split_dimension": "下钻：机制无法消除的科学风险",
    },
    "s4-2": {"stage_id": "S4", "code": "2.2", "sort_order": 4, "title": "20%–47.5% 的初始高占股，会引发怎样的创始人与外部 VC 摩擦？", "split_dimension": "成本侧：激励摩擦"},
    "st-1-2": {
        "stage_id": "ST-S3", "code": "3.1", "sort_order": 5,
        "title": "按谁主导命题与资产装配，四类 Studio 有何本质差异、各适合什么场景？",
        "split_dimension": "横向：四类形态谱系",
    },
    "st-3-2": {
        "stage_id": "ST-S3", "code": "3.2", "sort_order": 6,
        "title": "企业共创 Studio 拿到首客与数据后，为何常卡在「第二客户与数据迁移权」？",
        "split_dimension": "纵深：企业联合创建的失败机制",
    },
    "st-3-2-1": {"stage_id": "ST-S3", "parent_topic_id": "st-3-2", "code": "3.2.1", "split_dimension": "落地：G0 签约三条款"},
    "st-4-1": {"code": "4.1", "sort_order": 7, "title": "「运营服务、工作室股权、关联基金」三本账为什么绝不能混算？", "split_dimension": "测量口径：三本账"},
    "st-4-2": {"code": "4.2", "sort_order": 8, "title": "单基金 Bill-Back、双实体与永续控股，哪种架构能减少利益错位？", "split_dimension": "制度安排：基金架构"},
    "s5-1": {"code": "5.1", "sort_order": 9, "title": "53% 的标称高 IRR，有多少只是筛选资深创始人带来的选择偏误？", "split_dimension": "归因检验"},
    "s5-2": {"code": "5.2", "sort_order": 10, "title": "扣掉失败项目与母体运营费后，Studio 全组合的实收净现金回报（DPI）站得住吗？", "split_dimension": "结果检验"},
    "s5-2-1": {"split_dimension": "下钻：三项审计口径"},
    "s5-2-1-1": {"split_dimension": "落地：签约前四条红线（L3 终点）"},
}

# Block headline fixes where the topic question was reframed
BLOCK_HEADLINES: dict[str, str] = {
    "s3-2-1:verdict": "三类资产的判断在企业软件与 AI4M 同构成立，但「持有资产」不自动等于「留住利润」。",
    "st-1-2-1:verdict": "提速机制能优化实验组织、专利布局与阶段止损，却消除不了人体有效性、制造放大与临床风险——同一体系内既有 Moderna，也有 Rubius。",
}


# ==============================================================================
# 4. EVIDENCE FROM THE 1,032-DOC / 17,833-EDGE BACKEND HLG CORPUS (v5.7 all997 edges)
#    人工逐条复核：support = 支持本题结论；challenge = 反驳或限定本题结论
# ==============================================================================
EVIDENCE_997: dict[str, dict[str, list[str]]] = {
    # AI
    "s1-1": {"support": ["A997-REL-07715", "A997-REL-06204"], "challenge": ["A997-REL-06784"]},
    "s1-2": {"support": ["A997-REL-06195", "A997-REL-05167"], "challenge": ["A997-REL-06398"]},
    "s2-1": {"support": ["A997-REL-05361", "A997-REL-02807", "A997-REL-03919"], "challenge": []},
    "s2-2": {"support": ["A997-REL-06267", "A997-REL-02732"], "challenge": ["A997-REL-04133"]},
    "s3-1": {"support": ["A997-REL-06118", "A997-REL-04709", "A997-REL-07194"], "challenge": []},
    "s3-2": {"support": ["A997-REL-06385", "A997-REL-06117", "A997-REL-04501", "A997-REL-04369"], "challenge": ["A997-REL-06122"]},
    "ai-4-1": {"support": ["A997-REL-04422", "A997-REL-05089"], "challenge": ["A997-REL-04656"]},
    "ai-4-2": {"support": [], "challenge": ["A997-REL-06872"]},
    "ai-5-1": {"support": ["A997-REL-05480", "A997-REL-04708"], "challenge": ["A997-REL-05484", "A997-REL-07237"]},
    "ai-5-2": {"support": ["A997-REL-04167", "A997-REL-05546", "A997-REL-07029"], "challenge": []},
    # Venture Studio（997 大库对 Studio 专题覆盖很薄，只挂确实相关的边）
    "s4-2": {"support": ["A997-REL-05478"], "challenge": []},
    "st-3-2": {"support": ["A997-REL-04728"], "challenge": ["A997-REL-04044"]},
    "s5-1": {"support": ["A997-REL-06451"], "challenge": ["A997-REL-06466"]},
}


def apply_logic_v58(con: sqlite3.Connection) -> dict[str, int]:
    """Apply the v5.8 logic overlay idempotently. Returns change counters."""
    con.row_factory = sqlite3.Row
    stats = {"tracks": 0, "stages": 0, "topics": 0, "blocks": 0, "evidence_links": 0, "missing_rels": 0, "cross_links": 0}
    active_rels = {
        r[0]
        for r in con.execute("SELECT rel_id FROM hlg_relations WHERE status='active' AND rel_id LIKE 'A997-REL-%'").fetchall()
    }

    for tid, f in TRACKS.items():
        cur = con.execute(
            "UPDATE tracks SET question=?, short_verdict=?, decision_line=? WHERE track_id=?",
            (f["question"], f["short_verdict"], f["decision_line"], tid),
        )
        stats["tracks"] += cur.rowcount

    for sid, f in STAGES.items():
        row = con.execute("SELECT theory_rel_ids_json FROM stages WHERE stage_id=?", (sid,)).fetchone()
        if not row:
            continue
        rids = _jl(row["theory_rel_ids_json"]) + [r for r in f.get("add_theory_rels", []) if r in active_rels]
        con.execute(
            "UPDATE stages SET label=?, question=?, short_verdict=?, theory_name=?, split_rationale=?, theory_rel_ids_json=? WHERE stage_id=?",
            (f["label"], f["question"], f["short_verdict"], f["theory_name"], f["split_rationale"], _jd(rids), sid),
        )
        stats["stages"] += 1

    allowed = ("title", "short_verdict", "split_dimension", "stage_id", "parent_topic_id", "depth", "code", "sort_order")
    for topic_id, f in TOPICS.items():
        sets = [(k, v) for k, v in f.items() if k in allowed and v is not None]
        if not sets:
            continue
        sql = "UPDATE topics SET " + ", ".join(f"{k}=?" for k, _ in sets) + " WHERE topic_id=?"
        cur = con.execute(sql, [v for _, v in sets] + [topic_id])
        stats["topics"] += cur.rowcount

    for bid, hl in BLOCK_HEADLINES.items():
        cur = con.execute("UPDATE conclusion_blocks SET headline=? WHERE block_id=?", (hl, bid))
        stats["blocks"] += cur.rowcount

    for topic_id, ev in EVIDENCE_997.items():
        sup = [r for r in ev.get("support", []) if r in active_rels]
        chg = [r for r in ev.get("challenge", []) if r in active_rels]
        stats["missing_rels"] += len(ev.get("support", [])) + len(ev.get("challenge", [])) - len(sup) - len(chg)
        blocks = {r["slot_type"]: r for r in con.execute("SELECT * FROM conclusion_blocks WHERE topic_id=?", (topic_id,)).fetchall()}
        # verdict block: all corpus edges become traceable sources; mechanism block: supports; counter block: challenges
        targets = [
            ("verdict", sup + chg, sup, chg),
            ("mechanism", sup, sup, []),
            ("counter", chg, [], chg),
        ]
        for slot, src_add, sup_add, chg_add in targets:
            b = blocks.get(slot)
            if not b or not (src_add or sup_add or chg_add):
                continue
            src = _jl(b["source_rel_ids_json"])
            spt = _jl(b["support_rel_ids_json"])
            cpt = _jl(b["challenge_rel_ids_json"])
            new_src, new_spt, new_cpt = src + src_add, spt + sup_add, cpt + chg_add
            if (len(set(new_src)), len(set(new_spt)), len(set(new_cpt))) != (len(set(src)), len(set(spt)), len(set(cpt))):
                stats["evidence_links"] += (len(set(new_src)) - len(set(src))) + (len(set(new_spt)) - len(set(spt))) + (len(set(new_cpt)) - len(set(cpt)))
                con.execute(
                    "UPDATE conclusion_blocks SET source_rel_ids_json=?, support_rel_ids_json=?, challenge_rel_ids_json=? WHERE block_id=?",
                    (_jd(new_src), _jd(new_spt), _jd(new_cpt), b["block_id"]),
                )
        # make sure the referenced corpus edges are also tagged to the owning track (so offline snapshot & graph views include them)
        trk = con.execute("SELECT track_id FROM topics WHERE topic_id=?", (topic_id,)).fetchone()
        if trk:
            for rid in sup + chg:
                rr = con.execute("SELECT track_ids_json FROM hlg_relations WHERE rel_id=?", (rid,)).fetchone()
                tids = _jl(rr["track_ids_json"]) if rr else []
                if trk["track_id"] not in tids:
                    con.execute("UPDATE hlg_relations SET track_ids_json=? WHERE rel_id=?", (_jd(tids + [trk["track_id"]]), rid))

    # keep cross-links consistent with moved topics
    for lk in con.execute("SELECT link_id, from_topic, to_topic, from_stage, to_stage FROM cross_links").fetchall():
        fs = con.execute("SELECT stage_id FROM topics WHERE topic_id=?", (lk["from_topic"],)).fetchone()
        ts = con.execute("SELECT stage_id FROM topics WHERE topic_id=?", (lk["to_topic"],)).fetchone()
        nfs = fs["stage_id"] if fs else lk["from_stage"]
        nts = ts["stage_id"] if ts else lk["to_stage"]
        if (nfs, nts) != (lk["from_stage"], lk["to_stage"]):
            con.execute("UPDATE cross_links SET from_stage=?, to_stage=? WHERE link_id=?", (nfs, nts, lk["link_id"]))
            stats["cross_links"] += 1

    return stats


if __name__ == "__main__":
    import pathlib
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    db = pathlib.Path(__file__).resolve().parent / "db" / "sros_v4.db"
    c = sqlite3.connect(db)
    with c:
        print("v5.8 logic overlay applied:", apply_logic_v58(c))
    c.close()
