"""R34：新增五个评优评奖项目及政策依据（示例大学虚构演示语料）。

新增：校园十佳学生、优秀共青团员、优秀学生干部、三好学生、优秀毕业生。
每项都有独立 demo 原文、知识库文档/片段、已复核条件规则、指南编目与可检索语料；
并同步生成 knowledge/curated 与 policy_manifest.json 的两个新条目及汇总。

幂等：按标题找文档、按 rule_code 找规则；重复运行只补缺不重复。
用法：
    .venv\\Scripts\\python.exe tools\\add_r34_awards.py
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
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
KN = ROOT / "knowledge"

TOP_TEN = "校园十佳学生申请人"
LEAGUE_MEMBER = "优秀共青团员申请人"
STUDENT_CADRE = "优秀学生干部申请人"
THREE_GOOD = "三好学生申请人"
OUTSTANDING_GRAD = "优秀毕业生申请人"


def _rule(code, rule_type, description, section, quote, *, field=None,
          operator="manual_review", expected=None, target=None,
          required=None, period=None):
    return {
        "rule_code": code, "rule_type": rule_type, "description": description,
        "section": section, "quote": quote, "field_key": field,
        "operator": operator, "expected_value": expected, "target_group": target,
        "required_information": required, "effective_period": period,
    }


POLICIES = [
    {
        "file": "20-校园十佳学生评选办法（2026年版）.md",
        "title": "校园十佳学生评选办法（2026年版）",
        "target": TOP_TEN,
        "rules": [
            _rule("R-1", "eligibility",
                  "申请校园十佳学生须为具有本校正式学籍的全日制在校本科学生。",
                  "第二章 评选条件", "具有本校正式学籍的全日制在校本科学生",
                  field="student_type", operator="contains_any", expected="本科", target=TOP_TEN),
            _rule("R-2", "eligibility", "申请校园十佳学生须为二年级以上（含二年级）学生。",
                  "第二章 评选条件", "二年级以上（含二年级）",
                  field="grade", operator="gte", expected="2", target=TOP_TEN),
            _rule("R-3", "eligibility", "申请校园十佳学生要求上一学年平均学分绩点不低于 3.5。",
                  "第二章 评选条件", "上一学年平均学分绩点不低于 3.5",
                  field="gpa", operator="gte", expected="3.5", target=TOP_TEN, period="上一学年"),
            _rule("R-4", "eligibility",
                  "申请校园十佳学生要求上一学年专业排名百分比位于本专业前 15%。",
                  "第二章 评选条件", "上一学年专业排名百分比位于本专业前 15%",
                  field="rank_percent", operator="lte", expected="15", target=TOP_TEN, period="上一学年"),
            _rule("R-5", "eligibility", "申请校园十佳学生要求上一学年内无纪律处分记录。",
                  "第二章 评选条件", "上一学年内无纪律处分记录",
                  field="disciplinary_record", operator="equals", expected="none",
                  target=TOP_TEN, period="上一学年"),
            _rule("R-6", "material", "申请校园十佳学生须提交校园十佳学生申请表（一式两份）。",
                  "第四章 申请材料与附则", "（一）校园十佳学生申请表（一式两份）",
                  target=TOP_TEN, required="校园十佳学生申请表（一式两份）"),
            _rule("R-7", "material", "申请校园十佳学生须提交上一学年成绩单（须加盖学院公章）。",
                  "第四章 申请材料与附则", "（二）上一学年成绩单（须加盖学院公章）",
                  target=TOP_TEN, required="上一学年成绩单（须加盖学院公章）"),
            _rule("R-8", "material", "申请校园十佳学生须提交上一学年专业排名证明。",
                  "第四章 申请材料与附则", "（三）上一学年专业排名证明",
                  target=TOP_TEN, required="上一学年专业排名证明"),
            _rule("R-9", "material", "申请校园十佳学生须提交个人事迹材料（不超过 1500 字）。",
                  "第四章 申请材料与附则", "（四）个人事迹材料（不超过 1500 字）",
                  target=TOP_TEN, required="个人事迹材料（不超过 1500 字）"),
            _rule("R-10", "material", "申请校园十佳学生可提交相关获奖或志愿服务证明（如有）。",
                  "第四章 申请材料与附则", "（五）相关获奖或志愿服务证明（如有）",
                  target=TOP_TEN, required="相关获奖或志愿服务证明（如有）"),
            _rule("R-11", "deadline",
                  "校园十佳学生每学年秋季学期集中受理一次，申请材料提交截止时间为当年 11 月 10 日 17:00，逾期不再受理。",
                  "第三章 评选程序与时间安排", "申请材料提交截止时间为当年 11 月 10 日 17:00",
                  target=TOP_TEN, expected="当年 11 月 10 日 17:00", period="每学年秋季学期"),
            _rule("R-12", "process",
                  "学生本人提出申请，并向所在学院提交申请材料。",
                  "第三章 评选程序与时间安排", "（一）学生本人提出申请，并向所在学院提交申请材料",
                  target=TOP_TEN),
        ],
    },
    {
        "file": "21-优秀共青团员评选办法（2026年版）.md",
        "title": "优秀共青团员评选办法（2026年版）",
        "target": LEAGUE_MEMBER,
        "rules": [
            _rule("R-1", "eligibility",
                  "申报优秀共青团员须为具有本校正式学籍的全日制在校本科生。",
                  "第二章 评选条件", "具有本校正式学籍的全日制在校本科生",
                  field="student_type", operator="contains_any", expected="本科", target=LEAGUE_MEMBER),
            _rule("R-2", "eligibility",
                  "申报优秀共青团员须为共青团员，团员身份由所在团支部核验。",
                  "第二章 评选条件", "政治面貌为共青团员", target=LEAGUE_MEMBER),
            _rule("R-3", "eligibility", "申报优秀共青团员要求上一学年平均学分绩点不低于 3.0。",
                  "第二章 评选条件", "上一学年平均学分绩点不低于 3.0",
                  field="gpa", operator="gte", expected="3.0", target=LEAGUE_MEMBER, period="上一学年"),
            _rule("R-4", "eligibility", "申报优秀共青团员要求上一学年内无纪律处分记录。",
                  "第二章 评选条件", "上一学年内无纪律处分记录",
                  field="disciplinary_record", operator="equals", expected="none",
                  target=LEAGUE_MEMBER, period="上一学年"),
            _rule("R-5", "eligibility",
                  "申报优秀共青团员须按时参加团组织生活，积极参加志愿服务和社会实践活动，由团支部评议确认。",
                  "第二章 评选条件", "按时参加团组织生活，积极参加志愿服务和社会实践活动",
                  target=LEAGUE_MEMBER),
            _rule("R-6", "material", "申请优秀共青团员须提交优秀共青团员推荐表（一式两份）。",
                  "第四章 申请材料与附则", "（一）优秀共青团员推荐表（一式两份）",
                  target=LEAGUE_MEMBER, required="优秀共青团员推荐表（一式两份）"),
            _rule("R-7", "material", "申请优秀共青团员须提交上一学年成绩单（须加盖学院公章）。",
                  "第四章 申请材料与附则", "（二）上一学年成绩单（须加盖学院公章）",
                  target=LEAGUE_MEMBER, required="上一学年成绩单（须加盖学院公章）"),
            _rule("R-8", "material",
                  "申请优秀共青团员须提交团员身份证明（“智慧团建”系统个人信息页或团员证复印件）。",
                  "第四章 申请材料与附则",
                  "（三）团员身份证明（“智慧团建”系统个人信息页或团员证复印件）",
                  target=LEAGUE_MEMBER, required="团员身份证明（“智慧团建”系统个人信息页或团员证复印件）"),
            _rule("R-9", "material", "申请优秀共青团员须提交个人事迹材料（不超过 1000 字）。",
                  "第四章 申请材料与附则", "（四）个人事迹材料（不超过 1000 字）",
                  target=LEAGUE_MEMBER, required="个人事迹材料（不超过 1000 字）"),
            _rule("R-10", "material", "申请优秀共青团员可提交志愿服务时长证明（如有）。",
                  "第四章 申请材料与附则", "（五）志愿服务时长证明（如有）",
                  target=LEAGUE_MEMBER, required="志愿服务时长证明（如有）"),
            _rule("R-11", "deadline",
                  "优秀共青团员每学年春季学期集中受理一次，申请材料提交截止时间为当年 4 月 20 日 17:00，逾期不再受理。",
                  "第三章 评选程序与时间安排", "申请材料提交截止时间为当年 4 月 20 日 17:00",
                  target=LEAGUE_MEMBER, expected="当年 4 月 20 日 17:00", period="每学年春季学期"),
            _rule("R-12", "process",
                  "团员本人向所在团支部提出申请，并提交申请材料。",
                  "第三章 评选程序与时间安排", "（一）团员本人向所在团支部提出申请，并提交申请材料",
                  target=LEAGUE_MEMBER),
        ],
    },
    {
        "file": "22-优秀学生干部评选办法（2026年版）.md",
        "title": "优秀学生干部评选办法（2026年版）",
        "target": STUDENT_CADRE,
        "rules": [
            _rule("R-1", "eligibility",
                  "申报优秀学生干部须为具有本校正式学籍的全日制在校本科生。",
                  "第二章 评选条件", "具有本校正式学籍的全日制在校本科生",
                  field="student_type", operator="contains_any", expected="本科", target=STUDENT_CADRE),
            _rule("R-2", "eligibility",
                  "申报优秀学生干部须截至申报时担任班级、团支部或校院两级团学组织学生干部满一学年。",
                  "第二章 评选条件", "截至申报时，担任班级、团支部或校院两级团学组织学生干部满一学年",
                  target=STUDENT_CADRE),
            _rule("R-3", "eligibility", "申报优秀学生干部要求上一学年平均学分绩点不低于 3.0。",
                  "第二章 评选条件", "上一学年平均学分绩点不低于 3.0",
                  field="gpa", operator="gte", expected="3.0", target=STUDENT_CADRE, period="上一学年"),
            _rule("R-4", "eligibility", "申报优秀学生干部要求上一学年内无纪律处分记录。",
                  "第二章 评选条件", "上一学年内无纪律处分记录",
                  field="disciplinary_record", operator="equals", expected="none",
                  target=STUDENT_CADRE, period="上一学年"),
            _rule("R-5", "eligibility", "申报优秀学生干部要求学生干部工作考核结果为合格及以上。",
                  "第二章 评选条件", "学生干部工作考核结果为合格及以上", target=STUDENT_CADRE),
            _rule("R-6", "material", "申请优秀学生干部须提交优秀学生干部推荐表（一式两份）。",
                  "第四章 申请材料与附则", "（一）优秀学生干部推荐表（一式两份）",
                  target=STUDENT_CADRE, required="优秀学生干部推荐表（一式两份）"),
            _rule("R-7", "material", "申请优秀学生干部须提交上一学年成绩单（须加盖学院公章）。",
                  "第四章 申请材料与附则", "（二）上一学年成绩单（须加盖学院公章）",
                  target=STUDENT_CADRE, required="上一学年成绩单（须加盖学院公章）"),
            _rule("R-8", "material", "申请优秀学生干部须提交学生干部任职证明及工作考核结果。",
                  "第四章 申请材料与附则", "（三）学生干部任职证明及工作考核结果",
                  target=STUDENT_CADRE, required="学生干部任职证明及工作考核结果"),
            _rule("R-9", "material", "申请优秀学生干部须提交个人工作事迹材料（不超过 1000 字）。",
                  "第四章 申请材料与附则", "（四）个人工作事迹材料（不超过 1000 字）",
                  target=STUDENT_CADRE, required="个人工作事迹材料（不超过 1000 字）"),
            _rule("R-10", "material", "申请优秀学生干部可提交相关获奖证明（如有）。",
                  "第四章 申请材料与附则", "（五）相关获奖证明（如有）",
                  target=STUDENT_CADRE, required="相关获奖证明（如有）"),
            _rule("R-11", "deadline",
                  "优秀学生干部每学年秋季学期集中受理一次，申请材料提交截止时间为当年 10 月 25 日 17:00，逾期不再受理。",
                  "第三章 评选程序与时间安排", "申请材料提交截止时间为当年 10 月 25 日 17:00",
                  target=STUDENT_CADRE, expected="当年 10 月 25 日 17:00", period="每学年秋季学期"),
            _rule("R-12", "process",
                  "学生本人提出申请，并向所在班级、团支部或任职组织提交申请材料。",
                  "第三章 评选程序与时间安排",
                  "（一）学生本人提出申请，并向所在班级、团支部或任职组织提交申请材料",
                  target=STUDENT_CADRE),
        ],
    },
    {
        "file": "23-三好学生评选办法（2026年版）.md",
        "title": "三好学生评选办法（2026年版）",
        "target": THREE_GOOD,
        "rules": [
            _rule("R-1", "eligibility",
                  "申请三好学生须为具有本校正式学籍的全日制在校本科学生。",
                  "第二章 评选条件", "具有本校正式学籍的全日制在校本科学生",
                  field="student_type", operator="contains_any", expected="本科", target=THREE_GOOD),
            _rule("R-2", "eligibility", "申请三好学生要求上一学年平均学分绩点不低于 3.3。",
                  "第二章 评选条件", "上一学年平均学分绩点不低于 3.3",
                  field="gpa", operator="gte", expected="3.3", target=THREE_GOOD, period="上一学年"),
            _rule("R-3", "eligibility",
                  "申请三好学生要求上一学年专业排名百分比位于本专业前 20%。",
                  "第二章 评选条件", "上一学年专业排名百分比位于本专业前 20%",
                  field="rank_percent", operator="lte", expected="20", target=THREE_GOOD, period="上一学年"),
            _rule("R-4", "eligibility", "申请三好学生要求上一学年内无纪律处分记录。",
                  "第二章 评选条件", "上一学年内无纪律处分记录",
                  field="disciplinary_record", operator="equals", expected="none",
                  target=THREE_GOOD, period="上一学年"),
            _rule("R-5", "material", "申请三好学生须提交三好学生申请表（一式两份）。",
                  "第四章 申请材料与附则", "（一）三好学生申请表（一式两份）",
                  target=THREE_GOOD, required="三好学生申请表（一式两份）"),
            _rule("R-6", "material", "申请三好学生须提交上一学年成绩单（须加盖学院公章）。",
                  "第四章 申请材料与附则", "（二）上一学年成绩单（须加盖学院公章）",
                  target=THREE_GOOD, required="上一学年成绩单（须加盖学院公章）"),
            _rule("R-7", "material", "申请三好学生须提交上一学年专业排名证明。",
                  "第四章 申请材料与附则", "（三）上一学年专业排名证明",
                  target=THREE_GOOD, required="上一学年专业排名证明"),
            _rule("R-8", "material", "申请三好学生须提交个人总结（不超过 800 字）。",
                  "第四章 申请材料与附则", "（四）个人总结（不超过 800 字）",
                  target=THREE_GOOD, required="个人总结（不超过 800 字）"),
            _rule("R-9", "material", "申请三好学生可提交相关获奖证明（如有）。",
                  "第四章 申请材料与附则", "（五）相关获奖证明（如有）",
                  target=THREE_GOOD, required="相关获奖证明（如有）"),
            _rule("R-10", "deadline",
                  "三好学生每学年秋季学期集中受理一次，申请材料提交截止时间为当年 10 月 15 日 17:00，逾期不再受理。",
                  "第三章 评选程序与时间安排", "申请材料提交截止时间为当年 10 月 15 日 17:00",
                  target=THREE_GOOD, expected="当年 10 月 15 日 17:00", period="每学年秋季学期"),
            _rule("R-11", "process",
                  "学生本人提出申请，并向所在班级提交申请材料。",
                  "第三章 评选程序与时间安排", "（一）学生本人提出申请，并向所在班级提交申请材料",
                  target=THREE_GOOD),
        ],
    },
    {
        "file": "24-优秀毕业生评选办法（2026年版）.md",
        "title": "优秀毕业生评选办法（2026年版）",
        "target": OUTSTANDING_GRAD,
        "rules": [
            _rule("R-1", "eligibility",
                  "申报优秀毕业生须为具有本校正式学籍的全日制在校本科应届毕业生。",
                  "第二章 评选条件", "具有本校正式学籍的全日制在校本科应届毕业生",
                  field="student_type", operator="contains_any", expected="本科", target=OUTSTANDING_GRAD),
            _rule("R-2", "eligibility", "申报优秀毕业生须为四年级本科生。",
                  "第二章 评选条件", "四年级本科生",
                  field="grade", operator="gte", expected="4", target=OUTSTANDING_GRAD),
            _rule("R-3", "eligibility", "申报优秀毕业生要求在校期间平均学分绩点不低于 3.3。",
                  "第二章 评选条件", "在校期间平均学分绩点不低于 3.3",
                  field="gpa", operator="gte", expected="3.3", target=OUTSTANDING_GRAD, period="在校期间"),
            _rule("R-4", "eligibility", "申报优秀毕业生要求在校期间无纪律处分记录。",
                  "第二章 评选条件", "在校期间无纪律处分记录",
                  field="disciplinary_record", operator="equals", expected="none",
                  target=OUTSTANDING_GRAD, period="在校期间"),
            _rule("R-5", "eligibility",
                  "申报优秀毕业生须能在规定学制内按期毕业并取得学士学位，由教务部门审核确认。",
                  "第二章 评选条件", "能在规定学制内按期毕业并取得学士学位", target=OUTSTANDING_GRAD),
            _rule("R-6", "material", "申请优秀毕业生须提交优秀毕业生申请表（一式两份）。",
                  "第四章 申请材料与附则", "（一）优秀毕业生申请表（一式两份）",
                  target=OUTSTANDING_GRAD, required="优秀毕业生申请表（一式两份）"),
            _rule("R-7", "material", "申请优秀毕业生须提交在校期间成绩单（须加盖学院公章）。",
                  "第四章 申请材料与附则", "（二）在校期间成绩单（须加盖学院公章）",
                  target=OUTSTANDING_GRAD, required="在校期间成绩单（须加盖学院公章）"),
            _rule("R-8", "material", "申请优秀毕业生须提交校级及以上获奖证书复印件。",
                  "第四章 申请材料与附则", "（三）校级及以上获奖证书复印件",
                  target=OUTSTANDING_GRAD, required="校级及以上获奖证书复印件"),
            _rule("R-9", "material", "申请优秀毕业生须提交个人事迹材料（不超过 1200 字）。",
                  "第四章 申请材料与附则", "（四）个人事迹材料（不超过 1200 字）",
                  target=OUTSTANDING_GRAD, required="个人事迹材料（不超过 1200 字）"),
            _rule("R-10", "material",
                  "申请优秀毕业生可提交毕业生就业去向登记表或升学录取证明（如有）。",
                  "第四章 申请材料与附则", "（五）毕业生就业去向登记表或升学录取证明（如有）",
                  target=OUTSTANDING_GRAD, required="毕业生就业去向登记表或升学录取证明（如有）"),
            _rule("R-11", "deadline",
                  "优秀毕业生每学年春季学期集中受理一次，申请材料提交截止时间为当年 5 月 20 日 17:00，逾期不再受理。",
                  "第三章 评选程序与时间安排", "申请材料提交截止时间为当年 5 月 20 日 17:00",
                  target=OUTSTANDING_GRAD, expected="当年 5 月 20 日 17:00", period="每学年春季学期"),
            _rule("R-12", "process",
                  "学生本人提出申请，并向所在学院提交申请材料。",
                  "第三章 评选程序与时间安排", "（一）学生本人提出申请，并向所在学院提交申请材料",
                  target=OUTSTANDING_GRAD),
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
    raise SystemExit(f"找不到规则引文：{doc_id} / {section} / {quote[:50]}")


def apply_policies() -> dict[str, int]:
    """把五份新政策及其规则补齐到当前 app 数据库；不写 manifest/curated。"""
    settings = current_settings()
    admin = db.session.execute(
        db.select(User).where(User.role == "admin").order_by(User.created_at)
    ).scalars().first()
    if admin is None:
        raise SystemExit("缺少管理员账号，无法写入演示政策")

    added_docs = 0
    added_rules = 0
    for spec in POLICIES:
        rules_here = 0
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
            added_docs += 1
            print(f"[add] {doc.title} · {doc.id} · {doc.chunk_count} chunks")
        else:
            print(f"[skip] {doc.title} · {doc.id} · 已存在")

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
            added_rules += 1
            rules_here += 1
        db.session.commit()
        print(f"[rules] {doc.title} · 本次新增 {rules_here} 条")
    return {"documents": added_docs, "rules": added_rules}


def sync_knowledge_files() -> int:
    """为新增 5 份政策写 curated 检索稿并补进 policy_manifest（不重写旧条目）。"""
    manifest_path = KN / "policy_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing_ids = {d["document_id"] for d in manifest["documents"]}
    (KN / "curated").mkdir(parents=True, exist_ok=True)
    added = 0
    for spec in POLICIES:
        doc = db.session.execute(
            db.select(Document).where(Document.title == spec["title"])
        ).scalars().one()
        if doc.id in existing_ids:
            continue
        chunks = db.session.execute(
            db.select(DocumentChunk)
            .where(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index)
        ).scalars().all()
        source = DEMO / spec["file"]
        slug = source.stem
        rel_curated = f"knowledge/curated/{slug}.md"
        lines = [
            f"# {doc.title}（规范化检索稿）", "",
            "> 由当前 `document_chunks` 直接导出；原始文件未改。",
            f"> 原件：`demo/{doc.file_name}` ｜ SHA-256：`{doc.file_hash}`",
            f"> 文档 ID：`{doc.id}` ｜ 效力：**未核实（unknown）** ｜ 版本标签：{doc.version_label or '原文未载明'}",
            f"> 说明：{DEMO_POLICY_NOTE}",
            "> 本稿只清除 PDF 页脚、合并版式换行拆开的数字；可能存在的原文冲突/错误仍保留，见 `knowledge/policy_issues.json`。",
            "",
        ]
        for c in chunks:
            loc = f"第{c.page_number}页" if c.page_number else "无可靠页码（DOCX，按章节）"
            lines += [
                f"<!-- chunk_index={c.chunk_index} page={c.page_number} section={c.section_title or ''} -->",
                f"## chunk {c.chunk_index} · {loc} · {c.section_title or '未分节'}", "",
                c.content, "",
            ]
        (ROOT / rel_curated).write_text("\n".join(lines), encoding="utf-8")
        manifest["documents"].append({
            "document_id": doc.id, "source_file": f"demo/{doc.file_name}",
            "curated_file": rel_curated, "sha256": doc.file_hash,
            "bytes": doc.file_size, "file_type": doc.file_type, "title": doc.title,
            "version_label": doc.version_label, "effective_status": doc.effective_status,
            "published_at": None, "academic_year": None, "supersedes_id": None,
            "source_kind": "ai_generated_demo", "scope_note": doc.scope_note,
            "chunks": len(chunks),
            "pages": max((c.page_number or 0 for c in chunks), default=None) or None,
        })
        existing_ids.add(doc.id)
        added += 1
    manifest["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest["note"] = (
        "25 份均为 AI 撰写、用于演示与满足系统功能需求的虚构示例大学语料，不是正式政策。"
        "R29 新增两份可匹配政策后共 20 份；R34 新增校园十佳学生、优秀共青团员、优秀学生干部、"
        "三好学生、优秀毕业生五份评优评奖政策后共 25 份。"
    )
    manifest["totals"] = {
        "documents": len(manifest["documents"]),
        "chunks": sum(int(d.get("chunks", 0)) for d in manifest["documents"]),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[manifest] appended {added} · totals {manifest['totals']}")
    return added


def main() -> int:
    app = create_app()
    with app.app_context():
        from app.models import ensure_columns
        ensure_columns()
        result = apply_policies()
        sync_knowledge_files()
        print(f"[done] {result}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
