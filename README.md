# 知校 · 校园政策理解与事务规划系统

**从一段政策原文，到能核对、能判断、能执行的个人事务计划。**

知校是一个面向大学生与高校管理人员的校园政策助手：回答尽量给出政策原文出处；资格判断把“符合、不符合、无法判定”分开；确认后才能生成任务与日历。项目使用 **Flask 3 + Vue 3 + SQLite + BM25**，可在单机 Windows 上运行，也可从源码复现。

> **重要数据说明**
>
> `demo/` 的 18 份资料是在项目初期由 AI 撰写的“示例大学”演示语料，**不是任何真实院校的正式政策，不能作为实际办事依据**。文件名中的 2025/2026 年版只是目录标签；源文件没有发布日期、发布机关、文号或生效/替代依据。R24 起知识库把所有演示文件的 `effective_status` 改为 `unknown`，不再人为指定“现行有效”或“已被替代”。历史版本仍保留并可点名查询。

---

## 1. 能做什么

| 模块 | 当前能力 | 入口 |
| --- | --- | --- |
| 政策知识库 | 上传 PDF/DOCX/TXT/MD，解析、切分、BM25 索引；查看原文片段、版本家族、元数据、内容核对状态 | `/library` |
| 智能问答 | 检索证据 → 模型归纳 → 引用白名单；R25 正文 `[n]` 与 `cited` 对齐（无效行内编号从正文移除、有效漏列自动补入）；证据不足主动拒答；最近 3 轮上下文；旧版可点名回查；未配置模型时显示原文候选并说明降级 | `/ask` |
| 资格匹配 | 画像 9 字段；三态逐条比较；政策原文依据；不调用模型；**规则未完整覆盖时显示“仅核对部分条件，不能认定完整资格”**；R28 空画像不能保存、无已存画像时载入按钮禁用并提示 | `/match` |
| 校园事务指南 | 8 类事务编目，分类名称后直接显示项数；正文实时来自知识库 chunks，不存第二份政策；可查看条件/材料/步骤、原文与同类事项 | `/guides` |
| 计划与任务 | 匹配结果/推荐生成草稿 → 用户确认 → 任务；支持待办、进行中、延期、完成、取消；每项有来源（学生功能） | `/plans` |
| 校园日历 | 任务、个人日程、政策日期节点合并；缺年份不猜；补年份、改期、完成状态同步 | `/calendar` |
| 我的收藏 | 政策、指南、问答、计划四类收藏；状态与原文实时读取，不保存过期快照 | `/favorites` |
| 个人资料与设置（R24/R26/R28） | 所有角色可改显示名称、密码；学生额外保存“我的学生画像”（空表不可保存，成功提示“保存成功”），管理员不显示学生画像 | `/account` |
| 管理员数据中心 | 画像与提问统计、明细、用户反馈管理；从顶部可进入“用户与内容管理” | `/admin` |
| 用户与内容管理（R24） | 用户列表/搜索/新建/编辑/角色调整/密码重置；18 份政策内容核对状态；学生画像查看与维护 | `/admin/manage` |
| 规则管理 | 从政策抽取候选条件、逐条通过/拒绝；R25 可编辑类型/说明/适用人群/画像字段/算子/预期值/补充信息/有效时段，修改已通过规则会先退回待复核；只有人工复核通过的资格条件参与匹配；可标记不适用 | `/rules` |

R24 的完整审查、修复、验证与交付材料见：

