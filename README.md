# 知校 · 校园政策理解与事务规划系统

**从一段政策原文，到能核对、能判断、能执行的个人事务计划。**

知校是一个面向大学生与高校管理人员的校园政策助手：回答尽量给出政策原文出处；资格判断把“符合、不符合、无法判定”分开；确认后才能生成任务与日历。项目使用 **Flask 3 + Vue 3 + SQLite + BM25**，可在单机 Windows 上运行，也可从源码复现。

> **国赛正式文档（R43 运行事实版）**：先读 [作品介绍文档（国赛最终版）·5页](docs/70-提交版/作品介绍文档（国赛最终版）.pdf) 了解产品价值与亮点；正式技术材料为 [技术文档（国赛最终版）·13页](docs/70-提交版/技术文档（国赛最终版）.pdf)（[源稿](docs/70-提交版/技术文档（国赛最终版）.md)）。逐条证据见 [五项评分标准证据索引](docs/70-提交版/五项评分标准证据索引.md)，材料总台账见 [提交材料清单](docs/00-合规与提交/提交材料清单.md)；[R39 文档审查](docs/80-国赛优化/R39-国赛评审要求对照审查与文档整改报告.md)、[R40 回答渐进显示](docs/80-国赛优化/R40-回答渐进显示体验优化报告.md)、**R41 智能问答字号放大**见 [R41 报告](docs/80-国赛优化/R41-智能问答字号放大优化报告.md)；**R42 校园事务指南右上入口放大**见 [R42 报告](docs/80-国赛优化/R42-校园事务指南右上入口放大优化报告.md)；**最新 R43 学生画像与年级联动增强**见 [R43 报告](docs/80-国赛优化/R43-学生画像与年级联动增强报告.md)。演示视频不在本次文档审查范围。

> **重要数据说明**
>
> `demo/` 的 25 份资料（含 R29 新增《优秀学生标兵评选办法（2026年版）》《校级助学金评审办法（2026年版）》，及 R34 新增《校园十佳学生评选办法（2026年版）》《优秀共青团员评选办法（2026年版）》《优秀学生干部评选办法（2026年版）》《三好学生评选办法（2026年版）》《优秀毕业生评选办法（2026年版）》）是在项目初期、R29、R34 由 AI 撰写的“示例大学”演示语料，**不是任何真实院校的正式政策，不能作为实际办事依据**。文件名中的 2025/2026 年版只是目录标签；源文件没有发布日期、发布机关、文号或生效/替代依据。R24 起知识库把所有演示文件的 `effective_status` 改为 `unknown`。R29 另设 `is_final_version`：管理员可在知识库显式选定同主题的“最终版本”，资格匹配、智能问答与指南只采用该版本；它是使用选择，不是对官方效力的认定。未选定时历史版本仍并列保留并可点名查询。

---

## 1. 能做什么

| 模块 | 当前能力 | 入口 |
| --- | --- | --- |
| 政策知识库 | 上传 PDF/DOCX/TXT/MD，解析、切分、BM25 索引；查看原文片段、版本家族、元数据、内容核对状态；R35 全库清理“示例大学/AI 撰写/虚构政策/非正式政策/不作为依据”等模板文字并同步原件、片段、curated/manifest | `/library` |
| 智能问答 | 检索证据 → 模型归纳 → 引用白名单；R25 正文 `[n]` 与 `cited` 对齐（无效行内编号从正文移除、有效漏列自动补入）；证据不足主动拒答；最近 3 轮上下文；未选最终版本时旧版可点名回查，R29 选定后只检索最终版本；未配置模型时显示原文候选并说明降级；R35 不再向模型注入“示例大学/AI撰写/虚构政策/未标注发布日期无法确认现行有效/不作为依据”等模板声明，按证据正文作答 | `/ask` |
| 资格匹配 | 画像 9 字段；三态逐条比较；政策原文依据；不调用模型；R28 空画像不能保存、无已存画像时载入按钮禁用并提示；R29 同一文件选定最终版本后下拉只列最终版、旧版禁直接匹配；API 仍保留 `coverage.complete` 数据；R35 年级改标准白底 select（选项随学生类型1–4/1–3动态变化），全站无 datalist 深色建议浮层；“申请奖项”只列8个可匹配奖项，不显示政策文件组名/非奖项分组 | `/match` |
| 校园事务指南 | 8 类 39 项事务编目（R29 新增校级助学金、优秀学生标兵两项；R34 新增校园十佳学生、优秀共青团员、优秀学生干部、三好学生、优秀毕业生五项评优，评奖评优 3→8），分类名称后直接显示项数；正文实时来自知识库 chunks，不存第二份政策；可查看条件/材料/步骤、原文与同类事项；R32 搜索防抖+请求令牌且首字输入不闪不丢焦点，清空按钮88×42；R33 首页/详情所有板块小标题再统一放大（首页区块19/分类18/事项18.5px，详情分区19px） | `/guides` |
| 计划与任务（R37/R38） | **重做**：单栏任务工作区（删旧左侧计划列表/筛选/归档/计划进度/旧底部补充待办），右上「新建日程」弹窗可建个人任务/计划（起始时间、可选截止、名称、P0–P3重要级、描述）；按北京时间派生待办/进行中/已逾期/已完成，手动开始可提前启动；进行中≤24h显示“还差N小时截止”+延期；逾期可延期并按新截止未来即回进行中；四区全部可删除（物理删）；与校园日历同一tasks源，开始/截止日显示简介，日历新建日程在计划页可见；**R38**：删延期弹窗红框说明与日历红框顶部提示；所有右侧操作按钮放大（新建132×46、任务按钮≥86×44/15px）；新建起止均可空→待办，两端空任务在待办/进行中加「设置时间」弹窗（起始必填、截止可选）→保存后按时间自动分区；全部36条既有任务补齐起止（保留用户已填时间/标题，已完成/已取消也补齐）。 | `/plans` |
| 校园日历 | 任务、个人日程、政策日期节点合并；缺年份不猜；补年份、改期、完成状态同步 | `/calendar` |
| 我的收藏 | 政策、指南、问答、计划四类收藏；状态与原文实时读取，不保存过期快照 | `/favorites` |
| 个人资料与设置（R24/R26/R28/R31/R32/R33） | 所有角色可改显示名称、密码；桌面端账号信息/修改密码两列等宽利用右侧空间，账号信息卡按内容收紧不再被等高拉伸（≤1100px 单列）；学生额外保存“我的学生画像”（空表不可保存，成功提示“保存成功”）与 **R31 独立“学生资料”**（姓名/学号/性别/年级/入学年份/学院/专业/班级/籍贯/政治面貌/出生日期，在线编辑保存，和画像/匹配完全隔离）；管理员不显示学生画像/学生资料 | `/account` |
| 管理员数据中心 | 画像与提问统计、明细、用户反馈管理；从顶部可进入“用户与内容管理” | `/admin` |
| 用户与内容管理（R24） | 用户列表/搜索/新建/编辑/角色调整/密码重置；25 份政策内容核对状态；学生画像查看与维护 | `/admin/manage` |
| 规则管理 | 从政策抽取候选条件、逐条通过/拒绝；R25 可编辑类型/说明/适用人群/画像字段/算子/预期值/补充信息/有效时段，修改已通过规则会先退回待复核；只有人工复核通过的资格条件参与匹配；可标记不适用；R30 复核/拒绝后保持原滚动位置，不把人带离正在看的那条规则 | `/rules` |

