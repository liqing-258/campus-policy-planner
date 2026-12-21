"""R29：新增两份可做资格匹配的演示政策，并给它们写入已复核条件与办理规则。

背景：资格匹配下拉原先只有 3 份有已复核条件的政策。R29 增补
《优秀学生标兵评选办法（2026年版）》和《校级助学金评审办法（2026年版）》
两份示例大学演示语料；原文文件放在 `demo/`，同时可被校园事务指南按
`doc_key` 解析。注意：两份文件仍是 AI 撰写的演示语料，不是正式政策。

幂等：按标题找文档，按 `rule_code` 找规则；重复运行只补缺、不重复插入。
用法：
    .venv\\Scripts\\python.exe tools\\add_r29_policies.py
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.bootstrap import DEMO_POLICY_NOTE  # noqa: E402
from app.contract import new_ulid  # noqa: E402
from app.documents import _parse_and_index  # noqa: E402
from app.models import Document, DocumentChunk, PolicyRule, User, db  # noqa: E402
from app.runtime import current_settings  # noqa: E402

DEMO = ROOT / "demo"


def _rule(code, rule_type, description, section, quote, *, field=None,
          operator="manual_review", expected=None, target=None,
          required=None, period=None):
    return {
        "rule_code": code, "rule_type": rule_type, "description": description,
        "section": section, "quote": quote, "field_key": field,
        "operator": operator, "expected_value": expected, "target_group": target,
        "required_information": required, "effective_period": period,
    }


MODEL = "优秀学生标兵申请人"
SCHOOL_GRANT = "校级助学金申请人"

POLICIES = [
    {
        "file": "18-优秀学生标兵评选办法（2026年版）.md",
        "title": "优秀学生标兵评选办法（2026年版）",
        "rules": [
            _rule("R-1", "eligibility",
                  "申请优秀学生标兵须为全日制在校本科二年级以上（含二年级）学生。",
                  "第二章 评选条件", "全日制在校本科二年级以上（含二年级）学生",
                  field="grade", operator="gte", expected="2", target=MODEL),
            _rule("R-2", "eligibility",
                  "申请优秀学生标兵要求上一学年平均学分绩点不低于 3.7。",
                  "第二章 评选条件", "上一学年平均学分绩点不低于 3.7",
                  field="gpa", operator="gte", expected="3.7", target=MODEL,
                  period="上一学年"),
            _rule("R-3", "eligibility",
                  "申请优秀学生标兵要求上一学年综合素质测评成绩位于本专业前 10%。",
                  "第二章 评选条件", "上一学年综合素质测评成绩位于本专业前 10%",
                  field="rank_percent", operator="lte", expected="10", target=MODEL,
                  period="上一学年"),
            _rule("R-4", "eligibility",
                  "申请优秀学生标兵要求上一学年内无纪律处分记录。",
                  "第二章 评选条件", "上一学年内无纪律处分记录",
                  field="disciplinary_record", operator="equals", expected="none",
                  target=MODEL, period="上一学年"),
            _rule("R-5", "material",
                  "申请优秀学生标兵须提交优秀学生标兵申请表（一式两份）。",
                  "第四章 申请材料与附则", "（一）优秀学生标兵申请表（一式两份）",
                  target=MODEL, required="优秀学生标兵申请表（一式两份）"),
            _rule("R-6", "material",
                  "申请优秀学生标兵须提交上一学年成绩单（须加盖学院公章）。",
                  "第四章 申请材料与附则", "（二）上一学年成绩单（须加盖学院公章）",
                  target=MODEL, required="上一学年成绩单（须加盖学院公章）"),
            _rule("R-7", "material",
                  "申请优秀学生标兵须提交上一学年综合素质测评成绩及专业排名证明。",
                  "第四章 申请材料与附则", "（三）上一学年综合素质测评成绩及专业排名证明",
                  target=MODEL, required="上一学年综合素质测评成绩及专业排名证明"),
            _rule("R-8", "material",
                  "申请优秀学生标兵须提交个人事迹材料（不超过 1500 字）。",
                  "第四章 申请材料与附则", "（四）个人事迹材料（不超过 1500 字）",
                  target=MODEL, required="个人事迹材料（不超过 1500 字）"),
            _rule("R-9", "deadline",
                  "优秀学生标兵每学年秋季学期集中受理一次，申请材料提交截止时间为当年 10 月 20 日 17:00，逾期不再受理。",
                  "第三章 评选程序与时间安排", "申请材料提交截止时间为当年 10 月 20 日 17:00",
                  target=MODEL, expected="当年 10 月 20 日 17:00", period="每学年秋季学期"),
            _rule("R-10", "process",
                  "学生本人提出申请，经所在班级民主评议后向学院提交材料。",
                  "第三章 评选程序与时间安排",
                  "（一）学生本人提出申请，经所在班级民主评议后向学院提交材料",
                  target=MODEL),
        ],
    },
    {
        "file": "19-校级助学金评审办法（2026年版）.md",
        "title": "校级助学金评审办法（2026年版）",
        "rules": [
            _rule("R-1", "eligibility",
                  "申请校级助学金须为具有本校正式学籍的全日制在校本科学生。",
                  "第二章 申请条件与资助标准", "具有本校正式学籍的全日制在校本科学生",
                  field="student_type", operator="contains_any", expected="本科",
                  target=SCHOOL_GRANT),
            _rule("R-2", "eligibility",
                  "申请校级助学金要求学籍状态为在籍在读。",
                  "第二章 申请条件与资助标准", "学籍状态为在籍在读",
                  field="enrollment_status", operator="equals", expected="enrolled",
                  target=SCHOOL_GRANT),
            _rule("R-3", "eligibility",
                  "申请校级助学金须经学校认定，当前学年为家庭经济困难学生。",
                  "第二章 申请条件与资助标准",
                  "经学校家庭经济困难学生认定程序认定，当前学年为家庭经济困难学生",
                  field="poverty_certified", operator="equals", expected="yes",
                  target=SCHOOL_GRANT),
            _rule("R-4", "eligibility",
                  "申请校级助学金要求学年内无纪律处分记录。",
                  "第二章 申请条件与资助标准", "学年内无纪律处分记录",
                  field="disciplinary_record", operator="equals", expected="none",
                  target=SCHOOL_GRANT),
            _rule("R-5", "material",
                  "申请校级助学金须提交校级助学金申请表（一式两份）。",
                  "第四章 申请材料与附则", "（一）校级助学金申请表（一式两份）",
                  target=SCHOOL_GRANT, required="校级助学金申请表（一式两份）"),
            _rule("R-6", "material",
                  "申请校级助学金须提交上一学年成绩单（须加盖学院公章）。",
                  "第四章 申请材料与附则", "（二）上一学年成绩单（须加盖学院公章）",
                  target=SCHOOL_GRANT, required="上一学年成绩单（须加盖学院公章）"),
            _rule("R-7", "material",
                  "申请校级助学金须提交家庭经济困难学生认定结果告知书。",
                  "第四章 申请材料与附则", "（三）家庭经济困难学生认定结果告知书",
                  target=SCHOOL_GRANT, required="家庭经济困难学生认定结果告知书"),
            _rule("R-8", "material",
                  "申请校级助学金须提交个人申请书（不少于 500 字）。",
                  "第四章 申请材料与附则", "（四）个人申请书（不少于 500 字）",
                  target=SCHOOL_GRANT, required="个人申请书（不少于 500 字）"),
            _rule("R-9", "deadline",
                  "校级助学金每学年秋季学期集中受理一次，申请材料提交截止时间为当年 9 月 25 日 17:00，逾期不再受理。",
                  "第三章 申请与评审程序", "申请材料提交截止时间为当年 9 月 25 日 17:00",
                  target=SCHOOL_GRANT, expected="当年 9 月 25 日 17:00", period="每学年秋季学期"),
            _rule("R-10", "process",
                  "学生本人提出申请，并向所在学院提交申请材料。",
                  "第三章 申请与评审程序", "（一）学生本人提出申请，并向所在学院提交申请材料",
                  target=SCHOOL_GRANT),
        ],
    },
]

_WS = re.compile(r"\s+")


def _squash(value: str) -> str:
    return _WS.sub("", value)


def _find_chunk(doc_id: str, section: str, quote: str) -> DocumentChunk:
    chunks = db.session.execute(
        db.select(DocumentChunk).where(
            DocumentChunk.document_id == doc_id,
            DocumentChunk.section_title == section,
        )
    ).scalars().all()
    needle = _squash(quote)
    for chunk in chunks:
        if needle in _squash(chunk.content):
            return chunk
    raise SystemExit(f"找不到规则引文：{section} / {quote[:40]}")


def main() -> int:
    app = create_app()
    with app.app_context():
        from app.models import ensure_columns
        ensure_columns()
        settings = current_settings()
        admin = db.session.execute(
            db.select(User).where(User.role == "admin").order_by(User.created_at)
        ).scalars().first()
        if admin is None:
            raise SystemExit("缺少管理员账号，无法写入演示政策")

        for spec in POLICIES:
            doc = db.session.execute(
                db.select(Document).where(Document.title == spec["title"])
            ).scalars().first()
            if doc is None:
                source = DEMO / spec["file"]
                content = source.read_bytes()
                settings.upload_dir.mkdir(parents=True, exist_ok=True)
                stored_name = f"{new_ulid()}.md"
                (settings.upload_dir / stored_name).write_bytes(content)
                doc = Document(
                    id=new_ulid(), title=spec["title"], file_name=spec["file"],
                    stored_name=stored_name, file_type="md", file_size=len(content),
                    file_hash=hashlib.sha256(content).hexdigest(),
                    academic_year=None, published_at=None,
                    version_label="2026年版（仅文件名标注）",
                    effective_status="unknown", is_final_version=False,
                    scope_note=DEMO_POLICY_NOTE, parse_status="uploaded",
                    uploader_id=admin.id,
                )
                db.session.add(doc)
                db.session.commit()
                _parse_and_index(doc, settings)
                print(f"[add] {doc.title} · {doc.id} · {doc.chunk_count} chunks")
            else:
                print(f"[skip] {doc.title} · {doc.id} · 已存在")

            added = 0
            for rule in spec["rules"]:
                exists = db.session.execute(
                    db.select(PolicyRule.id).where(
                        PolicyRule.document_id == doc.id,
                        PolicyRule.rule_code == rule["rule_code"],
                    )
                ).first()
                if exists:
                    continue
                chunk = _find_chunk(doc.id, rule["section"], rule["quote"])
                db.session.add(PolicyRule(
                    id=new_ulid(), document_id=doc.id, chunk_id=chunk.id,
                    rule_code=rule["rule_code"], rule_type=rule["rule_type"],
                    description=rule["description"], target_group=rule["target_group"],
                    field_key=rule["field_key"], operator=rule["operator"],
                    expected_value=rule["expected_value"],
                    required_information=rule["required_information"],
                    effective_period=rule["effective_period"],
                    page_or_section=rule["section"],
                    original_quote=rule["quote"], quote_verified=1,
                    extraction_status="verified", review_status="approved",
                    confidence="high",
                ))
                added += 1
            db.session.commit()
            print(f"[rules] {doc.title} · 新增 {added} 条")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
