"""资格规则覆盖度说明（R24-C，回应 Q3）。

三态求值只说明“已复核的规则里哪些满足”，不自动证明“已经核查了政策中的
每一项申请条件”。R24-A 盘点发现当前 3 份可匹配演示文档存在未覆盖条件：

- 2026 奖学金：只批准了国家励志的 5 个字段，缺中国国籍/全日制本科属性
  与“同一学年未获得国家奖学金”，且校级优秀奖学金条件未启用；
- 推免办法：只批准 GPA 与纪律 2 条，缺应届身份、无不及格课、CET6≥425；
- 助学贷款：只批准 2 条且一条是 manual_review，缺“未办理生源地贷款”等。

在业务方逐条确认并补齐之前，匹配结果必须显示“已核对部分条件的结果”，
不能把 `met` 子集当作完整资格。该映射只说明本项目的演示语料；真实上传的
文档没有经过覆盖审计时，按“未验证”保守标注。
"""

from __future__ import annotations

_PROFILES = {
    "01-本科生奖学金评审办法（2026年版）.pdf": {
        "expected_conditions": 8,
        "missing": [
            "具有中华人民共和国国籍、全日制在校本科的完整适用属性（当前仅核验年级）",
            "同一学年内未获得国家奖学金",
            "校级优秀学生奖学金的 3 项条件尚未纳入当前可匹配范围",
        ],
    },
    "05-推荐免试攻读研究生遴选办法.pdf": {
        "expected_conditions": 5,
        "missing": [
            "纳入国家普通本科招生计划录取的应届毕业生",
            "前六个学期无不及格课程记录",
            "全国大学英语六级考试成绩不低于 425 分",
        ],
    },
    "07-国家助学贷款与勤工助学管理办法.pdf": {
        "expected_conditions": None,
        "missing": [
            "校园地国家助学贷款要求的“未办理生源地贷款”未在已批准规则中校验",
            "生源地贷款的‘家庭经济困难的全日制本专科学生’当前为人工复核，尚未自动判定",
            "勤工助学、临时困难补助、家庭经济困难认定等其他条款未纳入资格匹配",
        ],
    },
}


def coverage_for(file_name: str, approved_conditions: int) -> dict:
    """返回 UI 可直接展示的覆盖度对象；没有审计过的文档不假定完整。"""
    profile = _PROFILES.get(file_name)
    if profile is None:
        return {
            "verified": False,
            "complete": False,
            "expected_conditions": None,
            "approved_conditions": approved_conditions,
            "missing": [],
            "note": (
                f"当前只核对了已复核的 {approved_conditions} 条条件；"
                "尚未完成对原文全部申请条件的覆盖校验，不能据此认定完整资格。"
            ),
        }
    expected = profile["expected_conditions"]
    missing = list(profile["missing"])
    complete = bool(expected is not None and approved_conditions >= expected and not missing)
    if expected is None:
        note = (
            f"当前只核对了 {approved_conditions} 条已复核条件；该办法含多项资助业务，"
            "以下关键条件/业务尚未覆盖，不能据此认定完整资格。"
        )
    else:
        note = (
            f"原文关键条件约 {expected} 项，当前只核对了 {approved_conditions} 条已复核条件；"
            "未覆盖的条件不能当成符合，也不能据此认定完整资格。"
        )
    return {
        "verified": True,
        "complete": complete,
        "expected_conditions": expected,
        "approved_conditions": approved_conditions,
        "missing": missing,
        "note": note,
    }
