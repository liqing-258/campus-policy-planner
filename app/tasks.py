"""任务中心（M5 下半之二）。

状态机是这一层的全部意义。`done → doing` 这类转移被拒绝，不是因为实现麻烦，
而是因为**它会让"完成时间"这个字段失去意义**：一个任务可以在完成与未完成之间反复，
`completed_at` 就不再是任何事实的记录。要重做就回到 `todo`，重做完成时写新的时间。

`same → same` 不报错而是直接返回现状：前端重试、双击都会触发，
把它当错误只会制造无意义的红色提示。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import Blueprint, request

from app.auth import current_user, login_required
from app.contract import body_json, new_ulid, ok, page_args, paginated
from app.errors import (
    Forbidden,
    InvalidParam,
    PlanNotFound,
    StateTransitionInvalid,
)
from app.models import ActionPlan, Task, db
from app.plans import serialize_task, _parse_iso, task_view_status
from app.schemas import TaskCreateRequest, TaskPatchRequest, TaskStatusRequest, validate
from shared.enums import (
    PLAN_ARCHIVED,
    PLAN_CONFIRMED,
    PLAN_DRAFT,
    PRIORITIES,
    TASK_CANCELLED,
    TASK_DEFERRED,
    TASK_DOING,
    TASK_DONE,
    TASK_STATUSES,
    TASK_TODO,
    TASK_TRANSITIONS,
    is_task_transition_allowed,
)

bp = Blueprint("tasks", __name__)


def _own_task_or_raise(task_id: str, user) -> Task:
    task = db.session.get(Task, task_id)
    if task is None:
        raise PlanNotFound("任务不存在")
    if task.user_id != user.id:
        # 任务标题里可能含个人信息（"补交家庭经济困难认定材料"），
        # 因此别人的任务既不给改，也不能靠 404/403 的差异探测它是否存在
        raise Forbidden("无权操作他人的任务")
    return task


def _own_plan_or_raise(plan_id: str, user) -> ActionPlan:
    plan = db.session.get(ActionPlan, plan_id)
    if plan is None:
        raise PlanNotFound("计划不存在")
    if plan.user_id != user.id:
        raise Forbidden("无权向他人的计划添加任务")
    return plan


@bp.get("/tasks")
@login_required
def list_tasks():
    user = current_user()
    page, page_size = page_args()

    stmt = db.select(Task).where(Task.user_id == user.id)
    status = request.args.get("status")
    if status:
        if status not in TASK_STATUSES:
            raise InvalidParam("status 取值非法")
        stmt = stmt.where(Task.status == status)
    priority = request.args.get("priority")
    if priority:
        if priority not in PRIORITIES:
            raise InvalidParam("priority 取值非法")
        stmt = stmt.where(Task.priority == priority)
    plan_id = request.args.get("plan_id")
    if plan_id:
        stmt = stmt.where(Task.plan_id == plan_id)

    total = db.session.execute(
        db.select(db.func.count()).select_from(stmt.subquery())
    ).scalar() or 0
    rows = db.session.execute(
        stmt.order_by(Task.sort_order, Task.created_at)
        .offset((page - 1) * page_size).limit(page_size)
    ).scalars().all()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return ok(paginated([serialize_task(t, now=now) for t in rows], total, page, page_size))


@bp.post("/tasks")
@login_required
def create_task():
    user = current_user()
    data = validate(TaskCreateRequest, body_json())
    plan = None
    if data.plan_id:
        plan = _own_plan_or_raise(data.plan_id, user)
        # 未确认的计划里没有任务表记录，手工加一条会造成"有任务但没有确认过计划"的脏状态
        if plan.status != PLAN_CONFIRMED:
            raise StateTransitionInvalid(
                f"计划当前状态为 {plan.status}，请先确认计划再添加任务"
            )
    start_at = _parse_iso(data.start_at) if data.start_at else None
    due_at = _parse_iso(data.due_at) if data.due_at else None
    if start_at is not None and due_at is not None and due_at <= start_at:
        raise InvalidParam("截止时间必须晚于项目起始时间")

    # R37：新个人任务按北京时间（与 UTC 同一绝对时刻比较）确定初始 raw 状态；
    # 旧带 plan_id 且不传 start_at 的添加待办路径保持原 todo 语义。
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    status = TASK_DOING if start_at is not None and start_at <= now else TASK_TODO
    scope = Task.plan_id == plan.id if plan is not None else Task.user_id == user.id
    sort_order = db.session.execute(
        db.select(db.func.coalesce(db.func.max(Task.sort_order), -1)).where(scope)
    ).scalar() + 1

    task = Task(
        id=new_ulid(), plan_id=plan.id if plan is not None else None, user_id=user.id,
        title=data.title, description=data.description,
        required_materials=data.required_materials,
        start_at=start_at,
        due_at=due_at, due_source="manual" if due_at else None,
        priority=data.priority, status=status,
        source_document_id=plan.document_id if plan is not None else None, sort_order=sort_order,
    )
    db.session.add(task)
    db.session.commit()
    # 不要把状态码拼成 tuple 再套一层：`ok(x), 201` 得到的是 ((Response, 200), 201)，
    # Flask 直接抛 "did not return a valid response"，用户看到的是 500。
    return ok(serialize_task(task), http_status=201)


@bp.patch("/tasks/<task_id>")
@login_required
def patch_task(task_id: str):
    user = current_user()
    task = _own_task_or_raise(task_id, user)
    data = validate(TaskPatchRequest, body_json())
    changes = data.model_dump(exclude_unset=True)

    new_start = task.start_at
    new_due = task.due_at
    if "start_at" in changes:
        new_start = _parse_iso(changes["start_at"]) if changes["start_at"] else None
    if "due_at" in changes:
        new_due = _parse_iso(changes["due_at"]) if changes["due_at"] else None
    if new_start is not None and new_due is not None and new_due <= new_start:
        raise InvalidParam("截止时间必须晚于项目起始时间")
    was_overdue = task_view_status(task) == "overdue"
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for key, value in changes.items():
        if key == "due_at":
            task.due_at = new_due
            task.due_source = "manual" if value else None
            # R37：逾期任务延期到未来后立即回到进行中（旧无 start_at 的待办也适用）。
            if was_overdue and new_due is not None and new_due > now:
                task.status = TASK_DOING
                task.completed_at = None
        elif key == "start_at":
            task.start_at = new_start
        else:
            setattr(task, key, value)
    db.session.commit()
    return ok(serialize_task(task))


@bp.post("/tasks/<task_id>/start")
@login_required
def start_task(task_id: str):
    """R37：待办任务手动开始（可早于计划开始时间启动）。"""
    task = _own_task_or_raise(task_id, current_user())
    if task_view_status(task) != TASK_TODO:
        raise StateTransitionInvalid("只有待办任务可以点击开始")
    task.status = TASK_DOING
    db.session.commit()
    return ok(serialize_task(task))


@bp.delete("/tasks/<task_id>")
@login_required
def delete_task(task_id: str):
    """R37：所有任务均可物理删除；本人校验沿用 _own_task_or_raise。"""
    task = _own_task_or_raise(task_id, current_user())
    db.session.delete(task)
    db.session.commit()
    return ok({"id": task_id, "deleted": True})


@bp.post("/tasks/<task_id>/status")
@login_required
def update_status(task_id: str):
    user = current_user()
    task = _own_task_or_raise(task_id, user)
    data = validate(TaskStatusRequest, body_json())

    if data.status == task.status:
        # 幂等：前端重试不该看到红色报错
        return ok(serialize_task(task))

    if not is_task_transition_allowed(task.status, data.status):
        allowed = TASK_TRANSITIONS.get(task.status, ())
        raise StateTransitionInvalid(
            f"当前状态 {task.status} 不允许转移到 {data.status}"
            f"（允许：{'/'.join(allowed) or '无，这是终态'}）"
        )

    task.status = data.status
    if data.status == TASK_DONE:
        task.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    elif task.completed_at is not None:
        # 撤销完成时清空时间，否则"未完成但有完成时间"就是个自相矛盾的记录
        task.completed_at = None
    db.session.commit()
    return ok(serialize_task(task))


@bp.get("/tasks/stats")
@login_required
def task_stats():
    """任务统计（M6 / 契约 #29）。

    **为什么单独一个接口，而不是让前端拉全量任务自己数**

    前端算出来的数字和接口算出来的数字迟早会不一致——分页拉不全、
    筛选条件不同、时区不同，都会让"待办 5 项"和列表里的 6 行对不上。
    统计口径只能有一个地方定义，那就是这里。

    口径说明（每个数字都要能被追问）：

    - `by_status` 覆盖**全部五个状态**，缺的补 0。只返回非零状态会让前端
      画图时列数时多时少，看起来像数据在跳。
    - `overdue` 只算 `due_at` 已过 **且** 未完成、未取消的任务：
      已完成的任务过了截止日期不是"逾期"，取消的更不是。
    - `due_soon` 是未来 7 天内到期（含今天）的未完成任务。
      7 天是拍的不是算的——它对应"这一周要动手"的心理单位，写在这里备查。
    - `completion_rate` 的分母**排除已取消**：把作废的任务算进分母，
      会让"完成率 60%"在作废两条之后变成 75%，用户看不懂为什么努力做事反而"变好了"。
    - `plans` 按状态分组，同样补 0。
    """
    user = current_user()
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    rows = db.session.execute(
        db.select(Task).where(Task.user_id == user.id)
    ).scalars().all()

    by_status = {status: 0 for status in TASK_STATUSES}
    by_priority = {priority: 0 for priority in PRIORITIES}
    overdue = 0
    due_soon = 0
    open_total = 0

    for task in rows:
        by_status[task.status] = by_status.get(task.status, 0) + 1
        priority = task.priority or "P2"
        by_priority[priority] = by_priority.get(priority, 0) + 1
        finished = task.status in (TASK_DONE, TASK_CANCELLED)
        if not finished:
            open_total += 1
            if task.due_at is not None:
                if task.due_at < now:
                    overdue += 1
                elif task.due_at <= now + timedelta(days=7):
                    due_soon += 1

    denominator = by_status[TASK_DONE] + by_status[TASK_TODO] + \
        by_status[TASK_DOING] + by_status[TASK_DEFERRED]
    completion_rate = round(by_status[TASK_DONE] / denominator, 4) if denominator else 0.0

    plan_rows = db.session.execute(
        db.select(ActionPlan.status, db.func.count())
        .where(ActionPlan.user_id == user.id)
        .group_by(ActionPlan.status)
    ).all()
    plan_counts = {PLAN_DRAFT: 0, PLAN_CONFIRMED: 0, PLAN_ARCHIVED: 0}
    for status, count in plan_rows:
        plan_counts[status] = plan_counts.get(status, 0) + count

    return ok({
        "total": len(rows),
        "open": open_total,
        "by_status": by_status,
        "by_priority": by_priority,
        "overdue": overdue,
        "due_soon": due_soon,
        "completion_rate": completion_rate,
        "plans": plan_counts,
        "generated_at": now.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