- [R24-A 项目完整审查报告](docs/80-国赛优化/R24-A-项目完整审查报告.md)
- [R24-A 分阶段修改计划](docs/80-国赛优化/R24-A-分阶段修改计划.md)
- [R24-B 政策文档专项审查与优化报告](docs/80-国赛优化/R24-B-demo政策文档专项审查与优化报告.md)
- [R24-B 2025 与 2026 奖学金办法对比报告](docs/80-国赛优化/R24-B-2025与2026奖学金办法对比报告.md)
- [R24-C 智能问答专项优化与验证报告](docs/80-国赛优化/R24-C-智能问答专项优化与验证报告.md)
- [R25 增量优化与复验报告](docs/80-国赛优化/R25-增量优化与复验报告.md)（R25 之后先看这份）
- [R26 UI 截图逐项整改与验证报告](docs/80-国赛优化/R26-UI截图逐项整改与验证报告.md)（R26 阶段）
- [R27 UI 图标与表单细节优化报告](docs/80-国赛优化/R27-UI图标与表单细节优化报告.md)（R27阶段 / 品牌图标）
- [R28 画像校验与全站效力标签清理报告](docs/80-国赛优化/R28-画像校验与全站效力标签清理报告.md)（最新业务细节）

> 若某份报告尚未列出，以 `docs/80-国赛优化/` 下的实际文件为准；不要引用 R24-A 审查前旧文档中的历史测试数作当前结论。

---

## 2. 技术架构

```text
Vue 3 + Pinia + TypeScript + Vite           Flask 3 + SQLAlchemy + Pydantic
  浏览器页面 / 响应式布局    ──HTTP JSON──>  /api/v1 蓝图
                                                │
                 ┌──────────────────────────────┼──────────────────────────┐
                 │                              │                          │
          SQLite data/app.db             文档解析/切分              模型适配层（可选）
   users / documents / chunks / rules    PyMuPDF / python-docx        OpenAI 兼容协议
   matches / plans / tasks / calendar    BM25（进程内）              DeepSeek 等
   feedback / favorites / profiles …     Page/Section 定位           失败可拒答/回退
```

- **后端**：`server.py`（waitress 启动；`--bootstrap/--reset/--selftest`）、`app/` 分域蓝图、`shared/` 错误码与枚举。
- **前端**：`frontend/src`：视图 15 个（含 R24 新增 `/account`、`/admin/manage` 对应页面），无外部 UI 框架；生产构建由 Flask 托管 `frontend/dist`。
- **数据库**：SQLite 单文件，本地离线；R24 新增 `student_profiles` 表及 `documents` 的 4 个内容核对字段（`db.create_all()+ensure_columns()` 幂等迁移）；表结构以 `app/models.py` 为准。
- **检索**：当前是 **BM25 字面检索 + 查询改写 + 多路 RRF + 覆盖率闸门**，**没有向量召回/向量数据库**。`document_chunks.embedding` 为空不参与检索；`EMBEDDING_*` 即使填写也不会被当作向量模式。

## 3. 环境要求

- Windows 10/11（本项目在 Windows + Python 3.13 上实测；macOS/Linux 可按同名命令调整）
- Python 3.11+
- Node.js 18+ 与 npm（仅前端构建/类型检查需要）
- Git（测试中的 `.env` 安全扫描会调用 `git`；没有 Git 时这两项测试会失败并在报告中如实保留）
- SQLite 由 Python 自带，不需要单独安装

## 4. 从源码启动（最短路径）

在项目根目录执行（PowerShell）：

```powershell
python -m venv .venv
# 推荐用锁定版本（2026-12-18 实测环境；requirements.txt 是未锁定的最低版本声明，留作升级审查）
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt

Set-Location frontend
npm ci
npm run build
Set-Location ..

Copy-Item .env.example .env
# 编辑 .env：至少把 JWT_SECRET 换成随机值；需要模型归纳问答时再配置 LLM_API_KEY/LLM_MODEL。
# 不配置模型的系统行为见 §5。
```

初始化空库并导入 18 份演示资料（首次约 10 秒；会建表、演示账号并解析入库）：

```powershell
$env:PYTHONUTF8 = "1"
.venv\Scripts\python.exe server.py --bootstrap --no-browser
```

打开 <http://127.0.0.1:5000>。演示账号：

| 账号 | 口令 | 角色 |
| --- | --- | --- |
| `student` | `student123` | 学生 |
| `admin` | `admin123` | 管理员 |