R24 的完整审查、修复、验证与交付材料见：

- [R24-A 项目完整审查报告](docs/80-国赛优化/R24-A-项目完整审查报告.md)
- [R24-A 分阶段修改计划](docs/80-国赛优化/R24-A-分阶段修改计划.md)
- [R24-B 政策文档专项审查与优化报告](docs/80-国赛优化/R24-B-demo政策文档专项审查与优化报告.md)
- [R24-B 2025 与 2026 奖学金办法对比报告](docs/80-国赛优化/R24-B-2025与2026奖学金办法对比报告.md)
- [R24-C 智能问答专项优化与验证报告](docs/80-国赛优化/R24-C-智能问答专项优化与验证报告.md)
- [R25 增量优化与复验报告](docs/80-国赛优化/R25-增量优化与复验报告.md)（R25 之后先看这份）
- [R26 UI 截图逐项整改与验证报告](docs/80-国赛优化/R26-UI截图逐项整改与验证报告.md)（R26 阶段）
- [R27 UI 图标与表单细节优化报告](docs/80-国赛优化/R27-UI图标与表单细节优化报告.md)（R27阶段 / 品牌图标）
- [R28 画像校验与全站效力标签清理报告](docs/80-国赛优化/R28-画像校验与全站效力标签清理报告.md)
- [R29 匹配扩充、知识库版面与最终版本机制优化报告](docs/80-国赛优化/R29-匹配扩充与最终版本机制优化报告.md)
- [R30 复核定位、版本提示清理、工作台排版与侧栏放大报告](docs/80-国赛优化/R30-复核定位与工作台排版优化报告.md)
- [R31 学生资料与资格匹配画像分离报告](docs/80-国赛优化/R31-学生资料与资格匹配画像分离报告.md)
- [R32 四图细节优化报告](docs/80-国赛优化/R32-四图细节优化报告.md)
- [R33 个人资料文案与全站小标题字号统一优化报告](docs/80-国赛优化/R33-个人资料文案与全站小标题字号统一优化报告.md)
- [R34 评优项目扩充与四图细节优化报告](docs/80-国赛优化/R34-评优项目扩充与四图细节优化报告.md)
- [R35 下拉统一与政策问答文本清理报告](docs/80-国赛优化/R35-下拉统一与政策问答文本清理报告.md)
- [R36 智能问答提问框上移优化报告](docs/80-国赛优化/R36-智能问答提问框上移优化报告.md)
- [R37 计划与任务模块重构优化报告](docs/80-国赛优化/R37-计划与任务模块重构优化报告.md)
- [R38 计划与任务反馈修订报告](docs/80-国赛优化/R38-计划与任务反馈修订报告.md)（最新业务细节）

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
- **数据库**：SQLite 单文件，本地离线；R24 新增 `student_profiles` 表及 `documents` 的 4 个内容核对字段；R29 新增 `documents.is_final_version`；R31 新增独立 `student_records` 表（与画像表分开，现共 19 张表/36 条外键）；`db.create_all()+ensure_columns()` 幂等迁移；表结构以 `app/models.py` 为准。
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

初始化空库并导入 25 份演示资料（首次约 10 秒；会建表、演示账号并解析入库）：

```powershell
$env:PYTHONUTF8 = "1"
.venv\Scripts\python.exe server.py --bootstrap --no-browser
```

打开 <http://127.0.0.1:5000>。演示账号：

| 账号 | 口令 | 角色 |
| --- | --- | --- |
| `student` | `student123` | 学生 |
| `admin` | `admin123` | 管理员 |

> **新克隆的仓库不含 `data/app.db`**（它被 `.gitignore` 排除）。`--bootstrap` 会在空库时导入 `demo/` 25 份政策；`demo/fixtures/` 三个异常样本只用于测试，不会导入。R29 新增两份与 R34 新增五份演示政策随 `demo/` 自动导入，但其已复核规则不在 `--bootstrap` 里自动生成：升级或补齐已有库请幂等运行 `tools/add_r29_policies.py`、`tools/add_r34_awards.py`（本交付运行库已执行；R34 同时更新 `knowledge/curated` 与 `policy_manifest.json`）。若复用已有工作库，直接 `.venv\Scripts\python.exe server.py --no-browser`，不要重复导入。演示口令仅用于本地演示，正式部署必须替换。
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
| 4 | `.venv\Scripts\python.exe server.py --bootstrap --no-browser` | 10–30 秒 | `[自举] ... 导入政策 25 份`；打开 127.0.0.1:5000 |
| 5 | 用 `student/student123` 登录：`/library` 看 25 份、`/ask` 问“校园十佳学生评选需要哪些条件？”（无模型时为原文候选）、`/match` 下拉应看到 10 份可匹配政策且“申请奖项”汇总多项评优、`/guides` 搜“校园十佳学生/优秀共青团员/优秀学生干部/三好学生/优秀毕业生” | 2–3 分钟 | 页面正常、每页可操作；数据来自真实本地接口 |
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

# 路由真实数量（R29 新增最终版本接口后为 69）
.venv\Scripts\python.exe tools\dump_routes.py

# 当前 20 文档 + 版本/冲突场景真实评测（会调用已配置的模型，不改工作库）
.venv\Scripts\python.exe tools\run_r24_eval.py --out eval\r24_report.json

# 真实浏览器：R25 新增的账户/管理员表单、规则编辑、移动端菜单、减少动效
.venv\Scripts\python.exe tools\r25_ui_check.py http://127.0.0.1:5001

# R26 截图整改：推荐精简、指南计数/下一步、资料库文案、管理员角色边界
.venv\Scripts\python.exe tools\r26_ui_check.py http://127.0.0.1:5001

# R27 截图整改：待办计数、问答滚动定位、匹配/计划细节、新图标与欢迎页
.venv\Scripts\python.exe tools\r27_ui_check.py http://127.0.0.1:5001

# R28 业务细节：画像空表保存/载入状态、全站去掉“效力未核实”、日历提示去重、问答Logo
.venv\Scripts\python.exe tools\r28_ui_check.py http://127.0.0.1:5001

# R29 业务细节：知识库删列/对齐/选中样式/小标题、问答收藏与反馈位置、最终版本、新增可匹配政策
.venv\Scripts\python.exe tools\r29_ui_check.py http://127.0.0.1:5001

# R30 业务细节：规则复核不跳顶、知识库版本提示清理、管理员工作台重排、侧栏字号/Logo放大
.venv\Scripts\python.exe tools\r30_ui_check.py http://127.0.0.1:5001

# R31 个人资料页学生资料：显示/在线编辑保存/刷新回显，与资格匹配画像双向隔离
.venv\Scripts\python.exe tools\r31_ui_check.py http://127.0.0.1:5001

