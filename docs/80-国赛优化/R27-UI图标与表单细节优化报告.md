# R27 UI 图标与表单细节优化报告

> **R44 归档定位（2026-12-24）**：本文件是相应轮次的详细证据/历史事实，保留当时的测试数、失败与修复，不代表当前总口径；最终系统验收、评分符合性与停止点以[R44最终系统验收与比赛符合性报告](R44-最终系统验收与比赛符合性报告.md)为准。

> **R28 后续（2026-12-21）**：用户继续提出画像保存/载入校验、全站去掉“效力未核实”、日历提示去重、问答欢迎Logo换新等业务细节；已按 R28 报告更新并重跑回归。最新状态见 [R28 报告](R28-画像校验与全站效力标签清理报告.md)。

> 日期：2026-12-20｜基线：`89a43b4`（R26 推送回执，409 次提交）  
> 触发：用户续发 8 张截图，要求继续做界面细节优化、重做功能/系统 Logo、更新文档与 GitHub。  
> 范围：`frontend/src`、`frontend/index.html`、`frontend/public/`、`tools/login_flow_check.py`、新增 `tools/r27_ui_check.py`、README 与国赛文档；**不改后端、数据库、政策、规则、问答模型或业务测试数据**。

## 1. 逐张截图 → 实际改动

| 截图 | 用户要求 | 已完成 |
| --- | --- | --- |
| 图1 工作台 | “8 项在办”移到“我的待办”旁边 | `.todo-heading` 把 `我的待办` 与 `N 项在办` 放在同一行（实测间距 8px、基线差 1px）；`去任务中心 →` 仍靠右。 |
| 图2 工作台 | 删“未来 7 天 0 项 · 逾期 1 项” | 删除 `.agenda-card .list-head` 的汇总 span；保留近期重要日程列表和“打开校园日历 →”。 |
| 图3 智能问答 | 删“检索与校验详情”和下面的“同一政策存在多个版本”；回答不要停在对话框最下方，要像图三从回答开头展示 | 删除成功解答下的 `details` 节点轨迹块（`检索与校验详情（可选）`）与版本冲突告警表（`同一政策存在多个版本`）；作答成功后改为把**本轮提问气泡**对齐到对话区顶部（`scrollToTurnStart`，不是 `scrollHeight`）；初次恢复历史仍保留回到底部。后端仍计算/返回 `workflow`、`conflicts` 与 `updated` 等数据，未删其事实，仅按用户要求不在这块 UI 铺开。 |
| 图4 资格匹配 | “政策文件”选项框太长，缩短一点 | `.row { max-width: 860px }`、首字段 `.grow { max-width: 620px }`，1440 实测文件下拉 **620px**（原约 1140px）；奖项下拉仍紧随其后，选项和数据不变。 |
| 图5 资格匹配 | 删全部红框文字；“可开始匹配”那个框整块删掉 | 删：①“建议选择你申请的奖项…”；②整个 `.rule-state` 准备度卡（截图里的实际标签为“可开始比对/填写画像后…”）；③“全部选填。未填写只会…”；④进度中“，还有 N 项未填”（只留“已填写 X / 9 项”）；⑤排名输入框旁/placeholder 的“越小越靠前”（只留 `0–100`）；⑥开始匹配按钮下方“该政策在知识库有 N 个版本，效力未核实…”整行（含查看版本列表链接，同时不再为该提示额外请求 `/documents/{id}/versions`）。 |
| 图6 计划与任务 | “全部计划”下拉移到“计划（9）”之后 | 从 `.page-head` 移到 `.plan-list-head`，紧邻 `计划（{{ planTotal }}）` 标题（12px间距，同一水平线）；“全部计划/草稿/已确认/已归档”选项、`statusFilter` 请求参数与筛选行为不变；页面右上不再有筛选。 |
| 图7 工作台 | 重做各功能 Logo + 整个系统 Logo | 新建统一线性 SVG 图标组件 `UiIcon.vue`，为 12 个模块画新图标（工作台/指南/问答/资格匹配/计划与任务/日历/知识库/收藏/个人资料/数据中心/用户与内容/规则管理）；用于侧栏、工作台快捷入口和收藏类型。重写 `LogoMark.vue` 为“开放书页 + 金色四芒星（启明星）”的新标识，顶栏、欢迎页、登录小窗自动同步；`index.html` 的旧 emoji favicon 换成新的 `/favicon.svg`（`frontend/public/favicon.svg`）。 |
| 图8 登录欢迎页 | 删“已收录 18 份示例政策”；蓝框话术改成类似“你的校园政策理解助手” | 删除正常态 `.scale` 收录计数；未连接时仍保留错误提示，加载中改为“正在连接服务…”。蓝框整句替换为 **你的校园政策理解助手**，字号17px；系统名、开启系统按钮、登录小窗逻辑不变。`login_flow_check.py` 的旧“知识库已收录”断言同步改为验证新话术与计数已移除。 |

