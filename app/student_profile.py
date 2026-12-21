"""学生当前画像：个人保存与管理员维护（R24-E · Q4 新增范围）。

历史匹配快照仍在 match_sessions；这里只保存可复用的“我的当前画像”，
保存动作不代表申请资格，也不会自动触发匹配。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from flask import Blueprint

from app.auth import admin_required, current_user, login_required
from app.contract import body_json, new_ulid, ok
from app.errors import InvalidParam, UserNotFound
from app.models import StudentProfile, User, db, utcnow
from app.schemas import Profile, validate

bp = Blueprint("student_profile", __name__)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def serialize(row: StudentProfile | None) -> dict:
    profile: dict = {}
    if row is not None:
        try:
            parsed = json.loads(row.profile_json or "{}")
            if isinstance(parsed, dict):
                profile = parsed
        except (ValueError, TypeError):
            profile = {}
    return {
        "profile": profile,
        "updated_at": _iso(row.updated_at) if row else None,
        "updated_by": row.updated_by if row else None,
    }


def save_for_user(user_id: str, actor_id: str, profile_model: Profile) -> StudentProfile:
    row = db.session.get(StudentProfile, user_id)
    profile = profile_model.model_dump(exclude_none=True)
    if row is None:
        row = StudentProfile(user_id=user_id)
        db.session.add(row)
    row.profile_json = json.dumps(profile, ensure_ascii=False)
    row.updated_by = actor_id
    row.updated_at = utcnow()
    return row


@bp.get("/student-profile")
@login_required
def get_my_profile():
    row = db.session.get(StudentProfile, current_user().id)
    return ok(serialize(row))


@bp.put("/student-profile")
@login_required
def save_my_profile():
    user = current_user()
    profile = validate(Profile, body_json())
    # R28：空白画像不落库，避免出现“保存成功但其实一条学生信息都没有”的假象。
    if not any(str(value).strip() for value in profile.model_dump(exclude_none=True).values()):
        raise InvalidParam("尚未填写任何信息，无法保存")
    row = save_for_user(user.id, user.id, profile)
    db.session.commit()
    return ok(serialize(row))


@bp.get("/admin/student-profiles")
@admin_required
def admin_list_profiles():
    students = db.session.execute(
        db.select(User).where(User.role == "student").order_by(User.username)
    ).scalars().all()
    rows = {
        r.user_id: r for r in db.session.execute(db.select(StudentProfile)).scalars().all()
    }
    return ok({
        "items": [
            {
                "user": user.to_public(),
                "has_saved_profile": user.id in rows,
                **serialize(rows.get(user.id)),
            }
            for user in students
        ],
        "total": len(students),
    })


@bp.put("/admin/student-profiles/<user_id>")
@admin_required
def admin_save_profile(user_id: str):
    target = db.session.get(User, user_id)
    if target is None:
        raise UserNotFound()
    if target.role != "student":
        raise InvalidParam("学生画像只能保存到学生账号")
    profile = validate(Profile, body_json())
    actor = current_user()
    row = save_for_user(target.id, actor.id, profile)
    db.session.add(_audit(actor.id, "admin.student_profile.update", target.id))
    db.session.commit()
    return ok({"user": target.to_public(), "has_saved_profile": True, **serialize(row)})


def _audit(user_id: str, action: str, resource_id: str):
    from app.models import AuditLog

    return AuditLog(
        id=new_ulid(), user_id=user_id, action=action,
        resource_type="student_profile", resource_id=resource_id,
    )
