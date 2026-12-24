"""R43：学生画像类型—年级约束、政治面貌、是否有挂科/门数、规则标签与完整性口径。"""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.matching import FIELD_LABELS, VALUE_LABELS, evaluate
from app.recommend import _profile_view
from app.schemas import Profile
from shared.enums import (
    GRADE_MAX_BY_STUDENT_TYPE,
    MATCH_MET,
    MATCH_NOT_MET,
    MATCH_UNKNOWN,
    OP_EQUALS,
    OP_LTE,
    PROFILE_FIELDS,
)


@pytest.mark.parametrize(("student_type", "max_grade"), list(GRADE_MAX_BY_STUDENT_TYPE.items()))
def test_r43_grade_max_matches_student_type(student_type, max_grade):
    p = Profile(student_type=student_type, grade=max_grade)
    assert p.grade == max_grade
    with pytest.raises(ValidationError):
        Profile(student_type=student_type, grade=max_grade + 1)


def test_r43_grade_without_type_or_legacy_keeps_base_range():
    assert Profile(grade=8).grade == 8
    assert Profile(student_type="full_time_undergraduate", grade=8).grade == 8
    assert GRADE_MAX_BY_STUDENT_TYPE["全日制在校本科生"] == 4
    assert GRADE_MAX_BY_STUDENT_TYPE["全日制在校硕士研究生"] == 3


def test_r43_political_status_and_failed_courses_validation():
    for status in ("中共党员", "中共预备党员", "共青团员", "群众"):
        assert Profile(political_status=status).political_status == status
    with pytest.raises(ValidationError):
        Profile(political_status="火星人")
    with pytest.raises(ValidationError):
        Profile(has_failed_courses="maybe")
    # 无挂科：门数空或0均归一为0；有挂科：1–50必填
    assert Profile(has_failed_courses="no").failed_course_count == 0
    assert Profile(has_failed_courses="no", failed_course_count=0).failed_course_count == 0
    assert Profile(has_failed_courses="yes", failed_course_count=1).failed_course_count == 1
    assert Profile(has_failed_courses="yes", failed_course_count=50).failed_course_count == 50
    for bad in (
        {"has_failed_courses": "yes"},
        {"has_failed_courses": "yes", "failed_course_count": 0},
        {"has_failed_courses": "yes", "failed_course_count": 51},
        {"has_failed_courses": "no", "failed_course_count": 2},
        {"failed_course_count": 2},
    ):
        with pytest.raises(ValidationError):
            Profile(**bad)
    assert len(PROFILE_FIELDS) == 12
    assert {"political_status", "has_failed_courses", "failed_course_count"} <= set(PROFILE_FIELDS)


def test_r43_profile_save_roundtrip_and_rejects_inconsistency(client, student_headers):
    url = "/api/v1/student-profile"
    payload = {
        "student_type": "全日制在校硕士研究生", "grade": 3,
        "political_status": "中共预备党员", "has_failed_courses": "yes", "failed_course_count": 2,
    }
    res = client.put(url, headers=student_headers, json=payload)
    assert res.status_code == 200, res.get_data(as_text=True)
    saved = res.get_json()["data"]["profile"]
    assert saved["political_status"] == "中共预备党员"
    assert saved["has_failed_courses"] == "yes" and saved["failed_course_count"] == 2
    again = client.get(url, headers=student_headers).get_json()["data"]["profile"]
    assert again == payload
    # 无挂科：隐藏的门数按0保存并回显，前端可据0/yes/no恢复
    no_fail = client.put(url, headers=student_headers, json={
        "student_type": "全日制在校本科生", "grade": 4,
        "political_status": "共青团员", "has_failed_courses": "no",
    }).get_json()["data"]["profile"]
    assert no_fail["failed_course_count"] == 0
    # 非法组合均由统一契约拒绝，且不覆盖上一条有效画像
    for bad in (
        {"student_type": "全日制在校本科生", "grade": 5},
        {"student_type": "全日制在校硕士研究生", "grade": 4},
        {"political_status": "未知面貌"},
        {"has_failed_courses": "yes"},
        {"has_failed_courses": "yes", "failed_course_count": 0},
        {"has_failed_courses": "no", "failed_course_count": 3},
    ):
        resp = client.put(url, headers=student_headers, json=bad)
        assert resp.status_code == 400 and resp.get_json()["code"] == 1001, (bad, resp.get_json())
    still = client.get(url, headers=student_headers).get_json()["data"]["profile"]
    assert still["has_failed_courses"] == "no" and still["grade"] == 4


def test_r43_matching_labels_and_evaluate_new_fields():
    assert FIELD_LABELS["political_status"] == "政治面貌"
    assert FIELD_LABELS["has_failed_courses"] == "是否有挂科"
    assert FIELD_LABELS["failed_course_count"] == "挂科门数"
    assert VALUE_LABELS["has_failed_courses"] == {"no": "无挂科", "yes": "有挂科"}

    def rule(field, op, expected):
        return SimpleNamespace(field_key=field, operator=op, expected_value=expected,
                               description=f"测试 {field}")

    r = rule("political_status", OP_EQUALS, "共青团员")
    met = evaluate(r, {"political_status": "共青团员"})
    assert met["status"] == MATCH_MET and "政治面貌" in met["rationale"] and "共青团员" in met["rationale"]
    assert evaluate(r, {"political_status": "群众"})["status"] == MATCH_NOT_MET
    assert evaluate(r, {})["status"] == MATCH_UNKNOWN

    r = rule("has_failed_courses", OP_EQUALS, "no")
    ok = evaluate(r, {"has_failed_courses": "no"})
    assert ok["status"] == MATCH_MET and "无挂科" in ok["rationale"] and "no" not in ok["rationale"]
    assert evaluate(r, {"has_failed_courses": "yes"})["status"] == MATCH_NOT_MET
    r = rule("failed_course_count", OP_LTE, "0")
    assert evaluate(r, {"failed_course_count": 0})["status"] == MATCH_MET
    bad = evaluate(r, {"failed_course_count": 2})
    assert bad["status"] == MATCH_NOT_MET and "挂科门数" in bad["rationale"] and "2" in bad["rationale"]


def test_r43_profile_completeness_counts_12_fields_and_old_profile_is_partial():
    import json
    old = {"student_type": "全日制在校本科生", "grade": 2, "gpa": 3.2, "rank_percent": 10,
           "disciplinary_record": "none", "poverty_certified": "no", "major": "计算机",
           "credits_earned": 80, "enrollment_status": "enrolled"}
    def session(profile):
        return SimpleNamespace(id="s1", document_id="d1", created_at=datetime(2026, 12, 24, 12, 0),
                               profile_json=json.dumps(profile, ensure_ascii=False))
    view = _profile_view(session(old), {})
    assert view["total"] == 12 and view["filled"] == 9 and view["completeness"] == 0.75
    assert view["missing_labels"] == ["政治面貌", "是否有挂科", "挂科门数"]
    full = dict(old, political_status="共青团员", has_failed_courses="no", failed_course_count=0)
    v2 = _profile_view(session(full), {})
    assert v2["total"] == 12 and v2["filled"] == 12 and v2["completeness"] == 1.0 and not v2["missing_fields"]
