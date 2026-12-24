# Git 提交日志与演进台账（R44 最终交付版）

> 项目：知校 · 校园政策智能理解与事务规划系统  
> 对应材料：国赛作品提交「Git 提交日志」  
> 核验日期：2026-12-24｜覆盖历史：M0–M7 + R1–R44（截至 R44 最终文档提交 `2000c875279135df871ee344aafd7d9383409f5b`）  
> **本文由当前 Git 仓库实际输出重新生成，非手工编造。** R39的长篇旧日志只保留在Git历史（`515e49f`）中；当前有效性以本文件与实时 `git log` 为准。量测点：`2000c875279135df871ee344aafd7d9383409f5b`，本文记录时仓库累计 **448 次提交**。随后补记回执的文档提交会增加总数；是否完整以 `git log` 实查，不据此修改旧提交。

## 1. 赛事要求与本文件的对应

| 编号 | 国赛要求（用户提供截图口径） | 本项目的落实 |
| --- | --- | --- |
| R-1 | 托管到 GitHub/Gitee，设为 Public 或提供评审访问权限 | 公开 GitHub 仓库 `https://github.com/liqing-258/campus-policy-planner`；2026-12-24匿名API实测 `HTTP200 / private=false / default_branch=main` |
| R-2 | 必须保留完整、细粒度的 Git 提交历史 | 真实 **448 次提交**、47天跨度、无重写/无手工日期；逐行完整台账见 §4 |
| R-3 | 禁止一次性 `initial commit` 含全部功能 | 首次提交 `b629152`（2026-11-07）仅5个文件：`.gitignore`、`.env.example`、3份规划文档；**0行业务代码/0个app、frontend、tests文件** |
| R-4 | 每次提交对应一次 AI 交互或一个功能模块落地 | 按M0–M7/R1–R44里程碑小步提交；类型含docs/feat/fix/test等；R37计划任务、R39文档审校、R40渐进、R41/R42界面可读性、R43画像增强、R44最终验收与文档合并均可按报告查证 |

## 2. 当前仓库事实（用命令可复核）

| 指标 | 实测值 | 复核命令示例 |
| --- | --- | --- |
| 总提交数（量测点） | **448** | `git rev-list --count 2000c87527` |
| 作者 | `liqing-258（448/448）` | `git shortlog -sne 2000c87527` |
| 时间跨度 | 首次 2026-11-07，末次 2026-12-24；2026-11 393次、2026-12 55次 | `git log --reverse --format=%ad --date=short` |
| 合并提交 | 0 | `git rev-list --merges --count 2000c87527` |
| 已跟踪文件 | 370 | `git ls-files` |
| 首次提交范围 | 5个规划/模板文件、2014行新增；尚无业务源码 | `git show --stat b629152` |
| 提交类型（按首词） | docs 276、feat 94、fix 35、test 29、chore 13、tools 1 | `git log --format=%s 2000c87527` |
| 每次改动文件数 | 最小1、中位3、平均4.26、最大111；**409/448次≤6文件** | 逐提交`git show --name-only`统计 |
| 最大批次 | 第448次为纯文档终审（111文件，R44合并/重写/删除旧稿，业务代码0改动）；代码类最大为R35（72文件，2026-12-22） | `git show --stat 2000c87527`；`git show --stat 7abd7f6091` |

> 汇总统计由`git log --numstat`与逐提交`git show --name-only`实算。少量大批次源于政策数据规范化/审核文档批量清理、新轮版本记录或R44最终文档合并；有独立报告与验收；并非首次提交或把全项目一次塞入。R44最大批次是纯文档删改（新增/重写与删旧稿相抵），不改业务代码。项目没有重写历史、没有补造提交日期。

## 3. 演进分段与真实问题驱动

| 阶段 | 主要产出与真实判断 |
| --- | --- |
| M0/M1（2026-11-07起） | 先立需求/设计/数据/接口契约，再写代码；基线与合规清单先行 |
| M2–M4（11-07至11-09） | 应用骨架/登录 → 文档解析切分索引 → BM25/改写/引用白名单/拒答，M4问答可信 |
| M5–M7（11-09至11-12） | 规则抽取→三态匹配→计划→任务，前端串行、单文件exe、复现门禁 |
| R1–R23 | 真实使用反馈：追问、版本、降级、指南、推荐、日历、收藏、反馈、匹配政策收敛、UX、登录落地页 |
| R24 | 完整审查与质量验收：演示数据效力纠偏、可信问答、管理员管理、外链/UI、真实模型评测 |
| R25–R36 | 规则编辑/引用一致性、匹配扩充与最终版本、学生资料分离、评优扩充、字号统一、政策语料清理、问答输入框上移 |
| R37 | 计划任务重构：新建弹窗、北京时间派生四态、24h提醒、延期、开始/完成/删除、日历同步、旧计划栏移除；幂等表迁移 |
| R38 | 按四图修订：删两处提示、放大按钮、起止可空+设置时间、为36条实际任务补齐时间；保留用户编辑与已有时间 |
| R39 | 国赛评审要求对照审查：重写12页技术文档/5页作品介绍/评分证据索引，刷新Git日志与材料台账；清理构建测试中间产物（产品代码未改） |
| R40 | 回答渐进显示：仅AskView，当前轮成功解答按句/行淡入去模糊，内容即时占位/历史不重播/reduced-motion即显；真实模型本地与exe14/14，后端仍整包非token流式 |
| R41 | 智能问答字号整体放大：仅AskView scoped样式36处字号+10–14%+共享收藏问答页:deep14px，三档布局与真实模型11/11，R40动画/后端不变 |
| R42 | 指南入口放大：仅GuideView scoped header统计胶囊/知识库按钮放大42px高/14、15px字/18px内边距；真实浏览器本地与exe10/10，r34/r35通过，R33旧AskView预期同步通过；后端/其他页未改 |
| R43 | 学生画像增强：7类学生类型→年级上限+切类型夹取，新增政治面貌、是否有挂科与条件式挂科门数；后端Pydantic跨字段校验、规则标签/提示/管理员选项、推荐/分析完整性12项；pytest541全绿、R43浏览器18/18、R35/R28/match_form通过 |
| R44 | 最终验收与文档终审：不改产品代码/exe/数据；针对R43+最终状态重跑pytest541与R43/R42/R41/R40/R33/match_form等全部EXIT0；exe三场景/七页/manifest88；重写README与主要文档、仅同日合订80报告、删除旧附录/旧PDF、90留痕加历史定位；清理临时构建缓存与老备份 |

**真实性证据**：核心问题的失败→修复→再验证分别见R24-C（问答）、R24-B（政策效力）、R25（规则编辑/行内引用）、R29（最终版本）、R34/R35（扩充/清理）、R37/R38（计划任务）、R39（文档审计）、R40（回答显现体验）、R41（可读性）。`docs/90-AI协作留痕/`为36条早期Prompt链台账（33篇链文），如实标为整理式原文快照，不伪造截图或平台导出。

## 4. 全量逐次提交台账（448 行）

> 列：序号｜日期｜短哈希｜本提交改动文件数｜提交说明。完整哈希用`git rev-parse <短哈希>`或`git log --format=%H`获取；“改动文件数”由`git show --name-only`去重统计。  
> 本文件自身的最终回执提交发生于量测点之后，不在此表内，但仍真实存在于`git log`。

