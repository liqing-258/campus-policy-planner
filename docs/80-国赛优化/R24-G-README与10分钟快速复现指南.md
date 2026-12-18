# R24 README 与 10 分钟快速复现指南

> 日期：2026-12-18。主 README 已重写为 [README.md](../../README.md)。本文件是评审/答辩时的短版操作卡，不替代实际执行。

## 0. 先说明当前资料

18份 demo 是 AI 撰写“示例大学”演示语料，不是实际政策；2025/2026两版及所有文件均效力未核实。当前为 **BM25 字面检索**，没有向量库/OCR。没有模型 Key 时问答进入“原文检索降级”，**不是AI生成答案**。系统适合演示与复现，不是正式生产。

## 1. 10分钟做什么（从新克隆开始）

### 第1–2分钟：取代码、装依赖

```powershell
git clone https://github.com/liqing-258/campus-policy-planner.git
Set-Location campus-policy-planner
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

需要 Python 3.11+、Node 18+/npm、Git；实际依赖下载时间受网络影响。

### 第3–5分钟：前端、环境

```powershell
Set-Location frontend
npm ci
npm run build
Set-Location ..
Copy-Item .env.example .env
# 编辑 .env：必须为正式部署设置随机 JWT_SECRET；可选 LLM_API_KEY/LLM_MODEL/LLM_BASE_URL
```

AI 模式的判断：`LLM_API_KEY` 和 `LLM_MODEL` 都非空，`LLM_BASE_URL` 为OpenAI兼容地址（DeepSeek示例 `https://api.deepseek.com/v1`，模型 `deepseek-flash`）。没 Key：`/api/v1/health.llm_mode=degraded`；问答检索到候选时返回业务码4006、HTTP 200、`answer=null`、`candidates`原文；规则抽取不可用。

### 第6分钟：初始化空库/启动

```powershell
$env:PYTHONUTF8 = "1"
.venv\Scripts\python.exe server.py --bootstrap --no-browser
```

打开 <http://127.0.0.1:5000>。`student/student123`、`admin/admin123`。若已有 `data/app.db` 无需自举，直接 `server.py --no-browser`。要重来用 `--reset`（旧库改名备份）；不要删 `demo/`。

### 第7–10分钟：真实走查

1. 学生登录：`/library` 有18份；`/ask` 问“国家励志奖学金申请条件是什么？”。
   - 有模型：应并列2025/2026两个版本、不称任一现行、指出未核实；引用可展开。
   - 无模型：仅原文候选，不能假装AI已答。
2. `/match` 选2026奖学金，填画像并开始匹配：三态区分；页面显示“仅核对部分条件，不能认定完整资格”与缺项提示；生成计划草稿→确认→任务中心。
3. `/guides` 搜“四六级”看详情原文；`/plans` 推进任务；`/calendar` 看同步。
4. 管理员登录：`/admin/manage` 有用户管理、政策内容核对、学生画像管理；`/admin` 看统计与反馈；`/rules` 规则待复核。
5. `/account`：改显示名/改密码/保存我的画像；匹配页可载入。

## 2. 复现检查命令

```powershell
.venv\Scripts\python.exe -m pytest -q                 # 必须确保 PATH 有 git
Set-Location frontend; npm run typecheck; npm run build; Set-Location ..
.venv\Scripts\python.exe tools\dump_routes.py         # 当前68条
.venv\Scripts\python.exe tools\run_r24_eval.py --out eval\r24_report.json
```

- 后端全量最终结果、时间、退出码、条数见 [R24-F](R24-F-全系统功能回归测试报告.md)；不再把 R24-A 之前493写作本轮结果。
- 浏览器巡检：`tools/browser_check.py http://127.0.0.1:5000`、`tools/ask_flow_check.py`、`tools/match_form_check.py`（隔离环境加 `--database <与页面相同的库>`）、`tools/r24_ui_check.py`；结果见 R24-D。
- 新评测：`eval/r24_qa_set.jsonl` 25题，日志 `eval/r24_report.json`；旧 `eval/qa_set.jsonl` 是历史2文档基线，不能充当前18文档验收。
- 新库表：18（增加 student_profiles）；文档新增4个内容核对列；路由68；这些与旧 README 里456/493、57、17、31等历史数字区分。

## 3. 常见问题

| 现象 | 真正原因/处理 |
| --- | --- |
| pytest两条安全用例 FileNotFoundError | 测试机PATH无git；安装Git或把便携Git cmd目录加PATH。不得删测试。 |
| 页面根路径返回 JSON 提示 | `frontend/dist` 不存在或过期；执行 `npm ci && npm run build`，然后重启server。 |
| 回答只有原文卡/业务4006 | 没配置 `LLM_API_KEY`+`LLM_MODEL` 或上游失败；配置后 `/health.llm_mode` 应为 `llm`。 |
| 回答总说效力未核实 | 这是当前演示语料真实状态；不要改成现行。需要真实依据请提供正式文件。 |
| 匹配显示部分条件 | 规则未完整覆盖（3份可匹配文档亦不完整）；等待业务方逐条复核，不能自动补批。 |
| 改demo后库没变 | 库是`data/app.db`；demo只是初始种子。通过管理员上传/重解析或换新文件走受控重建，不要直接覆盖原库。 |
| `dist` exe还能直接用吗 | 本轮已重新生成并验证（104.4 MB，`verify_exe`三场景/7页UI/82项清单通过）。`dist/` 不入Git，克隆后需自行 `tools/build_exe.py`；旧R24前包已备份`.build/dist-prev-r24-20261218`，不要再用。 |

## 4. 比赛交付相关未闭环（Q5 暂不处理）

- 真实评测是25/25（18份逐问+7特殊场景），但只是小样本自动判定，不夸大为通用正确率。
- 用户口述2分34秒AI修复视频未在会话/工作区提供，未核验格式/时长/内容/拼接；不要求重录已合规的视频，但当前不能写“视频合规已完成”。
- 原始AI对话截图/录屏证据缺；原有Prompt链为整理稿，不能伪造原始截图；最终官方要求/截止以用户最新通知为准，项目内只有转述。
- 因此最终交付结论是**有条件交付**（详见 R24-H），不是“全部官方要求已无条件符合”。
