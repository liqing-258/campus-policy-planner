"""R37：个人日程/任务时间派生、24h 提醒、延期、删除、日历双向可见。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models import db
from app.plans import serialize_task, task_view_status
from app.models import Task


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(dt: datetime) -> str:
    return dt.isoformat() + "Z"


def _create(client, headers, **overrides):
    payload = {
        "title": "个人学习计划",
        "start_at": _iso(_now() - timedelta(hours=1)),
        "due_at": _iso(_now() + timedelta(hours=3)),
        "priority": "P1",
        "description": "准备期末复习",
    }
    payload.update(overrides)
    return client.post("/api/v1/tasks", headers=headers, json=payload)


def test_r37_create_standalone_task_time_based_initial_state(client, student_headers):
    future = _create(client, student_headers, title="下周开始", priority="P3",
                     start_at=_iso(_now() + timedelta(days=1)),
                     due_at=_iso(_now() + timedelta(days=2)), description="提前规划")
    assert future.status_code == 201, future.get_data(as_text=True)
    f = future.get_json()["data"]
    assert f["plan_id"] is None and f["start_at"] and f["description"] == "提前规划"
    assert f["status"] == "todo" and f["view_status"] == "todo"
    assert f["due_soon"] is False and f["can_start"] is True and f["can_extend"] is False

    active = _create(client, student_headers, title="现在进行",
                     start_at=_iso(_now() - timedelta(hours=1)),
                     due_at=_iso(_now() + timedelta(days=3)))
    a = active.get_json()["data"]
    assert active.status_code == 201 and a["status"] == "doing" and a["view_status"] == "doing"
    assert a["due_soon"] is False and a["can_start"] is False

    overdue = _create(client, student_headers, title="已经逾期",
                      start_at=_iso(_now() - timedelta(days=2)),
                      due_at=_iso(_now() - timedelta(hours=1)))
    o = overdue.get_json()["data"]
    assert overdue.status_code == 201 and o["view_status"] == "overdue"
    assert o["can_extend"] is True and o["can_start"] is False

    listing = client.get("/api/v1/tasks?page_size=100", headers=student_headers).get_json()["data"]
    assert listing["total"] == 3
    assert {t["title"]: t["view_status"] for t in listing["items"]} == {
        "下周开始": "todo", "现在进行": "doing", "已经逾期": "overdue"}
    assert all("start_at" in t and "can_extend" in t for t in listing["items"])


def test_r37_create_validation(client, student_headers):
    # R38：独立任务起始/截止均可空；空时间先进入待办，并标记 can_set_time。
    untimed = _create(client, student_headers, title="暂未定时间", start_at=None, due_at=None)
    assert untimed.status_code == 201, untimed.get_data(as_text=True)
    u = untimed.get_json()["data"]
    assert u["status"] == "todo" and u["view_status"] == "todo"
    assert u["start_at"] is None and u["due_at"] is None and u["can_set_time"] is True
    # 有 plan_id 的旧路径仍先报计划不存在（兼容）
    old = client.post("/api/v1/tasks", headers=student_headers,
                      json={"plan_id": "01R37NOPLAN000000000000000", "title": "兼容路径"})
    assert old.status_code == 404 and old.get_json()["code"] == 2004
    now = _now()
    bad = _create(client, student_headers, start_at=_iso(now), due_at=_iso(now))
    assert bad.status_code == 400 and "截止时间必须晚于" in bad.get_json()["message"]
    bad_prio = _create(client, student_headers, priority="P9")
    assert bad_prio.status_code == 400


def test_r38_set_time_for_untimed_todo_and_doing(client, student_headers):
    """R38：空时间任务在待办/进行中可“设置时间”，PATCH 同时写起止并按新时间自动分区。"""
    blank = _create(client, student_headers, title="补时间-待办", start_at=None, due_at=None).get_json()["data"]
    assert blank["can_set_time"] is True
    # 空名之外：设置时间弹窗起始必填由前端保证；接口允许只设置 start_at。
    start_future = _iso(_now() + timedelta(days=1))
    due_future = _iso(_now() + timedelta(days=3))
    r = client.patch(f"/api/v1/tasks/{blank['id']}", headers=student_headers,
                     json={"start_at": start_future, "due_at": due_future})
    assert r.status_code == 200, r.get_data(as_text=True)
    d = r.get_json()["data"]
    assert d["view_status"] == "todo" and d["start_at"] == start_future and d["due_at"] == due_future
    assert d["can_set_time"] is False
    # 设置时间后起止仍须先后有序，即便同请求下发也按1001拒绝
    bad = client.patch(f"/api/v1/tasks/{blank['id']}", headers=student_headers,
                       json={"start_at": due_future, "due_at": start_future})
    assert bad.status_code == 400 and bad.get_json()["code"] == 1001

    blank2 = _create(client, student_headers, title="补时间-进行中", start_at=None, due_at=None).get_json()["data"]
    assert client.post(f"/api/v1/tasks/{blank2['id']}/start", headers=student_headers).status_code == 200
    started = client.get("/api/v1/tasks?page_size=100", headers=student_headers).get_json()["data"]
    s = next(x for x in started["items"] if x["id"] == blank2["id"])
    assert s["view_status"] == "doing" and s["can_set_time"] is True
    # 仍在进行中手动开始语义保留；设置过去开始+未来截止后进入doing与24h提示，按钮消失。
    st = _iso(_now() - timedelta(hours=1)); du = _iso(_now() + timedelta(hours=3))
    r2 = client.patch(f"/api/v1/tasks/{blank2['id']}", headers=student_headers,
                      json={"start_at": st, "due_at": du})
    d2 = r2.get_json()["data"]
    assert r2.status_code == 200 and d2["view_status"] == "doing" and d2["due_soon"] is True
    assert d2["can_set_time"] is False and 1 <= d2["hours_to_due"] <= 3


def test_r38_calendar_notice_removed(client, student_headers):
    res = client.get("/api/v1/calendar?from=2026-12-01&to=2026-12-31", headers=student_headers)
    assert res.status_code == 200 and res.get_json()["data"]["notice"] == ""
    # 待确认日期本身仍保留
    assert isinstance(res.get_json()["data"]["undated"], list)


def test_r37_view_state_boundaries_and_24h_warning(app):
    """纯函数+序列化：24h 边界含等号、剩余小时向上取整且最小1；done优先。"""
    t0 = datetime(2026, 12, 23, 4, 0, 0)
    t = Task(id="01R37STATE00000000000000000", user_id="u", title="边界", priority="P2", status="todo",
             start_at=t0 - timedelta(hours=1), due_at=t0 + timedelta(hours=24))
    assert task_view_status(t, t0) == "doing"
    s = serialize_task(t, t0)
    assert s["due_soon"] is True and s["hours_to_due"] == 24 and s["can_extend"] is True
    t.due_at = t0 + timedelta(hours=24, seconds=1)
    assert serialize_task(t, t0)["due_soon"] is False
    t.due_at = t0 + timedelta(minutes=30)
    assert serialize_task(t, t0)["hours_to_due"] == 1 and serialize_task(t, t0)["due_soon"] is True
    t.due_at = t0
    assert task_view_status(t, t0) == "overdue"
    t.due_at = t0 + timedelta(hours=1)
    t.status = "done"
    assert task_view_status(t, t0) == "done" and serialize_task(t, t0)["due_soon"] is False
    t.status = "todo"; t.start_at = t0 + timedelta(hours=1); t.due_at = None
    assert task_view_status(t, t0) == "todo"
    t.start_at = t0 - timedelta(seconds=1); assert task_view_status(t, t0) == "doing"


def test_r37_manual_start_extend_lifecycle(client, student_headers):
    created = _create(client, student_headers, start_at=_iso(_now() + timedelta(hours=8)),
                      due_at=_iso(_now() + timedelta(days=1)), title="待启动")
    t = created.get_json()["data"]
    assert t["view_status"] == "todo"
    started = client.post(f"/api/v1/tasks/{t['id']}/start", headers=student_headers)
    assert started.status_code == 200
    assert started.get_json()["data"]["status"] == "doing"
    assert started.get_json()["data"]["view_status"] == "doing"
    assert client.post(f"/api/v1/tasks/{t['id']}/start", headers=student_headers).status_code == 409

    overdue = _create(client, student_headers, title="需延期",
                      start_at=_iso(_now() - timedelta(days=2)),
                      due_at=_iso(_now() - timedelta(hours=1))).get_json()["data"]
    assert overdue["view_status"] == "overdue"
    new_due = _iso(_now() + timedelta(hours=5))
    ext = client.patch(f"/api/v1/tasks/{overdue['id']}", headers=student_headers,
                       json={"due_at": new_due})
    assert ext.status_code == 200
    e = ext.get_json()["data"]
    assert e["view_status"] == "doing" and e["due_soon"] is True and e["can_extend"] is True
    assert 1 <= e["hours_to_due"] <= 5
    # 延到仍早于现在：仍已逾期
    still_past = client.patch(f"/api/v1/tasks/{overdue['id']}", headers=student_headers,
                              json={"due_at": _iso(_now() - timedelta(minutes=30))})
    assert still_past.get_json()["data"]["view_status"] == "overdue"
    # 截止不能早于开始（对已有 start_at 生效）
    too_early = client.patch(f"/api/v1/tasks/{overdue['id']}", headers=student_headers,
                             json={"due_at": _iso(_now() - timedelta(days=3))})
    assert too_early.status_code == 400 and too_early.get_json()["code"] == 1001


def test_r37_complete_undo_delete_and_owner_isolation(client, student_headers, admin_headers):
    t = _create(client, student_headers, title="可删除").get_json()["data"]
    done = client.post(f"/api/v1/tasks/{t['id']}/status", headers=student_headers, json={"status": "done"})
    assert done.status_code == 200 and done.get_json()["data"]["view_status"] == "done"
    assert done.get_json()["data"]["completed_at"]
    undo = client.post(f"/api/v1/tasks/{t['id']}/status", headers=student_headers, json={"status": "todo"})
    assert undo.status_code == 200 and undo.get_json()["data"]["view_status"] == "doing"
    # 他人任务不可删
    mine = _create(client, admin_headers, title="管理员的任务").get_json()["data"]
    forbidden = client.delete(f"/api/v1/tasks/{mine['id']}", headers=student_headers)
    assert forbidden.status_code == 403
    assert client.delete(f"/api/v1/tasks/{t['id']}", headers=student_headers).get_json()["data"] == {"id": t["id"], "deleted": True}
    assert client.delete(f"/api/v1/tasks/{t['id']}", headers=student_headers).status_code == 404
    with client.application.app_context():
        assert db.session.get(Task, t["id"]) is None
    listing = client.get("/api/v1/tasks?page_size=100", headers=student_headers).get_json()["data"]
    assert t["id"] not in [x["id"] for x in listing["items"]]


def test_r37_calendar_sync_start_and_due_and_events(client, student_headers):
    # 07:00 北京 = 前一日 23:00 UTC：仍必须落在北京日期 12-25，而不是被画到 12-24。
    start = "2026-12-25T07:00:00+08:00"
    due = "2026-12-27T18:30:00+08:00"
    res = _create(client, student_headers, title="跨日任务", start_at=start, due_at=due,
                  description="同步到日历的简介", priority="P1")
    assert res.status_code == 201, res.get_data(as_text=True)
    t = res.get_json()["data"]
    cal = client.get("/api/v1/calendar?from=2026-12-24&to=2026-12-28", headers=student_headers).get_json()["data"]
    mine = [it for it in cal["items"] if it["ref_id"] == t["id"]]
    assert len(mine) == 2
    by_occ = {it["occurrence"]: it for it in mine}
    assert by_occ["start"]["date"] == "2026-12-25" and by_occ["start"]["time"] == "07:00"
    assert by_occ["due"]["date"] == "2026-12-27" and by_occ["due"]["time"] == "18:30"
    assert all(it["title"] == "跨日任务" and it["description"] == "同步到日历的简介" for it in mine)
    assert all(it["id"].startswith(f"task:{t['id']}:") for it in mine)
    assert t["id"] not in [it["ref_id"] for it in cal["undated"] if it["kind"] == "task"]
    # 改截止：旧截止日消失，新截止日出现；开始日仍在（同一 task 行派生）
    client.patch(f"/api/v1/tasks/{t['id']}", headers=student_headers,
                 json={"due_at": "2026-12-28T10:00:00Z"})  # UTC→北京 18:00
    cal2 = client.get("/api/v1/calendar?from=2026-12-24&to=2026-12-28", headers=student_headers).get_json()["data"]
    mine2 = [it for it in cal2["items"] if it["ref_id"] == t["id"]]
    assert {(it["date"], it["occurrence"]) for it in mine2} == {("2026-12-25", "start"), ("2026-12-28", "due")}
    # 删除：计划与日历同时消失
    assert client.delete(f"/api/v1/tasks/{t['id']}", headers=student_headers).status_code == 200
    cal3 = client.get("/api/v1/calendar?from=2026-12-24&to=2026-12-28", headers=student_headers).get_json()["data"]
    assert t["id"] not in [it["ref_id"] for it in cal3["items"]]
    # 仅开始（无截止）也进日历
    only = _create(client, student_headers, title="仅开始", start_at=start, due_at=None).get_json()["data"]
    cal4 = client.get("/api/v1/calendar?from=2026-12-24&to=2026-12-28", headers=student_headers).get_json()["data"]
    assert [it["occurrence"] for it in cal4["items"] if it["ref_id"] == only["id"]] == ["start"]

    # 日历新建日程 → 计划页读取的 GET /calendar/events 可见；删后消失
    created = client.post("/api/v1/calendar/events", headers=student_headers,
                          json={"title": "日历里的新日程", "date": "2026-12-26", "time": "15:00", "note": "带资料"})
    assert created.status_code == 201
    ev = created.get_json()["data"]
    listed = client.get("/api/v1/calendar/events", headers=student_headers).get_json()["data"]
    assert any(x["id"] == ev["id"] and x["title"] == "日历里的新日程" and x["time"] == "15:00" for x in listed)
    assert listed == sorted(listed, key=lambda x: (x["date"], x["time"] or ""))
    assert client.delete(f"/api/v1/calendar/events/{ev['id']}", headers=student_headers).status_code == 200
    assert not any(x["id"] == ev["id"] for x in client.get("/api/v1/calendar/events", headers=student_headers).get_json()["data"])
