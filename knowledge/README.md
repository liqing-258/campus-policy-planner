# knowledge — 政策检索辅助层（R24-B）

本目录是 18 份演示政策的**可追溯辅助材料**，不是新增的官方政策，也不替代 `demo/` 原件。

| 文件 | 用途 |
| --- | --- |
| `policy_manifest.json` | 18 份演示语料的审计清单：SHA-256、原文件、规范化稿、DB 文档 ID、版本标签、效力状态、chunk 数 |
| `policy_issues.json` | 24 条首轮发现的问题/冲突，均标记 `pending`；未经制文方/业务负责人确认不得 resolves |
| `curated/*.md` | 从实际入库 chunks 导出的规范化检索稿；保留页码/chunk/章节锚点与所有原文疑点 |

## 数据层

1. `demo/` 原件：不修改、不覆盖；SHA-256 与备份见 `.build/r24b-backup-*/ORIGINAL_SHA256.txt`（备份为本地运行产物，不入库）。
2. `knowledge/`：供评审、审核和追溯的辅助层（本目录）。
3. `data/app.db → document_chunks`：实际检索层。R24-B 只清掉 PDF 页脚与跨行数字断裂，未改政策字词、条件或数字。
4. `embedding`：全为空；当前检索是 BM25，不是向量。

## 重要边界

- 18 份文件都是项目初期由 AI 撰写的“示例大学”演示语料，并非真实院校政策，不能作为实际办事依据。
- 2025/2026 奖学金两版均标为 `unknown`：文件名只能证明目录标签，不能证明发布日期、施行或替代。问现行/最新时必须并列并提示确认。
- 24 条 `policy_issues.json` 争议不是 UI 文案问题，涉及政策原意，不能自动“修好”或自行选定版本。
- 规范化函数是 `app/policy_text.py::normalize_search_text`；入库前、迁移脚本、规范化稿使用同一函数。