> **新克隆的仓库不含 `data/app.db`**（它被 `.gitignore` 排除）。`--bootstrap` 会在空库时导入 `demo/` 18 份政策；`demo/fixtures/` 三个异常样本只用于测试，不会导入。若复用已有工作库，直接 `.venv\Scripts\python.exe server.py --no-browser`，不要重复导入。演示口令仅用于本地演示，正式部署必须替换。
>
> `--reset` 会把现有数据库改名备份后重新自举，仅在确认要重置演示数据时使用。

## 5. 密钥与降级模式（评委最常问）

`.env` 已列入 `.gitignore`，不得提交。模板在 `.env.example`。

- **JWT**：`JWT_SECRET` 正式部署必须填入随机值（`python -c "import secrets;print(secrets.token_hex(32))"`）。未填写时代码会使用固定开发弱密钥并打印警告、仍可本地演示；这**不是**生产安全配置。
- **模型**：实际启用门槛是 `LLM_API_KEY` 与 `LLM_MODEL` 非空；`LLM_BASE_URL` 为 OpenAI 兼容地址（DeepSeek 可用 `https://api.deepseek.com/v1`）。超时默认 30 秒（模板设 60 秒则取 60）。
- **未配置模型时**：问答仍先检索；证据不足仍返回 `4001`。检索到相关片段时返回 `mode=degraded`（业务码 `4006`，HTTP 200），`answer=null`，`candidates` 是真实原文候选 —— **这是原文检索，不是 AI 归纳**。规则抽取、查询改写等模型功能此模式下不可用/回退原查询；其余登录、匹配（本来不调模型）、计划、日历、收藏可用。
- **配置模型时**：回答要求返回 JSON，包括 `answer/cited/sufficient/confidence`；引用编号只能来自本轮候选，服务端只回填合法编号对应原文。引用校验不等于逐句语义事实验证，复杂结论仍应点开原文核对。
- 不要把真实 API Key、学号/姓名等隐私信息写进 README、截图、测试或 Git 历史。

## 6. 10 分钟快速复现 / 验收路径

目标：在一台新的 Windows 机器上，10 分钟内看到真实页面与真实接口（网络和 pip/npm 下载速度可能影响实际耗时）。

| 步骤 | 操作 | 预计 | 看到什么 |
| --- | --- | --- | --- |
| 1 | `git clone` 仓库，进入根目录；确认 `git status` 正常 | 1 分钟 | 源码、docs、demo |
| 2 | 装 Python 依赖与 `npm ci`、`npm run build` | 2–4 分钟 | `frontend/dist/index.html` 出现 |
| 3 | 复制 `.env.example → .env`；填 `JWT_SECRET`，按需填 `LLM_API_KEY`/`LLM_MODEL`/`LLM_BASE_URL` | 1 分钟 | `/api/v1/health` 显示 `llm_mode=llm` 或 `degraded` |
| 4 | `.venv\Scripts\python.exe server.py --bootstrap --no-browser` | 10–30 秒 | `[自举] ... 导入政策 18 份`；打开 127.0.0.1:5000 |
| 5 | 用 `student/student123` 登录：`/library` 看 18 份、`/ask` 问“国家励志奖学金申请条件是什么？”（无模型时为原文候选）、`/match` 选奖学金看“部分条件”提示、`/guides` 搜“四六级” | 2–3 分钟 | 页面正常、每页可操作；数据来自真实本地接口 |
| 6 | 换 `admin/admin123`：`/admin/manage` 看用户管理/政策内容核对/学生画像；`/rules` 看规则复核；`/admin` 看统计与反馈 | 1–2 分钟 | 角色菜单不同、越权请求返回 403 |
| 7 | 新 PowerShell：`npm run typecheck`；`.venv\Scripts\python.exe -m pytest -q`（确保 PATH 有 Git） | 5–8 分钟 | 见 §7 当前实测口径 |

