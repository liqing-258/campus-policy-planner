"""R38 浏览器/API 验收：删两处红框文字/右侧按钮放大/无时间任务设置时间/全部既有任务补齐时间。"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402
from r25_ui_check import api, api_login, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r38-qa" / "shots"


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(tzinfo=None).isoformat() + "Z"


def bj_input(dt: datetime) -> str:
    return (dt + timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9650)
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
    prefix = f"R38验收{tag}"

    # ---- 1) 既有36条全部补齐时间（含隐藏 cancelled；保留用户已有时间/标题）----
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    all_tasks = (tb.get("data") or {}).get("items", []) if stt == 200 else []
    check("既有任务36条全量返回，两个时间字段全部非空（待办/进行中/已逾期/已完成/已取消）",
          len(all_tasks) == 36 and all(t.get("start_at") and t.get("due_at") for t in all_tasks),
          f"n={len(all_tasks)}, nulls={[(t['title'][:16],bool(t.get('start_at')),bool(t.get('due_at'))) for t in all_tasks if not (t.get('start_at') and t.get('due_at'))][:4]}")
    raw_counts = {k: sum(1 for t in all_tasks if t["status"] == k) for k in ("todo", "doing", "done", "cancelled")}
    view_counts = {k: sum(1 for t in all_tasks if t.get("view_status") == k) for k in ("todo", "doing", "overdue", "done")}
    check("补齐后 raw 分区保持：待办18/进行中1/已完成16/已取消1；派生 待办17/进行中1/已逾期1/已完成16",
          raw_counts == {"todo": 18, "doing": 1, "done": 16, "cancelled": 1}
          and view_counts == {"todo": 17, "doing": 1, "overdue": 1, "done": 16}
          and all(not t.get("can_set_time") for t in all_tasks), f"{raw_counts} / {view_counts}")
    final_task = next((t for t in all_tasks if t["title"] == "期末考试复习"), None)
    check("用户已设置的时间不覆盖：期末考试复习仍为 12-05 08:23 → 12-12 08:23 UTC",
          bool(final_task and final_task["start_at"].startswith("2026-12-05T08:23:00")
               and final_task["due_at"].startswith("2026-12-12T08:23:00")), str(final_task)[:240] if final_task else None)
    edited = next((t for t in all_tasks if t["title"] == "（我改过）提交申请表与成绩单"), None)
    check("用户改过的任务标题与已完成/取消任务内容保留；仅补其缺失时间",
          bool(edited and edited["start_at"] and edited["due_at"] and edited["status"] == "todo"), str(edited)[:220] if edited else None)
    od = next((t for t in all_tasks if t.get("view_status") == "overdue"), None)
    check("既有逾期任务保留原截止（2026-09-09 00:00 UTC=北京08:00）且只补了更早的start",
          bool(od and od["due_at"].startswith("2026-09-09T00:00:00") and od["start_at"] < od["due_at"]), str(od)[:240] if od else None)

    # ---- 2) 计划与任务页面：旧“未设置”消失，右侧按钮放大 ----
    c.goto(base + "/plans"); c.wait_for("!!document.querySelector('.task-board')", 20); time.sleep(.9)
    initial = c.eval("""(() => {
      const all=[...document.querySelectorAll('.page-head .new-schedule-btn, .task-actions button, .event-row > button')].map(b=>{const s=getComputedStyle(b),r=b.getBoundingClientRect();return {t:b.innerText.trim(),w:Math.round(r.width),h:Math.round(r.height),fs:parseFloat(s.fontSize),ff:s.fontFamily}});
      return {board:document.querySelector('.task-board').innerText.includes('未设置'), settings:[...document.querySelectorAll('.task-actions button')].filter(b=>b.innerText.trim()==='设置时间').length,
        newBtn:all.find(x=>x.t==='新建日程'), right:all.filter(x=>x.t!=='新建日程'), overflow:document.documentElement.scrollWidth-innerWidth,
        rows:document.querySelectorAll('.task-row').length, groups:[...document.querySelectorAll('.group-head')].map(x=>x.innerText.trim())};
    })()""")
    check("页面初始没有任何“未设置”：35条可见旧任务均显示开始/截止时间", initial["board"] is False and initial["rows"] == 35 and initial["settings"] == 0, str(initial)[:260])
    check("右上「新建日程」按钮放大：≥132×46、字号≥15.5px",
          initial["newBtn"] and initial["newBtn"]["w"] >= 132 and initial["newBtn"]["h"] >= 46 and initial["newBtn"]["fs"] >= 15.5, str(initial["newBtn"]))
    check("全部右侧任务操作按钮（开始/完成/延期/撤销完成/删除）放大：均≥86×44、字号15px且单行",
          len(initial["right"]) >= 80 and all(x["w"] >= 86 and x["h"] >= 44 and x["fs"] >= 15 for x in initial["right"])
          and len({(x["h"],x["fs"]) for x in initial["right"]}) == 1,
          str(sorted({(x["t"], x["w"], x["h"], x["fs"]) for x in initial["right"]}))[:450])
    check("1680宽无横向溢出，进行中/待办/已逾期/已完成四区存在", initial["overflow"] <= 2
          and any(x.startswith("进行中") for x in initial["groups"]) and any(x.startswith("待办") for x in initial["groups"])
          and any(x.startswith("已逾期") for x in initial["groups"]) and any(x.startswith("已完成") for x in initial["groups"]), str(initial["groups"]))
    c.shot(str(OUT / "01-plans-bigger-buttons-all-times.png"), full=False)

    # ---- 3) 第一张图：延期弹窗说明整段删除 ----
    opened = c.eval("""(() => {const g=[...document.querySelectorAll('.task-group')].find(x=>x.querySelector('.group-head')?.innerText.startsWith('已逾期')); const b=[...g.querySelectorAll('.task-actions button')].find(x=>x.innerText.trim()==='延期'); if(!b)return false;b.click();return true;})()""")
    c.wait_for("document.querySelector('.modal-card h3')?.innerText.includes('修改截止时间')", 8); time.sleep(.25)
    ext = c.eval("({text:document.querySelector('.modal-card').innerText, inputs:document.querySelectorAll('.modal-card input[type=datetime-local]').length})")
    check("延期弹窗仍正常打开且有标题/任务名/新截止输入/取消保存",
          bool(opened) and "修改截止时间" in ext["text"] and ext["inputs"] == 1 and "新的截止时间" in ext["text"] and "保存" in ext["text"], str(ext)[:220])
    check("延期弹窗红框说明文字整段删除，无残留（仍早于当前时间/回到进行中提示均无）",
          "新的截止时间晚于当前北京时间后" not in ext["text"] and "仍早于当前时间则保持" not in ext["text"]
          and "任务会回到「进行中」" not in ext["text"], str(ext)[:220])
    c.shot(str(OUT / "02-extend-modal-clean.png"), full=False)
    c.eval("[...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='取消').click(); true")
    c.wait_for("!document.querySelector('.modal-card')", 5)

    # ---- 4) 第三张图：日历红框提示删除 ----
    c.goto(base + "/calendar"); c.wait_for("!!document.querySelector('.calendar')", 20); time.sleep(.8)
    cal = c.eval("({text:document.body.innerText, notice:document.querySelectorAll('p.notice').length, h2:document.querySelector('h2')?.innerText||''})")
    stc, cdata = api(base, "GET", "/api/v1/calendar?from=2026-12-01&to=2026-12-31", token=token)
    check("校园日历加载正常，红框顶部提示整条不再出现在页面",
          cal["h2"] == "校园日历" and cal["notice"] == 0 and "政策原文只给出月日、没有年份的" not in cal["text"]
          and "不会自动补年份，统一列在" not in cal["text"], str(cal)[:200])
    check("日历API的 notice 返回空串（提示不再回流），待确认日期区/数据仍保留",
          stc == 200 and cdata["data"]["notice"] == "" and "待确认日期" in cal["text"], str(cdata.get("data", {}).get("notice")))
    c.shot(str(OUT / "03-calendar-notice-removed.png"), full=False)

    # ---- 5) 新建时可留空起止；待办显示“设置时间”，点开始后进行中也保留 ----
    c.goto(base + "/plans"); c.wait_for("!!document.querySelector('.task-board')", 20); time.sleep(.8)
    c.eval("document.querySelector('.new-schedule-btn').click(); true"); c.wait_for("!!document.querySelector('.modal-card[role=dialog]')", 8); time.sleep(.25)
    modal = c.eval("""(() => {const m=document.querySelector('.modal-card'); const ls=[...m.querySelectorAll('label.form-field')]; return {labels:ls.map(l=>l.querySelector('span')?.innerText.trim()||''),
      dates:[...m.querySelectorAll('input[type=datetime-local]')].map(i=>i.value), startStar:!!ls[1]?.querySelector('em')};})()""")
    check("新建弹窗R38：起始/截止均标可不填且默认都为空（不再把起始标成必填）",
          any("项目起始时间（可不填）" == x for x in modal["labels"]) and any(x.startswith("截止时间") and "可不填" in x for x in modal["labels"])
          and modal["dates"] == ["", ""] and modal["startStar"] is False, str(modal))
    title_a = f"{prefix}-无时间任务A"
    c.eval(f"""(() => {{const m=document.querySelector('.modal-card'); const set=(el,v)=>{{el.value=v;el.dispatchEvent(new Event('input',{{bubbles:true}}));el.dispatchEvent(new Event('change',{{bubbles:true}}));}};
      set(m.querySelector('input[maxlength="100"]'),{json.dumps(title_a)}); set(m.querySelector('textarea'),'起止都未填，新建后应有设置时间');
      [...m.querySelectorAll('.modal-actions button')].find(b=>b.innerText.trim()==='创建').click(); return true;}})()""")
    hit_a = c.wait_for(f"!document.querySelector('.modal-card') && document.body.innerText.includes({json.dumps(title_a)})", 15); time.sleep(.5)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    ta = next((t for t in (tb.get("data") or {}).get("items", []) if t["title"] == title_a), None)
    check("起止都留空也能创建成功：两端null、raw/view=待办、can_set_time=true",
          bool(hit_a and ta and ta["start_at"] is None and ta["due_at"] is None and ta["status"] == "todo"
               and ta["view_status"] == "todo" and ta.get("can_set_time") is True and not ta.get("can_start") is False), str(ta)[:230] if ta else None)

    def card_js(title: str):
        return c.eval(f"""(() => {{const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()==={json.dumps(title)}); if(!r)return null; return {{group:r.closest('.task-group')?.querySelector('.group-head')?.innerText||'',text:r.innerText,btns:[...r.querySelectorAll('.task-actions button')].map(b=>b.innerText.trim()),
          sizes:[...r.querySelectorAll('.task-actions button')].map(b=>{{const s=getComputedStyle(b),q=b.getBoundingClientRect();return {{t:b.innerText.trim(),w:Math.round(q.width),h:Math.round(q.height),fs:parseFloat(s.fontSize)}};}})}}; }})()""")

    def click_btn(title: str, label: str) -> bool:
        return bool(c.eval(f"""(() => {{const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()==={json.dumps(title)}); if(!r)return false; const b=[...r.querySelectorAll('.task-actions button')].find(b=>b.innerText.trim()==={json.dumps(label)}); if(!b)return false;b.click();return true;}})()"""))

    ca = card_js(title_a)
    check("无时间新任务在待办：显示“未设置”，按钮为 设置时间+开始+完成+删除",
          bool(ca and ca["group"].startswith("待办") and ca["text"].count("未设置") == 2 and set(ca["btns"]) == {"设置时间", "开始", "完成", "删除"}), str(ca)[:380] if ca else None)
    check("「设置时间」按钮也同步放大（≥86×44、15px，单行）",
          bool(ca and any(s["t"] == "设置时间" and s["w"] >= 86 and s["h"] >= 44 and s["fs"] >= 15 for s in ca["sizes"])
               and all(s["h"] >= 44 and s["fs"] >= 15 for s in ca["sizes"])), str(ca["sizes"] if ca else None))
    c.eval(f"(()=>{{const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()==={json.dumps(title_a)});r?.scrollIntoView({{block:'center'}});return true}})()"); time.sleep(.3)
    c.shot(str(OUT / "04-untimed-todo-with-set-time.png"), full=False)

    check("无时间任务在待办可点击「开始」", click_btn(title_a, "开始"))
    c.wait_for(f"(() => {{const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()==={json.dumps(title_a)});return !!r && r.closest('.task-group')?.querySelector('.group-head')?.innerText.startsWith('进行中');}})()", 12); time.sleep(.4)
    ca2 = card_js(title_a)
    check("点开始进入进行中，两端仍空时“设置时间”仍保留：设置时间+完成+删除",
          bool(ca2 and ca2["group"].startswith("进行中") and set(ca2["btns"]) == {"设置时间", "完成", "删除"} and ca2["text"].count("未设置") == 2), str(ca2)[:340] if ca2 else None)
    check("无时间任务点「设置时间」打开弹窗", click_btn(title_a, "设置时间"))
    c.wait_for("document.querySelector('.modal-card h3')?.innerText === '设置时间'", 8); time.sleep(.3)
    tm = c.eval("({text:document.querySelector('.modal-card').innerText, dates:[...document.querySelectorAll('.modal-card input[type=datetime-local]')].map(i=>i.value)})")
    check("设置时间弹窗含项目起始时间(必填)/截止时间(可不填)两输入，默认空",
          "项目起始时间" in tm["text"] and "截止时间（可不填）" in tm["text"] and len(tm["dates"]) == 2 and tm["dates"] == ["", ""], str(tm)[:280])
    c.eval("[...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='保存').click(); true"); time.sleep(.35)
    terr = c.eval("document.querySelector('.modal-card .form-error')?.innerText || ''")
    check("设置时间时项目起始时间为空被拦截，提示并保持弹窗", "请选择项目起始时间" in terr and c.eval("!!document.querySelector('.modal-card')"), terr)
    # 设置近24h内（实际是6h后）截止→进行中且出倒计时；设置时间按钮消失
    start_set = (now - timedelta(hours=2)).replace(second=0, microsecond=0)
    due_set = (now + timedelta(hours=6)).replace(second=0, microsecond=0)
    c.eval(f"""(() => {{const ins=document.querySelectorAll('.modal-card input[type=datetime-local]'); const set=(el,v)=>{{el.value=v;el.dispatchEvent(new Event('input',{{bubbles:true}}));el.dispatchEvent(new Event('change',{{bubbles:true}}));}};
      set(ins[0],{json.dumps(bj_input(start_set))}); set(ins[1],{json.dumps(bj_input(due_set))}); [...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='保存').click(); return true;}})()""")
    set_ok = c.wait_for("!document.querySelector('.modal-card')", 12); time.sleep(.7)
    ca3 = card_js(title_a)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    ta2 = next((t for t in (tb.get("data") or {}).get("items", []) if t["id"] == ta["id"]), None)
    check("设置时间保存成功：进行中卡片立即显示起止时间/“还差N小时截止”，设置时间按钮消失且出现延期",
          bool(set_ok and ca3 and ca3["group"].startswith("进行中") and "设置时间" not in ca3["btns"]
               and set(ca3["btns"]) == {"完成", "延期", "删除"} and "还差" in ca3["text"] and ca3["text"].count("未设置") == 0
               and ta2 and ta2["view_status"] == "doing" and ta2["due_soon"] is True and ta2["can_set_time"] is False),
          str(ca3)[:420] if ca3 else None)
    c.eval(f"(()=>{{const r=[...document.querySelectorAll('.task-row')].find(x=>x.querySelector('.task-title')?.innerText.trim()==={json.dumps(title_a)});r?.scrollIntoView({{block:'center'}});return true}})()"); time.sleep(.3)
    c.shot(str(OUT / "05-untimed-doing-time-set.png"), full=False)

    # ---- 6) 第二个无时间任务：在待办直接设置未来起始→保持待办、按钮消失 ----
    title_b = f"{prefix}-无时间任务B"
    stb, rb = api(base, "POST", "/api/v1/tasks", payload={"title": title_b, "description": "待办直接设置时间"}, token=token)
    tb_id = (rb.get("data") or {}).get("id") if stb == 201 else None
    c.goto(base + "/plans"); c.wait_for("!!document.querySelector('.task-board')", 20); time.sleep(.8)
    cb = card_js(title_b)
    check("第二个无时间任务在待办也显示设置时间（同为待办+两端空规则）", bool(cb and cb["group"].startswith("待办") and "设置时间" in cb["btns"]), str(cb)[:300] if cb else None)
    click_btn(title_b, "设置时间"); c.wait_for("document.querySelector('.modal-card h3')?.innerText === '设置时间'", 8); time.sleep(.25)
    future_start = now + timedelta(days=2); future_due = now + timedelta(days=4)
    c.eval(f"""(() => {{const ins=document.querySelectorAll('.modal-card input[type=datetime-local]'); const set=(el,v)=>{{el.value=v;el.dispatchEvent(new Event('input',{{bubbles:true}}));el.dispatchEvent(new Event('change',{{bubbles:true}}));}};
      set(ins[0],{json.dumps(bj_input(future_start))}); set(ins[1],{json.dumps(bj_input(future_due))}); [...document.querySelectorAll('.modal-card .modal-actions button')].find(b=>b.innerText.trim()==='保存').click(); return true;}})()""")
    c.wait_for("!document.querySelector('.modal-card')", 12); time.sleep(.7)
    cb2 = card_js(title_b)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    tb2 = next((t for t in (tb.get("data") or {}).get("items", []) if t["id"] == tb_id), None)
    check("待办任务补未来起止后仍在待办、按时显示起止、设置时间消失（raw todo+start>now）",
          bool(cb2 and cb2["group"].startswith("待办") and "设置时间" not in cb2["btns"] and "未设置" not in cb2["text"]
               and tb2 and tb2["status"] == "todo" and tb2["view_status"] == "todo" and tb2["start_at"] and tb2["due_at"] and tb2["can_set_time"] is False),
          str(cb2)[:360] if cb2 else None)
    c.shot(str(OUT / "06-todo-set-future-times.png"), full=False)

    # ---- 7) 390 响应式：大按钮换行但无横向溢出 ----
    c.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True}); time.sleep(.7)
    mob = c.eval("""(() => {const all=[...document.querySelectorAll('.task-actions button')].map(b=>{const r=b.getBoundingClientRect();return {w:Math.round(r.width),h:Math.round(r.height),right:r.right};});
      return {overflow:document.documentElement.scrollWidth-innerWidth,minW:Math.min(...all.map(x=>x.w)),minH:Math.min(...all.map(x=>x.h)),maxRight:Math.max(...all.map(x=>x.right)),iw:innerWidth,btnWidth:Math.round(document.querySelector('.new-schedule-btn').getBoundingClientRect().width)};})()""")
    check("390宽：按钮仍≥86×44，自动换行且不溢出视口（maxRight≤视口）", mob["overflow"] <= 2 and mob["minW"] >= 86 and mob["minH"] >= 44 and mob["maxRight"] <= mob["iw"] and mob["btnWidth"] >= 100, str(mob))
    c.shot(str(OUT / "07-mobile-large-buttons.png"), full=False)

    # 恢复桌面后 QA API 确认两条新任务最终状态
    c.send("Emulation.setDeviceMetricsOverride", {"width": 1680, "height": 1000, "deviceScaleFactor": 1, "mobile": False}); time.sleep(.2)
    stt, tb = api(base, "GET", "/api/v1/tasks?page=1&page_size=100", token=token)
    final_items = (tb.get("data") or {}).get("items", [])
    final_ids = {t["id"]: t for t in final_items}
    want_ids = [ta["id"], tb_id] if ta and tb_id else []
    check("测试新增两条均有完整起止时间且 can_set_time=false（旧任务补齐不受新增影响，总38条）",
          len(final_items) == 38 and all(final_ids[x].get("start_at") and final_ids[x].get("due_at") and final_ids[x]["can_set_time"] is False for x in want_ids), str(len(final_items)))
    errs = c.errors()
    check("R38全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failed:
        print("FAILURES:", " | ".join(failed)); return 1
    print("R38_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
