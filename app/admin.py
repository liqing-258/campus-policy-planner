"""管理员工作台 API（R24-E · Q4 新增范围）。

包含：用户管理、政策内容核对状态、学生画像管理入口。它们不是新的「超级权限」：
全部要求 admin_required，所有变更写 audit_logs，用户管理不返回密码哈希。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from flask import Blueprint, request

from app.auth import admin_required, current_user, hash_password
from app.contract import body_json, new_ulid, ok, page_args, paginated
from app.errors import DocumentNotFound, InvalidParam, UserDuplicated, UserNotFound
from app.models import (
    AuditLog, Conversation, Document, MatchSession, StudentProfile, User, db, utcnow,
)
from app.schemas import (
    AdminUserCreateRequest, AdminUserUpdateRequest, DocumentContentReviewRequest, validate,
)
from shared.enums import ROLE_ADMIN, ROLES

bp = Blueprint("admin_management", __name__)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _audit(action: str, resource_type: str, resource_id: str | None, detail: str | None = None) -> None:
    db.session.add(AuditLog(
        id=new_ulid(), user_id=current_user().id, action=action,
        resource_type=resource_type, resource_id=resource_id,
        detail_json=detail, request_id=request.headers.get("X-Request-Id"),
    ))


def _user_public(user: User) -> dict:
    return {
        "id": user.id, "username": user.username, "display_name": user.display_name,
        "role": user.role, "created_at": _iso(user.created_at),
    }


# ------------------------------------------------------------ 用户管理
@bp.get("/admin/users")
@admin_required
def list_users():
    page, page_size = page_args()
    keyword = (request.args.get("q") or "").strip()
    rows = db.session.execute(db.select(User).order_by(User.created_at.asc())).scalars().all()
    if keyword:
        low = keyword.lower()
        rows = [u for u in rows if low in u.username.lower() or low in u.display_name.lower()]
    ids = [u.id for u in rows]
    conv = {
        uid: cnt for uid, cnt in db.session.execute(
            db.select(Conversation.user_id, db.func.count())
            .where(Conversation.user_id.in_(ids)).group_by(Conversation.user_id)
        ).all()
    } if ids else {}
    matches = {
        uid: cnt for uid, cnt in db.session.execute(
            db.select(MatchSession.user_id, db.func.count())
            .where(MatchSession.user_id.in_(ids)).group_by(MatchSession.user_id)
        ).all()
    } if ids else {}
    saved = set(db.session.execute(
        db.select(StudentProfile.user_id).where(StudentProfile.user_id.in_(ids))
    ).scalars().all()) if ids else set()
    total = len(rows)
    rows = rows[(page - 1) * page_size: page * page_size]
    items = [
        {**_user_public(u), "conversation_count": conv.get(u.id, 0),
         "match_count": matches.get(u.id, 0), "has_saved_profile": u.id in saved}
        for u in rows
    ]
    return ok(paginated(items, total, page, page_size))


@bp.post("/admin/users")
@admin_required
def create_user():
    data = validate(AdminUserCreateRequest, body_json())
    exists = db.session.execute(db.select(User).where(User.username == data.username)).scalar_one_or_none()
    if exists is not None:
        raise UserDuplicated("该用户名已存在")
    user = User(
        id=new_ulid(), username=data.username, display_name=data.display_name,
        password_hash=hash_password(data.password), role=data.role,
    )
    db.session.add(user)
    _audit("admin.user.create", "user", user.id, json.dumps({"role": data.role}))
    db.session.commit()
    return ok(_user_public(user))


@bp.patch("/admin/users/<user_id>")
@admin_required
def update_user(user_id: str):
    target = db.session.get(User, user_id)
    if target is None:
        raise UserNotFound()
    data = validate(AdminUserUpdateRequest, body_json())
    actor = current_user()
    fields: list[str] = []
    if data.display_name is not None and data.display_name != target.display_name:
        target.display_name = data.display_name
        fields.append("display_name")
    if data.role is not None and data.role != target.role:
        if data.role not in ROLES:
            raise InvalidParam("角色只能是 student 或 admin")
        if target.id == actor.id and data.role != ROLE_ADMIN:
            raise InvalidParam("不能把自己降级为学生，请用另一个管理员账号操作")
        if target.role == ROLE_ADMIN:
            admins = db.session.execute(
                db.select(db.func.count()).select_from(User).where(User.role == ROLE_ADMIN)
            ).scalar_one()
            if admins <= 1:
                raise InvalidParam("至少保留一个管理员账号")
        target.role = data.role
        fields.append("role")
    if data.new_password is not None:
        target.password_hash = hash_password(data.new_password)
        fields.append("password")
    if fields:
        _audit("admin.user.update", "user", target.id, json.dumps({"fields": fields}))
    db.session.commit()
    return ok(_user_public(target))


# ----------------------------------------------------- 政策内容核对
def _review_public(doc: Document) -> dict:
    return {
        "document_id": doc.id, "title": doc.title, "file_name": doc.file_name,
        "file_type": doc.file_type, "version_label": doc.version_label,
        "effective_status": doc.effective_status,
        "published_at": doc.published_at.isoformat() if doc.published_at else None,
        "scope_note": doc.scope_note, "chunk_count": doc.chunk_count,
        "content_review_status": doc.content_review_status or "pending",
        "content_review_note": doc.content_review_note,
        "content_reviewed_by": doc.content_reviewed_by,
        "content_reviewed_at": _iso(doc.content_reviewed_at),
    }


@bp.get("/admin/policies/review")
@admin_required
def list_policy_reviews():
    rows = db.session.execute(
        db.select(Document).where(Document.deleted_at.is_(None)).order_by(Document.file_name)
    ).scalars().all()
    return ok({"items": [_review_public(d) for d in rows], "total": len(rows)})


@bp.patch("/admin/policies/review/<document_id>")
@admin_required
def update_policy_review(document_id: str):
    doc = db.session.get(Document, document_id)
    if doc is None or doc.deleted_at is not None:
        raise DocumentNotFound("政策文档不存在或已删除")
    data = validate(DocumentContentReviewRequest, body_json())
    note = (data.note or "").strip()
    if data.status in ("reviewed", "needs_changes") and not note:
        raise InvalidParam("标记为已核对或需修订时必须写明核对说明")
    doc.content_review_status = data.status
    doc.content_review_note = note or None
    if data.status == "pending":
        doc.content_reviewed_by = None
        doc.content_reviewed_at = None
    else:
        doc.content_reviewed_by = current_user().id
        doc.content_reviewed_at = utcnow()
    db.session.add(doc)
    _audit("admin.policy.review", "document", doc.id, json.dumps({"status": data.status}))
    db.session.commit()
    return ok(_review_public(doc))
