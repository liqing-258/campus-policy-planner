"""把 demo 奖学金两个版本恢复到 R24-B 的“未核实”元数据。

历史版本（R15 演示）曾把 2026 版固定写成 active/2026-09-01，把 2025 版固定写成
superseded/2025-09-01。项目初期 18 份资料均由 AI 撰写为演示语料，原文没有发布
日期、签发机关、文号或替代条款；把文件名中的年份当成官方生效证据是不成立的。

本脚本只做可核对的演示元数据归一化，不创建新版本、不决定谁现行：
- 两个版本均保持 ``effective_status='unknown'``；
- ``published_at`` / ``academic_year`` / ``supersedes_id`` 为空；
- 将“年版仅来自文件名”写进 `version_label`，将演示语料声明写进 `scope_note`。

用法（只应在确认后的演示库执行；先备份 data/app.db）：
    .venv\\Scripts\\python.exe tools\\seed_demo_versions.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.bootstrap import DEMO_POLICY_NOTE, ensure_documents  # noqa: E402
from app.models import Document, db  # noqa: E402

DEMO = ROOT / "demo"
TARGETS = {
    "01-本科生奖学金评审办法（2025年版）.pdf": ("2025年版（仅文件名标注）", "2025"),
    "01-本科生奖学金评审办法（2026年版）.pdf": ("2026年版（仅文件名标注）", "2026"),
}


def main() -> int:
    if not (DEMO / "01-本科生奖学金评审办法（2025年版）.pdf").exists():
        raise SystemExit("缺少 demo 奖学金样例，请先确认工作目录")
    app = create_app()
    with app.app_context():
        # R24-B：干净复现流程（init_db → seed_demo → 本脚本）此前依赖本脚本
        # 上传两份奖学金样例；现在 bootstrap 统一导入18份，避免新树只有两份。
        if db.session.execute(db.select(Document.id).where(Document.deleted_at.is_(None))).first() is None:
            imported = ensure_documents()
            print(f"[seed] 空知识库已通过 bootstrap 导入 {imported} 份演示语料")
        changed = 0
        found = 0
        for name, (label, _year) in TARGETS.items():
            doc = db.session.execute(
                db.select(Document).where(Document.file_name == name, Document.deleted_at.is_(None))
            ).scalar_one_or_none()
            if doc is None:
                print(f"[skip] 未找到活动文档：{name}")
                continue
            found += 1
            doc.effective_status = "unknown"
            doc.published_at = None
            doc.academic_year = None
            doc.supersedes_id = None
            doc.version_label = label
            doc.scope_note = DEMO_POLICY_NOTE
            changed += 1
        db.session.commit()
        print(f"[ok] 演示语料元数据归一：{changed}/{found} 个奖学金版本改为未核实；未指定任何现行/替代关系")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