| # | 日期 | 提交 | 文件数 | 说明 |
| ---: | --- | --- | ---: | --- |
| 1 | 2026-11-07 | `b629152c83` | 5 | chore: init repo with planning docs, gitignore and env template |
| 2 | 2026-11-07 | `265f2ea161` | 1 | docs(compliance): add competition rules checklist, submission matrix and 11-day countdown |
| 3 | 2026-11-07 | `2c78afdba1` | 1 | docs(prd): define P0-P2 scope with verifiable acceptance criteria |
| 4 | 2026-11-07 | `7f32a05814` | 2 | docs(design): freeze stack as flask3+vue3 in spec v1.1 and add data model |
| 5 | 2026-11-07 | `e8676869fb` | 2 | docs(contract): add unified response spec, error codes and 30-endpoint inventory |
| 6 | 2026-11-07 | `c6341363e1` | 2 | docs(ai-log): add prompt trace template and first requirement/architecture record |
| 7 | 2026-11-07 | `c25d8b98a6` | 2 | docs(readme): upgrade readme to v1.1 and add implementation flow report |
| 8 | 2026-11-07 | `541cd56c8f` | 1 | docs(ai-log): backfill commit hashes for the three trace entries |
| 9 | 2026-11-07 | `4888fabaa4` | 3 | docs(ai-log): add prompt history index with evidence ledger and gap gates |
| 10 | 2026-11-07 | `04684f2cdd` | 1 | docs(ai-log): record two engineering failure chains with falsified hypotheses |
| 11 | 2026-11-07 | `eb5b2dab25` | 2 | docs(compliance): add git commit log with granularity proof and dialogue matrix |
| 12 | 2026-11-07 | `d04bff6a98` | 1 | docs(readme): link prompt index and commit log in documentation map |
| 13 | 2026-11-07 | `0ea814e3e0` | 1 | docs(prd): add US-09/US-10 to close P0 acceptance gaps |
| 14 | 2026-11-07 | `e159a16171` | 1 | docs(design): fix table count to 13 and add missing indexes |
| 15 | 2026-11-07 | `79646b362e` | 2 | docs(compliance): add submission checklist and risk register for M0 |
| 16 | 2026-11-07 | `c87ec42a77` | 1 | docs(prd): add user journey for M1 design freeze |
| 17 | 2026-11-07 | `4b06d325bd` | 1 | docs(design): bump spec to v1.2 with FR-F mapping and risk alignment |
| 18 | 2026-11-07 | `5d63e63778` | 2 | docs(compliance): add M0/M1 gate self-check report and refresh task status |
| 19 | 2026-11-07 | `5020b79fbf` | 3 | docs(ai-log): register chain G for M0/M1 closeout and gate check |
| 20 | 2026-11-07 | `10b1eb8668` | 1 | docs(readme): add four new M0/M1 deliverables to documentation index |
| 21 | 2026-11-07 | `7ad42b7057` | 2 | docs(ai-log): backfill chain G commits and refresh git log for M1 closeout |
| 22 | 2026-11-07 | `cd287f7785` | 1 | docs(prd): drop colon from journey title to avoid mermaid parse ambiguity |
| 23 | 2026-11-08 | `e088ca0ab8` | 4 | chore(deps): add pinned requirements and shared enum/code constants |
| 24 | 2026-11-08 | `560ab5022c` | 5 | feat(core): add config loader, error codes and unified response envelope |
| 25 | 2026-11-08 | `c6c3741721` | 1 | feat(db): add thirteen orm models with sqlite wal and foreign-key pragmas |
| 26 | 2026-11-08 | `b8db6e58a2` | 3 | feat(core): wire app factory with health and jwt auth blueprints |
| 27 | 2026-11-08 | `4ec86d8561` | 2 | feat(db): add create-tables and demo-seed scripts with pragma assertions |
| 28 | 2026-11-08 | `b212282e7b` | 6 | test: cover envelope, auth, health and secret scan for m2 gate |
| 29 | 2026-11-08 | `f2c4624e35` | 14 | feat(ui): add vue3 skeleton with login view, guard and degraded banner |
| 30 | 2026-11-08 | `e4cc60288c` | 8 | chore(scripts): add setup/start scripts, env selfcheck and route dump |
| 31 | 2026-11-08 | `9062ae3eda` | 2 | docs(runbook): add verified run instructions and refresh readme for m2 |
| 32 | 2026-11-08 | `7207aa3e33` | 1 | feat(core): add waitress entrypoint with host and port overrides |
| 33 | 2026-11-08 | `cc2b21cf42` | 2 | docs(ai-log): record chain h for m2 skeleton with seven real defects |
| 34 | 2026-11-08 | `378adaa354` | 1 | docs(compliance): append m2 commits and disclose two granularity deviations |
| 35 | 2026-11-08 | `b09bd4f723` | 3 | test(docs): add m3 acceptance cases for ingest, guard and bm25 index |
| 36 | 2026-11-08 | `064b60cedc` | 2 | feat(parse): extract text from pdf/docx/txt with magic check and scanned hint |
| 37 | 2026-11-08 | `668ee22fa3` | 2 | feat(index): add structure-aware chunking and bm25 with query coverage |
| 38 | 2026-11-08 | `d49dba3d62` | 6 | chore(demo): ship five fictional sample files with generator script |
| 39 | 2026-11-08 | `1ecd3c2017` | 4 | feat(api): expose document ingest routes and bump to 0.3.0 |
| 40 | 2026-11-08 | `cb0a67bb29` | 1 | fix(auth): read login rate limit from settings and expose reset helper |
| 41 | 2026-11-08 | `0f43297ae3` | 2 | chore(tools): add index rebuild probe and end-to-end gate runner |
| 42 | 2026-11-08 | `b4297abe41` | 1 | docs(readme): refresh status, quickstart and endpoints for m3 |
| 43 | 2026-11-08 | `bb29b89090` | 2 | docs(delivery): record m3 measured outputs and three contract deviations |
| 44 | 2026-11-08 | `050c5c0fb8` | 2 | docs(ai-log): record chain i for m3 with the bm25 score reversal |
| 45 | 2026-11-08 | `4b2e9d643f` | 2 | docs(design): bump spec to v1.3 with bm25 coverage threshold from m3 measurement |
| 46 | 2026-11-08 | `35419d2023` | 1 | docs(log): add m3 batch with red-green worktree evidence and backfill six missing commits |
| 47 | 2026-11-09 | `ab708e0fc9` | 2 | test(qa): add 24-case eval set and 22 tests for the three-gate answer path |
| 48 | 2026-11-09 | `8ce76a5f48` | 4 | feat(llm): add model adapter with retry, fence stripping and reasoning guards |
| 49 | 2026-11-09 | `3a6d37c19e` | 3 | feat(retrieval): number evidence 1..N and split hits into passed and rejected |
| 50 | 2026-11-09 | `63beab1b6e` | 2 | fix(index): add cjk bigram fallback and lazy-load the index after restart |
| 51 | 2026-11-09 | `53f065d162` | 3 | feat(qa): add the three-gate answer route with citation check and refusal payload |
| 52 | 2026-11-09 | `0aeef8ad13` | 3 | chore(eval): add eval runner with threshold sweep and keep the raw reports |
| 53 | 2026-11-09 | `f09ca7a98d` | 1 | docs(api): register four m4 routes and seven implementation deviations |
| 54 | 2026-11-09 | `27ec51d02b` | 1 | docs(readme): document the three gates, the m4 verification path and 14 limits |
| 55 | 2026-11-09 | `195daa2fe9` | 2 | docs(ai-log): record chain j for m4 including nine real defects and four rejected designs |
| 56 | 2026-11-09 | `866bd8253b` | 1 | docs(design): bump spec to v1.4 and correct v1.3's own conclusion about the gate |
| 57 | 2026-11-09 | `7ff237ad5e` | 1 | docs(delivery): refresh runbook to v1.3 with m4 outputs and a correction |
| 58 | 2026-11-09 | `1bd762452d` | 1 | chore(config): document llm budget, calibration and the retired score threshold |
| 59 | 2026-11-09 | `e4833f6125` | 1 | docs(compliance): log the 12 m4 commits with red-green proof and three admissions |
| 60 | 2026-11-09 | `1758818926` | 4 | test(rules): add 52 acceptance cases for extraction, three-state matching and plans |
| 61 | 2026-11-10 | `bd071756c6` | 6 | feat(domain): add rule/match/plan/task vocabulary, three-state codes and the note column |
| 62 | 2026-11-10 | `6450e0670c` | 1 | feat(rules): extract candidate rules behind four contract gates |
| 63 | 2026-11-10 | `384ccd7c19` | 1 | feat(matching): evaluate rules as met, not_met or unknown without calling the model |
| 64 | 2026-11-10 | `6924e5ee97` | 3 | feat(plans): draft, confirm and track tasks with trace back to the source rule |
| 65 | 2026-11-10 | `5846f8304d` | 2 | test(m5): assert the month-day note and the rule trace survive confirmation |
| 66 | 2026-11-10 | `1fde841ea9` | 5 | feat(web): wire the request envelope, the role guard and a seven-page shell |
| 67 | 2026-11-10 | `41210f9f2f` | 5 | feat(web): add library, ask, match, plans and rules pages on real endpoints |
| 68 | 2026-11-10 | `316edc97dd` | 2 | fix(web): replace the m2 placeholder dashboard with live counters |
| 69 | 2026-11-10 | `cda4fc99a2` | 2 | chore(tools): review demo rules with per-item reasons and ignore db backups |
| 70 | 2026-11-10 | `2c957091ec` | 1 | docs(ai-log): record chain k for m5 with thirteen real defects |
| 71 | 2026-11-10 | `35820e39a9` | 1 | docs(readme): bring the readme up to v0.5.0 and drop every m2-era claim |
| 72 | 2026-11-10 | `855eede650` | 1 | docs(api): register the thirteen m5 routes and eight deviations |
| 73 | 2026-11-10 | `bd02c75685` | 2 | docs(design): bump the spec to v1.5 and admit three columns never had values |
| 74 | 2026-11-10 | `4d5809ce83` | 1 | docs(delivery): refresh the runbook to v1.4 with m5 outputs and ten new fixes |
| 75 | 2026-11-10 | `f189f70fac` | 6 | chore(docs): normalize six files back to lf after my own writes turned them into crlf |
| 76 | 2026-11-10 | `1889d396b0` | 1 | docs(compliance): log the 16 m5 commits with red-green proof and five admissions |
| 77 | 2026-11-10 | `ecf6e87adf` | 1 | docs(compliance): state what the frontend build check actually covered |
| 78 | 2026-11-10 | `2ca57959a8` | 1 | chore: ignore the vite timestamp config files left behind by an out-dir build |
| 79 | 2026-11-11 | `27152bd8b8` | 4 | feat(workflows): record what actually ran, and say so when a node did not |
| 80 | 2026-11-11 | `17feb1c521` | 6 | feat(qa): trace the pipeline, keep the trace when the answer is refused |
| 81 | 2026-11-11 | `44e9c41f68` | 5 | feat(documents): let an admin fix version metadata without re-uploading |
| 82 | 2026-11-11 | `02cc8251f2` | 4 | test(m6): 42 cases for the trace, the injection gate and version detection |
| 83 | 2026-11-11 | `815c5cc745` | 3 | test(m6): feedback, task stats and multi-turn history |
| 84 | 2026-11-11 | `a761a5ce07` | 2 | test(documents,matching): metadata patch and award filtering |
| 85 | 2026-11-11 | `1d8a814223` | 2 | feat(ui/types): model workflows, injection, conflicts and stats in the client |
| 86 | 2026-11-11 | `854dcc3e9b` | 1 | feat(ui/ask): show the six-node trace, the version conflict and the injection panel |
| 87 | 2026-11-11 | `7bb7627d18` | 3 | feat(ui): task distribution, version metadata editing and the award selector |
| 88 | 2026-11-11 | `05f12064ba` | 3 | tools(demo): add a 2025 edition so the version conflict can actually be seen |
| 89 | 2026-11-11 | `ad2b275658` | 2 | docs(design): v1.6 — two gates turn green, one semantic gets written down |
| 90 | 2026-11-11 | `7ae02fc788` | 2 | docs(data-model,runbook): the trace envelope, and how to reproduce M6 by hand |
| 91 | 2026-11-11 | `21a8c3e688` | 2 | docs(qa): test report and security self-check, with the red runs kept in |
| 92 | 2026-11-11 | `58797ebaf1` | 2 | docs(limits): 22 known limits in one place, plus the M6 collaboration record |
| 93 | 2026-11-11 | `4f3f399ee9` | 1 | docs(readme): v0.6.0 — 31 routes, 222 tests, and the three gates of M6 |
| 94 | 2026-11-11 | `6f05b0bdce` | 9 | chore(docs): normalize eight files back to lf, and stop the same accident recurring |
| 95 | 2026-11-11 | `97511e758e` | 1 | docs(compliance): log the 16 m6 commits with three kinds of red |
| 96 | 2026-11-11 | `2807c0d2f1` | 3 | fix(plans): say what the draft actually persists, and prove it in a test |
| 97 | 2026-11-11 | `81439848c2` | 1 | fix(ui): name the task card after its scope, and give it an empty state |
| 98 | 2026-11-11 | `f0850e16fa` | 1 | feat(tools): seed the match->plan->task flow through the real api |
| 99 | 2026-11-11 | `6d5f0396bf` | 1 | docs(runbook): rebuild the test table and the route list from real output |
| 100 | 2026-11-11 | `1406251f97` | 3 | docs(design): correct three promises m6 did not keep |
| 101 | 2026-11-11 | `8ad9b1febc` | 1 | docs(limits): two gaps that were missing, and a count that now adds up |
| 102 | 2026-11-11 | `d451ad0e87` | 2 | docs(ai-log): index chains k and l, and record what the self-check caught |
| 103 | 2026-11-11 | `03670d6779` | 1 | docs(readme): 223 tests, 22 limits, and twelve prompt chains |
| 104 | 2026-11-11 | `1334bbfd49` | 1 | docs(compliance): log the eight self-check commits, and sort the revision table |
| 105 | 2026-11-11 | `4a600f8464` | 2 | docs(test-report,ai-log): the last two files that were still counting 222 |
| 106 | 2026-11-11 | `03e44919c0` | 3 | docs: close the last gaps between the numbers and the files they point at |
| 107 | 2026-11-12 | `e0fffa3823` | 5 | feat(server): split resource paths from writable paths, and serve the built frontend |
| 108 | 2026-11-12 | `0fc0b6defc` | 10 | feat(ui): rebuild the shell as a product, not a milestone report |
| 109 | 2026-11-12 | `6d436fd9f4` | 4 | feat(pack): one-file exe, and a check that runs it instead of trusting it |
| 110 | 2026-11-12 | `a29323f162` | 1 | test(health): the root path has two legal shapes now |
| 111 | 2026-11-12 | `d244d8a1d8` | 1 | feat(tools): audit the rendered UI, not the source |
| 112 | 2026-11-12 | `2151869d16` | 13 | docs(m7): the numbers the code actually produced, and the doc a judge will read |
| 113 | 2026-11-12 | `0e082b2dc8` | 1 | docs(compliance): log the m7 batch, and fix a header that stopped at m4 |
| 114 | 2026-11-12 | `90769b26ea` | 3 | docs(limits): the five m7 priorities nobody did, and why that is not a slip |
| 115 | 2026-11-12 | `0787b0f8ed` | 6 | feat(tools): count the pages instead of guessing them |
| 116 | 2026-11-12 | `4800c06ee2` | 4 | fix(pdf): look at the pages you generated, three things were wrong |
| 117 | 2026-11-12 | `e79d1f7736` | 2 | fix(match): retire the number widget instead of repainting its spinner |
| 118 | 2026-11-12 | `1538045c1f` | 4 | fix(ask): a three-row grid, and follow-ups that belong to this answer |
| 119 | 2026-11-12 | `1870cc8c56` | 28 | fix(demo): eighteen documents, and three fixtures that never enter the library |
| 120 | 2026-11-12 | `4e60cbebfd` | 3 | docs(ai): chain n, including the crash i caused while fixing a form |
| 121 | 2026-11-12 | `6e62919d3c` | 1 | docs(ai): fill in the four commit hashes chain n points at |
| 122 | 2026-11-12 | `548973ef8c` | 8 | docs: the numbers the fix round actually produced |
| 123 | 2026-11-12 | `25ccc072bf` | 1 | docs(compliance): log the r1 batch, and admit the index slipped again |
| 124 | 2026-11-12 | `4be1cb11af` | 1 | docs(submission): regenerate the pdf after the numbers changed |
| 125 | 2026-11-12 | `34271864fe` | 1 | docs(limits): adding an item is not the same as fixing a count |
| 126 | 2026-11-12 | `69db417317` | 3 | docs(delivery): three runbook numbers that no longer matched the database |
| 127 | 2026-11-12 | `5fd0e1a600` | 3 | docs: chase the last "5 documents" through readme, design and test report |
| 128 | 2026-11-12 | `b863e77f7b` | 2 | docs(submission): the 30-page edition still described a five-document library |
| 129 | 2026-11-12 | `f35c49fadc` | 3 | docs(compliance): a mitigation that no longer describes the system |
| 130 | 2026-11-12 | `c95e4cbfe3` | 2 | fix(library): the list never loaded because mount only handled deep links |
| 131 | 2026-11-12 | `748d4856cb` | 20 | feat(kb): give every policy doc the chapters people actually ask about |
| 132 | 2026-11-12 | `a075438516` | 1 | fix(tools): eval still opened the file name removed last round |
| 133 | 2026-11-12 | `72914defd2` | 1 | fix(tools): rebuilds left their old upload files behind |
| 134 | 2026-11-12 | `51a24802d1` | 4 | docs(trace): chain O, and the list that said zero files |
| 135 | 2026-11-12 | `85c3931493` | 4 | docs(delivery): the counts the knowledge base actually has now |
| 136 | 2026-11-12 | `6b0aaffc83` | 4 | docs(delivery): rerun the exe selftest and say what the folder now holds |
| 137 | 2026-11-12 | `e96e6e4422` | 3 | fix(retrieval): let a gated neighbour back into the evidence window |
| 138 | 2026-11-12 | `8916ff0edc` | 1 | docs(contract): a candidate can now say it came in as a neighbour |
| 139 | 2026-11-12 | `b45a58e0be` | 4 | docs(trace): B-10 closed, and the test that was red for a silent reason |
| 140 | 2026-11-12 | `d5aecf11de` | 4 | docs(delivery): rebundle and say which build the numbers came from |
| 141 | 2026-11-12 | `50643a867a` | 1 | docs(trace): the forward-looking row said two files and shipped four |
| 142 | 2026-11-12 | `2d226919e2` | 3 | docs: the test count every reader sees first is 230 now |
| 143 | 2026-11-12 | `20396a3a40` | 2 | docs(submission): the 30-page edition is a 230-test system now |
| 144 | 2026-11-12 | `3fbddf2ffa` | 1 | docs(trace): eight commits, not five, and the count lands on 144 |
| 145 | 2026-11-12 | `6043d4b7a3` | 2 | docs(trace): chain O gains its follow-up, and no new chain number |
| 146 | 2026-11-12 | `781730e075` | 3 | test(exe): a self-check that passes on the old build proves nothing |
| 147 | 2026-11-12 | `d44dbd8a9d` | 4 | docs: three scenarios everywhere the self-check is described |
| 148 | 2026-11-12 | `59492bbb52` | 1 | docs(trace): the count lands on 148, and one line stops claiming to be the only code |
| 149 | 2026-11-12 | `bc895977a9` | 3 | docs(delivery): the page, not just the endpoint, was checked against the exe |
| 150 | 2026-11-12 | `b9a1fda3a2` | 4 | feat(tools): one command to check the exe's own UI, and a guard against a stale dist |
| 151 | 2026-11-12 | `a057f8b839` | 3 | feat(tools): ask each of the 18 documents one question it can actually answer |
| 152 | 2026-11-12 | `095b772bcb` | 2 | docs(test): the six refusals were six bad questions, and the report says so |
| 153 | 2026-11-12 | `4fa7b841a3` | 3 | fix(tools): the pollution check flagged SQLite's own WAL side-files |
| 154 | 2026-11-12 | `99d7c3c7a7` | 4 | docs: a final full run on the shipped tree, and two tools the readme forgot |
| 155 | 2026-11-12 | `a9b01e1341` | 3 | docs: "ahead 59" was a false alarm, the api push never moves your origin/main |
| 156 | 2026-11-13 | `5cb10bcd0c` | 2 | feat(rewrite): ask the model what the question means before searching for it |
| 157 | 2026-11-13 | `bc820927b3` | 4 | fix(retrieval): a rewrite may only add candidates, never take them away |
| 158 | 2026-11-13 | `dbce16f2ab` | 5 | fix(qa): a refusal does not end the conversation |
| 159 | 2026-11-13 | `572acc5942` | 6 | fix(frontend): the ask thread survives a route switch |
| 160 | 2026-11-13 | `2a2a9c7dda` | 6 | docs: chain P, and the numbers that would otherwise drift |
| 161 | 2026-11-13 | `ea186b8246` | 4 | docs: backfill the R3 hashes, and say where the chain count went |
| 162 | 2026-11-13 | `b1203c2653` | 6 | docs(delivery): the shipped exe was built before the fix |
| 163 | 2026-11-13 | `19a2338e59` | 4 | docs: sweep the counters the fix left behind |
| 164 | 2026-11-13 | `20f0cd77c3` | 1 | fix(store): an empty session should not occupy storage |
| 165 | 2026-11-13 | `f9e497ffff` | 4 | docs: two more failures, both mine, both only visible when actually run |
| 166 | 2026-11-13 | `20a176f810` | 1 | docs(log): the closing batch was two commits, not one |
| 167 | 2026-11-13 | `ebfad3d5de` | 3 | docs(demo): the refusal example stopped refusing |
| 168 | 2026-11-13 | `f8e37a3223` | 4 | test(eval): D-04 was passing because retrieval could not reach the clause |
| 169 | 2026-11-13 | `a90a200ca3` | 1 | test(ui): the new blocks also fit at 768, the width the design promises |
| 170 | 2026-11-13 | `95c8bbc229` | 2 | test(kb): all 18 documents still answerable after the retrieval change |
| 171 | 2026-11-13 | `a259d47d6f` | 6 | fix(repro): the reproduction gate was validating somebody else's database |
| 172 | 2026-11-13 | `e71c54ee1e` | 4 | fix(retrieval): a quoted document name is a scope, not a search term |
| 173 | 2026-11-13 | `5accb15132` | 1 | test(anchor): the named version must be the one that answers |
| 174 | 2026-11-13 | `63b3dbcddf` | 4 | docs: chain Q, and the 26-to-27 count that was wrong |
| 175 | 2026-11-13 | `c2e63f0f33` | 6 | docs: the counts the fix moved, and the ones that were wrong before it |
| 176 | 2026-11-13 | `55ffec18e6` | 3 | docs(delivery): the exe was built before the anchor fix |
| 177 | 2026-11-13 | `97e2f6c5bb` | 1 | docs: backfill the Q hashes, taken after the fact |
| 178 | 2026-11-13 | `0908889e10` | 3 | docs: the 16 unpushed commits were a stale ref, not a missing push |
| 179 | 2026-11-13 | `ae1d32ea92` | 20 | feat(kb): nine documents gain the chapter the follow-ups ask about |
| 180 | 2026-11-13 | `8d9daed8d4` | 2 | feat(qa): follow-ups come from the evidence, not the label |
| 181 | 2026-11-13 | `e6ef1b58b0` | 2 | feat(web): use the server's follow-ups |
| 182 | 2026-11-13 | `d5af09c737` | 3 | docs: chain R, and the follow-ups that had no answer to find |
| 183 | 2026-11-13 | `1716e1015d` | 4 | docs: the follow-up contract, and the limit it does not cover |
| 184 | 2026-11-13 | `5c27c7cef8` | 6 | docs(delivery): the exe had the old corpus and the old follow-ups |
| 185 | 2026-11-13 | `48e311d142` | 1 | docs: backfill the R hashes, taken after the fact |
| 186 | 2026-11-14 | `584d7bdeae` | 4 | fix(qa): three follow-ups that refused when you actually clicked them |
| 187 | 2026-11-14 | `5a13d6ac2b` | 5 | docs: the two bugs only a click could find |
| 188 | 2026-11-14 | `8569dd0f31` | 5 | docs: the ordinals were six commits off, and the exe had the old chips |
| 189 | 2026-11-14 | `d6d2fbaf32` | 2 | docs: the corpus changed, so the other two gates had to be re-run |
| 190 | 2026-11-14 | `13a9c3f1ff` | 5 | test(tool): promote the follow-up probe out of the scratch directory |
| 191 | 2026-11-14 | `7cd8042cfb` | 8 | fix(qa): a refusal suggestion that led straight into a second refusal |
| 192 | 2026-11-14 | `076effd140` | 9 | fix(qa): the refused turn now enters history, so "那它呢" has something to point at |
| 193 | 2026-11-14 | `8897e4f354` | 4 | fix(qa): a pure-pronoun follow-up now retrieves even without a model |
| 194 | 2026-11-14 | `28055e7e2c` | 6 | docs: B-11 is closed on the degraded path, and the count moves to 298 |
| 195 | 2026-11-14 | `d556a289bb` | 2 | docs(compliance): section 4.17 was a broken table, and the round now ends at 195 |
| 196 | 2026-11-14 | `5ccf2f5adc` | 3 | docs: the new retrieval field reaches the design, the contract and the runbook |
| 197 | 2026-11-14 | `08b6c5b7ba` | 1 | docs(compliance): two documentation commits land after the round closed |
| 198 | 2026-11-14 | `bc0fdb4117` | 6 | fix(config): the exe looked for .env one directory too shallow |
| 199 | 2026-11-14 | `32523e27a4` | 3 | fix(web): one degraded result was rendered as two different things |
| 200 | 2026-11-14 | `44c4d5949d` | 1 | chore(tools): a launcher for the current command, not a daemon |
| 201 | 2026-11-14 | `47d9b6b5c6` | 3 | docs: degraded mode has to be able to explain itself |
| 202 | 2026-11-14 | `870f43c68e` | 4 | docs: two limits close the same day they were found |
| 203 | 2026-11-14 | `28b0378685` | 1 | docs(trace): chain S -- degraded is a state, not a failure message |
| 204 | 2026-11-14 | `6fcc7a5943` | 4 | docs(limits): the count was one short and the index was three versions behind |
| 205 | 2026-11-14 | `0c2296d1d8` | 3 | docs(compliance): R6 closes at 205, and the ledger was wrong in two places the code never touched |
| 206 | 2026-11-14 | `725ef02db2` | 1 | docs(trace): chain T -- the launcher never survived the next command, and that was the bug |
| 207 | 2026-11-14 | `0b13e5e59d` | 2 | docs(ops): the launcher is a foreground process, and B-16 says so |
| 208 | 2026-11-14 | `ca576c9891` | 5 | docs: the design baseline now says why there is no daemon |
| 209 | 2026-11-14 | `74ff7d556d` | 1 | docs(trace): two more findings that were older than this round |
| 210 | 2026-11-14 | `1f4b7f337e` | 2 | docs(compliance): R7 closes at 210, and the trace index counted from the rows |
| 211 | 2026-11-14 | `e3ad3797d2` | 3 | feat(web): nine interface notes, and six of them said "show me less" |
| 212 | 2026-11-14 | `d24a94b443` | 1 | docs(trace): chain U -- deleting and folding look the same on screen, until you need it back |
| 213 | 2026-11-14 | `b3a743689f` | 2 | docs(delivery): R8 moves the interface, so the runbook and the limits follow |
| 214 | 2026-11-14 | `3e15f3cd40` | 6 | docs(design): the baseline now says why a screen may show less |
| 215 | 2026-11-14 | `5ce59fab83` | 3 | docs(compliance): R8 closes at 215, and the overflow count was two short |
| 216 | 2026-11-14 | `b0fc7baf4c` | 5 | feat(auth): student self-registration with a one-shot numeric captcha |
| 217 | 2026-11-14 | `0b06106f2a` | 2 | feat(analytics): admin dashboard reads existing facts instead of new ones |
| 218 | 2026-11-14 | `e960122203` | 6 | feat(web): the front door is a landing page, and login rises out of it |
| 219 | 2026-11-14 | `d3686799fc` | 3 | feat(web): the dashboard lists scroll themselves, and the cursor leaves bubbles |
| 220 | 2026-11-14 | `4c2f14c5aa` | 2 | feat(web): the admin data centre, and the word cloud has to self-collide-check |
| 221 | 2026-11-14 | `9c1bc35fab` | 2 | feat(auth): register from the panel, and logout clears the match cache too |
| 222 | 2026-11-14 | `d54b2dfae6` | 1 | test(auth,analytics): 19 cases for the captcha, registration and the dashboard |
| 223 | 2026-11-14 | `c4a0a63bb1` | 2 | docs(trace,contract): chain V, and the first real endpoint growth since R8 |
| 224 | 2026-11-14 | `be19769e12` | 3 | docs(design,delivery): the token table actually matches the code now |
| 225 | 2026-11-14 | `5efbde0425` | 3 | docs(test,index): 323 passing, 45 browser assertions, and the counts that aged |
| 226 | 2026-11-14 | `497608feee` | 4 | docs(compliance): R9 closes at 226, and the review guide was four rounds stale |
| 227 | 2026-11-14 | `bf137f28ce` | 2 | feat(web): give the system a mark, and delete the placeholder it replaces |
| 228 | 2026-11-14 | `479cf0c630` | 4 | feat(web): switch to a light teal theme, and stop painting white on white |
| 229 | 2026-11-14 | `a0c2397e8e` | 1 | feat(web): drift a few particles behind the landing page |
| 230 | 2026-11-14 | `b9ae5c20b2` | 3 | docs(design,delivery): record the light-theme rules, and the two limits they cost |
| 231 | 2026-11-14 | `b66bf559df` | 4 | docs(test,index): 44 browser assertions that measure drawing, not existence |
| 232 | 2026-11-14 | `ab4d5eefd8` | 6 | docs(test,index,compliance): R10 ledger closes at 231, and the PDF matches the prose again |
| 233 | 2026-11-14 | `d1cdc4b3b5` | 2 | feat(web): give the inner page a layered gradient, and stop dim sitting on it |
| 234 | 2026-11-14 | `0626f66b1f` | 3 | docs(design,delivery): record the gradient rules and the one limit they cost |
| 235 | 2026-11-14 | `9dca3d6e3a` | 4 | docs(test,index): 18 gradient assertions, chain X in the ledger, counts that moved |
| 236 | 2026-11-14 | `48aba91130` | 3 | docs(submission): the condensed document moves to the R11 numbers |
| 237 | 2026-11-14 | `d6ebc59f29` | 2 | docs(compliance): R11 ledger closes at 237, shas looked up after landing |
| 238 | 2026-11-15 | `49b3c37841` | 4 | feat(guides): read-only campus guide that stores pointers, not copies |
| 239 | 2026-11-15 | `57b32fcd5b` | 3 | feat(web): guide list and item detail pages |
| 240 | 2026-11-15 | `278de6be2b` | 5 | feat(web): guide routes, nav entry, and two prefilled hand-offs |
| 241 | 2026-11-15 | `4371549ba9` | 1 | test(guides): 18 cases pinned to concrete text and concrete ids |
| 242 | 2026-11-15 | `12689fdcfa` | 3 | docs(design): guide chapter, three read-only endpoints, and the missing 2011 |
| 243 | 2026-11-15 | `db63eccf92` | 3 | docs(delivery): 341 tests, 104 browser assertions, and C-19 |
| 244 | 2026-11-15 | `5d56f1fffc` | 3 | docs(submission): the condensed document moves to the R12 numbers |
| 245 | 2026-11-15 | `2a299c230b` | 3 | docs(ai-log): chain Y lands, and the ledger is recounted by row |
| 246 | 2026-11-15 | `9aab93e07e` | 1 | docs(compliance): R12 ledger closes at 245, shas looked up after landing |
| 247 | 2026-11-15 | `e430516c40` | 1 | docs(compliance): the submission checklist was counting a 154-commit repo |
| 248 | 2026-11-15 | `3f93677344` | 1 | docs(compliance): the ledger accounts for its own three reconciliation commits |
| 249 | 2026-11-15 | `bc8bcfe722` | 2 | feat(recommend): read-only policy recommendations built on the existing matching engine |
| 250 | 2026-11-15 | `f2f3f12a5f` | 1 | test(recommend): 19 cases pinning the verdict aggregation and the no-write promise |
| 251 | 2026-11-15 | `ff7f08bb2d` | 5 | feat(web): "for you" panel on the dashboard, with the match-to-plan mapping shared |
| 252 | 2026-11-15 | `296cf2bf25` | 2 | docs(design): design spec V2.9 and API contract V1.15 for the recommendation layer |
| 253 | 2026-11-15 | `a701ac4dc1` | 3 | docs(delivery): test report, known limits and runbook aligned with R13 |
| 254 | 2026-11-15 | `0dff938669` | 2 | docs(submission): submission tech doc V2.2, 19 pages, with a note on what is not in the repo |
| 255 | 2026-11-15 | `11fb6e79e1` | 3 | docs(ai-log): chain Z and README state for R13 |
| 256 | 2026-11-15 | `82aa4da97d` | 1 | docs(compliance): recompute the submission checklist in the same batch as the code |
| 257 | 2026-11-15 | `0be43e59fb` | 1 | docs(compliance): log V1.28 records the R13 batch and its own accounting |
| 258 | 2026-11-15 | `d7c4b2ecfa` | 6 | feat(calendar): merge tasks, personal events and policy dates into one calendar |
| 259 | 2026-11-15 | `63a34aaac7` | 1 | test(calendar): 33 cases on dates that look right but are not |
| 260 | 2026-11-15 | `a31f36fb4f` | 4 | feat(web): calendar route, nav entry, types and the personal-event colour |
| 261 | 2026-11-15 | `0211992fd5` | 3 | feat(web): month/week/list calendar with an undated rail that refuses to guess |
| 262 | 2026-11-15 | `16968f2c2d` | 3 | docs(design): design spec V3.0, data model V1.5, API contract V1.16 |
| 263 | 2026-11-15 | `d150ee0b82` | 3 | docs(delivery): test report, runbook and known limits aligned with R14 |
| 264 | 2026-11-15 | `7a2270341d` | 2 | docs(submission): submission tech doc V2.3, 20 pages |
| 265 | 2026-11-15 | `e55d21cbbe` | 3 | docs(ai-log): chain AA and README state for R14 |
| 266 | 2026-11-15 | `5795a62fe1` | 3 | docs(compliance): log V1.29, checklist V1.3 and chain AA commit list |
| 267 | 2026-11-15 | `0360fd797e` | 4 | docs(design): post-R14 audit catches eight live numbers stuck at R13 |
| 268 | 2026-11-15 | `f0a34b9a4e` | 6 | docs(delivery): second audit pass catches three more stale numbers |
| 269 | 2026-11-15 | `7bf419f84c` | 2 | docs(compliance): log V1.30 and checklist V1.4 close the R14 audit |
| 270 | 2026-11-15 | `2e1fa2c05a` | 5 | feat(policy-updates): wire up supersedes_id and surface policy changes honestly |
| 271 | 2026-11-15 | `21f0c72c52` | 1 | test(policy-updates): 21 cases on what the response must not contain |
| 272 | 2026-11-15 | `b7befb36df` | 5 | feat(web): policy detail, version banners and an updates block that only states facts |
| 273 | 2026-11-15 | `ed25a02199` | 3 | docs(design): design spec V3.1, data model V1.6, API contract V1.17 |
| 274 | 2026-11-15 | `73e15fb4ce` | 3 | docs(delivery): test report, runbook and known limits aligned with R15 |
| 275 | 2026-11-15 | `1bcaaf026d` | 3 | docs(ai-log): chain AB and README state for R15 |
| 276 | 2026-11-15 | `16e335a75c` | 2 | docs(submission): submission tech doc V2.4, 22 pages |
| 277 | 2026-11-15 | `c212515919` | 3 | docs(compliance): log V1.31 and checklist V1.5 close the R15 round |
| 278 | 2026-11-15 | `93234f213b` | 5 | feat(feedback): correction_feedback table, status columns and their enums |
| 279 | 2026-11-15 | `93b7e3fd4e` | 5 | feat(feedback): the feedback blueprint, admin view, stats and the migration hook |
| 280 | 2026-11-15 | `8a8885ecc3` | 2 | test(feedback): restore the M6 answer-rating tests and add the correction suite |
| 281 | 2026-11-15 | `5313fb86f3` | 3 | feat(web): correction modal and the feedback types and labels |
| 282 | 2026-11-15 | `5fa9b83eca` | 5 | feat(web): three correction entry points, the comment box, and the admin panel |
| 283 | 2026-11-15 | `38d53dcc52` | 3 | docs(design): design spec V3.2, data model V1.7, API contract V1.18 |
| 284 | 2026-11-15 | `6bb81c5756` | 3 | docs(delivery): known limits, runbook and packaging aligned with R16 |
| 285 | 2026-11-15 | `90ee1129ec` | 3 | docs(ai-log): chain AC and README state for R16 |
| 286 | 2026-11-15 | `2b07daf05b` | 1 | docs(delivery): test report for R16 - 28 files, 436 cases, 472.95s |
| 287 | 2026-11-15 | `223f354f51` | 2 | docs(submission): submission tech doc V2.5, 23 pages |
| 288 | 2026-11-15 | `2b8ff6cc56` | 3 | docs(compliance): log V1.32 and checklist V1.6 close the R16 round |
| 289 | 2026-11-15 | `039c2cbd0d` | 2 | docs(delivery): post-R16 sweep catches two stale figures |
| 290 | 2026-11-15 | `ef91632957` | 2 | docs(compliance): account for the post-R16 sweep patch |
| 291 | 2026-11-15 | `097be95c0d` | 1 | docs(ai-log): chain AC commit list now covers the sweep patch and the ledger batch |
| 292 | 2026-11-15 | `f63f99db20` | 2 | feat(favorites): favorites table and the four target enums |
| 293 | 2026-11-15 | `cf178f2ab5` | 3 | feat(favorites): the favorites blueprint with four endpoints |
| 294 | 2026-11-15 | `1150f68e31` | 1 | test(favorites): 20 cases covering the four endpoints |
| 295 | 2026-11-15 | `f723eae729` | 4 | feat(web): favorites store, types and labels |
| 296 | 2026-11-15 | `58812df9d7` | 4 | feat(web): the favorite button component and the favorites page |
| 297 | 2026-11-15 | `0636798006` | 5 | feat(web): five favorite entry points |
| 298 | 2026-11-15 | `b6654c6f98` | 3 | docs(design): data model V1.8, API contract V1.19, design spec V3.3 |
| 299 | 2026-11-15 | `0df43c0f86` | 4 | docs(delivery): runbook V3.3, known limits C-26, test report R17 |
| 300 | 2026-11-15 | `9622aa844b` | 3 | docs(ai-log): chain AD and README state for R17 |
| 301 | 2026-11-15 | `9821b86b26` | 2 | docs(submission): submission tech doc V2.6, 23 pages |
| 302 | 2026-11-15 | `6be0167e4a` | 3 | docs(compliance): log V1.33 and checklist V1.7 close the R17 round |
| 303 | 2026-11-15 | `92735a87c0` | 6 | docs(delivery): post-R17 sweep catches stale table/test/endpoint figures |
| 304 | 2026-11-15 | `8ecabd8142` | 1 | docs(compliance): account for the post-R17 sweep patch |
| 305 | 2026-11-15 | `0ca6266189` | 4 | feat(web): R18 UI unification across four views |
| 306 | 2026-11-15 | `957f4574ba` | 3 | docs(ai-log): chain AE and README state for R18 |
| 307 | 2026-11-15 | `d0cebf2a9a` | 2 | docs(design): design spec V3.4 and test report §6.13/6.14 |
| 308 | 2026-11-15 | `8d34369374` | 3 | docs(compliance): log V1.34 and checklist V1.8 close the R18 round |
| 309 | 2026-11-16 | `db2922fd69` | 5 | docs(test): R19 system functional test report, 198 cases |
| 310 | 2026-11-16 | `eea67acb29` | 3 | docs(compliance): log V1.35 and checklist V1.9 close the R19 round |
| 311 | 2026-11-16 | `6f62633633` | 5 | fix(qa): retrieval consumes effective_status so answers stop saying 'cannot tell' |
| 312 | 2026-11-16 | `70e1aa9a48` | 4 | fix(web): library department column, version label, plan progress, stat wording |
| 313 | 2026-11-16 | `758a2760e4` | 5 | docs(test): R19 report reflects 2 withdrawals and 4 fixes, design spec V3.5 |
| 314 | 2026-11-16 | `7180c3ec13` | 4 | docs(compliance): log V1.36, checklist V1.10, submission doc V2.7 |
| 315 | 2026-11-16 | `2affc36963` | 2 | docs(sweep): two live 456 figures still stale after the fix round |
| 316 | 2026-11-16 | `50efc17d9b` | 1 | docs(compliance): account for the post-fix sweep patch |
| 317 | 2026-11-16 | `e951eefeac` | 3 | docs(test): close the two unexecuted scenarios with isolated-port instances |
| 318 | 2026-11-16 | `fdaa99f87a` | 2 | docs(compliance): log V1.37 and checklist V1.11 for the degraded-mode backfill |
| 319 | 2026-11-16 | `913ffcf7d5` | 3 | docs(ledger): AF row was stale, plus two 199 figures need the backfill note |
| 320 | 2026-11-16 | `f9dc141f0c` | 2 | docs(compliance): log V1.38 and checklist V1.12 close R19 for good |
| 321 | 2026-11-16 | `9e2e6face8` | 2 | fix(favorites): concurrent duplicate create returns idempotent success, not 500 |
| 322 | 2026-11-16 | `7b484bbfc2` | 4 | docs(test): P2-03 recorded, tally 213 with the rapid-click cases |
| 323 | 2026-11-16 | `ecc2624a65` | 2 | docs(compliance): log V1.39 and checklist V1.13 for the concurrency fix |
| 324 | 2026-11-16 | `00be9fc470` | 6 | docs(sweep): test count 461 to 462 across six documents, PDF rebuilt |
| 325 | 2026-11-16 | `6af8fbe79c` | 2 | docs(compliance): log V1.40 and checklist V1.14 close the 462 sync |
| 326 | 2026-11-16 | `f1f8bc8cdd` | 1 | docs(test): 6.16 tally line missed the five rapid-click cases |
| 327 | 2026-11-16 | `c7f16059ad` | 1 | docs(compliance): header to 326 and note that git log is authoritative |
| 328 | 2026-11-16 | `2b337feeb5` | 5 | feat(matching): rule-readiness states and a persisted extraction attempt |
| 329 | 2026-11-16 | `6a9d6a400b` | 4 | fix(matching): extraction budget escalation, attempt logging, state-aware 2008 |
| 330 | 2026-11-16 | `764493109e` | 1 | test(matching): 21 cases for readiness states, applicability, extraction logging |
| 331 | 2026-11-16 | `6e30a9f07f` | 4 | feat(web): show why a policy cannot be matched instead of a bare zero |
| 332 | 2026-11-16 | `ecc3432836` | 3 | docs(design): data model V1.9, API contract V1.20, design spec V3.6 |
| 333 | 2026-11-16 | `057ee05f22` | 3 | docs(delivery): test report 483 with 6.17, known limits C-27, runbook V3.4 |
| 334 | 2026-11-16 | `2a4170fa06` | 3 | docs(ai-log): chain AG and README state for R20 |
| 335 | 2026-11-16 | `21e6c75158` | 2 | docs(submission): submission tech doc V2.8, 24 pages |
| 336 | 2026-11-16 | `57ceba55fa` | 2 | docs(compliance): log V1.37 and checklist V1.15 close the R20 round |
| 337 | 2026-11-16 | `a052e21a57` | 5 | docs(sweep): eight live figures still said 16 tables / 56 endpoints / 23 pages |
| 338 | 2026-11-16 | `cbca274e15` | 1 | docs(compliance): account for the post-R20 sweep patch |
| 339 | 2026-11-16 | `050dad80b5` | 2 | docs(submission): three chain-count figures still said 26/29/30 |
| 340 | 2026-11-16 | `c50dd03850` | 2 | docs(compliance): account for the second sweep (339) and note the lesson |
| 341 | 2026-11-16 | `5605643236` | 2 | docs(submission): material base still cited the R19 spec (V3.5) |
| 342 | 2026-11-16 | `998306b5e4` | 2 | docs(compliance): account for 341 and close the R20 sweep |
| 343 | 2026-11-16 | `032155a310` | 1 | feat(matching): match_ready filter so the dropdown only lists usable policies |
| 344 | 2026-11-16 | `3f78bf837d` | 1 | test(matching): 10 cases proving the filter is dynamic, not a hardcoded list |
| 345 | 2026-11-16 | `0fe1af2eb0` | 1 | feat(web): request only matchable policies and recover when the pick vanishes |
| 346 | 2026-11-16 | `9592f8b9e5` | 2 | docs(design): spec V3.7 section 8.20, contract V1.21 section 2.18 |
| 347 | 2026-11-16 | `b637a34c6f` | 2 | docs(delivery): test report 493 with 6.18, runbook V3.5 |
| 348 | 2026-11-16 | `1405696c8a` | 3 | docs(ai-log): chain AH and README state for R21 |
| 349 | 2026-11-16 | `6b07d2c415` | 2 | docs(submission): submission tech doc V2.9, 25 pages |
| 350 | 2026-11-16 | `2718c17214` | 2 | docs(compliance): log V1.38 and checklist V1.16 close the R21 round |
| 351 | 2026-11-16 | `349c27da0d` | 3 | docs(sweep): change-log said R20 and the contract progress line said V1.20 |
| 352 | 2026-11-16 | `64a45cea86` | 2 | docs(compliance): account for the post-R21 sweep patch |
| 353 | 2026-11-16 | `1997a872b3` | 3 | docs(test): verify the empty-state branch that the demo data can never reach |
| 354 | 2026-11-16 | `20c9d9535d` | 1 | docs(compliance): point the R20/R21 header at the verification commit |
| 355 | 2026-11-16 | `93520a45e8` | 2 | docs(compliance): correct the R21 commit numbering after checking rev-list |
| 356 | 2026-11-16 | `472ff8f832` | 5 | chore(tools): doc_integrity catches a document rewritten down to its title |
| 357 | 2026-11-16 | `49ceb85531` | 1 | feat(admin-ui): rebuild the data center layout and measure the cloud instead of scaling it |
| 358 | 2026-11-16 | `69dc45b563` | 2 | test(tools): assert the rendered geometry instead of looking at a screenshot |
| 359 | 2026-11-16 | `19c3479ebc` | 2 | docs(design): record the two causes of the empty cloud and the gate that measures it |
| 360 | 2026-11-16 | `09acbc14a6` | 2 | docs(test): the count did not move, so the report says what layer was verified |
| 361 | 2026-11-16 | `e02e6eed73` | 3 | docs(trace): chain AI, plus the ledger and revision rows the last five rounds skipped |
| 362 | 2026-11-16 | `6f010bbfc1` | 2 | docs(submission): V2.10 with the measured before/after, re-rendered to 26 pages |
| 363 | 2026-11-16 | `fb92030ea9` | 2 | docs(compliance): account for seven batches, and say where file count and size split |
| 364 | 2026-11-16 | `13c7aacdb3` | 5 | docs(compliance): the sweep found the limitation count still stale in the README body |
| 365 | 2026-11-16 | `1d094ba75d` | 7 | fix(tools): the packaged exe check looked for a table count that stopped being true in R14 |
| 366 | 2026-11-16 | `293700bedf` | 2 | feat(admin-ui): mark the busiest weekday, which the activity card never did |
| 367 | 2026-11-16 | `2dd6255b6c` | 5 | docs(test): the gate has 42 assertions, not the 19 written in the first draft |
| 368 | 2026-11-16 | `fc447a28a4` | 2 | docs(submission): V2.10 counts follow the extra batches, still 26 pages |
| 369 | 2026-11-16 | `fcca88437f` | 2 | docs(compliance): thirteen batches this round, and why the count is that high |
| 370 | 2026-11-16 | `4b3e8b09b8` | 3 | fix(auth): show the landing page instead of bouncing straight into the workbench |
| 371 | 2026-11-16 | `e2c898e65c` | 5 | test(tools): gate the entry path, and point the five old checks at ?open=1 |
| 372 | 2026-11-16 | `d0bd4a5542` | 1 | test(match): align two assertions with the design instead of with the old habit |
| 373 | 2026-11-16 | `4fae3daafb` | 6 | docs: chain AJ records what was actually wrong with the entry path |
| 374 | 2026-11-16 | `929be032bc` | 4 | docs(compliance): account for the entry-path fix as its own five batches |
| 375 | 2026-11-17 | `f50ea85941` | 5 | test(tools): four new gates, and a follow-up check that stopped assuming a dead interaction |
| 376 | 2026-11-17 | `d55eadc4fa` | 3 | docs(delivery): the acceptance report says what was wrong, including two earlier conclusions |
| 377 | 2026-11-17 | `3b71094cfc` | 3 | docs(design): section 8.23 records how the verification is built, not just its result |
| 378 | 2026-11-17 | `64eb6e0d35` | 4 | docs(trace): chain AK, and the revision row R23 never wrote |
| 379 | 2026-11-17 | `b7a37feec3` | 4 | docs(compliance): freeze R24 at 379, and the numbers are recounted rather than carried over |
| 380 | 2026-11-17 | `d9af14b325` | 6 | docs(security): the citation in C-29 pointed at a section that did not exist |
| 381 | 2026-11-17 | `b0599ad5e0` | 5 | docs(delivery): the freeze line pointed at "to be filled in after freezing" - it is frozen now |
| 382 | 2026-11-17 | `5b669a85e9` | 6 | docs(guide): the guides named screens that do not exist |
| 383 | 2026-11-17 | `26978d4d73` | 6 | docs: two troubleshooting entries still described the behaviour R23 removed |
| 384 | 2026-11-17 | `53f1a0edfc` | 6 | docs(delivery): the package tree and the video script describe an older build |
| 385 | 2026-11-17 | `b6f889f041` | 3 | docs: the README still said 103 MB and "建表 13 张", and the chunk count needed a reason |
| 386 | 2026-11-17 | `3a503789d3` | 4 | docs(compliance): twelve batches, 386 submissions, and the counts were read from git |
| 387 | 2026-11-17 | `505b7d1ac2` | 4 | test(match): nobody had ever clicked the two buttons the demo depends on |
| 388 | 2026-11-17 | `8d8cc642a5` | 4 | docs(compliance): the closure batch, and one fewer claim that was not measured |
| 389 | 2026-11-17 | `8cc3b5e51d` | 1 | docs(demo): the narration said one undecidable rule; the screen shows two |
| 390 | 2026-11-17 | `94745ff628` | 4 | docs(compliance): 389 submissions, and the narration fix enters the ledger |
| 391 | 2026-11-17 | `36032753e2` | 4 | docs(compliance): I left the accounting commit out of its own count |
| 392 | 2026-11-17 | `326c0adfee` | 6 | feat(tools): the delivery package can now prove it arrived intact |
| 393 | 2026-11-17 | `950040ac19` | 5 | docs(delivery): the transient-file rule earned its place in the first real run |
| 394 | 2026-12-16 | `174a57d5e2` | 1 | `feat(tools): md_to_pdf supports \![alt](path) figures and pulls local images` |
| 395 | 2026-12-16 | `2d829c9792` | 2 | docs(delivery): add 作品介绍文档 covering the seven submission items |
| 396 | 2026-12-16 | `15f252e70f` | 16 | docs(delivery): add the live screenshots for the delivery documents |
| 397 | 2026-12-16 | `18083ad81e` | 2 | docs(delivery): V3.1 technical document for the national-round rubric |
| 398 | 2026-12-16 | `db0ed8170e` | 5 | docs(delivery): five companion documents for the rubric review |
| 399 | 2026-12-18 | `24856f5b35` | 56 | feat(knowledge,qa,admin): implement R24 trusted-policy and management backend |
| 400 | 2026-12-18 | `2369983a20` | 20 | feat(ui): streamline student views and add account and admin management |
| 401 | 2026-12-18 | `8edc0d7e1d` | 21 | docs(delivery): finalize R24 audit, README and verified technical document |
| 402 | 2026-12-18 | `e9b0f18dcb` | 2 | docs(delivery): record GitHub push attempt failure and final local commit state |
| 403 | 2026-12-18 | `0bd7215ed4` | 9 | feat(r25): add rule editing safeguards, citation reconciliation and mobile accessibility |
| 404 | 2026-12-18 | `9783ebb416` | 9 | docs(r25): record incremental fixes, 510-test regression and packaged-binary verification |
| 405 | 2026-12-18 | `0134be27f2` | 5 | fix(deps): lock tested dependency versions for clean-tree reproduction |
| 406 | 2026-12-18 | `f75ef6e33a` | 1 | docs(r25): record clean-tree reproduction failure and locked-dependency pass |
| 407 | 2026-12-19 | `8c8c5e6194` | 10 | docs(submission): remove duplicate and superseded submission documents |
| 408 | 2026-12-19 | `2e8e9b6c55` | 12 | feat(ui): apply R26 screenshot-driven cleanup and admin role boundaries |
| 409 | 2026-12-19 | `89a43b43c4` | 5 | docs(r26): record successful GitHub push and close stale push caveats |
| 410 | 2026-12-20 | `75f7b1ed24` | 17 | feat(ui): apply R27 screenshot polish and redesign brand/icons |
| 411 | 2026-12-20 | `d4efd5904d` | 2 | docs(r27): record GitHub delivery and final verification receipt |
| 412 | 2026-12-21 | `5700a39e57` | 23 | feat(app): apply R28 profile validation and remove retired status labels |
| 413 | 2026-12-21 | `a0e0e23034` | 2 | docs(r28): record GitHub delivery and milestone verification receipts |
| 414 | 2026-12-21 | `e662b4c147` | 27 | feat(app): apply R29 final-version selection and expand matchable policies |
| 415 | 2026-12-21 | `f03178d2a3` | 2 | docs(r29): record final verification and GitHub delivery receipts |
| 416 | 2026-12-21 | `808ba85c06` | 10 | feat(app): apply R30 review position and admin workbench UI refinements |
| 417 | 2026-12-21 | `7064fcda6d` | 2 | docs(r30): record final verification and GitHub delivery receipts |
| 418 | 2026-12-21 | `4672996941` | 14 | feat(app): add R31 student record separated from match profile |
| 419 | 2026-12-21 | `1d3d441bbb` | 2 | docs(r31): record final verification and GitHub delivery receipts |
| 420 | 2026-12-21 | `a083e38a17` | 10 | fix(ui): apply R32 account, recommendation and guide refinements |
| 421 | 2026-12-21 | `123a0971fa` | 2 | docs(r32): record final verification and GitHub delivery receipts |
| 422 | 2026-12-21 | `9c739886fe` | 26 | feat(ui): apply R33 account copy and system-wide heading refinements |
| 423 | 2026-12-21 | `87265f0d31` | 2 | docs(r33): record final verification and GitHub delivery receipts |
| 424 | 2026-12-22 | `1dca7dc1b0` | 34 | feat(app): add R34 award policies and finish screenshot UI refinements |
| 425 | 2026-12-22 | `c1b42a1145` | 2 | docs(r34): record final verification and GitHub delivery receipts |
| 426 | 2026-12-22 | `7abd7f6091` | 72 | feat(app): unify dropdowns and clean policy disclaimers for R35 |
| 427 | 2026-12-22 | `fd86a65a80` | 2 | docs(r35): record final verification and GitHub delivery receipts |
| 428 | 2026-12-22 | `5309e03f5f` | 6 | feat(ask): lift composer area for R36 |
| 429 | 2026-12-22 | `9d5d2500c2` | 2 | docs(r36): record final verification and delivery receipts |
| 430 | 2026-12-23 | `722504aec2` | 21 | feat(plans): rebuild personal schedule tasks with calendar sync for R37 |
| 431 | 2026-12-23 | `8af3be3626` | 2 | docs(r37): record final verification and GitHub delivery receipts |
| 432 | 2026-12-23 | `f8d6b0c798` | 20 | fix(plans): polish R38 task controls and backfill existing task times |
| 433 | 2026-12-23 | `515e49f489` | 2 | docs(r38): record final verification and GitHub delivery receipts |
| 434 | 2026-12-24 | `3d03cdeeb1` | 16 | docs(r39): audit national requirements and rewrite final competition documents |
| 435 | 2026-12-24 | `6b9e24ca48` | 1 | docs(r39): record audit delivery receipt |
| 436 | 2026-12-24 | `e93292bc75` | 11 | feat(ask): progressively reveal grounded answers for R40 |
| 437 | 2026-12-24 | `2657784413` | 7 | docs(r40): synchronize final competition documents with answer reveal |
| 438 | 2026-12-24 | `58f5464bdf` | 2 | docs(r40): record delivery and GitHub receipts |
| 439 | 2026-12-24 | `041f1dc2ae` | 12 | feat(ask): enlarge question-answering typography for R41 |
| 440 | 2026-12-24 | `258b9cc240` | 3 | docs(r41): refresh git ledger and final technical document |
| 441 | 2026-12-24 | `584de977e1` | 2 | docs(r41): record typography delivery and GitHub receipts |
| 442 | 2026-12-24 | `b9681310d1` | 3 | feat(guides): enlarge header status and library buttons for R42 |
| 443 | 2026-12-24 | `625e7757ab` | 10 | docs(r42): synchronize guide header docs and verified delivery records |
| 444 | 2026-12-24 | `12f3596008` | 2 | docs(r42): record final delivery and GitHub receipts |
| 445 | 2026-12-24 | `d5bd83337f` | 18 | feat(profile): tie grade to student type and add political status, failed courses for R43 |
| 446 | 2026-12-24 | `c115b1e4b4` | 13 | docs(r43): synchronize student-profile enhancement docs and verified release records |
| 447 | 2026-12-24 | `5e92067240` | 2 | docs(r43): record student-profile release and GitHub receipts |
| 448 | 2026-12-24 | `2000c87527` | 111 | docs(r44): final acceptance audit, rewrite and consolidate delivery docs |