更细的复现步骤见 [README 与10分钟快速复现指南](docs/80-国赛优化/R24-G-README与10分钟快速复现指南.md)（其中测试数/旧版功能描述如与 R25–R27 冲突，以这份 README 与 `docs/80-国赛优化/` 的对应实测报告为准）。

## 7. 测试与质量命令

```powershell
# 后端（约 6–9 分钟；先确保 `git --version` 可用）
.venv\Scripts\python.exe -m pytest -q

# 前端类型检查 / 构建
Set-Location frontend
npm run typecheck
npm run build
Set-Location ..

# 路由真实数量（R24 新增接口后为 68）
.venv\Scripts\python.exe tools\dump_routes.py

# 当前 18 文档 + 版本/冲突场景真实评测（会调用已配置的模型，不改工作库）
.venv\Scripts\python.exe tools\run_r24_eval.py --out eval\r24_report.json

# 真实浏览器：R25 新增的账户/管理员表单、规则编辑、移动端菜单、减少动效
.venv\Scripts\python.exe tools\r25_ui_check.py http://127.0.0.1:5001

# R26 截图整改：推荐精简、指南计数/下一步、资料库文案、管理员角色边界
.venv\Scripts\python.exe tools\r26_ui_check.py http://127.0.0.1:5001

# R27 截图整改：待办计数、问答滚动定位、匹配/计划细节、新图标与欢迎页
.venv\Scripts\python.exe tools\r27_ui_check.py http://127.0.0.1:5001

# R28 业务细节：画像空表保存/载入状态、全站去掉“效力未核实”、日历提示去重、问答Logo
.venv\Scripts\python.exe tools\r28_ui_check.py http://127.0.0.1:5001

# 交付包 SHA-256（若有 dist）
.venv\Scripts\python.exe tools\dist_manifest.py --verify
```

- **不要删除失败测试或修改断言让它变绿**。测试必须记录环境/命令/总数/通过/失败/跳过/退出码；若退出码异常，先定位环境或代码根因。
- 旧 `eval/qa_set.jsonl` / `eval/report.json` 是 2 份政策、24 题的历史基线，**不能代表当前 18 份语料**。R24 新评测见 `eval/r24_qa_set.jsonl` 与 `eval/r24_report.json`；具体通过数、未通过项与模型日期写在对应报告中，不在 README 编造。
- 浏览器 E2E/响应式检查需要无头 Edge/CDP；对应脚本与结果在 `tools/`、`docs/80-国赛优化/`。若本机没安装 Edge，这部分应如实记为未执行，而不是宣称通过。

## 8. R24–R28 交付与数据状态（截至 2026-12-21）