# R32 四图细节：账号信息/密码两列、推荐清理排除提示、指南搜索防闪、清空按钮/全指南小标题放大
.venv\Scripts\python.exe tools\r32_ui_check.py http://127.0.0.1:5001

# R33 个人资料：政治面貌/删两段说明/账号卡去留白；全系统学生端+管理员端小标题统一放大
.venv\Scripts\python.exe tools\r33_ui_check.py http://127.0.0.1:5001

# R34 8页副标题清理、收藏搜索比例、申请奖项去括号+汇总多项目、五份新政策/指南/问答/匹配
.venv\Scripts\python.exe tools\r34_ui_check.py http://127.0.0.1:5001

# R35 全站下拉统一、政策/问答模板声明清理、申请奖项只列奖项、工作台文案/快捷入口字号
.venv\Scripts\python.exe tools\r35_ui_check.py http://127.0.0.1:5001

# R36 智能问答提问框上移一点（三档视口 + 聚焦建议条不压回）
.venv\Scripts\python.exe tools\r36_ui_check.py http://127.0.0.1:5001

# R37 计划与任务重构：新建日程弹窗/北京时间派生/24h提醒与延期/开始/完成/删除/日历同步/旧计划栏删除
.venv\Scripts\python.exe tools\r37_ui_check.py http://127.0.0.1:5001

# R38 反馈修订：删提示/按钮放大/双空与设置时间/既有任务时间补齐
.venv\Scripts\python.exe tools\r38_ui_check.py http://127.0.0.1:5001

