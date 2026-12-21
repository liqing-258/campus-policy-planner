"""R31：学生资料（学籍基本资料）与资格匹配画像分开保存。"""

from __future__ import annotations

from app.models import AuditLog, StudentProfile, StudentRecord, db


FULL_RECORD = {
    "full_name": "测试同学",
    "student_no": "20240001",
    "gender": "女",
    "grade": "2024级",
    "enrollment_year": 2024,
    "college": "计算机与信息工程学院",
    "major": "计算机科学与技术",
    "class_name": "2024级计算机1班",
    "hometown": "江苏省南京市",
    "political_status": "共青团员",
    "birth_date": "2006-05-20",
}


def test_student_record_roundtrip_is_separate_from_profile(app, client, student_headers):
    empty = client.get("/api/v1/student-record", headers=student_headers).get_json()
    assert empty["code"] == 0
    assert empty["data"] == {"record": {}, "updated_at": None, "updated_by": None}

    # 先保存资格匹配画像；保存学生资料不得改它，也不得把它并进学生资料
    profile = client.put(
        "/api/v1/student-profile", headers=student_headers,
        json={"gpa": 3.25, "grade": 2, "major": "软件工程"},
    ).get_json()
    assert profile["code"] == 0
    saved = client.put("/api/v1/student-record", headers=student_headers, json=FULL_RECORD).get_json()
    assert saved["code"] == 0, saved
    rec = saved["data"]["record"]
    assert rec["full_name"] == "测试同学"
    assert rec["student_no"] == "20240001"
    assert rec["enrollment_year"] == 2024
    assert rec["birth_date"] == "2006-05-20"
    assert rec["political_status"] == "共青团员"
    assert rec["grade"] == "2024级"
    assert rec["major"] == "计算机科学与技术"
    assert saved["data"]["updated_at"]
    assert "gpa" not in rec and "rank_percent" not in rec

    again = client.get("/api/v1/student-record", headers=student_headers).get_json()["data"]
    assert again["record"]["class_name"] == "2024级计算机1班"
    assert again["record"]["hometown"] == "江苏省南京市"
    # 两张表互不影响
    prof = client.get("/api/v1/student-profile", headers=student_headers).get_json()["data"]
    assert prof["profile"] == {"gpa": 3.25, "grade": 2, "major": "软件工程"}
    assert "full_name" not in prof["profile"] and "student_no" not in prof["profile"]
    with app.app_context():
        rec_row = db.session.execute(db.select(StudentRecord)).scalar_one()
        prof_row = db.session.get(StudentProfile, rec_row.user_id)
        assert prof_row is not None and rec_row is not prof_row
        assert db.session.query(AuditLog).filter(AuditLog.action == "student_record.update").count() == 1

    # PUT 是整张表单保存：只传姓名的下一次请求会按空值清除其余项
    partial = client.put(
        "/api/v1/student-record", headers=student_headers, json={"full_name": "新姓名"}
    ).get_json()
    assert partial["code"] == 0
    assert partial["data"]["record"] == {"full_name": "新姓名"}


def test_student_record_validation_and_blank_rejection(app, client, student_headers):
    for payload in (
        {},
        {"full_name": "   ", "student_no": "  "},
        {"political_status": "中共预备党员"},
        {"gender": "未知选项"},
        {"enrollment_year": 1800},
        {"birth_date": "2999-01-01"},
        {"full_name": "张三", "unexpected": "x"},
    ):
        body = client.put("/api/v1/student-record", headers=student_headers, json=payload).get_json()
        assert body["code"] == 1001, (payload, body)
    # 全空拒绝不落库
    assert client.get("/api/v1/student-record", headers=student_headers).get_json()["data"]["record"] == {}
    with app.app_context():
        assert db.session.query(StudentRecord).count() == 0


def test_student_record_requires_student_identity(app, client, admin_headers):
    assert client.get("/api/v1/student-record").status_code == 401
    denied_get = client.get("/api/v1/student-record", headers=admin_headers)
    denied_put = client.put(
        "/api/v1/student-record", headers=admin_headers, json={"full_name": "管理员"}
    )
    assert denied_get.status_code == 403 and denied_put.status_code == 403
    assert denied_get.get_json()["code"] == 3002
    with app.app_context():
        assert db.session.query(StudentRecord).count() == 0