- 18 份演示政策：`effective_status=unknown`，`published_at=null`，`academic_year=null`，`supersedes_id=null`；`knowledge/policy_manifest.json` 记录 SHA-256、规范稿与 DB 对应；`knowledge/policy_issues.json` 记录 24 条首轮问题/冲突，均 `pending`。
- `demo/` 原件未改。`knowledge/curated/*.md` 是规范化检索稿，仅清理 PDF 页脚、合并版式换行拆开的数字；疑点、计算错误和冲突原样保留并标注。
- **规则覆盖不全**：当前 3 份可匹配演示政策存在未覆盖的原文条件，匹配接口返回 `coverage.complete=false` 及缺项；学生页面显著提示“仅核对部分条件，不能认定完整资格”。未擅自补批模型抽取规则。
- **R25 增量**：管理员现在可在 `/rules` 修改抽取错的字段/算子/阈值并在核对原文后重新通过；修改已通过规则会自动回待复核并写审计。全局 ≤900px 导航改为默认收起的“菜单”按钮，加入跳主内容链接；自动滚动列表支持键盘聚焦暂停与 `prefers-reduced-motion`。行内 `[n]`/`cited` 现做确定性一致性校验。覆盖审计仍是 R24 快照，不会因通过规则自动变完整（业务确认未做）。
- **R26 增量**：工作台推荐改为“政策名 + 查看详情/资格匹配/生成办理计划/问 AI”的紧凑单行；删画像完整度通知、最近提问和理由/条件大卡片；指南分类项数移到名称后、事项详情删「下一步」整块；资料库删 OCR/日期效力提示与重复格式说明，“下架”与“收藏”拉开20px；管理员账号不显示学生画像、导航/工作台/路由均不再提供资格匹配和计划任务。详见 [R26 报告](docs/80-国赛优化/R26-UI截图逐项整改与验证报告.md)。
- **GitHub 同步（2026-12-19 23:54）**：R24/R25/R26 本地提交已成功推送到公开仓库 `origin/main`（`db0ed81..2e8e9b6`）；GitHub API 核对远端 HEAD=`2e8e9b6c558468ca5b10532c6828619c1ffdc83f`。随后追加的文档回执提交继续推送；此前文档中“未推送”是历史状态，已加R26补记。
- **R27 增量**：待办数量贴到“我的待办”标题旁并删日程统计；智能问答删节点轨迹/版本冲突两个展示块，作答后把本轮提问对齐顶部而不是滚到最底；匹配页文件下拉620px、删准备度卡及多项辅助提示/匹配前版本提示；计划筛选移到“计划（N）”后；统一重做12个功能SVG图标与书页+启明星主Logo及favicon；欢迎页删收录计数，话术改为“你的校园政策理解助手”。详见 [R27 报告](docs/80-国赛优化/R27-UI图标与表单细节优化报告.md)。
- **R27 GitHub 同步**：R27 功能/文档提交 `75f7b1e` 已成功推到 `origin/main`，GitHub API 核对远端 HEAD=`75f7b1ed240e9408dfc4086ee9287f6d0eb1cfc1`；随后追加的推送回执文档提交继续推送。
- **R28 增量**：匹配页空白学生画像不再允许保存（提示“尚未填写任何信息，无法保存”，有效保存提示“保存成功”，后端也返回1001）；无已保存画像时“载入已保存画像”置灰并带 `title="尚未保存我的画像"`；**所有前端界面的“效力未核实”状态标签移除**（unknown 状态标签不渲染、表单选项显示“暂不标注”），问答提示词/证据与旧回答展示层也不再出现该旧标签；匹配结果顶部“仅核对部分条件”“该政策存在多个版本”两张告警卡按图2移除（API的 `coverage`/`version_note` 数据保留）；日历日期补填区删重复年份提示（保留上方一次）；智能问答欢迎区改用 R27 新版 LogoMark。详见 [R28 报告](docs/80-国赛优化/R28-画像校验与全站效力标签清理报告.md)。
- **R28 GitHub 同步**：R28 功能/文档提交 `5700a39` 已成功推送到 `origin/main`，GitHub API 核对远端 HEAD=`5700a39e57d82c8c1a3bb53408414b9d3f8ec71c`；随后追加的推送回执文档提交继续推送。
- 管理员政策内容核对的 `pending/reviewed/needs_changes` 只记录演示语料的核对，不等于官方效力。
- 新页面：`/account`（学生可存画像；管理员只有显示名/密码）、`/admin/manage`（用户管理、政策内容核对、学生画像）。管理员写操作全部 `admin_required` 并写审计日志；不提供直接删除用户，避免破坏历史会话/任务。
- 本地可执行交付包已按R28最终源码重建（`dist/` 被 gitignore，不随仓库克隆；用 `tools/build_exe.py` 可再生成）：`dist/知校校园政策助手.exe` 104.4 MB（109,449,772B）、SHA-256 `E45C337024A6B69F923C8D73A179474D24A834B2C375DD6F8D7C13A19D6D93AC`；R28重打包后 `verify_exe.py` 三场景（裸exe/带库/起服务检索）、`exe_ui_check.py` 七页实操、81项清单全部通过。R24曾发现旧dist WAL/SHM错配导致`invalid rootpage`，已修 `build_exe.py` 用 sqlite backup API写一致快照并清旧附属文件，R25/R26/R27/R28沿用修复并通过。
- 真实问答、完整测试与已知限制见 [R24-C 智能问答专项优化与验证报告](docs/80-国赛优化/R24-C-智能问答专项优化与验证报告.md)、[R24-F 全系统功能回归测试报告](docs/80-国赛优化/R24-F-全系统功能回归测试报告.md) 与 `docs/80-国赛优化/` 其他材料。

