"""R38 一次性补齐既有任务缺失的起止时间（幂等；只填 NULL，不覆盖已有值、不改 raw status）。

用法（先备份 DB）：
    .venv\\Scripts\\python.exe tools\\r38_backfill_task_times.py --db data\\app.db --log .build\\r38-qa\\backfill.json

规则（anchor=执行时刻 UTC，比较与存储均 UTC naive；页面按北京时间 UTC+8 显示）：
- 待办(todo) 两个时间都缺：start=anchor+24h, due=anchor+7d（保持待办）
- 进行中(doing) 两个时间都缺：start=anchor-30min, due=anchor+72h（保持进行中，>24h不提醒）
- 只有 due 缺 start（实际为旧逾期）：start=due-14d，原 due 不变（保持已逾期）
- done：start=completed_at-2d, due=completed_at
- cancelled：start=created_at, due=created_at+7d（隐藏行也补齐，数据库不再有空)
- 只缺 due：按状态给未来/已完成时间；只缺 start：保持原分区；有任一时间不覆盖。
新补的 due 标 due_source='manual'。全部更新在同事务，异常回滚。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


def parse_dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def fmt(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%d %H:%M:%S.%f") if dt is not None else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/app.db")
    ap.add_argument("--log", default="")
    ap.add_argument("--now", default="", help="UTC ISO 测试用时间；生产默认为当前时刻")
    args = ap.parse_args()
    anchor = (datetime.fromisoformat(args.now).replace(tzinfo=None) if args.now
              else datetime.now(timezone.utc).replace(tzinfo=None).replace(microsecond=0))
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "select id,title,status,priority,start_at,due_at,completed_at,created_at,updated_at,due_source "
        "from tasks order by created_at,id"
    ).fetchall()
    changes: list[dict] = []
    try:
        con.execute("begin immediate")
        for r in rows:
            old_start, old_due = parse_dt(r["start_at"]), parse_dt(r["due_at"])
            if old_start is not None and old_due is not None:
                continue
            start, due = old_start, old_due
            created = parse_dt(r["created_at"]) or anchor
            completed = parse_dt(r["completed_at"]) or parse_dt(r["updated_at"]) or created
            status = r["status"]
            if status == "done":
                if start is None:
                    start = due - timedelta(days=2) if due is not None else completed - timedelta(days=2)
                if due is None:
                    due = completed
                    if due <= start:
                        due = start + timedelta(days=1)
            elif status == "cancelled":
                if start is None:
                    start = created
                if due is None:
                    due = start + timedelta(days=7)
            elif status == "doing":
                if start is None:
                    if due is not None and due <= anchor:
                        start = due - timedelta(days=14)
                    elif due is not None and due - anchor <= timedelta(minutes=30):
                        start = due - timedelta(hours=1)
                    else:
                        start = anchor - timedelta(minutes=30)
                if due is None:
                    due = max(anchor + timedelta(hours=72), start + timedelta(hours=72))
            else:  # todo（及任何非标准旧状态按待办处理）
                if start is None:
                    if due is None:
                        start, due = anchor + timedelta(days=1), anchor + timedelta(days=7)
                    elif due <= anchor:
                        start = due - timedelta(days=14)  # 已逾期：只补开始，原截止保持
                    else:
                        start = min(anchor + timedelta(days=1), due - timedelta(minutes=1))
                if due is None:
                    due = max(anchor + timedelta(days=7), start + timedelta(days=1))
            if start == old_start and due == old_due:
                continue
            new_source = "manual" if (old_due is None and due is not None) else r["due_source"]
            con.execute(
                "update tasks set start_at=?, due_at=?, due_source=? where id=?",
                (fmt(start), fmt(due), new_source, r["id"]),
            )
            changes.append({
                "id": r["id"], "title": r["title"], "status": status,
                "old_start_at": r["start_at"], "old_due_at": r["due_at"],
                "start_at": fmt(start), "due_at": fmt(due),
                "start_beijing": (start + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M") if start else None,
                "due_beijing": (due + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M") if due else None,
                "due_source": new_source,
            })
        con.commit()
    except Exception:
        con.rollback()
        raise
    check = con.execute(
        "select count(*) total, sum(start_at is null) missing_start, sum(due_at is null) missing_due, "
        "sum(start_at is null and due_at is null) missing_both from tasks"
    ).fetchone()
    summary = {"anchor_utc": anchor.isoformat(), "updated": len(changes), "changes": changes,
               "after": dict(check)}
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.log:
        Path(args.log).parent.mkdir(parents=True, exist_ok=True)
        Path(args.log).write_text(text, encoding="utf-8")
    print(f"updated {len(changes)} / total {check['total']}; missing_start {check['missing_start']} "
          f"missing_due {check['missing_due']} missing_both {check['missing_both']} anchor {anchor.isoformat()}")
    for c in changes[:5]:
        print(c["status"], c["start_beijing"], c["due_beijing"], c["title"][:36])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