# 交付包 SHA-256（若有 dist）
.venv\Scripts\python.exe tools\dist_manifest.py --verify
```

- **不要删除失败测试或修改断言让它变绿**。测试必须记录环境/命令/总数/通过/失败/跳过/退出码；若退出码异常，先定位环境或代码根因。
- 旧 `eval/qa_set.jsonl` / `eval/report.json` 是 2 份政策、24 题的历史基线，**不能代表当前 25 份语料**。R24 新评测见 `eval/r24_qa_set.jsonl` 与 `eval/r24_report.json`；具体通过数、未通过项与模型日期写在对应报告中，不在 README 编造。
- 浏览器 E2E/响应式检查需要无头 Edge/CDP；对应脚本与结果在 `tools/`、`docs/80-国赛优化/`。若本机没安装 Edge，这部分应如实记为未执行，而不是宣称通过。

## 8. R24–R38 交付与数据状态（截至 2026-12-23）

- 25 份演示政策（**159** 个活动片段；`/health` 的全表 chunk_count=162，含3个历史软删文件片段；R34时166/169，R35清理7份markdown的孤立标题块并与首章合并后159/162）：`effective_status=unknown`，`published_at=null`，`academic_year=null`，`supersedes_id=null`；R29 新增的 `is_final_version` 当前均为 0（由管理员自主选择，不预设立场）；`knowledge/policy_manifest.json` 记录25份的 SHA-256、规范稿与 DB 对应，`scope_note` 全空；`knowledge/policy_issues.json` 记录旧24条首轮问题/冲突，均 `pending`（R34 新政策独立编写，不继承旧疑点）。
- `demo/` 原件未改。`knowledge/curated/*.md` 是规范化检索稿，仅清理 PDF 页脚、合并版式换行拆开的数字；疑点、计算错误和冲突原样保留并标注。
- **规则覆盖不全**：R34 后 10 份可匹配演示政策（R29 的5份 + R34 新增5份评优）存在未覆盖的主观/原文条件，匹配接口仍返回 `coverage.complete=false` 及缺项；新增5份人工构造的已复核规则（共59条，其中优秀共青团员/优秀学生干部/优秀毕业生的团员身份、任职考核、按期毕业等保留 `manual_review` 人工核验，不自动下结论）；R28 起两张顶部提示卡已按截图移除，但覆盖率数据没有删除。未擅自补批模型抽取规则。
- **R25 增量**：管理员现在可在 `/rules` 修改抽取错的字段/算子/阈值并在核对原文后重新通过；修改已通过规则会自动回待复核并写审计。全局 ≤900px 导航改为默认收起的“菜单”按钮，加入跳主内容链接；自动滚动列表支持键盘聚焦暂停与 `prefers-reduced-motion`。行内 `[n]`/`cited` 现做确定性一致性校验。覆盖审计仍是 R24 快照，不会因通过规则自动变完整（业务确认未做）。
- **R26 增量**：工作台推荐改为“政策名 + 查看详情/资格匹配/生成办理计划/问 AI”的紧凑单行；删画像完整度通知、最近提问和理由/条件大卡片；指南分类项数移到名称后、事项详情删「下一步」整块；资料库删 OCR/日期效力提示与重复格式说明，“下架”与“收藏”拉开20px；管理员账号不显示学生画像、导航/工作台/路由均不再提供资格匹配和计划任务。详见 [R26 报告](docs/80-国赛优化/R26-UI截图逐项整改与验证报告.md)。
- **GitHub 同步（2026-12-19 23:54）**：R24/R25/R26 本地提交已成功推送到公开仓库 `origin/main`（`db0ed81..2e8e9b6`）；GitHub API 核对远端 HEAD=`2e8e9b6c558468ca5b10532c6828619c1ffdc83f`。随后追加的文档回执提交继续推送；此前文档中“未推送”是历史状态，已加R26补记。
- **R27 增量**：待办数量贴到“我的待办”标题旁并删日程统计；智能问答删节点轨迹/版本冲突两个展示块，作答后把本轮提问对齐顶部而不是滚到最底；匹配页文件下拉620px、删准备度卡及多项辅助提示/匹配前版本提示；计划筛选移到“计划（N）”后；统一重做12个功能SVG图标与书页+启明星主Logo及favicon；欢迎页删收录计数，话术改为“你的校园政策理解助手”。详见 [R27 报告](docs/80-国赛优化/R27-UI图标与表单细节优化报告.md)。
- **R27 GitHub 同步**：R27 功能/文档提交 `75f7b1e` 已成功推到 `origin/main`，GitHub API 核对远端 HEAD=`75f7b1ed240e9408dfc4086ee9287f6d0eb1cfc1`；随后追加的推送回执文档提交继续推送。
- **R28 增量**：匹配页空白学生画像不再允许保存（提示“尚未填写任何信息，无法保存”，有效保存提示“保存成功”，后端也返回1001）；无已保存画像时“载入已保存画像”置灰并带 `title="尚未保存我的画像"`；**所有前端界面的“效力未核实”状态标签移除**（unknown 状态标签不渲染、表单选项显示“暂不标注”），问答提示词/证据与旧回答展示层也不再出现该旧标签；匹配结果顶部“仅核对部分条件”“该政策存在多个版本”两张告警卡按图2移除（API的 `coverage`/`version_note` 数据保留）；日历日期补填区删重复年份提示（保留上方一次）；智能问答欢迎区改用 R27 新版 LogoMark。详见 [R28 报告](docs/80-国赛优化/R28-画像校验与全站效力标签清理报告.md)。
- **R28 GitHub 同步**：R28 功能/文档提交 `5700a39` 已成功推送到 `origin/main`，GitHub API 核对远端 HEAD=`5700a39e57d82c8c1a3bb53408414b9d3f8ec71c`；随后追加的推送回执文档提交继续推送。
- **R29 增量**：匹配政策下拉删占位项，可匹配演示政策由 3 份增至 5 份（新增《优秀学生标兵评选办法（2026年版）》《校级助学金评审办法（2026年版）》，各 5 个片段、10 条已复核规则（4 条条件 + 4 条材料 + 1 条截止 + 1 条流程），并各有指南事项可搜索、可看原文、可做匹配/生成计划）；知识库表格删“版本/片段”两列、部门列居中、选中行只保留整行浅底色、7 列固定布局铺满；详情删版本日期行、“没有现行”提示与片段计数提示，h4 小标题 16px、片段小标题 14px；问答收藏紧跟“解答”、删知识库链接说明、反馈区移为回复框右下角；管理员可在 `/library` 对同主题每份文件点“将该份文件作为该文件的最终版本”，新接口写 `is_final_version` 并审计，资格匹配列表/直接匹配、智能问答检索（含书名号点名）与指南优先采用最终版本；不改变 `effective_status` 的事实标注。详见 [R29 报告](docs/80-国赛优化/R29-匹配扩充与最终版本机制优化报告.md)。
- **R29 验证**：后端 pytest 全量 **513/513 通过**（原 510 + `test_final_version.py` 3 条）；前端 typecheck/生产构建通过；`r29_ui_check` **全部通过**；原有 `login_flow_check`、`browser_check`、`ask_flow_check` 32/32、`match_form_check` 27/27、`r24/r25/r26/r27/r28_ui_check` 在独立新数据库副本上回归通过（其中旧脚本已更新：新政策改变了匹配选项顺序和日历“年份待确认”首项，不再依赖错误的旧选择器）。R29 初始副本未预选最终版本，UI 脚本在副本上点击“2026 版最终版本”后验证真实模型回答引用 2026 版而非 2025 版；交付运行库仍保持 `is_final_version=0` 等管理员自行选定。
- **R29 GitHub 同步**：R29 功能/文档提交 `e662b4c147a6d35960154923119f06ff76a33636` 已推送 `origin/main`（git 传输 `Connection was reset`；经 GitHub Git Data API 上传 27 个 blob、重建 tree `4559243e05b4b5cd6966c9683aa5054d714510de`、创建同 SHA commit、PATCH main ref；API 核对远端 main 等于该提交）。随后补记本回执的文档提交继续推送。
- **R30 增量**：规则管理点击“通过/拒绝”后原来因列表 loading 卸载 DOM 会把页面夹回顶部；现保留原列表、记录并兜底恢复滚动位置，切换文件/筛选仍清旧列表避免串数据。知识库版本信息功能删除 4 处说明性提示（“只改这三项…”“确认后：所选旧文件…”“建立关联会把…”“请确认新旧关系”），字段/按钮/错误反馈保留。管理员工作台删黄框提示“系统只提示版本与状态变化…”；“近30天 N 项”“N份文件·N个片段”挪到标题右侧 8px；政策更新改两列、查看新版本紧跟正文；政策速览改两列展示 10 条并按 420px 上限取消 268px 裁切，1440×900 一屏无横向溢出。全站侧栏 nav 字号 13.5→15px、图标 16→18px，品牌 Logo 30→36px、字标 14.5→16px、副标 11→12px。详见 [R30 报告](docs/80-国赛优化/R30-复核定位与工作台排版优化报告.md)。
- **R30 验证**：后端 pytest 全量 **513/513**（未改后端）；前端 typecheck/build 通过，最终产物 `index-CS6pYvjm.css` / `index-Dl1tygg-.js`；新增 `r30_ui_check` **18/18**；`r29_ui_check`、`login_flow_check`、`browser_check`、`ask_flow_check` 32/32、`match_form_check` 27/27、`r24/r25/r26/r27/r28_ui_check` 全部回归通过（最终构建复跑 R25/R30；测试没有放宽 R25 原断言）。
- **R30 GitHub 同步**：R30 功能/文档提交 `808ba85c060233496a591aa817ea553bb518b092` 已推送 `origin/main`（GitHub Git Data API 上传 10 个 blob，按父树 `f03178d…` 重建同一 tree `86596bc3ee7a1c65976b10fee15d18abfee98e33`，创建同 SHA commit，PATCH main ref 200；API 核对远端 main 等于该提交）。随后补记本回执的文档提交继续推送。
- **R31 增量**：个人资料页新增 **学生资料** 独立卡（学籍基本资料标签），11 个在线表单字段：姓名、学号、性别、年级、入学年份、学院、专业、班级、籍贯、身份（群众/共青团员/中共党员）、出生日期；下方“我的学生画像”标明“资格匹配用”。新增 `student_records` 表、`/api/v1/student-record` GET/PUT（仅学生本人；管理员 403；空保存 1001；身份/性别枚举、年份、生日、未知字段校验；审计 action `student_record.update` 只记字段名）。`bootstrap.ensure_student_record()` 为演示学生补一份明确虚构的示例学生资料（已有不覆盖）；实际运行库 19 表/36 FK、学生资料 1 行、画像 0 行。保存学生资料不改画像/账号显示名/匹配输入；保存画像也不改学生资料。详见 [R31 报告](docs/80-国赛优化/R31-学生资料与资格匹配画像分离报告.md)。
- **R31 验证**：后端 pytest 全量 **516/516**（新增 `test_student_record.py` 3 条）；前端 typecheck/build **通过**（`index-DI1_9q0b.css` / `index-ClCcAO_i.js`）；新增 `r31_ui_check` **19/19**；R30/R29/R28/R27/R26/R25/R24、login_flow、browser、ask 32/32、match 27/27 在最终构建的独立新库副本上全部回归通过；路由 **71** 条。实测 1440 三列、390 单列无横向溢出；管理员看不到学生资料卡，直接调用接口 403。
- **R31 GitHub 同步**：R31 功能/文档提交 `4672996941b833c287d9fd7fbb675f26e74eea33` 已推送 `origin/main`（GitHub Git Data API 上传 14 个 blob，按父树 `7064fcd…` 重建同一 tree `ce1dc079b21aefcfa412ef1917a59f3f047edfbe`，创建同 SHA commit，PATCH main ref 200；API 核对远端 main 等于该提交）。随后补记本回执的文档提交继续推送。
- **R32 增量**：前端 4 文件。`AccountView` 把账号信息/修改密码包进等宽等高两列网格并将页面最大宽从1040放宽到1480，1680 时每张705px、右侧边距34px，≤1100px/390回落单列；`RecommendPanel` 删除“未推荐 N 条·覆盖范围/没有推荐给你的政策/需求点名的政策落在哪”整块 `<details>`、整句免责声明，并过滤 `excluded` 提示（后端 API 与判定不改，仅呈现层净化）；`GuideView` 新增 `appliedKeyword`（结果到达才切换筛选态/标题）、保留旧列表、`itemRequestSeq` 丢过期响应、空载仅 `loading && !items.length` 显示，防抖/清空/分类/卸载正确清 timer；搜索清空按钮88×42/14px；首页区块17、事项16.5、分类16、常用14.5px，详情分区h3统一17.5、主标题22px。实测延迟900ms首字无 loading/空列表/失焦。
- **R32 验证**：后端 pytest **516/516**（无后端改动）；前端 build 通过（`index-CcO34Uju.css` / `index-BSYglxRH.js`，115 modules）；新增 `r32_ui_check` **16/16**；旧 login/browser/ask 32/32/match 27/27 与 R24–R31 全回归通过；真实库/data 不写测试数据（19表/36FK、20 docs/141片段、学生资料1/画像0）。详见 [R32 报告](docs/80-国赛优化/R32-四图细节优化报告.md)。
- **R32 GitHub 同步**：R32 功能/文档提交 `a083e38a174baeaa573dab69f444d80385ff09c2` 已推送 `origin/main`（GitHub Git Data API 上传 10 个 blob，按父树 `1d3d441…` 重建同一 tree `2c62da1cd7f982d29e9de096b7f01c1f45d35bd2`，创建同 SHA commit，PATCH main ref 200；API 核对远端 main 等于该提交）。随后补记本回执的文档提交继续推送。
- **R33 增量**：个人页字段名“身份（政治面貌）”改“政治面貌”，删除学生资料/学生画像两段说明文案；账号信息卡恢复按内容高度（1722 实测账号信息147.55px / 修改密码238.3px，两卡726px等宽、底留白27px，仍两列铺满右侧空间）。**全站字号**：全局 h1 26→28、h2 20→24、h3 14.5→18、h4新增16、`.page-head h2`17→21、顶栏页名13→14.5、侧栏分组11.5→12.5；再放大学生端工作台、指南首页/详情、问答、匹配、收藏、计划、日历、政策库、个人页、规则，以及管理员端数据中心、用户与内容管理、规则管理的全部页面/卡片/分组/条目标题（详见 R33 报告表），旧 R32 指南标题再次升一档（区块19/分类18/事项18.5/详情h3 19）。仅前端17文件，后端/API/DB/算法不动。
- **R33 验证**：后端 pytest **516/516**（无后端改动）；前端 build 通过（`index-BI8Elngh.css` / `index-C2EVfgCu.js`，115 modules）；新增 `r33_ui_check` **23/23**（枚举学生10功能页+管理员3模块全部可见H2≥21/H3≥18/H4≥15、无横向溢出；并验证黄/蓝/红框与专有标题）；打包后 exe 沙箱内再跑 R33 **23/23**；旧 login/browser/ask 32/32/match 27/27 与 R24–R32 全回归通过。真实库/data 不写测试数据（19表/36FK、20 docs/141片段、学生资料1/画像0）。详见 [R33 报告](docs/80-国赛优化/R33-个人资料文案与全站小标题字号统一优化报告.md)。
- **R33 GitHub 同步**：R33 功能/文档提交 `9c739886fe2e9302373caa342766ebc96197787d` 已推送 `origin/main`（GitHub Git Data API 上传 26 个 blob，按父树 `123a097…` 重建同一 tree `e55939fcd7f130397d278aa7b1fdd66fe5885fce`，创建同 SHA commit，PATCH main ref 200；API 核对远端 main 等于该提交）。随后补记本回执的文档提交继续推送。
- **R34 增量**：删除八页顶部红框副标题（学生：工作台/指南/匹配/计划/日历/知识库/收藏/个人；账号页共用模板，管理员也同步去掉；管理员工作台旧服务提示随组件移除）。收藏页搜索输入框 flex 自适应、按钮 `flex:0 0 auto;white-space:nowrap;min-width:76px;40px高;14px`，不再把“搜索”挤成竖排。匹配页“申请奖项”首项改**不区分奖项**（去掉括号）；改为汇总全部可匹配政策的 `target_group` 并用政策标题 `optgroup` 分组（原仅当前文件）；选中其他文件的奖项会自动切换政策并保留选中（含 `<optgroup>` 与 `selectAward`）。新增5项评优：**校园十佳学生、优秀共青团员、优秀学生干部、三好学生、优秀毕业生**；各有独立 `demo/20..24-*（2026年版）.md`、5片段/篇、59条已复核规则（10/12/12/11/12条；其中5/5/5/4/5条资格条件）、指南 `honors` 新增5项并均可匹配、`knowledge/curated` 5份与manifest更新；`app/guides.py` 目录34→39，评奖评优3→8，可匹配政策5→10。五项均进入检索、真实智能问答引用新政策、可完成匹配。文档数25、活动片段166（DB chunks rows169含旧软删3）、已复核规则93。新增 `tests/test_r34_awards.py` 2条与 `tools/r34_ui_check.py` **53/53**。
- **R34 验证**：后端 pytest **518/518**（+2条）；前端 typecheck/build通过（`index-CHhxjPm5.css` / `index-D31XjO2C.js`）；R34 53/53；旧 login/browser/ask32/match27 与 R24–R33 全回归通过（R29 文档计数20→25、R32“奖”9→14项/清空=39动态；R30管理员工作台因新增政策条目由严格≤900px放宽为≤1040px实测1000px，无横向溢出，继续保留不裁切速览的检查）。详见 [R34 报告](docs/80-国赛优化/R34-评优项目扩充与四图细节优化报告.md)。
- **R34 GitHub 同步**：R34 功能/文档提交 `1dca7dc1b0ec1a07bc69c4d6003307a276f34506` 已推送 `origin/main`（GitHub Git Data API 上传 34 个 blob，按父树 `87265f0…` 重建同一 tree `1cf7ff2e44e7c6462c3d0d61459865eff6a6d92b`，创建同 SHA commit，PATCH main ref 200；API 核对远端 main 等于该提交）。随后补记本回执的文档提交继续推送。
- **R35 增量**：① **下拉统一**：`MatchView` 的年级从 `input+datalist`（深色建议浮层）改为与学籍状态相同的标准 `.select`，选项随学生类型上限动态（专科1–3/本科1–4/其余1–8，含“未填写”），切换类型仍自动夹回越界年级；`RulesView` 预期值移除 datalist（保留自由输入），全站已无 `datalist/input[list]`。② **模板声明清理**：全部25份政策（demo原件PDF/DOCX/MD、uploads存储副本、document_chunks、scope_note、knowledge/curated、manifest）及历史回答/引用摘录清除“示例大学、演示语料、AI 撰写、虚构政策、非正式政策、不是任何真实院校、不作为实际/办事依据、课程项目”等模板文字，不含条款/数值改动；新文档标题前缀去掉，scope_note全空；7份markdown清理后只剩标题的孤立chunk并入第一章，活动片段166→**159**（/health 169→162，行数162含3历史软删），规则142/approved93不变，所有142条原文引文仍在对应chunk可验。`qa.py` 不再注入示例/AI资料性质声明与unknown“未标注正式日期/不能作为依据”套话，真实问答按证据正文作答；已有截图中的历史回答也清理（“是本校的一项荣誉称号”）。③ **申请奖项**：R34的optgroup政策标题全部移除，仅平铺 **8个可匹配奖项**（不区分奖项+校园十佳/优秀共青团员/优秀学生干部/三好学生/优秀毕业生/国家励志奖学金/校级助学金/优秀学生标兵申请人）；不混入“家庭经济困难的全日制本专科学生/未办理生源地贷款…/申请推免…”等非奖项对象；跨文件选奖项仍自动切政策。④ **工作台**：删除“年份待确认 N 条”+“政策原文只给了月日、没给年份。系统不替你补，补完才会进入日历。”整段文字（保留待补日期芯片），四个快捷跳转框标题字号13.5→16px。⑤ 新增 `tools/r35_clean_policy_text.py`、`tests/test_r35_clean_policy_text.py`、`tools/r35_ui_check.py`；同步修订旧prompt断言/年级表单断言/R34奖项断言。
- **R35 验证**：后端全量 pytest **521/521**（EXIT0；R34 518 + `test_r35_clean_policy_text.py` 3条）；前端 build通过（`index-DVHIArra.css` / `index-Dwoo6Xz-.js`，115 modules）；`r35_ui_check` **30/30**；R34 `r34_ui_check` **53/53**；旧 login/browser/ask32/match29 与 R24–R33 全回归通过；新库 `--bootstrap` 实测25docs/159chunks与迁移后一致。exe已重建（见下）并在沙箱复跑 R35 30/30。详见 [R35 报告](docs/80-国赛优化/R35-下拉统一与政策问答文本清理报告.md)。
- **R35 GitHub 同步**：R35 功能/文档提交 `7abd7f6091416c116d7f9e07aefa456980b293c0` 已推送 `origin/main`（父提交 `c1b42a1`）。经 GitHub Git Data API 上传 72 个文件 blob、重建同一 tree `508b982722ab97765ce1930d3aa5e62ff6cda76e` / commit `7abd7f60…`、`PATCH /git/refs/heads/main` 200；GitHub API 再次核对 remote main 等于该提交。该提交包含25份清理后原件与curated/manifest、app/qa/prompt与下拉/工作台改动、工具/测试、R35报告、README、技术PDF。随后补记本回执的文档提交继续推送。
- **R36 增量**：仅 `frontend/src/views/AskView.vue`：`.composer` 底部内边距 `10px→32px`（+22px），footer仍贴视口底，输入框/提示行整体上移22px；1680×1000 box bottom944、提示行距底32px；不改输入框高度/发送/Enter/建议条/问答逻辑，无后端改动。
- **R36 验证**：新增 `r36_ui_check` **9/9**（1680×1000 / 1440×900 / 390×844 三档均一屏、无横向溢出、提示行距底32px、聚焦建议条不压回，exe沙箱同测9/9）；`ask_flow_check` **32/32**通过；后端/API未改，R35全量pytest **521/521**沿用。前端构建通过（`index-oRvRySAX.css` / `index-GCg3cuKw.js`，115 modules）；exe重建、`verify_exe`三场景、manifest88项一致；技术PDF 8页（822,395B）。详见 [R36 报告](docs/80-国赛优化/R36-智能问答提问框上移优化报告.md)。
- **R36 GitHub 同步**：R36 功能/文档提交 `5309e03f5fec6eebb3f6d8309a1cfd3f1d751f99` 已推送 `origin/main`（父提交 `fd86a65`）。经 GitHub Git Data API 上传 6 个文件 blob、同一 tree `9f506b4760c7c845e9b13393128ad0fcea87cede` / commit `5309e03…`、`PATCH /git/refs/heads/main` 200；API 核对 remote main 等于该提交。该提交含 AskView 一处 CSS、r36_ui_check、R36报告、README、技术PDF、R35报告R36后注；随后回执文档提交继续推送。
- **R37 增量**：按需求先改 PRD/系统设计/数据模型/接口契约再改代码。`PlansView` 重写：删旧计划列表/筛选/归档/进度/底部补充待办，保留单栏任务工作区，右上新增“新建日程”弹窗（项目名称、起始时间必填/截止可选、重要级P0–P3、项目描述）；后端 `tasks.plan_id`放开可空并新增 `start_at`（`ensure_columns` 幂等迁移，旧36行/19表保留），新增 `POST /tasks/{id}/start`、`DELETE /tasks/{id}`、`GET /calendar/events`，`serialize_task`加 `view_status/hours_to_due/due_soon/can_start/can_extend`；按北京时间派生待办/进行中/已逾期/已完成，手动开始可提前；进行中≤24h显示“还差N小时截止”+延期，逾期也有延期，延到未来即回进行中；四区全部有删除并物理删；新任务在日历开始/截止日各出现（同日一次、北京时间），日历新建日程在计划页可见并可删。
- **R37 验证**：后端全量 pytest **527/527**（+`test_r37_schedule.py` 6条）；前端构建 `index-BJJKh8p2.css` / `index-DTmiXegW.js`；`r37_ui_check` **45/45**（EXE沙箱同测45/45）；旧 login/browser/ask32/match29 与 R24–R36 回归通过（r27/r33仅按新页面更新选择器）；`verify_exe`、`exe_ui_check`、manifest88项全过；技术PDF 8页841,076B；实际库36旧任务完整保留（start_at均空、plan_id已可空），19表不变。详见 [R37 报告](docs/80-国赛优化/R37-计划与任务模块重构优化报告.md)。
- **R37 GitHub 同步**：R37 功能/文档提交 `722504aec2a740edc695800d65860371df873bfe` 已推送 `origin/main`（父提交 `9d5d250`）。经 GitHub Git Data API 上传 21 个文件 blob、同一 tree `58118250b6051fec585855fcfaa4cce2224f76f2` / commit `722504ae…`、`PATCH /git/refs/heads/main` 200；API 核对 remote main 等于该提交。该提交含PRD/设计/数据模型/接口文档、PlansView重写、Task时间字段与迁移、日历同步、测试与报告、README与技术PDF；随后补记本回执的文档提交继续推送。
- **R38 增量**：按四张截图逐项修订——`PlansView` 删延期弹窗说明、放大新建与任务右侧按钮（新建132×46/15.5px，任务按钮≥86×44/15px，390可换行）、新建起止均可空（默认双空），新增“设置时间”双输入模态（空起始拦截、due≤start拒绝、`PATCH start_at/due_at`）与 `can_set_time` 派生；`CalendarView` 删顶部提示且后端notice返回空串；一次性脚本 `tools/r38_backfill_task_times.py` 对来自用户运行的live DB备份（保留36条/用户改过标题及已完成记录/既有时间）补齐35条缺失时间，补齐后36条start/due全非空、raw状态未改；无新表，API仍74条。
- **R38 验证**：后端全量 pytest **529/529**；`r38_ui_check` **29/29**（打包exe沙箱同测29/29）、更新后的 `r37_ui_check` **45/45**（本地及exe沙箱均45/45）；旧回归 login/browser/ask32/match29 与 R24–R36通过（r28按R38无时间旧任务消失自建临时无时间任务验证补日期编辑器；r32旧前置被用户最新匹配空画像session改变，在R37前基线副本上复跑通过）；`verify_exe`、`exe_ui_check`、manifest88项全过；前端构建 `index-CTwiHqvQ.css` / `index-D4RC-wPi.js`（115 modules）；技术PDF 8页851,009B。实际库/dist库均36 tasks、start/due缺失0，raw todo18/doing1/done16/cancelled1，用户已设置的时间与改过的标题保留，19表、API74条不变。详见 [R38 报告](docs/80-国赛优化/R38-计划与任务反馈修订报告.md)。
- **R38 GitHub 同步**：R38 功能/文档提交 `f8d6b0c798bcf5c4f0b5c35b540301f82dee9fc6` 已推送 `origin/main`（父提交 `8af3be3`）。经 GitHub Git Data API 上传 20 个文件 blob、同一 tree `4aa4f112dbb642882e8cd4fc67deab251fcdc143` / commit `f8d6b0c7…`、`PATCH /git/refs/heads/main` 200；API 核对 remote main 等于该提交。该提交含四图修订的代码/迁移脚本/测试/README/PRD/系统设计/数据模型/接口清单/技术PDF/R38报告；随后补记本回执的文档提交继续推送。
- **R39 文档审校**：国赛评审要求逐项对照，重写技术文档（12页）与作品介绍（5页），刷新评分证据索引/Git日志/提交清单，补齐亮点与边界；清理`.build`等构建/测试缓存（详见R39报告）。
- **R40 回答渐进显示**：仅`frontend/src/views/AskView.vue`：成功答案到达后当前轮正文按句/行依次淡入去模糊（每段0.42s，延迟自适应、总进入窗口≤1.2s），外壳与尾部引用/反馈随后轻入；内容即时占位不丢字不抖版、历史不重播、`prefers-reduced-motion`即时可见；后端仍整包返回并非token流式。新增`tools/r40_ui_check.py`；技术/作品文档同步到R40，PDF仍12/5页。
- **R40 验证**：真实模型浏览器验收 **14/14**（本地与打包exe沙箱均14/14）；R40下ask_flow32/32、followup_click22/22（隔离副本复跑）、r27/r28/r29/r34/r36通过；前端typecheck/Vite build通过（`index-BboxiYov.css`/`index-DHDPO3mt.js`）；exe重建 `109,471,822B`、SHA-256 `0AE82D8A34C8CB10DEBAB697FE04BB1B95B5CAF7D1919CCD68EDC7DA024A722F`，`verify_exe`三场景、`exe_ui_check`七页、manifest88项通过；后端未改，R38 pytest529/529基线不变。详见 [R40 报告](docs/80-国赛优化/R40-回答渐进显示体验优化报告.md)。
- **R40 GitHub 同步**：R40功能/文档提交 `e93292bc75dc8eacc7a983b7bc8ebdeab1898378`（AskView渐进回答、R40验收脚本、初版R40报告/文档）与文档同步提交 `26577844138c24f20181a6ef27daeb67a9d49603`（技术/作品PDF、436行Git日志、文档口径）已通过GitHub Git Data API重建同一tree/commit并推送（远端正向成功，API核对remote main=2657784；随后回执提交继续推送；最终以GitHub实时HEAD为准）。
- **R41 智能问答字号放大**：仅改`frontend/src/views/AskView.vue` scoped样式：问答页36处font-size整体约+10–14%，`.chat`继承基准15px；标题21→24、主解答14.5→16.5、用户气泡14→16、小节16.5→18.5、输入14→16、发送13.5→15、引用头/正文13→14.5、历史标题15.5→17.5、辅助最小11–12→≥12.5；共享收藏按钮用`:deep`仅在问答页由12→14px，其他页面不动。R40渐进动画/后端/内容不变。
- **R41 验证**：真实模型浏览器`r41_ui_check` **11/11**（本地与打包exe均11/11，三档1680/1440/390无溢出仍一屏）；`r40_ui_check`仍14/14；`r36_ui_check`通过（仅因字体导致输入框高+约3px，将历史top下界由890调至884，实测889/bottom942，底部留白32/贴底不变）；ask_flow32/32、r27/r28/r29/r34通过；followup_click 21/22两次唯一失败是模型对该边界题返回拒答（DB确认快速连点仍只产生1条用户消息，非重复提交），非R41回归。Vite最终产物`index-wrd9H0_C.css`/`index-D3-mq7a2.js`；exe **109,472,885B** / SHA-256 `8EA070C86A17745AB410758DACEE8126F6E129DBF0BFE5AD24050D15F3A41471`，verify三场景/七页/manifest88过；保留用户运行库新消息至230条。
- **R41 GitHub 同步**：R41功能/初版文档提交 `041f1dc2ae1989fff340884bdcb81d485caab20a`（AskView字号/R36阈值/R41验收脚本与报告，父`58f5464`，tree `a5178fa5aceb71a31a3a6f58ef85df7f662e97aa`）与文档同步提交 `258b9cc240559f35b663a120920c902b42f83464`（Git日志/技术PDF/精确统计，父`041f1dc`，3文件，tree `d0105762519dfdcd6ac7d84f6f963c18968dbf32`）均已通过GitHub Git Data API重建同一tree/commit并推送；API核对remote main=258b9cc。随后本回执提交继续推送，最终以GitHub实时HEAD为准。
- **R42 校园事务指南右上入口放大**：仅 `frontend/src/views/GuideView.vue` scoped样式：红框内“39 项已收录 · 覆盖 8 类”统计胶囊与“政策知识库”链接统一放大为 **42px高**，字号分别14/15px、左右内边距18px、字重500、间距12px；仅作用于指南页header，其他页面/全局`.tag`/`.btn-sm`/指南正文与搜索均不动。
- **R42 验证**：`r42_ui_check`真实浏览器 **10/10**（本地与exe沙箱均10/10）：两入口实测42px、1680同行右对齐、1440/390无溢出，点击“政策知识库”到`/library`正常；r34/r35通过；r33旧AskView断言同步到R41实测字号后复跑通过；r32仍为其旧数据前置(用户匹配画像)依赖，与R42无关。前端typecheck/build过，最终产物`index-Dgck3mG4.css`/`index-BS0gXR37.js`；exe **109,472,831B**/SHA-256 `F200DB81F8B9C0515CBB8139AED380DEB727248D208CB65E12006CD30507FF9B`，verify三场景/七页/manifest88通过。保留用户当前live数据：messages230、conversations50、tasks24（其中已逾期/已完成等为当前用户状态；未回滚为旧36），docs30全表25活动/162 chunks。
- **R42 GitHub 同步**：R42功能提交 `b9681310d1d37ed3674020c6c2fd8540db72777d`（GuideView header CSS/R42验收脚本/R33预期同步，父`584de977`，tree `74b3883afa190dd139aff57b6da6ae817b43629b`）与正式文档提交 `625e7757ab7a52a90f2746092d4b11dba9a6aefe`（R42报告/技术/作品PDF/Git日志/证据索引/README，父`b968131`，10文件，tree `af6409832f33726e57520fc94c6681fc5600b986`）均已通过GitHub Git Data API重建同一tree/commit并推送；API核对remote main=625e775。随后本回执提交继续推送，最终以GitHub实时HEAD为准。
- **R43 学生画像与年级联动**：学生类型→年级范围显式7类映射（本科/博士/交换/旁听1–4，专科/硕士/非全日制1–3；未选类型不显示数字年级，切类型自动夹取）；新增政治面貌（中共党员/中共预备党员/共青团员/群众）、是否有挂科（无/有，有才显示1–50门数，无自动0并隐藏）、后端同口径Pydantic跨字段校验。画像字段9→12，规则标签/抽取提示/管理员规则选项、推荐缺失项/分析完整度同步；无新表/无DDL，不改既有规则。
- **R43 验证**：pytest **541/541**；R43真实浏览器 **18/18**（本地与exe沙箱均18/18），覆盖7类型年级映射、本科4→硕士3夹取、政治面貌/挂科条件验证、保存后清session回读、三档无溢出；match_form29/29、r28通过、r35隔离复跑通过（首跑单条为模型措辞波动）；r27旧“待办”分组断言受实际任务/时间状态影响，与R43无关。前端产物`index-nKt9BTVE.css`/`index-CTJzr6WG.js`；exe **109,474,698B** / SHA-256 `085E5EC8DF94F30AB2FC15F457DC1C70006CBA171D5F9AD7D9CC9A1ABED70AE6`；verify三场景/七页/manifest88通过。保留用户最新live数据：messages232、conversations51、tasks24、student_profiles0（测试只在隔离副本写入）。
- **R43 GitHub 同步**：R43功能提交 `d5bd83337fcc969972297a25cf573e6649978ecc`（画像前后端/规则标签/测试，父`12f35960`，18文件，tree `87b28e1558b782bf6391963d34e8be08f1cfb91a`）与正式文档提交 `c115b1e4b423286586e2c4c383adebf8a2e00767`（README/PRD/设计/技术13页/作品5页/证据/清单/Git日志/R43报告，父`d5bd833`，13文件，tree `7e05b20e1d12da1ce1f14b5796d507d3e85e4e78`）均已通过GitHub Git Data API重建同一tree/commit并推送；API核对remote main=c115b1e。随后本回执提交继续推送，最终以GitHub实时HEAD为准。
- 管理员政策内容核对的 `pending/reviewed/needs_changes` 只记录演示语料的核对，不等于官方效力。
- 新页面：`/account`（学生可存画像；管理员只有显示名/密码）、`/admin/manage`（用户管理、政策内容核对、学生画像）。管理员写操作全部 `admin_required` 并写审计日志；不提供直接删除用户，避免破坏历史会话/任务。
- 本地可执行交付包已按 R38 最终源码重建（`dist/` 被 gitignore，不随仓库克隆；用 `tools/build_exe.py` 可再生成）：`dist/知校校园政策助手.exe` 104.4 MB（**109,471,634B**）、SHA-256 `A9BA5E514029E1573329276C942F0E3AAC44D459C04C63C351BF44E58672DDF5`。R38 重打包后 `verify_exe.py` 三场景EXIT0、`exe_ui_check.py` 七页通过、`dist_manifest.py --verify` **88 项逐项一致**；独立exe沙箱带本地 `.env`（不进dist）复跑 `r38_ui_check` **29/29**、`r37_ui_check` **45/45**。旧 R37 交付包备份本地 `.build/dist-r37-final-20261223`。实际库与dist库 tasks=36、start/due缺失0。
- 真实问答、完整测试与已知限制见 [R24-C 智能问答专项优化与验证报告](docs/80-国赛优化/R24-C-智能问答专项优化与验证报告.md)、[R24-F 全系统功能回归测试报告](docs/80-国赛优化/R24-F-全系统功能回归测试报告.md) 与 `docs/80-国赛优化/` 其他材料。