### 当前已知限制（必须向评委保留）

1. 演示政策为 AI 撰写的虚构语料；**两版奖学金及所有其他政策的发布/生效/替代关系均未核实**。回答不得作为正式政策依据。
2. 仅 BM25 字面检索，无向量、无 OCR、无真实教务系统联通；用户画像需手动填写，不是学校审核结论。
3. 法规/政策文本自身有算错、重号、内部冲突之处，系统不能自行裁决；`policy_issues.json` 保留待核实。对含歧义的原文，应以文件解释/制文部门书面答复为准。
4. 管理员演示口令公开、JWT 无可撤销黑名单、单机无 HTTPS、限流/锁为进程内；只适合作品演示，不直接上生产。
5. 未实现 token 级流式；生成后一次返回；未配置模型走原文降级，不要称为 AI 生成。
6. 本轮未提供/未核验 2 分 34 秒 AI 协同修复视频与最终官方要求截图；比赛提交的该项保持“待核验”，不能从 README 宣称视频/全部官方合规已完成。
7. 政策规则覆盖仍在待补：可匹配范围只覆盖三份演示政策且不完整，不能把“符合已复核条件”当“符合全部资格”。

## 9. 目录地图

```text
app/                  Flask 后端（模型、蓝图、服务）
shared/               错误码/枚举
frontend/             Vue 3 前端源码与依赖锁
demo/                 18 份 AI 演示政策原件 + fixtures 异常测试样本
knowledge/            R24-B 规范化检索稿、manifest、问题台账
data/                 本地 SQLite 与上传件（gitignore）
eval/                 历史 qa_set / report、R24 新评测集与结果
tests/                后端 pytest
tools/                初始化和验收脚本
docs/80-国赛优化/     R24 审查报告、优化报告、回归与交付材料
docs/00-合规与提交/   项目自述的合规研究（不是官方原件）
docs/70-提交版/       最终提交 PDF（技术文档/作品介绍）+ 交付清单/核验/索引
server.py             生产/演示启动入口
.env.example          配置模板（无真实密钥）
```

## 10. 常见问题

- **为什么问“现行/最新政策”不直接选一版？** 因为演示语料没有官方生效/替代依据。R24 起系统会说明不确定并并列版本；请点名“2025 年版/2026 年版”查询，并核对原文。
- **为什么不说某校真实政策？** 所有资料均为“示例大学”虚构语料，AI 不能编造真实政策。
- **匹配页为什么显示“仅核对部分条件”？** 资格规则只复核了一部分原文条件。无覆盖审计时，系统必须保守提示，不把未覆盖条件当作符合；需要管理员/policy owner逐条补审。
- **没有模型 Key 怎么看效果？** 仍可检索、查看原文候选、做资格匹配/计划/日历/管理；不会生成 AI 归纳答案。配置一个 OpenAI 兼容 Key 后 `/health` 的 `llm_mode` 变 `llm`。
- **测试失败提示找不到 git？** 安装 Git 或把便携 Git 的 cmd 目录加入 PATH 后重试；不要跳过/删除 `.env` 安全测试。
- **改了 `demo/` 文件为什么问答没变？** 知识库来自 `data/app.db`，不会自动热更新。需通过管理员上传/重解析或运行受控重建脚本；重新解析失败会从检索索引隐藏旧片段（R24 修复），但仍应检查规则依赖。R24 的政策修订规范稿见 `knowledge/`。

---

维护原则：**先有证据再回答；不确定就说不知道；界面精简不删政策依据；演示语料不冒充真实政策。**
