#!/usr/bin/env python3
"""
Idempotent HLG v3.0 Migration Pipeline for Strategic Research OS v4.0.

Merges:
  1. Legacy SQLite corpus (533 docs / 37 orgs / 7,517 nodes / 9,232 relations) + real MD/PDF fulltext
  2. v3.2 synthesized issue trees (Track #1 AI 与价值创造, Track #2 Venture Studio, xl-1..xl-3)
  3. AI4M HLG v2.1 complete graph (76 nodes / 58 Rationale-tau edges / 6 conflicts / 4 shocks / 4 proposals / 30 players)
  4. AI4M v3 5-dimension enriched company cases (16 core+contrast companies + 5 PK pairs)
  5. Cross-track links xl-4..xl-6 + seed curated info_sources + realistic non-destructive review demos
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.db.repository import DEFAULT_DB_PATH, SrosRepository, jdump
from backend.track_enrichment_v53 import (
    AI_CONFLICTS,
    AI_SCENARIOS_AND_PROPOSALS,
    AI_STAGE_SPECS,
    ENRICHED_NESTED_SEEDS,
    EXTRA_CANONICAL_DOCS,
    STUDIO_CONFLICTS,
    STUDIO_SCENARIOS_AND_PROPOSALS,
    STUDIO_STAGE_SPECS,
    TRACK_OVERRIDES,
    build_ai_companies,
    build_studio_companies,
    collect_all_enriched_locked_rel_ids,
)

SRC_V22_DB = pathlib.Path(r"E:\实习\含参科技\sites\sros-hlg-v22-full\backend\sros_hlg_v22_full.db")
SRC_V3_SYN = pathlib.Path(r"E:\实习\含参科技\sites\sros-v3-hlg-driven\backend\v3_synthesized.json")
SRC_BI_V3 = pathlib.Path(r"E:\实习\含参科技\sites\sros-v3-hlg-driven\backend\bilingual_cache_v3.json")
SRC_AI4M_HLG = pathlib.Path(r"E:\实习\含参科技\AI4M_HLG_v2_1_深度梳理_2026\AI4M_HLG_v2_1_完整图谱数据.json")
SRC_AI4M_V3 = pathlib.Path(r"E:\实习\含参科技\AI4M_超级案例解剖_v3_深度润色_2026\v3_cases_enriched.json")
SRC_AI4M_REPORT = pathlib.Path(r"E:\实习\含参科技\AI4M_HLG_v2_1_深度梳理_2026\AI4M_HLG_v2_1_行业逻辑图谱深度报告.md")
SRC_AI4M_LATEST_20261208 = pathlib.Path(r"E:\实习\含参科技\AI4M_全球与中国市场全景行研_2026\AI4M_全球与中国市场全景深度行研报告_2026_外发版.md")
SRC_ALL997 = pathlib.Path(r"E:\实习\含参科技\六类资产与创新生命周期_信息源资料\HLG_v2_战略信号版\all997\merged_hlg_v22_all997.json")

DOMAIN_EN_TO_ID = {
    "strategic goal clarification": "1",
    "environmental change foresight": "2",
    "industry attractiveness & market entry": "3",
    "customer needs validation": "4",
    "technology opportunity assessment": "5",
    "productivity & cost structure": "6",
    "value creation & capture": "7",
    "competitive advantage": "8",
    "ecosystem & platform dependency": "9",
    "business model design": "10",
    "innovation path & validation": "11",
    "organizational boundaries & collaboration": "12",
    "investment & resource allocation": "13",
    "strategic risk & resilience": "14",
    "effect & causal evaluation": "15",
    "execution monitoring & strategy update": "16",
}

GROUP_CN_LABELS = {
    "A": "理论与实证机构",
    "C": "科技公司",
    "D": "数据与核验机构",
    "F": "投资机构与共创平台",
    "R": "核心指定精读文献",
    "O": "其他扩展研究源",
}

STUDIO_ORGS = {"D12", "D10", "D11", "F16", "F17", "F15", "F19", "A08", "F18", "F09"}

# Orthogonal 2-subtopic structure for each of the 5 AI4M issues (RM-01..RM-05)
AI4M_STAGE_SPECS = [
    {
        "stage_id": "AI4M-S1",
        "issue_id": "RM-01",
        "code": "01",
        "label": "技术深水区与双轨壁垒",
        "question": "常规原子势能开源之后，AI4M 的真实技术壁垒是否商品化？核心瓶颈在哪？",
        "short_verdict": "非简单开源商品化！呈现「底层硬核建模（电子/长程/反应/泛化）」与「数据—表征—工艺闭环」双轨并重",
        "status": "contested",
        "theory_name": "约束理论（TOC）× 多尺度物理方法边界（2026-12 最新行研校准）",
        "split_rationale": "必须严格区分三组概念：① 量子力学 DFT（第一性原理）≠ 经典 MD/FEP（经验力场）；② 计算速度/体系规模 ≠ 预测准确性；③ 材料研发是「成分—微结构—工艺—性能」双向多尺度闭环，而非单向线性接力。",
        "subtopics": [
            {
                "topic_id": "ai4m-1-1",
                "code": "1.1",
                "title": "常规原子势能（MLIP）开源后，底层物理计算模型还有真壁垒吗？",
                "short_verdict": "有壁垒，并非全面商品化；开源只压低浅层封装溢价，电子结构、长程电荷、反应与 OOD 泛化仍是硬核深水区",
                "split_dimension": "上游算法壁垒侧（开源替代 vs 硬核深水区）",
                "status": "supported",
                "verdict_h": "常规基态 MLIP 开源只压低浅层算子封装溢价，底层硬核科学大模型依然具备极高技术壁垒与定价权。",
                "verdict_s": "2026-12 最新 24 企全景行研校准：Orb/DPA/MACE 主要缓解常规基态模拟效率瓶颈，但电子结构精确求解、长程电荷作用、复杂化学反应、激发态、真正跨尺度耦合及未知材料（OOD）泛化仍远未攻克。深势（超 8 亿 C 轮）、分子之心（QuantaMind 登 Science Advances 十万原子反应 MD）、鸿之微（宁德时代领投亿元战略轮）与 Entalpic（英伟达战投）印证底层硬核建模仍受产业重金押注。",
                "mech_h": "必须严格区分「速度/体系规模」与「预测准确性」，并区分 DFT（第一性原理）与 MD/FEP（经验力场）。",
                "mech_s": "AI 势能模型将模拟扩展至十万至百万原子、速度提速数个数量级，并不自动保留第一性原理精度；Schrödinger 2026 底《Nature》揭示锂电电解液 40% 锂离子以多离子团簇主导 SEI 成核，凸显复杂界面物理建模的不可替代性。",
                "counter_h": "缺乏前沿物理突破、工作流入口或国产替代刚需的浅层仿真封装最先遭遇续费与估值承压。",
                "counter_s": "若仅做常规基态模型二次封装或纯 GPU 算力转售，毛利将从 70%+ 滑落至 40–55%，极易被开源工具与大厂内部团队替代。",
                "bound_h": "评估底层模型标的时，绝不以“十万原子/百倍提速”单指标买单，必须核验复杂反应与未知体系实测精度。",
                "bound_s": "适用于新能源界面、半导体器件、脱碳催化与国产自主可控替代场景；常规配方筛选则应优先评估工作流数据底座（路径一）。",
                "h_a": ("攻克电子/长程/反应/跨尺度泛化的下一代科学大模型将形成高壁垒底座", "复杂工业材料无法靠常规基态开源 MLIP 解决，国产安全替代亦提供刚性预算", "跟踪鸿之微 DS-PAW、深势 DPA-3、分子之心 QuantaMind 在复杂反应与非平衡界面的实测精度"),
                "h_b": ("工业客户更愿为结果与工作流买单，纯底层物理软件长期受制于下游 5–10% 净利率天花板", "电池与大宗化工净利率远低于创新药企（70–80% 毛利），难以承受 10 万美元/席位报价", "对比 Schrödinger 制药与材料板块增速，以及国产算力云平台扣掉 GPU 转售后的净软件毛利"),
            },
            {
                "topic_id": "ai4m-1-2",
                "code": "1.2",
                "title": "模型筛出候选材料后，为何卡死在「合成不出来」与「测不准」？",
                "short_verdict": "A-Lab 自动 PXRD 定相误判直击闭环死穴；AI 原生表征仪器（如清析智研半年融近亿）正成高毛利卡位切口",
                "split_dimension": "下游物理验证与表征保真侧",
                "status": "challenged",
                "verdict_h": "如果合成出来的材料连「究竟有没有合成对」都测不准，后续全部 AI 闭环迭代都会失真。",
                "verdict_s": "Leeman & Palgrave（PRX Energy 2024）复核伯克利 A-Lab 暴露大量自动 PXRD 定相误判；2026 年 5 月成立的清析智研将物理约束多模态表征大模型直接嵌入仪器整机，成立半年即获中芯聚源、高瓴、智元机器人等近亿元天使轮及数千万元签约订单。",
                "mech_h": "自动谱学匹配在无序相与杂质峰前容易误判为目标新相，诱发虚假闭环正反馈。",
                "mech_s": "将 XRD/TEM/SEM/光谱多模态解析与物理精修耦合进 AI 原生仪器整机（毛利 50%–65%），同时解决测不准与私有数据采集两大痛点。",
                "counter_h": "AI 原生表征仪器面临精密光学/射线供应链整合与外资分析仪器巨头渠道壁垒双考验。",
                "counter_s": "软件算法跑通仅是第一步，2027 年整机量产一致性、售后运维与跨进龙头测试中心采购名录才是真正胜负手。",
                "bound_h": "缺乏第三方独立晶体学精修的自报“百倍加速”或“300 万亿筛 20 个 MOF”均须核查真实工况收率。",
                "bound_s": "尽调自驱动实验室与表征标的时，必须实测未知复杂混合相误判率及独立实验室复现率。",
                "h_a": ("AI 原生多模态表征仪器将成路径三最高毛利与确定性基建新龙头", "解决全行业共同的表征真伪卡脖子且具备清晰整机采购预算", "跟踪清析智研等标的 2027 整机量产交付率与半导体/电池客户复购"),
                "h_b": ("精密仪器整机供应链与外资既有渠道墙将拉长商业化放量周期", "传统巨头（布鲁克/赛默飞/岛津）可通过软件升级快速补齐 AI 解析插件", "对比国产 AI 表征整机与外资仪器升级插件在龙头研究院的实测中标率"),
            },
        ],
    },
    {
        "stage_id": "AI4M-S2",
        "issue_id": "RM-02",
        "code": "02",
        "label": "创新过程与放大",
        "question": "拥有高通量机器人实验室，为何仍跨不过克级到吨级放大与 3–7 年工业认证？",
        "short_verdict": "存在连续四道死亡之谷，Zymergen 50 亿美元归零印证吞吐量不等于工艺兼容与客户买单",
        "status": "challenged",
        "theory_name": "化学反应工程放大理论 × 连续风险关口",
        "split_rationale": "将「实验室高通量干湿闭环（克级）」与「中试放大 TEA 及下游工业认证（吨级）」正交拆分，避免把实验室提速误判为商业化闭环。",
        "subtopics": [
            {
                "topic_id": "ai4m-2-1",
                "code": "2.1",
                "title": "自驱动机器人实验室（SDL）重资产投入能算平账吗？瓶颈在哪？",
                "short_verdict": "重资产折旧与换线成本极高，且克级数据难外推产线；但中国低成本硬件供应链正跑出结构化负样本优势",
                "split_dimension": "实验室克级闭环经济性",
                "status": "contested",
                "verdict_h": "自驱动实验室（SDL）将轻软件拉入重 CapEx 折旧博弈，产能利用率决定生死。",
                "verdict_s": "Lila、Periodic 等海外超级实验室融资数亿美元押注通用干湿闭环，但高昂折旧与标准化负样本沉淀周期形成沉重现金流压力。",
                "mech_h": "统一仪器协议产出的结构化失败实验（负样本）才是训练模型边界的稀缺燃料。",
                "mech_s": "传统文献只发成功样本，机器人实验室的真实价值在于以低边际成本生产一致精度的正负样本数据集。",
                "counter_h": "克级微反应器数据无法捕获传质、传热与流体混合等宏观工程非线性效应。",
                "counter_s": "即使实验室通量提高百倍，如果不能与中试工艺参数对齐，只会更快速地产生无法量产的实验室精品。",
                "bound_h": "缺乏反事实对照，目前无法剥离“AI 算法净贡献 vs. 硬件高通量自动化贡献”。",
                "bound_s": "本议题对应 15 号核心域（效果与因果评估）目前诚实标为待补一手数据，不可轻信企业单方自报的 10x/100x 提速口径。",
                "h_a": ("低成本自动化供应链可让中国团队跑通盈利性 SDL 闭环", "中国精密硬件与工程师红利大幅压低单台机器人集群 CapEx", "拆解晶泰与镁伽机器人集群的真实产能利用率与单机折旧回收期"),
                "h_b": ("通用重资产实验工厂难以覆盖多材料高昂换线与折旧成本", "不同材料体系前处理与表征硬件差异巨大，难以复用同一产线", "跟踪重资产 SDL 在跨 3 种以上材料体系时的单位实验成本变化"),
            },
            {
                "topic_id": "ai4m-2-2",
                "code": "2.2",
                "title": "为什么克级到吨级中试放大（TEA）与 3–7 年工业认证会卡死多数 AI4M 公司？",
                "short_verdict": "95% 成本与失败集中在热力学放大、设备兼容与车规/半导体认证，Zymergen 50 亿美元归零印证吞吐量不等于量产",
                "split_dimension": "工业量产与长认证死亡之谷",
                "status": "challenged",
                "verdict_h": "Zymergen 50 亿美元崩盘证明：分子发现提速无法绕过工艺兼容、TEA 成本与长认证周期。",
                "verdict_s": "材料行业一旦进入车规、半导体或航空航天，测试验证周期长达 3–7 年且客户切换供应链的试错风险极高。",
                "mech_h": "从烧瓶到万吨反应釜的热力学放大与副产物控制，决定了最终吨成本能否击穿竞品。",
                "mech_s": "技术经济评估（TEA）往往在放量阶段才暴露前驱体贵、收率跌、设备不兼容等致命问题。",
                "counter_h": "日化美妆、特种涂料与算力散热等短验证场景（6–18 个月）可绕开漫长认证墙。",
                "counter_s": "深度原理美妆双轨合同与 Orbital 液冷硬件证明，选对验证周期短且有刚性痛点的切口可提前兑现收入。",
                "bound_h": "AI 工艺放大（Process Scale-up AI）仍是供给极度稀缺的结构性蓝海。",
                "bound_s": "私有企业内部管线止损阈值与失败归因属于商业黑盒（16 号域诚实留空），需通过一手产业高管访谈补证。",
                "h_a": ("切入 6–18 个月短验证刚需场景可穿越长认证死亡之谷", "合规禁令（PFAS）或功耗墙倒逼下游缩短导入周期", "跟踪算力液冷与无 PFAS 替代订单从送样到批量采购的实际月数"),
                "h_b": ("材料工业化本质仍是漫长耐力赛，难在 VC 基金周期内兑现巨额退出", "主材体系高度保守，大客户宁可自研也不愿把核心工艺交给初创", "对比已上市标的 Schrödinger 材料板块收入增速与估值倍数"),
            },
        ],
    },
    {
        "stage_id": "AI4M-S3",
        "issue_id": "RM-03",
        "code": "03",
        "label": "稀缺资产与壁垒",
        "question": "算法贬值后，在六类资产中什么才是 AI4M 不可替代的真护城河？",
        "short_verdict": "壁垒向“私有负样本再训练权 + 龙头产线认证入场券 + 跨学科组织”集中，但面临客户数据隔离反飞轮",
        "status": "contested",
        "theory_name": "Teece 互补资产 × 六类资产（技术/人才/数据/渠道/资本/组织）",
        "split_rationale": "把「私有数据权属与再训练条款」与「产业龙头渠道与跨学科组织」正交拆开，精准识别真飞轮与伪飞轮项目。",
        "subtopics": [
            {
                "topic_id": "ai4m-3-1",
                "code": "3.1",
                "title": "大客户严防配方数据出网，AI4M 平台怎样避免陷入「无飞轮外包」陷阱？",
                "short_verdict": "生死线在合同是否拿到「脱敏负样本再训练权」或卡住日常 ELN 录入入口，否则每单都得从零开始",
                "split_dimension": "数据权属与跨客户复用飞轮",
                "status": "contested",
                "verdict_h": "大厂严防配方数据出网，定制大单若拿不到脱敏再训练权将陷入“每单从零开始”的反飞轮。",
                "verdict_s": "工业化工与电池巨头视配方与失败数据为命根，强势甲方往往要求本地化物理隔离与 IP 100% 归甲方。",
                "mech_h": "脱敏后的物理特征与失败边界参数跨项目沉淀，才能让模型随订单增长持续拉开代差。",
                "mech_s": "像 Albert Invent 通过切入日常研发 ELN 工作流，成为化学家每天录入数据的默认底座，天然获得结构化数据流。",
                "counter_h": "中国定制大单虽然起量快、现金流好，但高比例私有化交付极易拖低毛利并锁死跨客户复用。",
                "counter_s": "对比海外云端 SaaS 与中国大客户定制项目，必须审计合同 IP 条款而非只看合同总金额（TCV）。",
                "bound_h": "纯靠公开论文与开源数据库训练的模型不具备任何数据壁垒。",
                "bound_s": "尽调 AI4M 项目时，必须核查其前五大客户合同中关于“模型权重微调权与脱敏负样本复用权”的书面条款。",
                "h_a": ("嵌入研发主工作流（ELN）+ 双轨分层合同可解开数据飞轮悖论", "允许基础物理表征共享、具体配方数值私有隔离的合同机制逐步被甲方接受", "核查头部标的（Albert Invent / 深度原理等）续约率与跨客户模型提效证据"),
                "h_b": ("头部制造巨头终将全面自建内部 AI4M 闭环并收紧数据外流", "宁德时代、万华化学等拥有海量产线数据与工程师，更倾向买工具而非共享数据", "监测头部电池/化工龙头内部 AI4M 团队招聘规模与对外联合研发预算变化"),
            },
            {
                "topic_id": "ai4m-3-2",
                "code": "3.2",
                "title": "纯 AI 博士团队为何难穿越产线？需要怎样的产业渠道与组织基因？",
                "short_verdict": "必须具备「AI 科学家 + 工艺老兵 + 自动化工程」三元基因并绑定龙头中试线，同时防范单一甲方集中度风险",
                "split_dimension": "产业中试渠道与跨学科组织",
                "status": "supported",
                "verdict_h": "单靠纯 AI 博士团队无法穿过产线验证，必须绑定产业龙头中试通道与工艺老兵。",
                "verdict_s": "CuspAI 绑定 45+ 产业伙伴打造 AI Materials Foundry、深势/晶泰深度嵌入大型药企与材料龙头，说明产业渠道本身就是稀缺资产。",
                "mech_h": "龙头产线提供真实工况反馈、合规背书与首单放量场景，极大压缩试错成本。",
                "mech_s": "跨学科组织能否让算法人员听懂反应釜约束、让工艺老兵信任模型推荐，决定了内部迭代速度。",
                "counter_h": "过度绑定单一产业大客户会导致丧失独立定价权，沦为单一甲方的专属研发外包。",
                "counter_s": "需要在“借船出海拿验证”与“保持多客户平台独立性”之间设定清晰营收集中度警戒线。",
                "bound_h": "四类公司基因（纯学术算法 / 传统软件 / 机器人硬件 / 产业老兵）各有先天盲区。",
                "bound_s": "详见「标的公司解剖」中的 16 家核心标杆与对照样本五维解剖（基因 / 材料体系 / 算法 / 场景 / 收费账本）。",
                "h_a": ("产业战投 + 联合 Foundry 生态能显著加速商业化首单落地", "龙头提供中试线与明确采购指标，降低初创自建重资产风险", "跟踪 CuspAI 等 Foundry 模式实际转化的商业量产材料数量"),
                "h_b": ("强产业绑定限制跨客户扩张与高估值软件倍数", "资本市场对高集中度定制收入按 CRO 而非平台软件估值", "对比多客户 SaaS 与大单联合研发标的的毛利率与 PS 倍数"),
            },
        ],
    },
    {
        "stage_id": "AI4M-S4",
        "issue_id": "RM-04",
        "code": "04",
        "label": "五大商业路径与定价体系",
        "question": "五大商业化路径与五种定价模型中，谁真正跑通现金流？定价为何必须服从下游毛利？",
        "short_verdict": "24 家样本收敛为五大路径，定价必须服从下游毛利现实（药企 70–80% vs 电池化工净利 5–10%）",
        "status": "contested",
        "theory_name": "五大商业化路径 × 五种收费账本与单位经济（2026-12 正式版）",
        "split_rationale": "将「路径一/二：高频 ELN 软件与硬核计算底座的毛利/天花板博弈」与「路径三/四/五：硬件基建、合作分成与实体交付正反镜鉴（Forge Nano $12亿上市 vs Zymergen $50亿破产）」正交对比。",
        "subtopics": [
            {
                "topic_id": "ai4m-4-1",
                "code": "4.1",
                "title": "路径一/二软件与计算底座谁更赚钱？为何不能照搬 AI 制药定价？",
                "short_verdict": "日常 ELN 入口 SaaS（Albert $3.4亿/Uncountable $2.8亿）胜过外挂软件（Citrine $1.3亿）；电池化工净利仅 5–10%，定价必须服从下游毛利",
                "split_dimension": "软件与计算底座（路径一/二）",
                "status": "contested",
                "verdict_h": "在化工与材料软件侧，占住一线日常 ELN 配方录入入口比纯外挂算法更值钱；且软件定价必须服从下游净利率现实。",
                "verdict_s": "Albert Invent（2026.10 B 轮 5500 万美元、估 3.4 亿，据汉高反馈减 30% 重复实验）与 Uncountable（2.6–2.83 亿，150+ 客户）靠 70–85% 高毛利 ELN Seat SaaS 领先；外挂式 Citrine 估值停留在 1.3 亿。计算底座侧 Schrödinger FY25 营收 2.559 亿美元（+23.3%）但材料远小于制药，根因在于电池与大宗化工净利仅 5–10%，无力支付药企级 10 万美元/席位年费；中国鸿之微（宁德时代领投）靠物理断网本地私有化 License 走通国产替代刚需。",
                "mech_h": "高频日常录入入口带来极高组织切换成本；物理断网本地 License 满足中国央国企与龙头电池厂的数据安全红线。",
                "mech_s": "Matlantis 靠自研芯片 MN-Core 2（最高提速 GPU 4 倍）把推理成本压成毛利壁垒；深势科技用玻尔算力云+垂直工业套件扩大覆盖，但需防范滑向低毛利 GPU 转售。",
                "counter_h": "纯软件模式天花板仍受制于材料研发 IT 预算盘子，在中国直接照搬纯云端多租户 SaaS 极易受阻。",
                "counter_s": "若未能卡住日常 ELN 录入或国产自主可控刚需，次年预算审查时极易遭到退订。",
                "bound_h": "四类已跑通稳定现金流模式之一/二：高频 ELN 入口 SaaS（欧美为主）与物理断网私有化部署（中国国产替代）。",
                "bound_s": "投资软件型 AI4M 必须核查净留存率（NDR）、一线科学家日活录入占比以及扣掉定制与 GPU 转售后的纯软件毛利率。",
                "h_a": ("占据日常 ELN 入口的全球化 SaaS 与国产自主可控求解底座具备最稳健复利", "切换成本高、毛利 70–85% 且不承担漫长产线良率风险", "跟踪 Albert Invent、Uncountable 与鸿之微的续费率及 ARPU 扩张"),
                "h_b": ("研发工具软件盘子天然有限，真正十亿美元级弹性仍来自硬件、分成或实体交付", "工业客户 IT 预算仅占研发总盘子的极小比例", "对比路径一/二与路径五龙头（如 Forge Nano $12 亿上市）的长期收入上限"),
            },
            {
                "topic_id": "ai4m-4-2",
                "code": "4.2",
                "title": "路径三/四/五（硬件基建、合作分成、实体交付）各自靠什么跑通现金流？",
                "short_verdict": "硬件赚确定基建（镁伽/清析智研），分成拼短验证选品（晶泰首盈/深度原理），实体拼工业底盘（Forge Nano 上市 vs Zymergen 破产）",
                "split_dimension": "硬件/分成/实体（路径三/四/五）",
                "status": "supported",
                "verdict_h": "路径三（自动化/表征硬件）赚确定性基建预算；路径四（合作分成）拼选品纪律；路径五（实体交付）成败取决于工业装备底盘与现金流安全垫。",
                "verdict_s": "2026-12 最新实证：① 硬件侧镁伽 2024 营收 9.30 亿、2026.11 获近 2 亿美元融资，青葵本地私有化（亿元 A 轮）胜过远程共享云 ECL，清析智研 AI 表征整机半年获近亿；② 分成侧晶泰 FY25 营收 8.03 亿首次全年盈利 1.346 亿并签协鑫 10 亿/5 年钙钛矿长约，深度原理 A 系列约 10 亿靠美妆短验证签欧莱雅与杉海双轨分成，CuspAI（26 亿）待 PoC 转万吨实单；③ 实体侧 Forge Nano（2026.10 纳斯达克 SPAC 估值 12 亿美元上市）与 Zymergen（单押 Hyaline 薄膜遭产线拒收、50 亿峰值归零破产）构成最锋利正反镜鉴。",
                "mech_h": "物理产品没有上线后“热更新”容错机制：先有工业装备/多客户造血底盘（Forge Nano）或强制法规替换窗口（Orbital 无 PFAS 液冷），再叠加 AI 放大效率，才可穿越 24–36 个月 J 型现金流曲线。",
                "mech_s": "合作研发必须优先选择 6–18 个月短验证、按克计价高毛利切口（如美妆功效小分子），并锁定合作龙头真实产线承接力。",
                "counter_h": "需严格穿透晶泰盈利中的非经常性损益（扣非经营现金流）以及深度原理从美妆向大工业复制的跨越难度；Orbital 以 5000 万美元双线推进化学品老化与液冷硬件容错率亦不高。",
                "counter_s": "同时需警惕远程共享云实验（ECL）被工业保密红线证伪、非标自动化集成摊薄毛利至 30% 以下。",
                "bound_h": "未来三年检验路径四成色的朴素标尺：剔除探索费与首付款后，全行业能跑出多少过亿元工业材料「实收销售分成」？",
                "bound_s": "评估路径五实体标的只有一个硬前提：在跨过 2–4 年产线良率与千小时老化认证前，是否具备成熟工业产线底盘、强制法规窗口或足够现金流安全垫。",
                "h_a": ("四大高壁垒终局生态位（ELN 入口 / 前沿模型与国产底座 / 本地自动化与 AI 表征仪器 / 垂直实体与合作闭环）将在 2026–2030 收敛胜出", "已出现 Forge Nano 上市、晶泰首盈、鸿之微/清析智研获产业重仓等扎实商业闭环样本", "按季度跟踪 Forge Nano 核心营收、晶泰协鑫 GW 级良率与 Orbital 无 PFAS 放量"),
                "h_b": ("高估值重折旧与长零收入窗口项目（Periodic/Lila/CuspAI）在未来 2–3 年将面临严苛现金流重估", "一级市场资本周期波动叠加工业认证不可压缩性", "持续审计重资产项目的扣非经营现金流与单客复购率"),
            },
        ],
    },
    {
        "stage_id": "AI4M-S5",
        "issue_id": "RM-05",
        "code": "05",
        "label": "资本配置与行动",
        "question": "面对 $10 亿广义市场与 $26–75 亿估值剪刀差，当下高确定性切口与估值陷阱在哪？",
        "short_verdict": "规避泛化重资产全赛道豪赌，优先押注“验证 ≤18 个月刚需场景”与“AI 原生表征仪器 / 工艺放大 AI”两大蓝海",
        "status": "contested",
        "theory_name": "资本周期 × 估值剪刀差与风险回报非对称性",
        "split_rationale": "把「高确定性细分切口与结构性蓝海」与「一级市场泡沫与估值陷阱」正交对照，直接服务投资与创业选方向决策。",
        "subtopics": [
            {
                "topic_id": "ai4m-5-1",
                "code": "5.1",
                "title": "未来 18 个月哪些刚需场景与结构性蓝海确定性最高？",
                "short_verdict": "算力散热墙（>2000W）与 PFAS 禁令倒逼硬需求；「AI 原生表征仪器」与「工艺放大 AI」竞争格局极佳",
                "split_dimension": "高确定性下注切口与蓝海",
                "status": "supported",
                "verdict_h": "优先押注“验证周期 ≤18 个月 + 刚性倒逼需求”场景，以及“AI 原生表征仪器”与“工艺放大 AI”两大结构性蓝海。",
                "verdict_s": "高功耗 GPU 散热墙（>2000W）与欧美 PFAS 禁用死线比纯碳中和付费更硬核；同时表征保真与中试放大直击全行业真瓶颈且巨头尚未垄断。",
                "mech_h": "法规禁令与算力物理墙创造“不换材料就无法出货”的刚性时间表，大幅压缩客户观望期。",
                "mech_s": "仪器软硬一体直卖（如 AI 原生谱学/表征设备）兼具高毛利、清晰采购预算与天然私有数据入口三重优势。",
                "counter_h": "细分切口若市场空间过窄，需提前设计好从首切口向相邻材料/工序横向扩张的路线图。",
                "counter_s": "需防范单一合规红利退潮或下游大客户扶持二供压价。",
                "bound_h": "提案体检 PROP-01（AI 原生表征仪器）与 PROP-03（无 PFAS 算力散热材料）通过门禁得分最高。",
                "bound_s": "适用于常规 VC/产业基金 5–7 年周期与高确定性创业切入；需配套验证下游标杆首客 LOI。",
                "h_a": ("算力散热墙 + PFAS 禁令将在未来 24 个月催生首批规模化 AI4M 商业标杆", "单卡功耗与合规死线属于硬工程与法律约束，不可无限推迟", "跟踪液冷液、先进封装材料与无 PFAS 替代品 2026–2027 年实际放量订单"),
                "h_b": ("传统化工巨头通过内部快速跟进吞噬大部分刚需替代红利", "3M/科慕/万华等拥有现成渠道与产能，可迅速推出合规替代牌号", "对比初创与传统化工巨头在无 PFAS 散热液送样认证上的进度"),
            },
            {
                "topic_id": "ai4m-5-2",
                "code": "5.2",
                "title": "面对 $10 亿市场与 $26–75 亿一级估值剪刀差，哪些重资产陷阱必须规避？",
                "short_verdict": "严防泛化通用超级实验室的高折旧与 24 个月估值重估冲击，绝不把高估值融资等同于商业成功",
                "split_dimension": "一级估值泡沫与止损红线",
                "status": "challenged",
                "verdict_h": "一级市场按“通用科学超级智能赢家通吃”给出 $26–75 亿天价估值，与上市公司标尺存在剧烈剪刀差。",
                "verdict_s": "2026 年 AI4M 广义市场规模仅约 $10 亿，上市公司标尺 Schrödinger 提示材料商业化远慢于制药，一旦头部重资产实验室 24 个月兑现不及预期将触发全板块重估。",
                "mech_h": "顶级资本的 FOMO 叙事把“算力+大模型”的互联网赢家通吃逻辑错误套用到了高度碎片化的物理材料世界。",
                "mech_s": "同时横跨超导、电池与高分子多赛道的通用 L4 机器人实验室（PROP-04）资本消耗极大且商业闭环最远。",
                "counter_h": "若某一超级实验室在能源/半导体等超大品类跑出颠覆性专利授权大单，仍可能兑现极端期权回报。",
                "counter_s": "但该类高波动期权仅适配超长周期主权/超级基金，绝不适合常规资金在泡沫高位接盘。",
                "bound_h": "红线：0 处将高估值融资新闻等同于商业化成功或基金净现金回报；缺乏反事实对照与实收现金流前严控估值倍数。",
                "bound_s": "核心止损触发器（SHOCK-03）：若某 $20B+ 或头部 $2B+ 超级实验室连续 24 个月无规模化量产交付，立即下调全赛道泛化平台估值锚。",
                "h_a": ("坚持商业化现金流与 18 个月验证纪律可避开一级市场估值泡沫回撤", "二级市场与产业并购终将回归毛利、复购与可量产交付实绩", "建立一级融资估值与可比上市公司 PS/毛利的季度剪刀差监控表"),
                "h_b": ("明星超级实验室凭借资本壁垒与人才虹吸持续拉开技术代差并再融巨资", "主权基金与科技巨头出于战略安全持续为其买单，不以短期财务盈利考核", "跟踪海外头部超级实验室的产业合同实收现金占比与下一轮领投结构"),
            },
        ],
    },
]


def extract_fulltext_from_disk(path_str: str, fallback_excerpt: str) -> tuple[str, str]:
    """Read real .md/.txt/.json or extract .pdf pages via pypdf so BUG-03 is permanently solved."""
    if not path_str:
        return fallback_excerpt or "", "txt"
    p = pathlib.Path(path_str)
    ext = p.suffix.lower().lstrip(".") or "txt"
    if not p.exists():
        return fallback_excerpt or "", ext
    if ext in ("md", "txt", "json"):
        try:
            return p.read_text(encoding="utf-8", errors="ignore")[:24000], ext
        except Exception:
            return fallback_excerpt or "", ext
    if ext == "pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(p))
            chunks = []
            for idx, page in enumerate(reader.pages[:15]):
                txt = (page.extract_text() or "").strip()
                if txt:
                    chunks.append(f"[第 {idx + 1} 页]\n{txt}")
            merged = "\n\n".join(chunks)[:24000]
            return (merged if merged else (fallback_excerpt or "")), "pdf"
        except Exception:
            return fallback_excerpt or "", "pdf"
    return fallback_excerpt or "", ext


def synthesize_legacy_rationale_tau(rel_type: str, src_cn: str, tgt_cn: str, exp_cn: str) -> dict[str, str]:
    """Upgrade locked legacy edges with structured Rationale tau (mechanism / preconditions / invalidation_trigger)."""
    if rel_type in ("Challenges", "Shifts-Constraint"):
        return {
            "mechanism": exp_cn or f"{src_cn}对{tgt_cn}形成反例证伪或约束迁移。",
            "preconditions": f"在真实生产/全周期统计口径下评估「{tgt_cn}」的净效果，而非仅看局部演示指标。",
            "invalidation_trigger": f"若后续大样本独立实证或审计数据证明「{src_cn}」所述摩擦已被低成本消除。",
        }
    if rel_type in ("Validates", "Operationalizes"):
        return {
            "mechanism": exp_cn or f"{src_cn}从实证或实践层面对「{tgt_cn}」提供支撑。",
            "preconditions": f"样本机构具备相应的组织配套、数据基础与合规落地条件。",
            "invalidation_trigger": f"若规模化推广阶段出现边际适配成本反噬或反事实对照推翻该正向收益。",
        }
    return {
        "mechanism": exp_cn or f"{src_cn}与{tgt_cn}之间存在结构性逻辑关联（{rel_type}）。",
        "preconditions": "当前行业技术成熟度、算力/人力成本结构及市场治理格局维持现行趋势。",
        "invalidation_trigger": "若底层技术范式、监管法规或头部生态供给格局发生结构性逆转。",
    }


def run_migration(db_path: pathlib.Path = DEFAULT_DB_PATH, force_rebuild: bool = True):
    if force_rebuild and db_path.exists():
        db_path.unlink()
    repo = SrosRepository(db_path)
    repo.init_schema()

    v22 = sqlite3.connect(str(SRC_V22_DB))
    v22.row_factory = sqlite3.Row
    syn = json.loads(SRC_V3_SYN.read_text(encoding="utf-8"))
    bi_v3 = json.loads(SRC_BI_V3.read_text(encoding="utf-8")) if SRC_BI_V3.exists() else {}
    bi_nodes = bi_v3.get("nodes", {}) if isinstance(bi_v3, dict) else {}
    bi_rels = bi_v3.get("rels", {}) if isinstance(bi_v3, dict) else {}
    ai4m = json.loads(SRC_AI4M_HLG.read_text(encoding="utf-8"))
    ai4m_v3 = json.loads(SRC_AI4M_V3.read_text(encoding="utf-8"))

    # Collect locked relation IDs from v3.2 synthesis so we guarantee 100% Rationale tau coverage on them
    locked_v3_rels: set[str] = set()
    for st in syn["stages"]:
        locked_v3_rels.update(str(x) for x in st.get("theory_rel_ids", []))
    for tp in syn["topics"]:
        for blk in tp.get("blocks", []):
            locked_v3_rels.update(str(x) for x in blk.get("source_rel_ids", []))
        for side in ("h_a", "h_b"):
            h = tp.get("hypotheses", {}).get(side)
            if h:
                locked_v3_rels.update(str(x) for x in h.get("source_rel_ids", []))
    for xl in syn["cross_links"]:
        locked_v3_rels.update(str(x) for x in xl.get("bridge_rel_ids", []))
    locked_v3_rels.update(collect_all_enriched_locked_rel_ids())

    with repo.connect() as con:
        # --------------------------------------------------------------
        # 1. Domains (16 core + 5 legacy extended + 5 AI4M extended)
        # --------------------------------------------------------------
        for r in v22.execute("SELECT * FROM domains").fetchall():
            did = str(r["domain_id"])
            is_ext = 1 if (not did.isdigit() or int(did) > 16) else 0
            con.execute(
                "INSERT OR REPLACE INTO domains (domain_id, name, group_name, is_extended, track_scope, theory_anchor, description) VALUES (?, ?, ?, ?, 'global', ?, ?)",
                (did, r["name"] if "name" in r.keys() else str(r[1]), r["group_name"] if "group_name" in r.keys() else "", is_ext, "", ""),
            )
        for dm in ai4m["domains"]:
            did = str(dm["domain_id"])
            is_ext = 0 if dm.get("is_core_16") else 1
            scope = "ai4m" if is_ext else "global"
            con.execute(
                "INSERT OR REPLACE INTO domains (domain_id, name, group_name, is_extended, track_scope, theory_anchor, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (did, dm["cn_name"], dm.get("group_name", ""), is_ext, scope, dm.get("academic_theory", ""), dm.get("en_name", "")),
            )

        # --------------------------------------------------------------
        # 2. Organizations (37 legacy) + AI4M source groups (6) + AI4M players (30 merged with 16 v3 enriched cases)
        # --------------------------------------------------------------
        for o in v22.execute("SELECT * FROM organizations").fetchall():
            con.execute(
                """
                INSERT OR REPLACE INTO organizations_and_players
                (entity_id, name, en_name, entity_type, org_group, org_group_label, profile_fact, doc_count, relation_count)
                VALUES (?, ?, ?, 'org', ?, ?, ?, ?, ?)
                """,
                (
                    o["org_id"],
                    o["name"],
                    o["full_name"] or "",
                    o["org_group"] or "",
                    o["org_group_label"] or "",
                    f"{o['org_group_label'] or '研究机构'} · 收录 {o['doc_count']} 篇文献 / {o['relation_count']} 条逻辑关系",
                    o["doc_count"] or 0,
                    o["relation_count"] or 0,
                ),
            )

        sg_map: dict[str, str] = {}
        for sg in ai4m["source_groups"]:
            eid = f"AI4M-SG-{sg['id']}"
            sg_map[sg["id"]] = eid
            sg_map[sg["name"]] = eid
            con.execute(
                """
                INSERT OR REPLACE INTO organizations_and_players
                (entity_id, name, entity_type, org_group, org_group_label, profile_fact)
                VALUES (?, ?, 'source_group', 'AI4M', 'AI4M 信源阵营', ?)
                """,
                (eid, sg["name"], sg.get("desc", sg["name"])),
            )

        # Build enriched case lookup by normalized name
        v3_cases = ai4m_v3.get("cases", [])
        v3_by_name: dict[str, dict] = {}
        for c in v3_cases:
            for key in (c.get("name", ""), c.get("en", "")):
                if key:
                    v3_by_name[key.lower().strip()] = c
                    v3_by_name[key.split("（")[0].split("(")[0].lower().strip()] = c

        player_id_by_name: dict[str, str] = {}
        matched_v3_ids: set[str] = set()
        for idx, pl in enumerate(ai4m["players"], start=1):
            pname = pl["name"]
            eid = f"AI4M-CO-{idx:02d}"
            player_id_by_name[pname] = eid
            # Match enriched 5D case
            enr = None
            for k_try in (pname.lower().strip(), pname.split("（")[0].split("(")[0].lower().strip()):
                if k_try in v3_by_name:
                    enr = v3_by_name[k_try]
                    break
            if not enr:
                for c in v3_cases:
                    cn = c.get("name", "").lower()
                    en = c.get("en", "").lower()
                    if (pname.lower() in cn) or (cn and cn.split("（")[0] in pname.lower()) or (en and pname.lower() in en):
                        enr = c
                        break
            if enr:
                matched_v3_ids.add(enr["id"])
            tech_sc = enr.get("material_system_core", "") + " ｜ " + enr.get("algo_tech_core", "") if enr else ""
            pricing = enr.get("monetization", "") or enr.get("contract_anatomy", "") if enr else ""
            gene = enr.get("founder_dna_note", "") or enr.get("dna_name", "") if enr else ""
            linked_rids = [f"AI4M-REL-{x}" for x in pl.get("linked_rel_ids", [])]
            con.execute(
                """
                INSERT OR REPLACE INTO organizations_and_players
                (entity_id, name, en_name, entity_type, region, tier, org_group, org_group_label,
                 profile_fact, tech_scenario, pricing_ledger, gene_diff, enriched_json, linked_rel_ids_json, relation_count)
                VALUES (?, ?, ?, 'company', ?, ?, 'AI4M', 'AI4M 标的公司', ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    pname,
                    enr.get("en", "") if enr else "",
                    pl.get("region", enr.get("region", "") if enr else ""),
                    pl.get("tier", enr.get("dna_short", "") if enr else ""),
                    pl.get("fact", enr.get("one_liner", "") if enr else ""),
                    tech_sc.strip(" ｜"),
                    pricing,
                    gene,
                    jdump(enr or {}),
                    jdump(linked_rids),
                    len(linked_rids),
                ),
            )

        # Ensure any remaining v3_cases not in players[] are also imported
        extra_idx = len(ai4m["players"]) + 1
        for c in v3_cases:
            if c["id"] in matched_v3_ids:
                continue
            eid = f"AI4M-CO-{extra_idx:02d}"
            extra_idx += 1
            player_id_by_name[c["name"]] = eid
            con.execute(
                """
                INSERT OR REPLACE INTO organizations_and_players
                (entity_id, name, en_name, entity_type, region, tier, org_group, org_group_label,
                 profile_fact, tech_scenario, pricing_ledger, gene_diff, enriched_json, linked_rel_ids_json, relation_count)
                VALUES (?, ?, ?, 'company', ?, ?, 'AI4M', 'AI4M 标的公司', ?, ?, ?, ?, ?, '[]', 0)
                """,
                (
                    eid,
                    c["name"],
                    c.get("en", ""),
                    c.get("region", ""),
                    c.get("dna_short", ""),
                    c.get("one_liner", ""),
                    f"{c.get('material_system_core', '')} ｜ {c.get('algo_tech_core', '')}".strip(" ｜"),
                    c.get("monetization", ""),
                    c.get("founder_dna_note", ""),
                    jdump(c),
                ),
            )

        # --------------------------------------------------------------
        # 3. Documents (533 legacy docs with REAL MD/PDF fulltext + 6 AI4M canonical synthesis docs)
        # --------------------------------------------------------------
        pdf_ok = 0
        for d in v22.execute("SELECT * FROM documents").fetchall():
            org_id = d["org_id"]
            tids = ["studio"] if org_id in STUDIO_ORGS else ["ai"]
            if "studio" in (d["title"] or "").lower() and "studio" not in tids:
                tids.append("studio")
            full_text, fmt = extract_fulltext_from_disk(d["original_path"] or "", d["excerpt"] or "")
            if fmt == "pdf" and len(full_text) > len(d["excerpt"] or ""):
                pdf_ok += 1
            grade = "A-已核实事实" if (d["org_group"] in ("A", "D", "R")) else "B-机构自报"
            con.execute(
                """
                INSERT OR REPLACE INTO documents
                (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format, content_hash,
                 full_text, excerpt, evidence_grade, published_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["doc_id"],
                    org_id,
                    jdump(tids),
                    d["title"] or d["original_name"] or d["doc_id"],
                    d["source_url"] or "",
                    d["original_path"] or "",
                    fmt,
                    d["sha256"] or "",
                    full_text,
                    d["excerpt"] or full_text[:400],
                    grade,
                    d["published_at"] or "",
                ),
            )
            con.execute(
                "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
                (d["doc_id"], d["title"] or "", d["excerpt"] or "", full_text[:12000]),
            )

        # Add AI4M report & 6 source-group synthesis documents so every AI4M relation has a real clickable fulltext doc!
        ai4m_report_text = SRC_AI4M_REPORT.read_text(encoding="utf-8", errors="ignore") if SRC_AI4M_REPORT.exists() else ""
        sg_doc_id: dict[str, str] = {}
        for sg in ai4m["source_groups"]:
            doc_id = f"AI4M-DOC-{sg['id']}"
            sg_doc_id[sg["id"]] = doc_id
            sg_doc_id[sg["name"]] = doc_id
            ent_id = sg_map[sg["id"]]
            sg_rels = [r for r in ai4m["relations"] if r.get("source_group") in (sg["id"], sg["name"])]
            doc_body = "\n\n".join(
                f"【#{r['rel_id']} · {r['relation_type']} · {r.get('evidence_grade', '')}】\n"
                f"{r['source_cn']} → {r['target_cn']}\n"
                f"核心阐释：{r['explanation_cn']}\n"
                f"作用机制：{r.get('rationale_tau', {}).get('mechanism', '')}\n"
                f"成立前提：{r.get('rationale_tau', {}).get('preconditions', '')}\n"
                f"失效触发器：{r.get('rationale_tau', {}).get('invalidation_trigger', '')}"
                for r in sg_rels
            )
            title = f"AI4M 调研证据汇编 · {sg['name']}"
            con.execute(
                """
                INSERT OR REPLACE INTO documents
                (doc_id, entity_id, track_ids_json, title, storage_path, doc_format, content_hash,
                 full_text, excerpt, evidence_grade, published_at)
                VALUES (?, ?, '["ai4m"]', ?, ?, 'md', ?, ?, ?, 'A-已核实事实', '2026-11-30')
                """,
                (
                    doc_id,
                    ent_id,
                    title,
                    str(SRC_AI4M_REPORT),
                    hashlib.sha256(doc_body.encode("utf-8")).hexdigest()[:16],
                    doc_body or ai4m_report_text[:12000],
                    f"AI4M HLG v2.1 深度梳理 · {sg['name']}（收录 {len(sg_rels)} 条带 Rationale τ 的受控逻辑边）。",
                ),
            )
            con.execute(
                "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
                (doc_id, title, sg["name"], (doc_body or ai4m_report_text)[:12000]),
            )

        # --------------------------------------------------------------
        # 4. HLG Nodes (7,517 legacy + 76 AI4M) & HLG Relations (9,232 legacy + 58 AI4M)
        # --------------------------------------------------------------
        for n in v22.execute("SELECT * FROM hlg_nodes").fetchall():
            nk = n["node_key"] if "node_key" in n.keys() else n[1]
            lcn = n["label_cn"] if "label_cn" in n.keys() else (n["label"] if "label" in n.keys() else nk)
            len_ = n["label"] if "label" in n.keys() else ""
            layer = n["layer"] if "layer" in n.keys() else "T2"
            con.execute(
                """
                INSERT OR IGNORE INTO hlg_nodes (node_id, canonical_key, layer, label_cn, label_en, track_ids_json)
                VALUES (?, ?, ?, ?, ?, '["ai","studio"]')
                """,
                (f"N-V22-{n[0]}", nk, layer or "T2", lcn or len_ or nk, len_ or ""),
            )

        for n in ai4m["nodes"]:
            ck = f"AI4M:{n['key']}"
            con.execute(
                """
                INSERT OR REPLACE INTO hlg_nodes (node_id, canonical_key, layer, label_cn, label_en, domain_ids_json, track_ids_json, degree)
                VALUES (?, ?, ?, ?, ?, ?, '["ai4m"]', ?)
                """,
                (
                    f"N-AI4M-{n['key']}",
                    ck,
                    n.get("layer", "T2"),
                    n["cn"],
                    n.get("en", ""),
                    jdump(n.get("domain_ids", [])),
                    int(n.get("degree", 0)),
                ),
            )

        # Migrate 9,232 legacy relations (overlay bilingual_cache_v3 for 100% natural Chinese on locked edges)
        for r in v22.execute("SELECT * FROM doc_relations").fetchall():
            rid = str(r["rel_id"])
            org_id = r["org_id"]
            tids = ["studio"] if org_id in STUDIO_ORGS else ["ai"]
            src_cn = bi_nodes.get(r["source_key"]) or bi_nodes.get(r["source_label"] or "") or r["source_cn"] or r["source_label"] or r["source_key"]
            tgt_cn = bi_nodes.get(r["target_key"]) or bi_nodes.get(r["target_label"] or "") or r["target_cn"] or r["target_label"] or r["target_key"]
            exp_cn = bi_rels.get(rid) or r["explanation_cn"] or r["explanation"] or ""
            tau = synthesize_legacy_rationale_tau(r["relation_type"], src_cn, tgt_cn, exp_cn) if rid in locked_v3_rels else {}
            is_hs = 1 if r["relation_type"] in ("Challenges", "Shifts-Constraint", "Validates", "Signals", "Emerges-From") else 0
            con.execute(
                """
                INSERT OR REPLACE INTO hlg_relations
                (rel_id, doc_id, entity_id, domain_id, track_ids_json,
                 source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                 relation_type, stance, is_high_signal, evidence_grade, confidence,
                 explanation_cn, quote_snippet, rationale_tau_json, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'A-已核实事实', ?, ?, ?, ?, 'active')
                """,
                (
                    rid,
                    r["doc_id"],
                    org_id,
                    str(r["domain_id"] or ""),
                    jdump(tids),
                    r["source_key"],
                    src_cn,
                    r["source_layer"] or "T2",
                    r["target_key"],
                    tgt_cn,
                    r["target_layer"] or "T2",
                    r["relation_type"],
                    r["stance"] or "neutral",
                    is_hs,
                    float(r["confidence"] or 0.85),
                    exp_cn,
                    (r["explanation"] or exp_cn)[:280],
                    jdump(tau),
                ),
            )

        # Migrate 58 AI4M relations (100% Rationale tau + linked_players)
        ai4m_rels_by_issue: dict[str, list[dict]] = {}
        for r in ai4m["relations"]:
            rid = f"AI4M-REL-{r['rel_id']}"
            sg_val = r.get("source_group", "")
            ent_id = sg_map.get(sg_val, next(iter(sg_map.values())))
            doc_id = sg_doc_id.get(sg_val, next(iter(sg_doc_id.values())))
            linked_eids = [player_id_by_name[p] for p in r.get("linked_players", []) if p in player_id_by_name]
            conf = float(r.get("confidence", 9))
            if conf > 1.0:
                conf = round(conf / 10.0, 2)
            con.execute(
                """
                INSERT OR REPLACE INTO hlg_relations
                (rel_id, doc_id, entity_id, domain_id, track_ids_json,
                 source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                 relation_type, stance, is_high_signal, evidence_grade, confidence,
                 explanation_cn, quote_snippet, rationale_tau_json, linked_entity_ids_json, status)
                VALUES (?, ?, ?, ?, '["ai4m"]', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                """,
                (
                    rid,
                    doc_id,
                    ent_id,
                    str(r.get("domain_id", "")),
                    f"AI4M:{r['source_key']}",
                    r["source_cn"],
                    r.get("source_layer", "T2"),
                    f"AI4M:{r['target_key']}",
                    r["target_cn"],
                    r.get("target_layer", "T2"),
                    r["relation_type"],
                    r.get("stance", "neutral"),
                    1 if r.get("is_high_signal") else 0,
                    r.get("evidence_grade", "A-已核实事实"),
                    conf,
                    r["explanation_cn"],
                    r["explanation_cn"][:260],
                    jdump(r.get("rationale_tau", {})),
                    jdump(linked_eids),
                ),
            )
            for iid in r.get("issue_ids", []):
                ai4m_rels_by_issue.setdefault(iid, []).append({**r, "v4_rel_id": rid})

        # --------------------------------------------------------------
        # 4B. Full 997-Document / 15,717-Edge HLG v2.2 Corpus Merge (v5.7)
        #     Preserves 100% of existing locked rel_ids while adding all ~489 net-new docs & ~10k+ net-new edges!
        # --------------------------------------------------------------
        all997_docs_added = 0
        all997_rels_added = 0
        if SRC_ALL997.exists():
            d997 = json.loads(SRC_ALL997.read_text(encoding="utf-8"))
            existing_doc_by_fname: dict[str, str] = {}
            for dr in con.execute("SELECT doc_id, title, storage_path FROM documents").fetchall():
                if dr["storage_path"]:
                    existing_doc_by_fname[pathlib.Path(dr["storage_path"]).name.lower()] = dr["doc_id"]
                if dr["title"]:
                    existing_doc_by_fname[dr["title"].lower().strip()] = dr["doc_id"]

            existing_orgs = {
                er["entity_id"] for er in con.execute("SELECT entity_id FROM organizations_and_players").fetchall()
            }
            existing_rel_sigs = {
                (
                    (rr["source_cn"] or "").strip().lower(),
                    (rr["target_cn"] or "").strip().lower(),
                    rr["relation_type"],
                )
                for rr in con.execute("SELECT source_cn, target_cn, relation_type FROM hlg_relations").fetchall()
            }
            valid_rt = {
                "Anchors", "Emerges-From", "Signals", "Validates",
                "Challenges", "Operationalizes", "Couples-With", "Shifts-Constraint",
            }
            node_cn_map: dict[str, str] = {}
            for nd in (d997.get("raw_graph") or {}).get("nodes") or []:
                lbl = (nd.get("label") or "").strip()
                cn = (nd.get("cn_label") or "").strip()
                if lbl and cn:
                    node_cn_map[lbl.lower()] = cn

            def _map_layer(raw_l, label_l: str) -> str:
                if raw_l in (3, "3", "T3", "L3"):
                    return "T3"
                if raw_l in (1, "1", "T1", "L1"):
                    return "T1"
                if raw_l in (2, "2", "T2", "L2"):
                    return "T2"
                return "T3" if label_l in DOMAIN_EN_TO_ID else "T2"

            # 1) Register any missing organizations from 997-doc corpus
            for doc in d997.get("documents") or []:
                sid = (doc.get("source_id") or "").strip()
                org_lbl = (doc.get("org") or "").strip()
                grp = (doc.get("group") or "O").strip()[:1] or "O"
                if sid and sid not in existing_orgs:
                    clean_org = org_lbl[len(sid):].strip() if org_lbl.startswith(sid) else (org_lbl or sid)
                    con.execute(
                        """
                        INSERT OR IGNORE INTO organizations_and_players
                        (entity_id, name, en_name, entity_type, region, tier, org_group, org_group_label, profile_fact)
                        VALUES (?, ?, ?, 'org', '', ?, ?, ?, ?)
                        """,
                        (sid, clean_org or sid, clean_org or sid, f"997篇全库·{grp}类机构", grp, GROUP_CN_LABELS.get(grp, "扩展研究源"), f"来自 997 篇战略研究 HLG v2.2 全库（{org_lbl}）。"),
                    )
                    existing_orgs.add(sid)

            # 2) Ingest all net-new documents & doc-level HLG relations across all 997 docs
            rel_seq = 0
            for doc in d997.get("documents") or []:
                gidx = int(doc.get("global_index") or 0)
                orig_name = (doc.get("original_name") or f"all997_doc_{gidx}").strip()
                orig_path = (doc.get("original_path") or "").strip()
                sid = (doc.get("source_id") or "").strip() or None
                org_lbl = (doc.get("org") or sid or "997篇底库").strip()
                grp = (doc.get("group") or "O").strip()
                fname_low = orig_name.lower()
                doc_id = existing_doc_by_fname.get(fname_low)

                l3_list = doc.get("Level3") or []
                l2_list = doc.get("Level2") or []
                l1_list = doc.get("Level1") or []
                tids = ["studio"] if (sid in STUDIO_ORGS or "studio" in orig_name.lower()) else ["ai"]
                if any(k in orig_name.lower() for k in ("material", "chemist", "battery", "catalyst", "材料", "电池")):
                    tids = list(dict.fromkeys(tids + ["ai4m"]))

                if not doc_id:
                    doc_id = f"DOC-997-{gidx:04d}"
                    clean_title = pathlib.Path(orig_name).stem
                    l_summary = (
                        f"【997篇全库 · {org_lbl}】"
                        f"L3战略域：{' / '.join(l3_list[:4])}；"
                        f"L2核心议题：{'；'.join(l2_list[:4])}；"
                        f"L1实证机制：{'；'.join(l1_list[:4])}"
                    )
                    ft_disk = ""
                    if orig_path and orig_path.lower().endswith((".md", ".txt")):
                        pp = pathlib.Path(orig_path)
                        if pp.is_file():
                            try:
                                ft_disk = pp.read_text(encoding="utf-8", errors="ignore")[:8000]
                            except Exception:
                                ft_disk = ""
                    full_txt = (ft_disk or l_summary)[:16000]
                    excerpt = l_summary[:420]
                    fmt = pathlib.Path(orig_name).suffix.lstrip(".").lower() or "md"
                    con.execute(
                        """
                        INSERT OR IGNORE INTO documents
                        (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format, content_hash, full_text, excerpt, evidence_grade, published_at)
                        VALUES (?, ?, ?, ?, '', ?, ?, ?, ?, ?, 'A-已核实事实', '2026-11')
                        """,
                        (doc_id, sid, jdump(tids), clean_title, orig_path, fmt, hashlib.sha256(orig_name.encode("utf-8")).hexdigest()[:16], full_txt, excerpt),
                    )
                    con.execute(
                        "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
                        (doc_id, clean_title, excerpt, full_txt[:12000]),
                    )
                    existing_doc_by_fname[fname_low] = doc_id
                    all997_docs_added += 1

                # Infer primary domain_id for this document from its L3 anchors
                doc_dom_id = "7"
                for l3_item in l3_list:
                    mapped = DOMAIN_EN_TO_ID.get(str(l3_item).strip().lower())
                    if mapped:
                        doc_dom_id = mapped
                        break

                l3_low = {str(x).strip().lower() for x in l3_list}
                l1_low = {str(x).strip().lower() for x in l1_list}

                for rel in doc.get("Relations") or []:
                    src = str(rel.get("source") or "").strip()
                    tgt = str(rel.get("target") or "").strip()
                    rtype = str(rel.get("relation") or rel.get("relation_type") or "Signals").strip()
                    if not src or not tgt or rtype not in valid_rt:
                        continue
                    src_cn = node_cn_map.get(src.lower()) or src
                    tgt_cn = node_cn_map.get(tgt.lower()) or tgt
                    sig = (src_cn.lower(), tgt_cn.lower(), rtype)
                    if sig in existing_rel_sigs:
                        continue
                    existing_rel_sigs.add(sig)
                    rel_seq += 1
                    rid = f"A997-REL-{rel_seq:05d}"

                    s_lay = "T3" if src.lower() in l3_low or src.lower() in DOMAIN_EN_TO_ID else ("T1" if src.lower() in l1_low else _map_layer(rel.get("source_layer"), src.lower()))
                    t_lay = "T3" if tgt.lower() in l3_low or tgt.lower() in DOMAIN_EN_TO_ID else ("T1" if tgt.lower() in l1_low else _map_layer(rel.get("target_layer"), tgt.lower()))
                    dom_id = DOMAIN_EN_TO_ID.get(src.lower()) or DOMAIN_EN_TO_ID.get(tgt.lower()) or doc_dom_id

                    sk = f"{s_lay}::{src.lower()[:48]}"
                    tk = f"{t_lay}::{tgt.lower()[:48]}"
                    for ck, cn, en_lbl, lay in ((sk, src_cn, src, s_lay), (tk, tgt_cn, tgt, t_lay)):
                        con.execute(
                            """
                            INSERT OR IGNORE INTO hlg_nodes (node_id, canonical_key, layer, label_cn, label_en, domain_ids_json, track_ids_json, degree)
                            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                            """,
                            (f"N997-{hashlib.md5(ck.encode('utf-8')).hexdigest()[:10]}", ck, lay, cn[:60], en_lbl[:80], jdump([dom_id]), jdump(tids)),
                        )

                    raw_conf = float(rel.get("confidence") or 8)
                    conf = round(raw_conf / 10.0, 2) if raw_conf > 1.0 else round(raw_conf, 2)
                    exp_raw = str(rel.get("explanation") or "").strip()
                    exp_full = f"【{org_lbl} · {rtype}】{exp_raw}" if exp_raw else f"【{org_lbl}】{src_cn} -> {tgt_cn}"
                    stance = "challenge" if rtype in ("Challenges", "Shifts-Constraint") else ("support" if rtype in ("Validates", "Operationalizes") else "neutral")
                    is_hs = 1 if rtype in ("Challenges", "Shifts-Constraint", "Validates", "Signals", "Emerges-From") else 0
                    grade = "B-机构自报" if grp == "C" else "A-已核实事实"
                    con.execute(
                        """
                        INSERT OR IGNORE INTO hlg_relations
                        (rel_id, doc_id, entity_id, domain_id, track_ids_json,
                         source_key, source_cn, source_layer, target_key, target_cn, target_layer,
                         relation_type, stance, is_high_signal, evidence_grade, confidence,
                         explanation_cn, quote_snippet, rationale_tau_json, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', 'active')
                        """,
                        (rid, doc_id, sid, dom_id, jdump(tids), sk, src_cn[:72], s_lay, tk, tgt_cn[:72], t_lay, rtype, stance, is_hs, grade, conf, exp_full[:340], exp_raw[:260]),
                    )
                    all997_rels_added += 1

            # Refresh doc_count & relation_count on organizations_and_players
            con.execute("""
                UPDATE organizations_and_players
                SET doc_count = (SELECT COUNT(*) FROM documents d WHERE d.entity_id = organizations_and_players.entity_id),
                    relation_count = (SELECT COUNT(*) FROM hlg_relations r WHERE r.entity_id = organizations_and_players.entity_id)
                WHERE entity_type = 'org'
            """)
            print(f"  [all997 merge] added_docs={all997_docs_added}, added_relations={all997_rels_added}")

        # --------------------------------------------------------------
        # 5. Tracks #1 (AI 与价值创造) & #2 (Venture Studio) — Deepened v5.3 AI4M-Parity Architecture
        #    (5 stages × 10 L1 topics × 40 conclusion blocks × 20 competing hypotheses per track)
        # --------------------------------------------------------------
        for idx, tr in enumerate(syn["tracks"], start=1):
            ov = TRACK_OVERRIDES.get(tr["track_id"], {})
            con.execute(
                """
                INSERT INTO tracks (track_id, name, tag, question, short_verdict, status, decision_line, stop_condition, review_trigger, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tr["track_id"],
                    ov.get("name", tr["name"]),
                    ov.get("tag", tr["tag"]),
                    ov.get("question", tr["question"]),
                    ov.get("short_verdict", tr["short_verdict"]),
                    ov.get("status", tr["status"]),
                    ov.get("decision_line", tr["decision_line"]),
                    ov.get("stop_condition", tr["stop_condition"]),
                    ov.get("review_trigger", tr["review_trigger"]),
                    idx,
                ),
            )

        for track_id, stage_specs in (("ai", AI_STAGE_SPECS), ("studio", STUDIO_STAGE_SPECS)):
            for s_idx, sp in enumerate(stage_specs, start=1):
                con.execute(
                    """
                    INSERT INTO stages (stage_id, track_id, code, label, question, short_verdict, theory_name, split_rationale, theory_rel_ids_json, status, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sp["stage_id"],
                        track_id,
                        sp["code"],
                        sp["label"],
                        sp["question"],
                        sp["short_verdict"],
                        sp.get("theory_name", ""),
                        sp.get("split_rationale", ""),
                        jdump(sp.get("theory_rel_ids", [])),
                        sp.get("status", "contested"),
                        s_idx,
                    ),
                )
                for t_idx, sub in enumerate(sp["subtopics"], start=1):
                    con.execute(
                        """
                        INSERT INTO topics (topic_id, track_id, stage_id, code, title, short_verdict, split_dimension, status, sort_order)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            sub["topic_id"],
                            track_id,
                            sp["stage_id"],
                            sub["code"],
                            sub["title"],
                            sub["short_verdict"],
                            sub["split_dimension"],
                            sub["status"],
                            (s_idx - 1) * 2 + t_idx,
                        ),
                    )
                    src_rels = sub.get("source_rels", [])
                    sup_rels = sub.get("support_rels", []) or src_rels[:3]
                    chg_rels = sub.get("challenge_rels", []) or src_rels[-2:]
                    is_gap_bound = sub["status"] == "gap" or ("待补一手数据" in sub.get("bound_s", ""))
                    gap_text = (
                        "本节点关键实证（如私域 LP 审计净 DPI / 非关联第二客户收入 / 产品级毛利与同口径人月账本）目前公开披露不足，诚实标为待补一手数据。"
                        if is_gap_bound
                        else ""
                    )
                    blocks_spec = [
                        ("verdict", "核心结论", sub["status"], sub["verdict_h"], sub["verdict_s"], "", src_rels[:5], sup_rels[:3], chg_rels[:2]),
                        ("mechanism", "支撑机制", "supported", sub["mech_h"], sub["mech_s"], "", sup_rels[:4], sup_rels[:4], []),
                        ("counter", "关键反证", "challenged", sub["counter_h"], sub["counter_s"], "", chg_rels[:4], [], chg_rels[:3]),
                        (
                            "boundary",
                            "适用边界与缺口",
                            "gap" if is_gap_bound else "contested",
                            sub["bound_h"],
                            sub["bound_s"],
                            gap_text,
                            src_rels[-4:],
                            sup_rels[:2],
                            chg_rels[:2],
                        ),
                    ]
                    for slot_type, slot_label, st_val, hl, sm, gn, srels, sp_r, ch_r in blocks_spec:
                        con.execute(
                            """
                            INSERT INTO conclusion_blocks
                            (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note,
                             source_rel_ids_json, support_rel_ids_json, challenge_rel_ids_json)
                            VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                f"{sub['topic_id']}:{slot_type}",
                                sub["topic_id"],
                                slot_type,
                                slot_label,
                                st_val,
                                hl,
                                sm,
                                gn,
                                jdump(list(dict.fromkeys(srels))),
                                jdump(list(dict.fromkeys(sp_r))),
                                jdump(list(dict.fromkeys(ch_r))),
                            ),
                        )
                    for side, code_lbl, hdata, hrels in (
                        ("h_a", "假设 A", sub["h_a"], sup_rels[:4] or src_rels[:3]),
                        ("h_b", "假设 B", sub["h_b"], chg_rels[:4] or src_rels[-3:]),
                    ):
                        con.execute(
                            """
                            INSERT INTO hypotheses (hyp_id, topic_id, side, code, version_no, title, premise, plan, source_rel_ids_json)
                            VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)
                            """,
                            (
                                f"{sub['topic_id']}:{side}",
                                sub["topic_id"],
                                side,
                                code_lbl,
                                hdata[0],
                                hdata[1],
                                hdata[2],
                                jdump(list(dict.fromkeys(hrels))),
                            ),
                        )

        # --------------------------------------------------------------
        # 6. Track #3: AI4M 材料科学 (5 stages × 10 topics × 40 blocks + 6 conflicts + shocks/proposals/PK)
        # --------------------------------------------------------------
        con.execute(
            """
            INSERT INTO tracks (track_id, name, tag, question, short_verdict, status, decision_line, stop_condition, review_trigger, sort_order)
            VALUES (
                'ai4m', 'AI4M 材料科学', '硬科技全景行研 · 12.08 最新版',
                'AI for 材料科学的真实双轨壁垒、五大商业化路径现金流与四大终局生态位在哪？',
                '非简单开源商品化：底层硬核物理建模与「数据—表征—工艺闭环」双轨并重，收敛为五大路径与四大高壁垒生态位',
                'contested',
                '战略待决：在四大终局生态位中，优先押注「ELN 数据入口」「前沿模型/国产底座」「本地自动化与 AI 表征仪器」还是「垂直实体/分成闭环」？',
                '停止/转向条件：绝不以纯论文提速或一级高估值立项；拒绝缺乏底层物理突破的浅层仿真封装、远程共享云实验，以及无装备底盘/无现金流安全垫的单押实体标的。',
                '下次回溯节点：跟踪 2026–2027 Forge Nano 上市后实绩、晶泰协鑫 GW 级良率、清析智研整机量产及无 PFAS 液冷放量。',
                3
            )
            """
        )

        for s_idx, sp in enumerate(AI4M_STAGE_SPECS, start=1):
            issue_rels = ai4m_rels_by_issue.get(sp["issue_id"], [])
            all_rids = [x["v4_rel_id"] for x in issue_rels]
            sup_rids = [x["v4_rel_id"] for x in issue_rels if x["relation_type"] in ("Validates", "Signals", "Operationalizes", "Emerges-From", "Couples-With")]
            chg_rids = [x["v4_rel_id"] for x in issue_rels if x["relation_type"] in ("Challenges", "Shifts-Constraint")]
            con.execute(
                """
                INSERT INTO stages (stage_id, track_id, code, label, question, short_verdict, theory_name, split_rationale, theory_rel_ids_json, status, sort_order)
                VALUES (?, 'ai4m', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sp["stage_id"],
                    sp["code"],
                    sp["label"],
                    sp["question"],
                    sp["short_verdict"],
                    sp["theory_name"],
                    sp["split_rationale"],
                    jdump(all_rids[:6]),
                    sp["status"],
                    s_idx,
                ),
            )
            for t_idx, sub in enumerate(sp["subtopics"], start=1):
                # Slice real AI4M relations cleanly between the 2 subtopics so each block locks >= 3 real edges
                half = max(len(all_rids) // 2, 4)
                sub_pool = all_rids[:half] if t_idx == 1 else (all_rids[half:] + all_rids[:4])
                if len(sub_pool) < 4:
                    sub_pool = all_rids[:6]
                sub_sup = [x for x in sup_rids if x in sub_pool] or sup_rids[:3] or sub_pool[:3]
                sub_chg = [x for x in chg_rids if x in sub_pool] or chg_rids[:2] or sub_pool[-2:]

                con.execute(
                    """
                    INSERT INTO topics (topic_id, track_id, stage_id, code, title, short_verdict, split_dimension, status, sort_order)
                    VALUES (?, 'ai4m', ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sub["topic_id"],
                        sp["stage_id"],
                        sub["code"],
                        sub["title"],
                        sub["short_verdict"],
                        sub["split_dimension"],
                        sub["status"],
                        (s_idx - 1) * 2 + t_idx,
                    ),
                )
                is_gap_boundary = sub["topic_id"] in ("ai4m-2-1", "ai4m-2-2")
                blocks_spec = [
                    ("verdict", "核心结论", sub["status"], sub["verdict_h"], sub["verdict_s"], "", sub_pool[:5], sub_sup[:3], sub_chg[:2]),
                    ("mechanism", "支撑机制", "supported", sub["mech_h"], sub["mech_s"], "", sub_sup[:4] or sub_pool[:4], sub_sup[:4], []),
                    ("counter", "关键反证", "challenged", sub["counter_h"], sub["counter_s"], "", (sub_chg + sub_pool)[:4], [], sub_chg[:3]),
                    (
                        "boundary",
                        "适用边界与缺口",
                        "gap" if is_gap_boundary else "contested",
                        sub["bound_h"],
                        sub["bound_s"],
                        "15 效果与因果评估 / 16 执行监测与战略更新域目前缺乏大样本反事实对照与私有管线止损实证，诚实标为待补一手数据。" if is_gap_boundary else "",
                        sub_pool[-4:],
                        sub_sup[:2],
                        sub_chg[:2],
                    ),
                ]
                for slot_type, slot_label, st_val, hl, sm, gn, srels, sp_r, ch_r in blocks_spec:
                    con.execute(
                        """
                        INSERT INTO conclusion_blocks
                        (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note,
                         source_rel_ids_json, support_rel_ids_json, challenge_rel_ids_json)
                        VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            f"{sub['topic_id']}:{slot_type}",
                            sub["topic_id"],
                            slot_type,
                            slot_label,
                            st_val,
                            hl,
                            sm,
                            gn,
                            jdump(list(dict.fromkeys(srels))),
                            jdump(list(dict.fromkeys(sp_r))),
                            jdump(list(dict.fromkeys(ch_r))),
                        ),
                    )
                for side, code_lbl, hdata, hrels in (
                    ("h_a", "假设 A", sub["h_a"], sub_sup[:4] or sub_pool[:3]),
                    ("h_b", "假设 B", sub["h_b"], sub_chg[:4] or sub_pool[-3:]),
                ):
                    con.execute(
                        """
                        INSERT INTO hypotheses (hyp_id, topic_id, side, code, version_no, title, premise, plan, source_rel_ids_json)
                        VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)
                        """,
                        (f"{sub['topic_id']}:{side}", sub["topic_id"], side, code_lbl, hdata[0], hdata[1], hdata[2], jdump(list(dict.fromkeys(hrels)))),
                    )

        # AI4M 6 Conflicts (CF-01..CF-06)
        cf_topic_map = {
            "CF-01": ["ai4m-5-1", "ai4m-5-2"],
            "CF-02": ["ai4m-4-1", "ai4m-4-2"],
            "CF-03": ["ai4m-1-1", "ai4m-3-1"],
            "CF-04": ["ai4m-1-2", "ai4m-2-1"],
            "CF-05": ["ai4m-3-1", "ai4m-4-2"],
            "CF-06": ["ai4m-5-2"],
        }
        for cf in ai4m["conflicts"]:
            cf_id = cf["cf_id"]
            sup = [f"AI4M-REL-{x}" for x in cf.get("support_rel_ids", [])]
            chg = [f"AI4M-REL-{x}" for x in cf.get("challenge_rel_ids", [])]
            con.execute(
                """
                INSERT INTO conflicts
                (conflict_id, track_id, topic_ids_json, title, camp_a_json, camp_b_json, root_cause, verification_action, linked_rel_ids_json, status)
                VALUES (?, 'ai4m', ?, ?, ?, ?, ?, ?, ?, 'contested')
                """,
                (
                    cf_id,
                    jdump(cf_topic_map.get(cf_id, ["ai4m-1-1"])),
                    cf["title"],
                    jdump({"label": cf.get("side_a_label", "观点 A"), "thesis": cf.get("side_a_thesis", ""), "rel_ids": sup}),
                    jdump({"label": cf.get("side_b_label", "观点 B"), "thesis": cf.get("side_b_thesis", ""), "rel_ids": chg}),
                    cf.get("resolution_boundary", ""),
                    cf.get("status", "持续检验中"),
                    jdump(list(dict.fromkeys(sup + chg))),
                ),
            )

        # Full 6 Explicit Conflicts for BOTH AI & Studio tracks (parity with AI4M CF-01..06)
        for trk_id, cf_list in (("ai", AI_CONFLICTS), ("studio", STUDIO_CONFLICTS)):
            for cf in cf_list:
                lrels = list(dict.fromkeys((cf["camp_a"].get("rel_ids") or []) + (cf["camp_b"].get("rel_ids") or [])))
                con.execute(
                    """
                    INSERT INTO conflicts
                    (conflict_id, track_id, topic_ids_json, title, camp_a_json, camp_b_json, root_cause, verification_action, linked_rel_ids_json, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cf["conflict_id"],
                        trk_id,
                        jdump(cf["topic_ids"]),
                        cf["title"],
                        jdump(cf["camp_a"]),
                        jdump(cf["camp_b"]),
                        cf["root_cause"],
                        cf["verification_action"],
                        jdump(lrels),
                        cf.get("status", "contested"),
                    ),
                )

        # AI & Studio Shock Scenarios (4 each), Proposal Audits (4 each), and Control-Variable PK Pairs (5 each)
        for trk_id, items in (("ai", AI_SCENARIOS_AND_PROPOSALS), ("studio", STUDIO_SCENARIOS_AND_PROPOSALS)):
            for it in items:
                con.execute(
                    "INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json) VALUES (?, ?, ?, ?, ?, ?)",
                    (it["item_id"], trk_id, it["kind"], it["title"], jdump(it["payload"]), jdump(it.get("linked_rel_ids", []))),
                )

        # AI4M Shock Scenarios, Proposal Audits, and 5 PK Pairs
        for sc in ai4m.get("impact_scenarios", []):
            lrels = [f"AI4M-REL-{x}" for x in sc.get("triggered_rel_ids", sc.get("linked_rel_ids", []))]
            con.execute(
                "INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json) VALUES (?, 'ai4m', 'shock_scenario', ?, ?, ?)",
                (sc["id"], sc["title"], jdump(sc), jdump(lrels)),
            )
        for pr in ai4m.get("proposals", []):
            lrels = [f"AI4M-REL-{x}" for x in pr.get("linked_rel_ids", [])]
            con.execute(
                "INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json) VALUES (?, 'ai4m', 'proposal_audit', ?, ?, ?)",
                (pr["id"], pr["title"], jdump(pr), jdump(lrels)),
            )
        for pk in ai4m_v3.get("pk_pairs", []):
            con.execute(
                "INSERT INTO scenarios_and_proposals (item_id, track_id, kind, title, payload_json, linked_rel_ids_json) VALUES (?, 'ai4m', 'pk_pair', ?, ?, '[]')",
                (f"PK-{pk['id']}", pk["title"], jdump(pk)),
            )

        # --------------------------------------------------------------
        # 7. Six Cross-Track HLG Cross-Validation Links (xl-1..xl-3 legacy + xl-4..xl-6 AI4M)
        # --------------------------------------------------------------
        for xl in syn["cross_links"]:
            con.execute(
                """
                INSERT INTO cross_links
                (link_id, kind, kind_label, from_track, from_stage, from_topic, to_track, to_stage, to_topic, title, rationale, bridge_rel_ids_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    xl["link_id"],
                    xl["kind"],
                    xl["kind_label"],
                    xl["from_track"],
                    xl["from_stage"],
                    xl["from_topic"],
                    xl["to_track"],
                    xl["to_stage"],
                    xl["to_topic"],
                    xl["title"],
                    xl["rationale"],
                    jdump([str(x) for x in xl.get("bridge_rel_ids", [])]),
                ),
            )

        # Build bridge edges for xl-4, xl-5, xl-6 from real DB edges
        ai_s3_rels = [str(x) for x in syn["topics"][5]["blocks"][0]["source_rel_ids"][:4]]
        ai_s2_rels = [str(x) for x in syn["topics"][3]["blocks"][0]["source_rel_ids"][:4]]
        st_s4_rels = [str(x) for x in syn["topics"][6]["blocks"][2]["source_rel_ids"][:4]]
        st_s5_rels = [str(x) for x in syn["topics"][9]["blocks"][0]["source_rel_ids"][:4]]
        ai4m_rm1_rels = [x["v4_rel_id"] for x in ai4m_rels_by_issue.get("RM-01", [])[:4]]
        ai4m_rm2_rels = [x["v4_rel_id"] for x in ai4m_rels_by_issue.get("RM-02", [])[:4]]
        ai4m_rm5_rels = [x["v4_rel_id"] for x in ai4m_rels_by_issue.get("RM-05", [])[:4]]

        new_xlinks = [
            (
                "xl-4",
                "isomorphic_proof",
                "同构校准",
                "ai",
                "S3",
                "s3-2",
                "ai4m",
                "AI4M-S1",
                "ai4m-1-1",
                "通用 AI 浅层封装贬值 ↔ AI4M 底层硬核物理建模 + 闭环双轨并重（2026-12 校准）",
                "两条独立调研共同印证：开源主要压缩浅层工具封装溢价，但并非底层科学智能商品化——通用 AI 价值转向专有数据与合规交付，AI4M 则形成「电子/长程/复杂反应硬核建模」与「私有负样本—精准表征—工艺闭环」双轨壁垒。",
                ai_s3_rels + ai4m_rm1_rels,
            ),
            (
                "xl-5",
                "tension_check",
                "同构反证",
                "studio",
                "S4",
                "s4-1",
                "ai4m",
                "AI4M-S2",
                "ai4m-2-1",
                "Studio 共享中台固定摊销 ↔ AI4M 重资产自驱动实验室折旧与数据隔离陷阱",
                "Venture Studio 与重资产 AI4M 实验室共同暴露了“共享基础设施 + 定制化项目”的结构性反例：一旦单案定制/换线成本高企或甲方锁死数据复用，重资产固定折旧便会迅速反噬单案经济性。",
                st_s4_rels + ai4m_rm2_rels,
            ),
            (
                "xl-6",
                "cycle_mirror",
                "周期印证",
                "studio",
                "S5",
                "s5-2",
                "ai4m",
                "AI4M-S5",
                "ai4m-5-2",
                "账面估值提速 vs. 退出周期滞后 ↔ AI4M 一级天价估值 vs. 3–7 年工业认证",
                "AI 与价值创造的企业采购长周期、Studio 的 MOIC/DPI 剪刀差与 AI4M 的 3–7 年工业认证三线互相印证：长验证周期赛道绝不能把高估值融资等同于实收回报，必须优先锚定 ≤18 个月刚需切口。",
                st_s5_rels[:2] + ai_s2_rels[:2] + ai4m_rm5_rels,
            ),
        ]
        for row in new_xlinks:
            con.execute(
                """
                INSERT INTO cross_links
                (link_id, kind, kind_label, from_track, from_stage, from_topic, to_track, to_stage, to_topic, title, rationale, bridge_rel_ids_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*row[:-1], jdump(list(dict.fromkeys(row[-1])))),
            )

        # --------------------------------------------------------------
        # 8. Curated Info Sources (9 seeds, disabled by default) + Non-destructive Inbox & Silent Filter Demos
        # --------------------------------------------------------------
        seed_sources = [
            ("src-ai-a16z", "a16z AI & Enterprise 专栏", "rss", "https://a16z.com/feed/", 1, ["ai", "studio"], "0 8 * * *"),
            ("src-ai-seq", "Sequoia Capital 洞察专栏", "rss", "https://www.sequoiacap.com/feed/", 1, ["ai", "studio"], "0 8 * * *"),
            ("src-ai-arxiv", "ArXiv cs.AI / econ.GN 前沿论文", "arxiv", "cat:cs.AI AND (productivity OR enterprise)", 1, ["ai"], "0 9 * * 1"),
            ("src-st-gssn", "GSSN / Venture Studio 行业研报源", "url", "https://www.gssn.co/blog", 1, ["studio"], "0 9 * * 1"),
            ("src-st-carta", "Carta / PitchBook 早期融资与 DPI 数据源", "url", "https://carta.com/data/", 1, ["studio"], "0 9 * * 1"),
            ("src-ai4m-meta", "Meta FAIR Chemistry & Materials Blog", "url", "https://ai.meta.com/blog/", 1, ["ai4m", "ai"], "0 8 * * *"),
            ("src-ai4m-nature", "Nature Computational Materials / Chem. Mater.", "rss", "https://www.nature.com/npjcompumats.rss", 1, ["ai4m"], "0 8 * * *"),
            ("src-ai4m-arxiv", "ArXiv cond-mat.mtrl-sci (AI4M)", "arxiv", "cat:cond-mat.mtrl-sci AND (machine learning OR interatomic potential)", 1, ["ai4m"], "0 8 * * *"),
            ("src-ai4m-cn", "中国 AI4S / 晶泰·深势·深度原理官方动态", "url", "https://www.dp.tech/news", 2, ["ai4m"], "0 10 * * 1,4"),
        ]
        for s in seed_sources:
            con.execute(
                """
                INSERT INTO info_sources (source_id, name, source_type, url_or_query, tier, track_ids_json, cron_expr, daily_cap, enabled)
                VALUES (?, ?, ?, ?, ?, ?, ?, 20, 0)
                """,
                (s[0], s[1], s[2], s[3], s[4], jdump(s[5]), s[6]),
            )

        # Pre-seed 2 high-signal pending change proposals (strictly pending_review, NEVER overwriting confirmed blocks!)
        con.execute(
            """
            INSERT INTO intake_items (intake_id, channel, source_id, raw_title, pipeline_status, impact_summary_json, created_by)
            VALUES
            ('intake-demo-1', 'scheduled', 'src-ai4m-nature', 'Nature Materials 独立复核：多模态联用表征将自动 XRD 定相误判率压至 6% 以下', 'impact_analyzed',
             '{"classification":"supplements","impact_score":0.84}', '定时采集引擎'),
            ('intake-demo-2', 'scheduled', 'src-st-carta', '2026 欧美成熟 Studio 基金匿名 LP 抽样：2018–2020 期基金实收净 DPI 中位数仅 0.42x', 'impact_analyzed',
             '{"classification":"refutes","impact_score":0.91}', '定时采集引擎'),
            ('intake-silent-1', 'scheduled', 'src-ai-a16z', '某大模型厂商发布常规季度 UI 微调与品牌焕新公告', 'silently_archived',
             '{"classification":"no_impact","impact_score":0.18,"reason":"属于常规产品公关发布，未触及任何成本、验证关口或壁垒前提，已静默归档不打扰。"}', '定时采集引擎'),
            ('intake-silent-2', 'scheduled', 'src-ai4m-cn', '某行业峰会通稿重申“AI 将加速材料发现进入新时代”', 'prefilter_rejected',
             '{"classification":"no_impact","impact_score":0.12,"reason":"确定性预清洗拦截：重复既有共识且缺乏一手实验/财务增量数据。"}', '定时采集引擎'),
            ('intake-silent-3', 'scheduled', 'src-ai-seq', '科技媒体转载已有 3 个月前的旧版 AI 编程效率调研数据', 'silently_archived',
             '{"classification":"no_impact","impact_score":0.21,"reason":"与底库既有实证高度重复，无新边界或反证增量，自动静默过滤。"}', '定时采集引擎')
            """
        )

        # Load exact current confirmed snapshots for the 2 demo proposals
        blk_ai4m = con.execute("SELECT * FROM conclusion_blocks WHERE block_id = 'ai4m-1-2:verdict'").fetchone()
        blk_st = con.execute("SELECT * FROM conclusion_blocks WHERE block_id = 's5-2:verdict'").fetchone()

        if blk_st:
            con.execute(
                """
                INSERT INTO change_proposals (
                    proposal_id, intake_id, track_id, target_type, target_id, impact_type, impact_score, priority,
                    before_snapshot_json, proposed_snapshot_json, reason_and_evidence_json, affected_cross_links_json, review_status
                ) VALUES (
                    'prop-demo-refute-dpi', 'intake-demo-2', 'studio', 'conclusion_block', 's5-2:verdict',
                    'refutes', 0.91, 'high', ?, ?, ?, '["xl-3","xl-6"]', 'pending_review'
                )
                """,
                (
                    jdump({"version_no": blk_st["version_no"], "headline": blk_st["headline"], "summary": blk_st["summary"], "status": blk_st["status"], "gap_note": blk_st["gap_note"]}),
                    jdump({
                        "headline": "最新 LP 抽样强化警告：Studio 早期融资提速尚未转化为达标实收净现金（DPI）。",
                        "summary": f"{blk_st['summary']} 新增欧美 2018–2020 期 Studio 基金抽样显示实收净 DPI 中位数仅 0.42x，进一步印证账面 MOIC 与实收现金的显著剪刀差，扩张止损条件应维持收紧。",
                        "status": "gap",
                        "gap_note": blk_st["gap_note"],
                    }),
                    jdump({
                        "reason": "命中「净现金回报（DPI）披露黑箱」与跨议题周期印证链路（xl-3 / xl-6）的核心前提，强化审慎止损边界。",
                        "quote_snippet": "2018–2020 vintage studio-affiliated funds median net DPI stands at 0.42x despite 2.1x paper TVPI [第三方抽样估算，待完整 LP 审计核验]。",
                        "evidence_grade": "C-第三方估算",
                        "source_title": "2026 欧美成熟 Studio 基金匿名 LP 抽样报告",
                    }),
                ),
            )

        if blk_ai4m:
            con.execute(
                """
                INSERT INTO change_proposals (
                    proposal_id, intake_id, track_id, target_type, target_id, impact_type, impact_score, priority,
                    before_snapshot_json, proposed_snapshot_json, reason_and_evidence_json, affected_cross_links_json, review_status
                ) VALUES (
                    'prop-demo-supp-xrd', 'intake-demo-1', 'ai4m', 'conclusion_block', 'ai4m-1-2:verdict',
                    'supplements', 0.84, 'medium', ?, ?, ?, '["xl-4"]', 'pending_review'
                )
                """,
                (
                    jdump({"version_no": blk_ai4m["version_no"], "headline": blk_ai4m["headline"], "summary": blk_ai4m["summary"], "status": blk_ai4m["status"], "gap_note": blk_ai4m["gap_note"]}),
                    jdump({
                        "headline": "物理可合成与表征保真仍是核心瓶颈，但多模态联用仪器已显现破局前兆。",
                        "summary": f"{blk_ai4m['summary']} 补充边界：最新多模态联用（XRD+电镜+物理精修）将自动定相误判率压至 6% 以下，部分逼近 #REL-7 的失效触发条件，进一步利好「AI 原生表征仪器」切口。",
                        "status": "contested",
                        "gap_note": blk_ai4m["gap_note"],
                    }),
                    jdump({
                        "reason": "直接关联 AI4M #REL-7 的失效触发器（多模态 AI 表征将自动定相误判率降至工业可接受水平），建议补充适用边界而不推翻既有判断。",
                        "quote_snippet": "Joint refinement combining PXRD, STEM electron diffraction, and thermodynamic phase filters reduced false-positive novel phase calls from 38% to 5.8%.",
                        "evidence_grade": "A-已核实事实",
                        "source_title": "Nature Materials 独立复核（2026）",
                    }),
                ),
            )

        # --------------------------------------------------------------
        # 9. Dec 8 2026 Latest AI4M Fulltext Report, Highlighted Companies & Nested L2/L3 Sub-Questions (v5.0)
        # --------------------------------------------------------------
        if SRC_AI4M_LATEST_20261208.exists():
            latest_md = SRC_AI4M_LATEST_20261208.read_text(encoding="utf-8", errors="ignore")
            con.execute(
                """
                INSERT OR REPLACE INTO documents
                (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format, content_hash, full_text, excerpt, evidence_grade, published_at)
                VALUES (?, NULL, '["ai4m"]', ?, '', ?, 'md', ?, ?, ?, 'A-已核实事实', '2026-12-08')
                """,
                (
                    "DOC-AI4M-20261208",
                    "全球与中国 AI for 材料科学（AI4M）全景市场深度研究报告（2026.12.08 合参正式版）",
                    str(SRC_AI4M_LATEST_20261208),
                    hashlib.sha256(latest_md.encode("utf-8")).hexdigest()[:16],
                    latest_md[:36000],
                    latest_md[:420],
                ),
            )
            con.execute(
                "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
                (
                    "DOC-AI4M-20261208",
                    "全球与中国 AI for 材料科学（AI4M）全景市场深度研究报告（2026.12.08 合参正式版）",
                    latest_md[:420],
                    latest_md[:36000],
                ),
            )

        dec8_companies = [
            (
                "AI4M-CO-FORGENANO", "Forge Nano", "Forge Nano (Nasdaq: NANO)", "company", "美国", "路径五 · 实体材料与工艺（上市标杆）",
                "美国工业流化床原子层沉积（ALD）纳米镀膜标杆，2026.10 通过 SPAC 登陆纳斯达克（估值约 12 亿美元、募资超 1.3 亿美元 + DOE 1 亿美元补贴）。",
                "先夯实 TEPHRA 工业级 ALD 装备与量产工艺底盘，再叠加自动化工艺优化软件，服务电池包覆、半导体与医药。",
                "⑤ 纳米镀膜代工 + 精密 ALD 装备销售 + 工艺授权多线造血；2026 年全年指引核心营收 1800 万美元（另含 1270 万政府资助与 940 万 HZO 并表）。",
                "C 类产业与精密装备背景；与 Zymergen（50 亿峰值归零破产）形成路径五最锋利正反镜鉴。",
            ),
            (
                "AI4M-CO-HZW", "鸿之微科技", "Hongzhiwei Technology", "company", "中国", "路径二 · 基础计算与大模型（国产替代）",
                "国产自主量子力学 DFT 求解器龙头，2026.11 获宁德时代领投亿元级 C 轮战略投资，已落地宁德时代、宝武、长存等 50+ 龙头。",
                "全自主平面波 DFT 求解器 DS-PAW + Device Studio + 鸿元 Physics AI，正面替代存在断供风险的海外 VASP 与 Materials Studio。",
                "② 物理断网本地私有化 License 授权 + 大厂联合 AI 实验室共建（与宁德时代共建实验室数十款材料进入验证）。",
                "B 类计算物理理论与国产求解底座基因；走通中国央国企与龙头电池厂安全替代刚需。",
            ),
            (
                "AI4M-CO-QINGXI", "清析智研", "Qingxi Zhiyan", "company", "中国", "路径三 · AI 原生表征仪器（新锐切口）",
                "2026.05 成立，精准切入 A-Lab 暴露的自动 PXRD 定相误判痛点，成立半年于 2026.11 获中芯聚源、高瓴、智元机器人等近亿元天使轮，累计签约订单数千万元。",
                "物理约束多模态表征大模型（XRD/TEM/SEM/光谱）直接嵌入 AI 原生科学仪器整机，切入终端材料、半导体薄膜与机器人永磁材料。",
                "⑤ AI 原生表征仪器整机直卖（行业参考毛利 50–65%）+ ② 表征大模型软件授权；目标 2027 年整机量产。",
                "C 类精密表征仪器背景；下阶段核心考验为精密光学/射线供应链与外资仪器渠道墙。",
            ),
            (
                "AI4M-CO-QINGKUI", "青葵智造", "Qingkui Robotics (vs ECL)", "company", "中国", "路径三 · 自动化实验硬件",
                "本地具身自动化化学实验系统（NexoLab）厂商，2026.11 获亿元级 A 轮融资；与美国远程共享云实验室 ECL 形成鲜明对照。",
                "面向精细化工液相配方与新能源前驱体的本地私有化自动化工作站，满足大型工业客户核心配方不出厂区的保密红线。",
                "④ 本地设备 CapEx + 私有云部署（对照美国 ECL 远程共享云受制于重折旧与数据保密红线）。",
                "C 类自动化工程背景；印证中国本土设备私有化交付比远程共享云更适配工业大客户。",
            ),
            (
                "AI4M-CO-MOLEMIND", "分子之心", "MoleculeMind", "company", "中国", "路径二 · 前沿科学大模型",
                "计算生物/化学大模型先锋，2026 年中完成逾亿美元 A 轮系列（红杉/凯赛生物/中粮/联想创投等），从功能蛋白向绿色生物制造单体与高性能化工新材料延伸。",
                "MoleculeOS + 登《Science Advances》的 QuantaMind 十万原子规模反应性分子动力学模拟。",
                "② 平台授权 + ③ 产业龙头（凯赛/中粮）多项目连续复购联合研发。",
                "B 类计算生物/化学背景；用前沿反应性分子动力学跨界打通生物制造与特种化工。",
            ),
            (
                "AI4M-CO-ENTALPIC", "Entalpic", "Entalpic (France)", "company", "法国", "路径二 · 工业脱碳催化",
                "源自 Mila 实验室（Yoshua Bengio 支持），2024.09 种子 850 万欧元，2026.10 获英伟达战略入股，专注工业脱碳催化剂与沉积前驱体。",
                "生成式 AI + 物理仿真（DFT/MLIP）+ 高通量实验闭环。",
                "②/③ 面向大型工业与能源企业的平台合作与定向联合研发。",
                "A 类 Mila 大模型派背景；代表欧洲工业脱碳催化分支。",
            ),
        ]
        for eid, nm, enm, etype, reg, tier, prof, tech, price, gene in dec8_companies:
            con.execute(
                """
                INSERT OR IGNORE INTO organizations_and_players
                (entity_id, name, en_name, entity_type, region, tier, org_group, org_group_label, profile_fact, tech_scenario, pricing_ledger, gene_diff)
                VALUES (?, ?, ?, ?, ?, ?, 'ai4m_company', 'AI4M 24 企代表样本', ?, ?, ?, ?)
                """,
                (eid, nm, enm, etype, reg, tier, prof, tech, price, gene),
            )

        # Ingest canonical primary-source AI & Venture Studio research documents (clickable fulltext)
        for doc_id, tids, title, fpath, grade, pub_at in EXTRA_CANONICAL_DOCS:
            if fpath.exists():
                md_txt = fpath.read_text(encoding="utf-8", errors="ignore")
                con.execute(
                    """
                    INSERT OR REPLACE INTO documents
                    (doc_id, entity_id, track_ids_json, title, source_url, storage_path, doc_format, content_hash, full_text, excerpt, evidence_grade, published_at)
                    VALUES (?, NULL, ?, ?, '', ?, 'md', ?, ?, ?, ?, ?)
                    """,
                    (
                        doc_id,
                        jdump(tids),
                        title,
                        str(fpath),
                        hashlib.sha256(md_txt.encode("utf-8")).hexdigest()[:16],
                        md_txt[:36000],
                        md_txt[:420],
                        grade,
                        pub_at,
                    ),
                )
                con.execute(
                    "INSERT INTO documents_fts (doc_id, title, excerpt, full_text) VALUES (?, ?, ?, ?)",
                    (doc_id, title, md_txt[:420], md_txt[:36000]),
                )

        # Ingest 18 verified 5D AI benchmark companies & 24 verified 5D Studio institutions/formation cases
        for comp in build_ai_companies() + build_studio_companies():
            lrels = comp.get("linked_rel_ids", [])
            con.execute(
                """
                INSERT OR REPLACE INTO organizations_and_players
                (entity_id, name, en_name, entity_type, region, tier, org_group, org_group_label,
                 profile_fact, tech_scenario, pricing_ledger, gene_diff, enriched_json, linked_rel_ids_json, relation_count)
                VALUES (?, ?, ?, 'company', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    comp["entity_id"],
                    comp["name"],
                    comp.get("en_name", ""),
                    comp.get("region", ""),
                    comp.get("tier", ""),
                    comp["org_group"],
                    comp["org_group_label"],
                    comp.get("profile_fact", ""),
                    comp.get("tech_scenario", ""),
                    comp.get("pricing_ledger", ""),
                    comp.get("gene_diff", ""),
                    jdump(comp.get("enriched", {})),
                    jdump(lrels),
                    len(lrels),
                ),
            )

        # Seed Nested L2 & L3 Sub-Questions demonstrating Infinite Nesting + Human Stop Control across ALL 3 TRACKS!
        nested_seeds = [
            # AI4M L2 under ai4m-1-1
            (
                "ai4m-1-1-1", "ai4m", "AI4M-S1", "ai4m-1-1", 2, 0, "", "1.1.1",
                "如何区分 DFT 与 MD/FEP？为什么「算得快/原子多」不等于「算得准」？",
                "DFT 才属第一性原理，MD/FEP 属经验力场；AI 势能提速百万原子并不自动保留复杂反应与界面精度",
                "追问物理方法边界（速度 ≠ 精度）", "supported",
                "绝不能把“十万原子/百倍提速”等同于第一性原理物理精度。",
                "2026.12 正式版行研强调：DFT 求解电子结构属第一性原理；经典 MD/FEP 依赖经验力场；MLIP 擅长扩尺度提速，但电子结构、长程电荷、激发态与未知材料（OOD）泛化仍是远未攻克的深水区。",
                "浅层封装团队常拿常规基态测试集的提速倍数做路演，掩盖复杂反应与真实工况下的精度塌陷。",
                "所有面向底层模型团队的尽调，均应下钻至 L3「三道硬核物理精度拷问清单」后即可收口执行。",
                None,
            ),
            # AI4M L3 leaf under ai4m-1-1-1 (pre-marked human-stopped!)
            (
                "ai4m-1-1-1-1", "ai4m", "AI4M-S1", "ai4m-1-1-1", 3, 1,
                "已拆到尽调现场可直接使用的三道定量验证题，人为收口为可执行终点，无需继续下钻。",
                "1.1.1.1",
                "尽调底层科学模型团队时，哪三道定量拷问能 30 分钟验出真假壁垒？",
                "必问三题：① 未知体系 OOD 盲测误差 ② 非平衡/长程界面实验回测 ③ 扣掉 GPU 转售后的纯软件毛利",
                "落到尽调可执行清单（L3 终点）", "supported",
                "用三道定量考题 30 分钟内区分「真硬核物理底座」与「浅层开源封装」。",
                "① 要求展示训练集外未知化学体系（OOD）而非同分布测试集的误差；② 核查电池恒压界面/催化反应过渡态等非平衡工况的实验回测；③ 审计扣掉算力转售与重度定制后的真实软件毛利率是否守住 70%。",
                "若企业回避 OOD 盲测或无法剥离硬件/算力转售毛利，直接触发红牌警惕。",
                "本节点已拆解至具体可执行的尽调核查清单，建议直接拍板纳入团队投研 SOP。",
                None,
            ),
            # AI4M L2 under ai4m-4-2
            (
                "ai4m-4-2-1", "ai4m", "AI4M-S4", "ai4m-4-2", 2, 0, "", "4.2.1",
                "同样做精密薄膜/镀膜实体交付，为何 Forge Nano $12 亿上市而 Zymergen $50 亿破产？",
                "生死分野在「是否有成熟工业装备底盘与多线现金流安全垫」——物理产品无法像软件一样热更新",
                "路径五正反标杆控制变量对照", "supported",
                "物理产品无法像软件一样热更新：有工业装备底盘才敢做实体交付，盲目单押终端膜必遭反噬。",
                "Forge Nano 先夯实流化床 ALD 工业装备，靠代工+装备+授权多线造血并获三星战投及 DOE 1 亿美元补贴，2026.10 估值 12 亿美元上市；Zymergen 无软件安全垫也无成熟产线底盘，单押折叠屏光学膜 Hyaline 遭客户产线良率拒收，4 个月股价崩盘最终破产。",
                "当前 Orbital 以 5000 万美元同步推进无 PFAS 化学品千小时老化认证与液冷硬件供应链，容错空间亦需严密盯防。",
                "评估任何路径五标的时，若未跨过 2–4 年产线认证前缺乏造血底盘或强制法规窗口，建议直接否决。",
                None,
            ),
            # AI4M L2 under ai4m-2-2
            (
                "ai4m-2-2-1", "ai4m", "AI4M-S2", "ai4m-2-2", 2, 0, "", "2.2.1",
                "哪些 6–18 个月短验证刚需切口，能帮 AI4M 绕开 3–7 年长工业认证墙？",
                "优先切入美妆功效小分子、无 PFAS 算力液冷与电池界面包覆——高毛利或法规强制替换可提前兑现现金流",
                "按验证周期与毛利筛选切口", "contested",
                "先用短验证高毛利品类打通现金流，再向半导体/新能源大盘子扩张。",
                "深度原理首战选验证仅数月、按克计价高毛利的美妆活性物，迅速签下欧莱雅与杉海双轨分成；Orbital 瞄准 EU REACH / US EPA 禁售 PFAS 强制替换窗口切入数据中心液冷。",
                "美妆单品市场池子相对有限，能否把双轨分润复制到半导体/新能源大工业尚未完全验证。",
                "待决策：优先孵化/投资哪一类短验证细分切口？可直接在本页下方拍板。",
                None,
            ),
        ] + ENRICHED_NESTED_SEEDS
        for tid, trk, stg, pid, dep, stopped, sreason, code, title, sverd, sdim, st, vh, vs, ch, bs, explicit_rids in nested_seeds:
            con.execute(
                """
                INSERT OR IGNORE INTO topics
                (topic_id, track_id, stage_id, parent_topic_id, depth, drill_stopped, stop_reason, code, title, short_verdict, split_dimension, status, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 99)
                """,
                (tid, trk, stg, pid, dep, stopped, sreason, code, title, sverd, sdim, st),
            )
            if explicit_rids:
                seed_rids = jdump(list(dict.fromkeys(explicit_rids)))
            else:
                parent_rels = [
                    r["source_rel_ids_json"]
                    for r in con.execute("SELECT source_rel_ids_json FROM conclusion_blocks WHERE topic_id = ? LIMIT 1", (pid,)).fetchall()
                ]
                seed_rids = parent_rels[0] if parent_rels else "[]"
            for slt, slbl, blk_st, hl, sm in (
                ("verdict", "核心结论", st, vh, vs),
                ("counter", "反面风险与边界", "challenged", ch, bs),
            ):
                con.execute(
                    """
                    INSERT OR IGNORE INTO conclusion_blocks
                    (block_id, topic_id, slot_type, slot_label, version_no, status, headline, summary, gap_note, source_rel_ids_json, support_rel_ids_json, challenge_rel_ids_json)
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, '', ?, ?, '[]')
                    """,
                    (f"{tid}:{slt}", tid, slt, slbl, blk_st, hl, sm, seed_rids, seed_rids),
                )

        # v5.8: logic restructure overlay for AI & Venture Studio tracks (idempotent, zero deletion)
        from backend.track_logic_v58 import apply_logic_v58
        print("  [v5.8 logic overlay]", apply_logic_v58(con))

        # Print migration summary stats
        counts = {
            t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in (
                "tracks", "stages", "topics", "conclusion_blocks", "hypotheses",
                "conflicts", "cross_links", "domains", "organizations_and_players",
                "documents", "hlg_nodes", "hlg_relations", "scenarios_and_proposals",
                "info_sources", "intake_items", "change_proposals",
            )
        }
        tau_cnt = con.execute("SELECT COUNT(*) FROM hlg_relations WHERE rationale_tau_json != '{}'").fetchone()[0]

    v22.close()
    # v6.0: deep-sync expanded HLG Intelligence DB if present (idempotent, zero duplication)
    try:
        from backend.sync_hlg_v60 import sync_expanded_hlg
        print("  [v6.0 HLG deep-sync]", sync_expanded_hlg(target_db=db_path, create_backup=False))
    except Exception as exc:
        print("  [v6.0 HLG deep-sync skipped]", exc)
    print("=== SR-OS v4.0 Migration Complete ===")
    print("DB Path:", db_path)
    for k, v in counts.items():
        print(f"  {k:28s}: {v}")
    print(f"  pdf_fulltext_extracted      : {pdf_ok}")
    print(f"  relations_with_rationale_tau: {tau_cnt}")
    return counts


if __name__ == "__main__":
    run_migration()