### 智能问答“从顶部开始”的判据

`finally` 中原为 `scroller.scrollTo({top: scrollHeight})`，会让新答案的最后一行停在视口底部。现在在 `answer` 渲染后的 `nextTick` 调用 `scrollToTurnStart()`：

- 以当前提问气泡 `ref="questionBubble"` 为锚点，用 `getBoundingClientRect()` 换算相对滚动容器位置，滚动到 `anchorTop - 4`；
- `prefers-reduced-motion: reduce` 时使用 `behavior:'auto'`，否则平滑滚动；
- 首次/恢复历史仍走 `scrollToEnd()`，不影响历史回落。

真实 LLM 问答实测（问题：“申请国家励志奖学金需要满足哪些条件？”）：回答出现后 `chat-main` 的 `qTop=0px`，答案第一行在滚动容器顶部下 **113px**，`scrollTop=0 < maxScroll-20`；截图显示问题气泡、解答标题和答题开头，类似用户给的图三。页面中不再出现“检索与校验详情”或“同一政策存在多个版本”这两个模块，解答正文、引用片段、政策原文链接仍在。

## 2. 新品牌/图标设计说明

- 旧版是绿色方框里的“校门+册子”白图形；R27 `LogoMark.vue` 改为“**两片扬起的书页 + 金色四芒星**”：书页=政策原文，四芒星=读懂后的方向/答案；青绿渐变底板加右上柔光与细描边，小尺寸（30px）仍保留清楚的轮廓。
- 新 `UiIcon.vue` 是24×24线性图标，描边 `currentColor`、圆头、1.75px；原 Unicode 几何字符（▤ ◎ ▦ ▩ 等）字号/基线混乱，已从侧栏、工作台快捷入口和收藏类型中移除。管理员入口也用同一套（`chart` 柱状条、`users` 双人、`rules` 调节滑杆）。
- `favicon.svg` 是同一品牌标识的独立静态版本；构建时由 Vite 复制进 `frontend/dist`。
- 没改 `GuideIcon.vue`（8 大类指南分类本来就是定制的线性 SVG），没改页面大标题字体与主色 tokens。

## 3. 验证（2026-12-20，final build；全新 `data/app.db`副本 + 独立5004端口）

### 3.1 构建/类型

- `npm run build`（含 `vue-tsc --noEmit`）：EXIT=0，**115 modules**；最终产物 `frontend/dist/assets/index-DKdFusfv.css`（122.63kB）、`index-1CBi1V9U.js`（327.93kB）；`frontend/public/favicon.svg` 已进入 dist。

### 3.2 真实浏览器（同一份最终构建；全部 EXIT=0）

