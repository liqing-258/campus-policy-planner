"""R24-E 新增管理能力与个人资料的回归测试（Q4）。"""
from __future__ import annotations

from app.contract import new_ulid
from app.models import AuditLog, Document, StudentProfile, User, db


def test_student_saved_profile_roundtrip(client, student_headers):
    empty = client.get("/api/v1/student-profile", headers=student_headers).get_json()
    assert empty["code"] == 0 and empty["data"]["profile"] == {}
    rejected = client.put(
        "/api/v1/student-profile", headers=student_headers, json={},
    ).get_json()
    assert rejected["code"] == 1001
    assert "尚未填写任何信息" in rejected["message"]
    assert client.get("/api/v1/student-profile", headers=student_headers).get_json()["data"]["profile"] == {}
    body = client.put(
        "/api/v1/student-profile", headers=student_headers,
        json={"gpa": 3.25, "grade": 2, "student_type": "全日制在校本科生", "major": "软件工程"},
    ).get_json()
    assert body["code"] == 0
    assert body["data"]["profile"]["gpa"] == 3.25
    assert body["data"]["profile"]["grade"] == 2
    again = client.get("/api/v1/student-profile", headers=student_headers).get_json()["data"]
    assert again["profile"]["major"] == "软件工程"


def test_admin_user_management_and_student_forbidden(app, client, admin_headers, student_headers):
    assert client.get("/api/v1/admin/users", headers=student_headers).status_code == 403
    listing = client.get("/api/v1/admin/users?page=1&page_size=100", headers=admin_headers).get_json()
    assert listing["code"] == 0 and len(listing["data"]["items"]) >= 2
    created = client.post(
        "/api/v1/admin/users", headers=admin_headers,
        json={"username": "r24user", "display_name": "新同学", "role": "student", "password": "secret88"},
    ).get_json()
    assert created["code"] == 0
    uid = created["data"]["id"]
    assert "password" not in created["data"] and "password_hash" not in created["data"]
    changed = client.patch(
        f"/api/v1/admin/users/{uid}", headers=admin_headers,
        json={"display_name": "改名学生", "role": "admin"},
    ).get_json()
    assert changed["data"]["display_name"] == "改名学生" and changed["data"]["role"] == "admin"
    # 当前管理员不能把自己降级（避免演示时唯一管理员把自己锁在门外）
    admin_id = client.get("/api/v1/auth/me", headers=admin_headers).get_json()["data"]["id"]
    denied = client.patch(
        f"/api/v1/admin/users/{admin_id}", headers=admin_headers, json={"role": "student"}
    ).get_json()
    assert denied["code"] == 1001
    with app.app_context():
        assert db.session.get(User, uid).display_name == "改名学生"
        assert db.session.query(AuditLog).filter(AuditLog.action == "admin.user.create").count() == 1


def test_admin_policy_content_review_requires_note_and_persists(
    app, client, admin_headers, student_headers, seeded_policy
):
    listing = client.get("/api/v1/admin/policies/review", headers=admin_headers).get_json()
    assert listing["code"] == 0 and listing["data"]["total"] == 1
    doc_id = seeded_policy
    assert client.patch(
        f"/api/v1/admin/policies/review/{doc_id}", headers=student_headers,
        json={"status": "reviewed", "note": "x"},
    ).status_code == 403
    bad = client.patch(
        f"/api/v1/admin/policies/review/{doc_id}", headers=admin_headers,
        json={"status": "reviewed", "note": ""},
    ).get_json()
    assert bad["code"] == 1001
    ok = client.patch(
        f"/api/v1/admin/policies/review/{doc_id}", headers=admin_headers,
        json={"status": "reviewed", "note": "已对照演示原文核对，非官方效力认定"},
    ).get_json()
    assert ok["code"] == 0
    assert ok["data"]["content_review_status"] == "reviewed"
    assert ok["data"]["content_reviewed_by"]
    with app.app_context():
        row = db.session.get(Document, doc_id)
        assert row.content_review_status == "reviewed"
        assert "演示原文" in row.content_review_note


def test_admin_can_save_student_profile_but_not_admin_profile(
    app, client, admin_headers, student_headers
):
    admin_id = client.get("/api/v1/auth/me", headers=admin_headers).get_json()["data"]["id"]
    wrong = client.put(
        f"/api/v1/admin/student-profiles/{admin_id}", headers=admin_headers,
        json={"gpa": 3.0},
    ).get_json()
    assert wrong["code"] == 1001
    students = client.get("/api/v1/admin/student-profiles", headers=admin_headers).get_json()
    assert students["code"] == 0
    sid = students["data"]["items"][0]["user"]["id"]
    assert client.put(
        f"/api/v1/admin/student-profiles/{sid}", headers=student_headers, json={"gpa": 1.0}
    ).status_code == 403
    assert client.put(
        f"/api/v1/admin/student-profiles/{sid}", headers=admin_headers,
        json={"gpa": 3.6, "grade": 3},
    ).get_json()["data"]["profile"]["gpa"] == 3.6
    assert client.get("/api/v1/admin/student-profiles", headers=student_headers).status_code == 403
    with app.app_context():
        row = db.session.get(StudentProfile, sid)
        assert row is not None and row.updated_by == admin_id


def test_account_display_name_and_password_change(app, client, student_headers):
    changed = client.patch("/api/v1/auth/me", headers=student_headers, json={"display_name": "新名字"}).get_json()
    assert changed["code"] == 0 and changed["data"]["display_name"] == "新名字"
    wrong = client.post(
        "/api/v1/auth/change-password", headers=student_headers,
        json={"current_password": "wrong", "new_password": "newpass88"},
    ).get_json()
    assert wrong["code"] == 1001
    ok = client.post(
        "/api/v1/auth/change-password", headers=student_headers,
        json={"current_password": "student123", "new_password": "newpass88"},
    ).get_json()
    assert ok["code"] == 0
    assert client.post("/api/v1/auth/login", json={"username": "student", "password": "student123"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "student", "password": "newpass88"}).get_json()["code"] == 0
