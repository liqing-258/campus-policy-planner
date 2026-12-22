"""R35：政策正文/检索稿/答案中不出现示例大学、AI 撰写、虚构政策等模板宣称。"""

from __future__ import annotations

import json
from pathlib import Path

from tools.r35_clean_policy_text import clean_answer_text, clean_policy_text

ROOT = Path(__file__).resolve().parent.parent
BANNED = ("示例大学", "演示语料", "AI 撰写", "AI撰写", "虚构政策", "AI生成", "非正式政策",
          "不是任何真实院校", "不作为实际", "不作为办事依据", "【资料性质】", "课程项目")


def _hits(text: str) -> list[str]:
    return [x for x in BANNED if x in text]


def test_clean_policy_text_removes_boilerplate_only_and_is_idempotent():
    old = ("示例大学校园十佳学生评选办法（2026年版）\n"
           "（演示语料：本办法为示例大学课程项目由 AI 撰写的虚构政策，不是任何真实院校的正式规定，不作为实际评优依据。）\n\n"
           "第一章 总则\n第四条 申请校园十佳学生应当同时具备下列条件：\n（三）上一学年平均学分绩点不低于 3.5；")
    new = clean_policy_text(old)
    assert not _hits(new)
    assert "校园十佳学生评选办法（2026年版）" in new
    assert "第一章 总则" in new and "平均学分绩点不低于 3.5" in new
    assert clean_policy_text(new) == new


def test_clean_answer_removes_parenthetical_and_tail_caveat_but_keeps_conditions():
    old = ("「校园十佳学生」是示例大学（【资料性质】与[3]说明：本办法为示例大学课程项目由 AI 撰写的虚构政策，"
           "不是任何真实院校的正式规定，不作为实际评优依据）的一项荣誉称号。\n\n"
           "评选条件：平均学分绩点不低于 3.5[1]。\n\n"
           "需要特别说明：上述片段均未标注正式发布日期与生效/替代依据，无法确认其是否现行有效，"
           "也不能作为实际办事依据[1]。")
    new = clean_answer_text(old)
    assert not _hits(new) and "未标注正式发布日期" not in new and "无法确认其是否现行有效" not in new
    assert new.startswith("「校园十佳学生」是本校的一项荣誉称号。")
    assert "平均学分绩点不低于 3.5[1]" in new


def test_clean_demo_and_curated_policy_files_have_no_sample_ai_disclaimers():
    for p in (ROOT / "demo").glob("*.md"):
        assert not _hits(p.read_text(encoding="utf-8")), p.name
    curated = list((ROOT / "knowledge" / "curated").glob("*.md"))
    assert len(curated) == 25
    for p in curated:
        assert not _hits(p.read_text(encoding="utf-8")), p.name
    manifest = json.loads((ROOT / "knowledge" / "policy_manifest.json").read_text(encoding="utf-8"))
    assert manifest["totals"] == {"documents": 25, "chunks": 159}
    assert all(not _hits(str(d.get("scope_note") or "")) for d in manifest["documents"])

    # 旧18份pdf/docx的原件标题也已去掉“示例大学”；直接提取文本核对。
    import pymupdf

    for p in (ROOT / "demo").glob("*.pdf"):
        with pymupdf.open(p) as doc:
            text = "\n".join(page.get_text() for page in doc)
            pages = doc.page_count
        assert not _hits(text), p.name
        assert pages > 0
    import docx

    d = docx.Document(ROOT / "demo" / "02-学生事务办理指南.docx")
    assert not _hits("\n".join(p.text for p in d.paragraphs))