| 脚本 | 结果 |
| --- | --- |
| `tools/r27_ui_check.py`（新增） | **30/30通过**，0 failed；覆盖图1–8的文本/DOM/几何/滚动/新SVG图标/欢迎页；截图在 `.build/r27-qa/shots/` |
| `tools/login_flow_check.py` | 全通过（旧收录计数断言已按 R27 需求改写：新话术 + 无“已收录” + 健康态无多余规模行；开启/登录/换账号/深链仍通过） |
| `tools/browser_check.py` | 七页巡检全部通过、无 JS 异常、无建设进度文案 |
| `tools/ask_flow_check.py` | **32/32通过**（真实模型问答、追问、历史、引用、恢复、缓存、新对话） |
| `tools/match_form_check.py` | **27/27通过**（输入边界、三态、草稿→确认、日历联动） |
| `tools/r24_ui_check.py` | R24_UI_ALL_PASS |
| `tools/r25_ui_check.py` | R25_UI_ALL_PASS（真实账户/管理员表单、规则编辑、移动菜单、减少动效） |
| `tools/r26_ui_check.py` | R26_UI_ALL_PASS（R26 推荐精简/指南/资料库/角色边界） |

最终回归日志在 `.build/r27-qa/final-*.log`，R27截图在 `.build/r27-qa/shots/`（本地审计目录，不纳入 git）。

### 3.3 数据/后端

- 本轮未改 `app/`、`shared/`、`tests/`、`data/app.db`、demo政策、规则；仅用 sqlite 副本进行浏览器测试。最近一次后端全量仍是 R25 后的 **510 passed / 0 failed / 0 skipped / EXIT=0（1146.44s）**，本轮没有声称重跑。
- 兼容性保留：R25/R26 页面、问答与匹配业务接口、规则审核状态、三态判定和 AI 引用均未动；只删了用户点名的提示层/记录展示，数据接口照旧。

## 4. 可执行包与文档

- README 功能表、R27 报告、`tools/r27_ui_check.py` 命令列入测试入口；R26 报告仍可查（历史阶段）。`docs/60-交付` 下6个文件处于用户工作区里的未提交删除状态，非本轮改动，未恢复也未提交。
- 国赛技术文档从 R26 临时源稿继续迭代（R27版本行/质量口径/续作/UI/验证表均更新），再生成 `docs/70-提交版/技术文档（国赛最终版）.pdf`：**6页 ≤30，666.0KB（681,972B）**；**源稿只在临时目录，提交版仍只保留最终PDF+单主题文档**。作品介绍PDF未改。
- `dist/` 在R27最终构建后重建并重新生成清单（不再引用 R26 的旧SHA）。

## 5. R27 可执行包与 GitHub（最终回填）

- `tools/build_exe.py` 181s完成，R27最终前端打进包：`dist/知校校园政策助手.exe` **104.4MB（109,448,258B）**，SHA-256 `66EC0BC5C6CE2A258817D5DBFB9848721A2490ACAEBB564948DFFA9329BD7539`（旧R26最终dist备份至`.build/dist-r26-final-20261220`）。
- `tools/verify_exe.py` **EXIT=0，三场景全过**（裸exe/带库/起服务检索；交付目录前后逐项一致未被污染）；`tools/exe_ui_check.py --keep-shots .build/r27-qa/shots-exe` **EXIT=0，七页巡检通过**（含欢迎页新文案、全站七页无溢出）；重新生成`dist/SHA256SUMS.txt`后 `tools/dist_manifest.py --verify` **EXIT=0，81项一致**。
- 日志：`.build/r27-qa/build-exe.log`、`verify-exe.log`、`exe-ui.log`、`manifest-write.log`、`manifest-verify.log`。
- **GitHub 已更新**：使用 `.env` 既有 `GITHUB_TOKEN`（仅经进程环境传给 Git，未打印、未写入仓库）向 `origin/main` 成功推送 R27 功能/文档提交：`89a43b4..75f7b1e main -> main`（EXIT=0，6.8s）；GitHub API 核对远端 HEAD=`75f7b1ed240e9408dfc4086ee9287f6d0eb1cfc1`，标题 `feat(ui): apply R27 screenshot polish and redesign brand/icons`。该提交包含本报告、README、技术PDF、新Logo/图标组件、R27测试脚本、全部前端改动。随后补记本回执的文档提交继续推送。