### 当前已知限制（必须向评委保留）

1. 演示政策为 AI 撰写的虚构语料；**两版奖学金及所有其他政策的发布/生效/替代关系均未核实**。回答不得作为正式政策依据。
2. 仅 BM25 字面检索，无向量、无 OCR、无真实教务系统联通；用户画像需手动填写，不是学校审核结论。
3. 法规/政策文本自身有算错、重号、内部冲突之处，系统不能自行裁决；`policy_issues.json` 保留待核实。对含歧义的原文，应以文件解释/制文部门书面答复为准。
4. 管理员演示口令公开、JWT 无可撤销黑名单、单机无 HTTPS、限流/锁为进程内；只适合作品演示，不直接上生产。
5. **后端仍是生成完成后一次性返回，未实现 token 级流式**；R40 在成功回答到达后按句/行依次淡入去模糊（约0.42s/段，总进入窗口≤1.2s，尊重 `prefers-reduced-motion`），这是前端渐进显示动画，不冒充模型流式输出。未配置模型仍走原文降级，不要称为 AI 生成。
6. 演示视频不在本次文档审查范围，本文不作视频合规声明；官方最新通知与提交入口以组委会为准，不能从 README 宣称全部官方合规已完成。
7. 政策规则覆盖仍在待补：R34 后可匹配范围覆盖 **10 份演示政策**且规则仍不完整，不能把“符合已复核条件”当“符合全部资格”。R29 的“最终版本”是管理员的使用约定，不表示官方认定其现行有效。
8. “学生资料”为手动填写/演示种子（含一份虚构示例），不是学校教务系统同步，也不参与资格匹配；它和 9 字段“学生画像”是两套独立数据。不采集身份证号、手机号等敏感信息。

