"""R37 浏览器+API 验收：计划与任务重构（新建弹窗/时间流转/24h/延期/开始/完成/删除/日历同步）。"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402
from r25_ui_check import api, api_login, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r37-qa" / "shots"


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(tzinfo=None).isoformat() + "Z"


def bj_input(dt: datetime) -> str:
    return (dt + timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M")


def bj_date(dt: datetime) -> str:
    return (dt + timedelta(hours=8)).strftime("%Y-%m-%d")


def bj_text(dt: datetime) -> str:
    return (dt + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9611)
    a = ap.parse_args()
    base = a.base.rstrip("/")
    OUT.mkdir(parents=True, exist_ok=True)
    launch(port=a.port)
    c = Cdp(a.port)
    failed: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failed.append(name)

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1680, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    st, login = api_login(base, "student", "student123")
    token = (login.get("data") or {}).get("token", "") if st == 200 else ""
    now = datetime.now(timezone.utc)
    tag = str(int(now.timestamp() * 1000))[-8:]
    prefix = f"R37验收{tag}"
    created: dict[str, dict] = {}

    def post_task(title: str, start: datetime, due: datetime | None, priority: str = "P2", desc: str = "") -> dict | None:
        payload = {"title": title, "start_at": iso(start), "due_at": iso(due) if due else None,
                   "priority": priority, "description": desc or None}
        stt, body = api(base, "POST", "/api/v1/tasks", payload=payload, token=token)
        check(f"API创建「{title}」成功并返回派生状态", stt == 201 and body.get("code") == 0,
              str(body)[:180])
        data = (body.get("data") or {}) if stt == 201 else {}
        if data:
            created[title] = data
        return data or None

    # 先走真实 UI：新建日程按钮 -> 弹窗字段/校验 -> 创建
    c.goto(base + "/plans"); c.wait_for("!!document.querySelector('.task-board')", 20); time.sleep(.8)
    layout = c.eval("""(() => {
      const b=document.querySelector('.new-schedule-btn')?.getBoundingClientRect();
      const r=document.querySelector('.page-head')?.getBoundingClientRect();
      return {btn:document.querySelector('.new-schedule-btn')?.innerText.trim()||'',b:b?.toJSON(),
        rightGap:r&&b?Math.round(r.right-b.right):null, topGap:r&&b?Math.round(b.top-r.top):null,
        oldList:document.querySelectorAll('.plan-list,.plan-list-head,.plan-filter,.list-card,.plan-title,.plan-progress').length,
        oldText:document.body.innerText.includes('全部计划'), addOld:document.body.innerText.includes('补充一条自己的待办'),
        groups:[...document.querySelectorAll('.group-head')].map(x=>x.innerText.trim()),
        rows:document.querySelectorAll('.task-row').length, overflow:document.documentElement.scrollWidth-innerWidth};
    })()""")
    check("页面右上出现「新建日程」主按钮，位于标题同一行右侧",
          layout["btn"] == "新建日程" and layout["b"] and layout["b"]["width"] >= 100 and layout["topGap"] is not None
          and layout["topGap"] <= 20 and layout["rightGap"] is not None and layout["rightGap"] <= 4 and layout["b"]["top"] >= 0,
          str(layout))
    check("旧左侧计划列表/筛选/进度/计划归档入口全部删除，无旧底部补充待办输入",
          layout["oldList"] == 0 and not layout["oldText"] and not layout["addOld"], str(layout))
    check("页面默认已有四类派生分组、35条旧任务可见、无横向溢出",
          layout["rows"] == 35 and any(x.startswith("进行中") for x in layout["groups"])
          and any(x.startswith("待办") for x in layout["groups"]) and any(x.startswith("已逾期") for x in layout["groups"])
          and any(x.startswith("已完成") for x in layout["groups"]) and layout["overflow"] <= 2, str(layout["groups"]))

    c.shot(str(OUT / "01-plans-redesigned-overview.png"), full=False)
    c.eval("document.querySelector('.new-schedule-btn').click(); true")
    c.wait_for("!!document.querySelector('.modal-card[role=dialog]')", 10); time.sleep(.25)
    modal = c.eval("""(() => {const m=document.querySelector('.modal-card');
      const fs=[...m.querySelectorAll('label.form-field')].map(l=>({label:l.querySelector('span')?.innerText.trim()||'',tag:l.querySelector('input,select,textarea')?.tagName||'',type:l.querySelector('input')?.type||''}));
      return {aria:m.getAttribute('aria-modal'), title:m.querySelector('h3')?.innerText||'', fields:fs,
        prio:[...m.querySelector('select').options].map(o=>o.value), startDefault:m.querySelector('input[type=datetime-local]')?.value||''};
    })()""")
    flabels = [f["label"] for f in modal["fields"]]
    check("点击打开 aria-modal 弹窗，标题「新建日程」，含项目名称/起始时间/截止时间/重要级/项目描述五字段",
          modal["aria"] == "true" and modal["title"] == "新建日程" and len(flabels) == 5
          and any("项目名称" in x for x in flabels) and any("项目起始时间" in x for x in flabels)
          and any(x.startswith("截止时间") for x in flabels) and any("重要级" in x for x in flabels)
          and any("项目描述" in x for x in flabels), str(modal))
    check("起始时间是必填 datetime-local 且默认预填北京时间；截止时间可选且默认空；重要级P0-P3",
          sum(1 for f in modal["fields"] if f["type"] == "datetime-local") == 2
          and modal["startDefault"] != "" and modal["fields"][2]["tag"] == "INPUT"
          and modal["prio"] == ["P0", "P1", "P2", "P3"], str(modal))
    c.shot(str(OUT / "02-new-schedule-modal.png"), full=False)

    # 空名提交 → 错误留在弹窗
    c.eval("[...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='创建').click(); true")
    c.wait_for("!!document.querySelector('.modal-card .form-error')", 5); time.sleep(.25)
    err1 = c.eval("document.querySelector('.modal-card .form-error')?.innerText || ''")
    check("空项目名称被拦截，有明确错误且弹窗不关闭", "请填写项目名称" in err1 and c.eval("!!document.querySelector('.modal-card')"), err1)

    ui_title = f"{prefix}-界面新建"
    ui_start = (now - timedelta(minutes=5)).replace(second=0, microsecond=0)
    ui_due = ui_start + timedelta(days=2)
    # 截止早于开始 → 前后端均拒绝（先验 UI）
    c.eval(f"""(() => {{
      const m=document.querySelector('.modal-card');
      const set=(el,v)=>{{el.value=v;el.dispatchEvent(new Event('input',{{bubbles:true}}));el.dispatchEvent(new Event('change',{{bubbles:true}}));}};
      set(m.querySelector('input[maxlength="100"]'),{json.dumps(ui_title)});
      const dts=m.querySelectorAll('input[type=datetime-local]'); set(dts[0],{json.dumps(bj_input(ui_start))}); set(dts[1],{json.dumps(bj_input(ui_start - timedelta(days=1)))});
      [...m.querySelectorAll('.modal-actions button')].find(b=>b.innerText.trim()==='创建').click(); return true;}})()""")
    time.sleep(.5)
    err2 = c.eval("document.querySelector('.modal-card .form-error')?.innerText || ''")
    check("截止时间早于起始时间被拦截，提示「截止时间必须晚于项目起始时间」",
          "截止时间必须晚于" in err2, err2)
    c.eval(f"""(() => {{
      const m=document.querySelector('.modal-card');
      const set=(el,v)=>{{el.value=v;el.dispatchEvent(new Event('input',{{bubbles:true}}));el.dispatchEvent(new Event('change',{{bubbles:true}}));}};
      const dts=m.querySelectorAll('input[type=datetime-local]'); set(dts[1],{json.dumps(bj_input(ui_due))});
      set(m.querySelector('select'),'P1'); set(m.querySelector('textarea'),'用于验证新建弹窗与自动分区');
      [...m.querySelectorAll('.modal-actions button')].find(b=>b.innerText.trim()==='创建').click(); return true;}})()""")
    closed = c.wait_for(f"!document.querySelector('.modal-card') && document.body.innerText.includes({json.dumps(ui_title)})", 15)
    time.sleep(.5)
    check("填写完整后点创建成功：弹窗关闭，新任务立即出现在计划与任务页",
          bool(closed), str(c.eval("document.body.innerText.includes(" + json.dumps(ui_title) + ")")))
    # API取回确认字段与自动状态
    st, tr = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    ui_task = next((x for x in (tr.get("data") or {}).get("items", []) if x["title"] == ui_title), None)
    check("新建任务关键字段落库：名称/P1/描述/开始/截止/无plan_id/自动进行中",
          bool(ui_task) and ui_task["priority"] == "P1" and ui_task["description"] == "用于验证新建弹窗与自动分区"
          and ui_task["start_at"] == iso(ui_start) and ui_task["due_at"] == iso(ui_due)
          and ui_task.get("plan_id") is None and ui_task["view_status"] == "doing"
          and ui_task["hours_to_due"] > 24, str(ui_task)[:500])
    if ui_task:
        created[ui_title] = ui_task
        c.eval(f"""(() => {{const t={json.dumps(ui_title)}; const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()===t); window.__r37card=()=>[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()===t); return r?true:false;}})()""")
        card = c.eval("""(() => {const r=window.__r37card(); if(!r)return null; return {group:r.closest('.task-group')?.querySelector('.group-head')?.innerText||'',text:r.innerText,btns:[...r.querySelectorAll('.task-actions button')].map(b=>b.innerText.trim()),tag:r.querySelector('.priority-tag')?.innerText||''}})()""")
        check("新任务卡片显示名称/P1/描述/起止时间，位于进行中；无24h提醒时不显示延期，含完成/删除",
              card and card["group"].startswith("进行中") and "用于验证新建弹窗与自动分区" in card["text"]
              and bj_text(ui_start) in card["text"] and bj_text(ui_due) in card["text"]
              and "还差" not in card["text"] and "延期" not in card["btns"]
              and set(card["btns"]) == {"完成", "删除"}, str(card)[:450])

    # API构造其余时间边界场景（同一任务表/同一API）
    t_todo = f"{prefix}-未来待办"
    t_soon = f"{prefix}-即将截止"
    t_far = f"{prefix}-进行中较远"
    t_over = f"{prefix}-已逾期"
    t_del = f"{prefix}-待删除"
    post_task(t_todo, now + timedelta(days=1), now + timedelta(days=3), "P1", "开始时间未到，应先放进待办")
    post_task(t_soon, now - timedelta(hours=1), now + timedelta(hours=5), "P0", "距截止不足24小时应提示可延期")
    post_task(t_far, now - timedelta(hours=1), now + timedelta(hours=30), "P2", "超过24小时不显示延期")
    post_task(t_over, now - timedelta(days=2), now - timedelta(hours=1), "P2", "截止已过且未完成应放已逾期")
    post_task(t_del, now - timedelta(hours=1), None, "P3", "用于验收删除按钮")
    check("通过API创建的待办/即将截止/进行中较远/已逾期/无截止任务派生状态正确",
          created.get(t_todo, {}).get("view_status") == "todo"
          and created.get(t_soon, {}).get("view_status") == "doing" and created.get(t_soon, {}).get("due_soon") is True
          and 1 <= (created.get(t_soon, {}).get("hours_to_due") or 0) <= 24
          and created.get(t_far, {}).get("view_status") == "doing" and created.get(t_far, {}).get("due_soon") is False
          and created.get(t_over, {}).get("view_status") == "overdue" and created.get(t_over, {}).get("can_extend") is True
          and created.get(t_del, {}).get("view_status") == "doing",
          str({k: (v.get("view_status"), v.get("due_soon"), v.get("hours_to_due")) for k, v in created.items()}))

    c.goto(base + "/plans"); c.wait_for("!!document.querySelector('.task-board')", 20); time.sleep(1.1)

    def card_js(title: str):
        lit = json.dumps(title)
        return c.eval(f"""(() => {{const t={lit}; const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()===t); if(!r)return null;return {{group:r.closest('.task-group')?.querySelector('.group-head')?.innerText||'',text:r.innerText,btns:[...r.querySelectorAll('.task-actions button')].map(b=>b.innerText.trim()),id:r.querySelector('.task-actions button')?r.dataset.id||'':''}}; }})()""")

    ct = card_js(t_todo); cs = card_js(t_soon); cf = card_js(t_far); co = card_js(t_over); cd = card_js(t_del)
    check("未来开始任务在待办区，有开始/完成/删除，不显示延期或截止倒计时",
          bool(ct and ct["group"].startswith("待办")) and set(ct["btns"]) == {"开始", "完成", "删除"}
          and "还差" not in ct["text"], str(ct)[:300] if ct else None)
    m = re.search(r"还差\s*(\d+)\s*小时截止", cs["text"]) if cs else None
    check("进行中且≤24h：任务旁显示“还差N小时截止”，并有完成/延期/删除",
          bool(cs and cs["group"].startswith("进行中") and m and 1 <= int(m.group(1)) <= 24
               and set(cs["btns"]) == {"完成", "延期", "删除"}), str(cs)[:350] if cs else None)
    check("进行中且>24h：不显示截止提示/延期，有完成/删除",
          bool(cf and cf["group"].startswith("进行中") and "还差" not in cf["text"]
               and set(cf["btns"]) == {"完成", "删除"}), str(cf)[:300] if cf else None)
    check("已过截止且未完成的任务在已逾期区，有完成/延期/删除",
          bool(co and co["group"].startswith("已逾期") and set(co["btns"]) == {"完成", "延期", "删除"}), str(co)[:300] if co else None)
    check("无截止的进行中任务只显完成/删除（没有虚构截止提示或延期）",
          bool(cd and cd["group"].startswith("进行中") and set(cd["btns"]) == {"完成", "删除"}), str(cd)[:300] if cd else None)
    check("所有当前显示的任务卡片都有「删除」按钮",
          c.eval("[...document.querySelectorAll('.task-row')].every(r=>[...r.querySelectorAll('.task-actions button')].some(b=>b.innerText.trim()==='删除'))"))
    check("旧取消任务未出现在新的四区，也不存在旧分组（已延期/已取消）",
          not any("已取消" in (g or "") or "已延期" in (g or "") for g in [ct and ct["group"], cs and cs["group"]]),
          str(c.eval("[...document.querySelectorAll('.group-head')].map(x=>x.innerText)")))
    c.shot(str(OUT / "03-task-groups-with-deadline-hint.png"), full=False)

    def click_card_btn(title: str, label: str) -> bool:
        return bool(c.eval(f"""(() => {{const t={json.dumps(title)}; const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()===t); if(!r)return false; const b=[...r.querySelectorAll('.task-actions button')].find(b=>b.innerText.trim()==={json.dumps(label)}); if(!b)return false; b.click(); return true; }})()"""))

    # 手动开始：未来待办立刻进入进行中
    check("待办任务可点击「开始」", click_card_btn(t_todo, "开始"))
    moved = c.wait_for(f"(() => {{const t={json.dumps(t_todo)};const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()===t);return !!r && r.closest('.task-group')?.querySelector('.group-head')?.innerText.startsWith('进行中');}})()", 15)
    time.sleep(.3)
    after_start = card_js(t_todo)
    check("手动开始后即使原开始时间未到也立即进入进行中；开始按钮消失",
          bool(moved and after_start and "开始" not in after_start["btns"]), str(after_start)[:300] if after_start else None)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    t_now = next((x for x in (tb.get("data") or {}).get("items", []) if x["id"] == created[t_todo]["id"]), None)
    check("手动开始持久化：API status=doing，view_status=doing", bool(t_now and t_now["status"] == "doing" and t_now["view_status"] == "doing"), str(t_now)[:260] if t_now else None)
    c.shot(str(OUT / "04-manual-start.png"), full=False)

    # 延期：进行中 soon → 改到 >24h，提示消失；已逾期 → 改到未来，回进行中
    check("24h内任务点击「延期」打开修改截止时间弹窗", click_card_btn(t_soon, "延期"))
    c.wait_for("document.querySelector('.modal-card h3')?.innerText.includes('修改截止时间')", 8); time.sleep(.3)
    ext_modal = c.eval("""(() => ({title:document.querySelector('.modal-card h3')?.innerText||'', value:document.querySelector('.modal-card input[type=datetime-local]')?.value||'', text:document.querySelector('.modal-card')?.innerText||''}))()""")
    check("延期弹窗含已回填的截止时间，只改截止不改任务名",
          ext_modal["title"] == "修改截止时间" and ext_modal["value"] != "" and t_soon in ext_modal["text"], str(ext_modal)[:250])
    new_far = now + timedelta(days=3)
    c.eval(f"""(() => {{const i=document.querySelector('.modal-card input[type=datetime-local]');i.value={json.dumps(bj_input(new_far))};i.dispatchEvent(new Event('input',{{bubbles:true}}));i.dispatchEvent(new Event('change',{{bubbles:true}}));[...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='保存').click();return true;}})()""")
    ext_ok = c.wait_for(f"!document.querySelector('.modal-card')", 12); time.sleep(.6)
    after_ext_soon = card_js(t_soon)
    check("进行中任务延期到3天后保存成功：仍在进行中、还差提示和延期按钮消失",
          bool(ext_ok and after_ext_soon and after_ext_soon["group"].startswith("进行中") and "还差" not in after_ext_soon["text"]
               and set(after_ext_soon["btns"]) == {"完成", "删除"}), str(after_ext_soon)[:350] if after_ext_soon else None)

    check("已逾期任务可点击「延期」", click_card_btn(t_over, "延期"))
    c.wait_for("document.querySelector('.modal-card h3')?.innerText.includes('修改截止时间')", 8); time.sleep(.3)
    new_overdue = now + timedelta(days=2)
    c.eval(f"""(() => {{const i=document.querySelector('.modal-card input[type=datetime-local]');i.value={json.dumps(bj_input(new_overdue))};i.dispatchEvent(new Event('input',{{bubbles:true}}));i.dispatchEvent(new Event('change',{{bubbles:true}}));[...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='保存').click();return true;}})()""")
    ext_over = c.wait_for(f"(() => {{const t={json.dumps(t_over)};const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()===t);return !!r && r.closest('.task-group')?.querySelector('.group-head')?.innerText.startsWith('进行中');}})()", 15)
    time.sleep(.4)
    after_ext_over = card_js(t_over)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    o_now = next((x for x in (tb.get("data") or {}).get("items", []) if x["id"] == created[t_over]["id"]), None)
    check("已逾期任务延期到未来后重归进行中：UI分组/API view_status与 due_at 同步改变",
          bool(ext_over and after_ext_over and after_ext_over["group"].startswith("进行中") and o_now
               and o_now["view_status"] == "doing"
               and o_now["due_at"] == iso(new_overdue.replace(second=0, microsecond=0))),
          str(after_ext_over)[:300] if after_ext_over else str(o_now)[:300])
    c.shot(str(OUT / "05-after-extend.png"), full=False)

    # 完成：手动开始的任务 → 已完成，仍有删除
    check("进行中任务有「完成」按钮并点击", click_card_btn(t_todo, "完成"))
    done_ok = c.wait_for(f"(() => {{const t={json.dumps(t_todo)};const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()===t);return !!r && r.closest('.task-group')?.querySelector('.group-head')?.innerText.startsWith('已完成');}})()", 15)
    time.sleep(.3)
    after_done = card_js(t_todo)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    d_now = next((x for x in (tb.get("data") or {}).get("items", []) if x["id"] == created[t_todo]["id"]), None)
    check("点完成后进入已完成，completed_at写入，按钮为撤销完成/删除，不再显示截止提示",
          bool(done_ok and after_done and after_done["group"].startswith("已完成") and d_now and d_now["view_status"] == "done"
               and d_now.get("completed_at") and set(after_done["btns"]) == {"撤销完成", "删除"} and "还差" not in after_done["text"]),
          str(after_done)[:300] if after_done else None)
    c.shot(str(OUT / "06-completed-with-delete.png"), full=False)

    # 删除：未来待办任务删除 → 确认弹窗 → 物理删 + 列表/日历消失
    check("待办任务有「删除」并可打开确认弹窗", click_card_btn(t_del, "删除"))
    c.wait_for("document.querySelector('.modal-card h3')?.innerText.includes('删除任务')", 8); time.sleep(.2)
    del_modal = c.eval("document.querySelector('.modal-card')?.innerText || ''")
    check("删除确认弹窗明确提示任务名、不可恢复且按钮为取消/确认删除",
          t_del in del_modal and "无法恢复" in del_modal and "确认删除" in del_modal)
    c.shot(str(OUT / "07-delete-confirm.png"), full=False)
    c.eval("[...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='确认删除').click(); true")
    del_ok = c.wait_for(f"!document.body.innerText.includes({json.dumps(t_del)})", 12); time.sleep(.4)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    ids = [x["id"] for x in (tb.get("data") or {}).get("items", [])]
    check("确认删除后任务立即从 UI 与 /tasks 列表消失（物理删除）", bool(del_ok) and created[t_del]["id"] not in ids, str(ids)[:120])

    # 日历同步：计划页新建的含起止任务 → 日历对应两天都显示简介；日历新建日程 → 计划页可见且删除同步
    cal_url = base + f"/api/v1/calendar?from={bj_date(ui_start)}&to={bj_date(ui_due)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(cal_url, headers={"Authorization": "Bearer " + token}), timeout=60) as cr:
            stc = cr.status
            cbody = json.loads(cr.read().decode("utf-8"))
    except Exception as exc:
        stc, cbody = 0, {"error": repr(exc)}
    items = (cbody.get("data") or {}).get("items", []) if stc == 200 else []
    mine = [x for x in items if x.get("ref_id") == ui_task["id"]]
    by_occ = {x.get("occurrence"): x for x in mine}
    check("计划页新建任务同步到校园日历：开始日/截止日各一条（对应北京日期），含标题与简介",
          stc == 200 and set(by_occ) == {"start", "due"}
          and by_occ["start"]["date"] == bj_date(ui_start) and by_occ["due"]["date"] == bj_date(ui_due)
          and all(x["title"] == ui_title and x.get("description") == "用于验证新建弹窗与自动分区" for x in mine)
          and by_occ["start"].get("phase_label") == "开始" and by_occ["due"].get("phase_label") == "截止",
          str([(x.get("date"),x.get("occurrence"),x.get("phase_label")) for x in mine]))
    c.goto(f"{base}/calendar?view=list&month={bj_date(ui_start)[:7]}"); time.sleep(1.2)
    caltext = c.eval("document.body.innerText") or ""
    check("在真实校园日历页面（列表视图）能看到该新建任务的标题简介",
          ui_title in caltext, str(caltext.count(ui_title)))
    c.shot(str(OUT / "08-calendar-sync-from-plans.png"), full=False)

    ev_title = f"{prefix}-日历新建日程"
    ev_date = "2027-01-15"
    ev = api(base, "POST", "/api/v1/calendar/events", payload={"title": ev_title, "date": ev_date, "time": "14:30", "note": "来自日历的新日程", "category": "personal"}, token=token)
    ev_data = (ev[1].get("data") or {}) if ev[0] == 201 else {}
    check("从校园日历接口新建个人日程成功", ev[0] == 201 and ev_data.get("id"), str(ev)[:160])
    c.goto(base + "/plans"); c.wait_for("!!document.querySelector('.task-board')", 20); time.sleep(.9)
    evrow = c.eval(f"""(() => {{const r=[...document.querySelectorAll('.event-row')].find(x=>x.querySelector('.event-title')?.innerText.trim()==={json.dumps(ev_title)}); if(!r)return null; return {{text:r.innerText, groupTitle:document.querySelector('.calendar-events .group-head')?.innerText||'', btn:[...r.querySelectorAll('button')].map(b=>b.innerText.trim())}}; }})()""")
    check("校园日历新建的日程能在计划与任务页的「来自校园日历的日程」中看到（标题/日期时间/备注/删除）",
          bool(evrow and ev_title in evrow["text"] and ev_date in evrow["text"] and "14:30" in evrow["text"]
               and "来自日历的新日程" in evrow["text"] and "校园日历" in evrow["groupTitle"]), str(evrow)[:350] if evrow else None)
    c.shot(str(OUT / "09-calendar-event-in-plans.png"), full=False)
    if evrow:
        c.eval(f"""(() => {{const r=[...document.querySelectorAll('.event-row')].find(x=>x.querySelector('.event-title')?.innerText.trim()==={json.dumps(ev_title)}); r.querySelector('button').click(); return true;}})()""")
        c.wait_for("document.querySelector('.modal-card h3')?.innerText.includes('删除日程')", 8); time.sleep(.2)
        c.eval("[...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='确认删除').click(); true")
        evgone = c.wait_for(f"!document.body.innerText.includes({json.dumps(ev_title)})", 12)
        evlist = api(base, "GET", "/api/v1/calendar/events", token=token)[1].get("data") or []
        check("从计划页删除日历日程后，该日程同时从计划页与日历源消失", bool(evgone) and not any(x["id"] == ev_data.get("id") for x in evlist))

    # 响应式：390 宽单列，无横向溢出，页头按钮仍可用
    c.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    time.sleep(.7)
    mob = c.eval("""(() => ({overflow:document.documentElement.scrollWidth-innerWidth, btn:document.querySelector('.new-schedule-btn')?.getBoundingClientRect().toJSON(), rows:document.querySelectorAll('.task-row').length, cols:getComputedStyle(document.querySelector('.task-row')).flexDirection}))()""")
    check("390px：单栏任务卡、无横向溢出、新建日程按钮可见", mob["overflow"] <= 2 and mob["rows"] >= 1 and mob["cols"] == "column" and mob["btn"]["width"] >= 100, str(mob)[:280])
    c.eval("document.querySelector('.new-schedule-btn').click(); true"); c.wait_for("!!document.querySelector('.modal-card')", 8); time.sleep(.25)
    mm = c.eval("({overflow:document.documentElement.scrollWidth-innerWidth, w:document.querySelector('.modal-card').getBoundingClientRect().width, inner:innerWidth})")
    check("390px 新建弹窗不超出视口（单列可滚动）", mm["overflow"] <= 2 and mm["w"] <= mm["inner"], str(mm))
    c.shot(str(OUT / "10-mobile-plans.png"), full=False)

    errs = c.errors()
    check("R37全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failed:
        print("FAILURES:", " | ".join(failed))
        return 1
    print("R37_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
