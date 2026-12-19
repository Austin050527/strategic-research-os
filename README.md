---
title: Strategic Research OS
emoji: 🧭
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# Strategic Research OS（SR-OS v4.2）云端全栈在线版

内置 **3 条独立战略议题**（AI 与价值创造 / Venture Studio / AI4M 材料科学）、**9,290 条 HLG 层级逻辑边**、**539 篇研究文献**、**74 家机构与 AI4M 五维公司档案**，以及 **6 大纯 DeepSeek 原生智能体**（HLG 增量抽取 / 战略参谋问答与红军挑刺 / 动态影响降噪 / 跨领域潜在联系与诚实拒连 / 16 域盲区视角拓展 / 反拍马屁质疑重分析）。

---

## 三种上线方式（均已预配置就绪，零代码修改）

### 方式一：Railway 24 小时持久在线（最推荐团队日常使用，约 $5/月）
1. 在 GitHub 新建一个**私有仓库（Private）**，将本目录（或 `Strategic_Research_OS_v4.2_云端部署包.zip` 解压后内容）推送上去（`.gitignore` 已严格排除 `.env` 密钥）。
2. 登录 [railway.app](https://railway.app) → **New Project → Deploy from GitHub Repo** → 选择该私有仓库（自动识别 `Dockerfile` 与 `railway.json`）。
3. 挂载一个持久化 Volume 到 `/data`（确保新增资料、审批与版本史重启不丢失）。
4. 在 Railway **Variables** 中填入 4 个环境变量即可自动上线生成 HTTPS 网址：
   - `LLM_API_BASE` = `https://api.deepseek.com/v1`
   - `LLM_API_KEY` = 您的 DeepSeek API Key（`sk-...`）
   - `SROS_ACCESS_CODE` = 您设定的团队访问口令（例如 `palm-sros-2026`）
   - `SROS_DB_PATH` = `/data/sros_v4.db`

### 方式二：Hugging Face Spaces 永久免费公网在线（适合零成本随时演示）
1. 登录 [huggingface.co/new-space](https://huggingface.co/new-space)，SDK 选择 **Docker（Blank）**，权限选 **Private** 或 **Public**。
2. 将本目录文件（`README.md`、`Dockerfile`、`requirements.txt`、`backend/`、`frontend/`）上传或 `git push` 至该 Space（`README.md` 顶部已预填 `sdk: docker` 与 `app_port: 7860`）。
3. 在 Space → **Settings → Variables and secrets** 中添加 2 个 Secret：
   - `LLM_API_KEY` = 您的 DeepSeek API Key
   - `SROS_ACCESS_CODE` = 团队访问口令
4. 等待约 2 分钟构建完成，即可获得永久可点击的 `https://<您的用户名>-<space名>.hf.space` 在线网址！

### 方式三：Render Blueprint 一键部署
1. 将代码推至 GitHub 私有仓库。
2. 登录 [render.com](https://render.com) → **New → Blueprint** → 选择仓库，自动读取 `render.yaml`。
3. 填入提示的 `LLM_API_KEY` 与 `SROS_ACCESS_CODE` 即可上线。

---

## 云端安全红线说明
- **访问口令门禁**：只要设置了 `SROS_ACCESS_CODE`，访问网页必须先通过口令验证（后端校验 `HttpOnly` HMAC 签名 Cookie），未授权请求访问任意 `/api/v4/*` 均返回 `401`。
- **云端只读锁**：镜像默认开启 `SROS_CLOUD_MODE=1`，禁止任何访客从浏览器改写服务器密钥或 `.env`，密钥仅由云平台 Secret 环境变量托管。
- **预算熔断**：默认 `LLM_DAILY_CALL_LIMIT=300`，防止异常刷量。
## 信息源与 HLG 更新工作台

打开 `/source-center` 查看信源目录、后台运行记录、资料版本与待审 HLG。云端持久卷、历史资料导入和启用调度的操作见 [信息源系统部署说明](SOURCE_SYSTEM.md)。

