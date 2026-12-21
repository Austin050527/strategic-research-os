# Strategic Research OS · 开发交接说明

> 给接手完善本产品的技术同学。产品需求与功能验收口径见 [docs/Strategic_Research_OS_v5.9_产品需求文档PRD.docx](docs/Strategic_Research_OS_v5.9_产品需求文档PRD.docx)（共 13 个核心功能，每个都写明输入、输出、评价方式）。

## 1. 这是什么

一个战略研究工作台：把「研究问题 → 拆解 → 证据 → 分歧 → 拍板 → 复核」做成可追溯、可持续更新的系统。每条结论都能下钻到 HLG 逻辑边（层级逻辑图谱）、原文和证据等级。

当前内置 4 条研究议题（AI 与价值创造 / Venture Studio / AI4M 材料科学 / 2026 总结与 2027 预测），底库约 3,480 篇去重文献、53,048 条 HLG 逻辑边、400 家机构与 274 条信源。

## 2. 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.11+（本地在 3.14 上验证），FastAPI + Uvicorn，SQLite（单文件 `backend/db/sros_v4.db`） |
| 前端 | 原生 JavaScript 单页应用（无构建步骤），`frontend/` 直接由后端静态托管 |
| 大模型 | OpenAI 兼容接口（默认 DeepSeek），见 `backend/agents/llm_router.py`；未配置密钥时自动降级为本地规则引擎 |
| 测试 | pytest（后端）、Playwright（浏览器端到端，`qa/*.cjs`）、离线黄金评测（`qa/run_offline_evals.py`） |
| 部署 | Dockerfile / compose、Railway、Render、Hugging Face Spaces |

## 3. 本地启动

> 注意：`backend/db/sros_v4.db`（约 172 MB）通过 **Git LFS** 托管，首次拉取请确保本机已安装 Git LFS（`git lfs install && git lfs pull`）。

```bash
pip install -r requirements.txt
cp .env.example .env          # 按需填写 LLM_API_KEY；不填也能运行（本地规则引擎）
python backend/app.py         # 默认 http://127.0.0.1:8799/
```

Windows 可直接双击 `start_sros_v4.bat`。信息源工作台入口：`/source-center`。

## 4. 目录结构

```
backend/
  app.py                      # FastAPI 入口与全部 /api/v4/* 路由
  db/repository.py            # 数据访问层（议题、HLG、决策、提案、版本史）
  db/schema_sqlite.sql        # 表结构（另有 schema_pg.sql 供迁移 PostgreSQL 参考）
  db/sros_v4.db               # 当前数据快照（约 172 MB，Git LFS 托管，开箱可用）
  agents/                     # 8 个智能体 + 深研合成器（deep_research_synthesizer.py）
  services/                   # 导出、Stage 2 引擎、信源系统、鉴权、调度
  migrate_v4.py               # 从原始研究资料重建数据库（见第 6 节）
  track_enrichment_v53.py     # AI / Studio 议题内容
  track_logic_v58.py          # AI / Studio 议题逻辑重梳覆盖层（幂等）
  track_market_outlook_v59.py # 第 4 议题导入脚本 + *_data.json 数据
  sync_hlg_v60.py             # HLG 扩充底库无重复深度同步脚本（幂等）
frontend/
  index.html, source-center.html
  js/api.js                   # 前后端接口层；同时包含「离线快照模式」的浏览器端实现
  js/app.js                   # 事件路由与页面状态
  js/views/ , js/drawers/     # 页面与抽屉组件
qa/                           # 测试与评测
docs/                         # PRD 与 PRD 生成脚本（gen_prd.py）
```

## 5. 测试

```bash
python -m pytest qa/test_backend_v4.py qa/test_source_system.py -q
python qa/run_offline_evals.py                         # 60 样本离线评测，必须 PASS
node qa/test_v55_deep_research.cjs --offline           # 需先导出离线快照，且依赖 playwright-core 与本机 Chrome
```

当前状态（2026-12-19）：后端 34 项中 33 项通过，离线评测 PASS。未通过项见第 8 节。

## 6. 数据与重建

- 仓库已包含 `backend/db/sros_v4.db`，**正常开发不需要重建**。
- `migrate_v4.py`、`track_enrichment_v53.py` 等脚本里有指向原作者本机（`E:\实习\含参科技\...`）的原始资料路径，这些资料**不在仓库里**。在其他机器上运行重建会失败，这是已知问题（见第 8 节）。
- 议题内容覆盖层（`track_logic_v58.py`、`track_market_outlook_v59.py`）都是幂等的，可对现有数据库直接重跑：
  `python -m backend.track_logic_v58`、`python -m backend.track_market_outlook_v59`

## 7. 安全约定（必须遵守）

- 任何密钥只放 `.env` 或云平台 Secret，**不得提交**。`.env` 已在 `.gitignore` 中。
- 导出的离线 HTML 不得包含密钥；`qa/test_backend_v4.py` 有扫描用例。
- 云端部署时设置 `SROS_ACCESS_CODE`（口令门禁）与 `SROS_CLOUD_MODE=1`（只读锁）。
- 数据库内含研究文献全文与内部研究结论，**本仓库应保持私有**，不要转为公开或二次分发。

## 8. 已知问题与建议优先完善项

| 优先级 | 问题 | 建议 |
|---|---|---|
| P0 | `test_ai4m_track_integrity_and_5d_companies` 断言 AI4M 为 4 阶段 / 12 子题，库内实际为 5 阶段 / 14 子题 | 与产品负责人确认后修正断言 |
| P0 | `qa/test_live_deepseek_smoke.py` 是联网冒烟脚本，被 pytest 误收集（缺 fixture 报错） | 改名为非 `test_` 前缀或加 skip 标记 |
| P0 | 重建脚本硬编码本机 Windows 路径 | 改为环境变量 / 配置文件，并提供原始资料包的获取方式 |
| P1 | 信息源工作台（F11）仅本地模拟验证，75 个信源均未启用 | 按 `SOURCE_SYSTEM.md` 在目标云端做真实采集验收 |
| P1 | 无使用埋点，PRD 中多项指标为「待建立」 | 接入事件埋点与北极星指标看板 |
| P1 | 第 4 议题「同源数据只算一条证据」仅为阅读规则 | 实现跨机构同源数据自动识别 |
| P2 | 单 SQLite + 单 worker，多人同时写入能力有限 | 多人协作需求出现时迁移 PostgreSQL（已有 `schema_pg.sql`） |
| P2 | `frontend/js/api.js` 同时承载在线接口与离线实现（约 170 KB） | 拆分在线 / 离线两套适配层 |
| P2 | 离线快照约 15 MB 且随库增长 | 按议题拆分快照 |

## 9. 更新 PRD

产品数据或功能变化后运行 `python docs/gen_prd.py`，会重跑测试并按数据库实时数字重新生成 PRD。