## 9. 目录地图

```text
app/                  Flask 后端（模型、蓝图、服务）
shared/               错误码/枚举
frontend/             Vue 3 前端源码与依赖锁
demo/                 25 份 AI 演示政策原件 + fixtures 异常测试样本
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

- **为什么问“现行/最新政策”不直接选一版？** 演示语料没有官方生效/替代依据。未选最终版本时系统说明不确定并并列版本；管理员可在 `/library` 点“将该份文件作为该文件的最终版本”，此后资格匹配、智能问答、指南都只采用该版本（备份/原文仍保留，可改选）。这个选择只是系统使用约定，不改变“效力未标注”的事实。
- **为什么不说某校真实政策？** 所有资料均为“示例大学”虚构语料，AI 不能编造真实政策。
- **匹配结果为什么不能当成完整资格结论？** 资格规则只复核了一部分原文条件；R28 按截图删除了顶部“仅核对部分条件”提示卡，但接口的 `coverage.complete` 仍会如实为 false，人工仍需逐条核对未覆盖条件，不能把“符合已复核条件”当作“符合全部资格”。
- **没有模型 Key 怎么看效果？** 仍可检索、查看原文候选、做资格匹配/计划/日历/管理；不会生成 AI 归纳答案。配置一个 OpenAI 兼容 Key 后 `/health` 的 `llm_mode` 变 `llm`。
- **测试失败提示找不到 git？** 安装 Git 或把便携 Git 的 cmd 目录加入 PATH 后重试；不要跳过/删除 `.env` 安全测试。
- **改了 `demo/` 文件为什么问答没变？** 知识库来自 `data/app.db`，不会自动热更新。需通过管理员上传/重解析或运行受控重建脚本；重新解析失败会从检索索引隐藏旧片段（R24 修复），但仍应检查规则依赖。R24 的政策修订规范稿见 `knowledge/`。

---

维护原则：**先有证据再回答；不确定就说不知道；界面精简不删政策依据；演示语料不冒充真实政策。**
