"""学生资料（R31）：与资格匹配画像分开保存的学籍基本资料。

个人资料页的“学生资料”用于展示与维护姓名、学号、班级、籍贯等基本信息；
`student_profiles` 中的 GPA、排名等“学生画像”才参与资格匹配。两张表互相独立：
保存学生资料不会改动画像或任何匹配输入。接口只操作当前登录学生本人的一行，
按整张表单保存，空值表示清除该字段。
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

from flask import Blueprint

from app.auth import current_user, login_required
from app.contract import body_json, new_ulid, ok
from app.errors import Forbidden, InvalidParam
from app.models import AuditLog, StudentRecord, db, utcnow
from app.schemas import StudentRecordInput, validate

bp = Blueprint("student_record", __name__)

TEXT_FIELDS = (
    "full_name", "student_no", "gender", "grade", "college", "major",
    "class_name", "hometown", "political_status",
)
ALL_FIELDS = TEXT_FIELDS + ("enrollment_year", "birth_date")


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def serialize(row: StudentRecord | None) -> dict:
    record: dict = {}
    if row is not None:
        for field in ALL_FIELDS:
            value = getattr(row, field)
            if value is not None:
                record[field] = value.isoformat() if isinstance(value, date) else value
    return {
        "record": record,
        "updated_at": _iso(row.updated_at) if row else None,
        "updated_by": row.updated_by if row else None,
    }


def _require_student(user) -> None:
    if user.role != "student":
        raise Forbidden("学生资料仅用于学生账号")


@bp.get("/student-record")
@login_required
def get_my_record():
    user = current_user()
    _require_student(user)
    return ok(serialize(db.session.get(StudentRecord, user.id)))


@bp.put("/student-record")
@login_required
def save_my_record():
    user = current_user()
    _require_student(user)
    data = validate(StudentRecordInput, body_json())
    values = data.model_dump()
    if not any(value is not None for value in values.values()):
        raise InvalidParam("尚未填写任何学生资料，无法保存")
    row = db.session.get(StudentRecord, user.id)
    if row is None:
        row = StudentRecord(user_id=user.id)
        db.session.add(row)
    for field in ALL_FIELDS:
        setattr(row, field, getattr(data, field))
    row.updated_by = user.id
    row.updated_at = utcnow()
    db.session.add(AuditLog(
        id=new_ulid(),
        user_id=user.id,
        action="student_record.update",
        resource_type="student_record",
        resource_id=user.id,
        detail_json=json.dumps({
            "filled_fields": [f for f in ALL_FIELDS if getattr(data, f) is not None],
        }, ensure_ascii=False),
    ))
    db.session.commit()
    return ok(serialize(row))
