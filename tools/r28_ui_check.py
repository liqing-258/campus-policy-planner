"""R28 业务细节回归：空画像不保存、载入按钮禁用提示、全站去掉效力未核实、日历去重提示、问答欢迎Logo。

需先在**全新的** data/app.db 副本上启动 5001/指定端口服务（学生尚无保存画像）：
    python tools/r28_ui_check.py http://127.0.0.1:5001
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402
from r25_ui_check import api, api_login, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r28-qa" / "shots"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9390)
    a = ap.parse_args()
    base = a.base.rstrip("/")
    OUT.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failures.append(name + (f" · {detail}" if detail else ""))

    def set_input(selector_expr: str, value: str) -> None:
        c.eval("""((value) => {
          const el = %s;
          if (!el) return false;
          const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
          setter.call(el, value);
          el.dispatchEvent(new Event('input', { bubbles: true }));
          el.dispatchEvent(new Event('change', { bubbles: true }));
          return true;
        })(%r)""" % (selector_expr, value))

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})

    # 保存前先拿一个 API token 用于核对后端状态。
    st_login, login = api_login(base, "student", "student123")
    token = (login.get("data") or {}).get("token", "") if st_login == 200 else ""
    st_docs, docs_data = api(base, "GET", "/api/v1/documents?page=1&page_size=100", token=token)
    multi_doc = next(
        (d["id"] for d in (docs_data.get("data") or {}).get("items", [])
         if "本科生奖学金评审办法" in d.get("title", "") and "2026" in d.get("title", "")),
        "",
    ) if st_docs == 200 else ""
    st_before, prof_before = api(base, "GET", "/api/v1/student-profile", token=token)
    before_profile = (prof_before.get("data") or {}).get("profile", {}) if st_before == 200 else None
    check("前置：测试副本中学生尚无保存画像", before_profile == {}, str(before_profile))

    # 复跑时同一浏览器页面可能还留有上一次的 sessionStorage 画像草稿；先清掉再从前端登录。
    c.goto(base + "/"); c.eval("localStorage.clear(); sessionStorage.clear(); true")
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.goto(base + "/match")
    c.wait_for("!!document.querySelector('.profile-grid') && document.querySelectorAll('.saved-profile-row button').length >= 2", 15)
    time.sleep(1.0)
    initial = c.eval("""(() => {
      const row=document.querySelector('.saved-profile-row');
      const load=[...row.querySelectorAll('button')].find(b=>b.innerText.trim()==='载入已保存画像');
      const save=[...row.querySelectorAll('button')].find(b=>b.innerText.trim()==='保存当前画像');
      return { loadDisabled: !!load?.disabled, loadTitle: load?.getAttribute('title') || '',
               saveDisabled: !!save?.disabled, err: row.querySelector('.err-line')?.innerText || '',
               ok: row.querySelector('.ok-line')?.innerText || '', fill: document.querySelector('.fill-hint')?.innerText.trim() || '' };
    })()""")
    check("无保存画像时『载入已保存画像』按钮禁用", initial["loadDisabled"] is True, str(initial))
    check("禁用按钮悬停提示为『尚未保存我的画像』", initial["loadTitle"] == "尚未保存我的画像", initial["loadTitle"])
    check("未填任何信息时『保存当前画像』按钮可点击（由点击后校验）", initial["saveDisabled"] is False)

    # ① 空表点击保存：旁边显示指定提示，不发请求、不落库。
    c.eval("[...document.querySelectorAll('.saved-profile-row button')].find(b=>b.innerText.trim()==='保存当前画像').click(); true")
    empty_msg = c.wait_for("[...document.querySelectorAll('.saved-profile-row .err-line')].some(x=>x.innerText.includes('尚未填写任何信息，无法保存'))", 5)
    check("空表点击『保存当前画像』旁边显示『尚未填写任何信息，无法保存』", bool(empty_msg), str(c.eval("document.querySelector('.saved-profile-row')?.innerText")))
    after_empty = c.eval("""(() => { const row=document.querySelector('.saved-profile-row'); return { err:row.querySelector('.err-line')?.innerText||'', ok:row.querySelector('.ok-line')?.innerText||'' }; })()""")
    check("空表保存不显示成功提示、仅显示错误提示", after_empty["ok"] == "" and after_empty["err"].strip() == "尚未填写任何信息，无法保存", str(after_empty))
    st_if, prof_if = api(base, "GET", "/api/v1/student-profile", token=token)
    check("空表保存没有写入数据库（profile 仍为{}）", st_if == 200 and (prof_if.get("data") or {}).get("profile") == {}, str(prof_if))

    # ② 填入合法学生信息后保存：旁边只显示“保存成功”，按钮变可用。
    set_input("[...document.querySelectorAll('input')].find(i=>(i.placeholder||'').includes('3.2'))", "3.25")
    c.eval("[...document.querySelectorAll('.saved-profile-row button')].find(b=>b.innerText.trim()==='保存当前画像').click(); true")
    ok_msg = c.wait_for("[...document.querySelectorAll('.saved-profile-row .ok-line')].some(x=>x.innerText.trim()==='保存成功')", 15)
    after_save = c.eval("""(() => { const row=document.querySelector('.saved-profile-row'); const load=[...row.querySelectorAll('button')].find(b=>b.innerText.trim()==='载入已保存画像'); return { ok:row.querySelector('.ok-line')?.innerText.trim()||'', err:row.querySelector('.err-line')?.innerText.trim()||'', loadDisabled:!!load?.disabled, loadTitle:load?.getAttribute('title')||'' }; })()""")
    check("填入学生信息后保存，旁边显示『保存成功』", bool(ok_msg) and after_save["ok"] == "保存成功" and after_save["err"] == "", str(after_save))
    st_saved, saved = api(base, "GET", "/api/v1/student-profile", token=token)
    saved_profile = (saved.get("data") or {}).get("profile", {}) if st_saved == 200 else {}
    check("保存成功真实写入后端（gpa=3.25）且有 updated_at", saved_profile.get("gpa") == 3.25 and bool((saved.get("data") or {}).get("updated_at")), str(saved_profile))
    check("保存后『载入已保存画像』变为可用，title 改为载入提示", after_save["loadDisabled"] is False and after_save["loadTitle"] != "尚未保存我的画像", str(after_save))
    c.shot(str(OUT / "01-match-save-success.png"), full=False)
    c.eval("[...document.querySelectorAll('.actions button')].find(b=>b.innerText.trim()==='开始匹配').click(); true")
    matched = c.wait_for("!!document.querySelector('.summary')", 30); time.sleep(.5)
    result_body = c.eval("document.body.innerText") or ""
    check("第二张图两张红框告警卡已去掉，匹配结论与逐条结果仍在", bool(matched) and "匹配结论" in result_body and "仅核对了部分条件" not in result_body and "该政策存在" not in result_body and "有效状态未唯一确定" not in result_body, "matched=" + str(bool(matched)))
    c.shot(str(OUT / "01b-match-result-clean.png"), full=False)

    c.goto(base + "/match"); time.sleep(1.2)
    persisted = c.eval("""(() => { const row=document.querySelector('.saved-profile-row'); const load=[...row.querySelectorAll('button')].find(b=>b.innerText.trim()==='载入已保存画像'); return { disabled:!!load?.disabled, gpa:[...document.querySelectorAll('input')].find(i=>(i.placeholder||'').includes('3.2'))?.value||'' }; })()""")
    check("重新进入匹配页：曾保存的画像可载入，字段自动恢复", persisted["disabled"] is False and persisted["gpa"] == "3.25", str(persisted))

    # ③ 全站不再出现“效力未核实”（学生所有主要页面）。
    student_routes = ["/", "/guides", "/guides/excellent-scholarship", "/ask", "/library", "/favorites", "/account", "/match", "/plans", "/calendar"]
    hits: list[str] = []
    for route in student_routes:
        c.goto(base + route); time.sleep(1.0)
        if c.eval("document.body.innerText.includes('效力未核实')"):
            hits.append(route)
    check("学生端所有主要页面均不再显示『效力未核实』", not hits, str(hits))
    # 展开知识库的 2026 奖学金文档（含多版本、详情 meta），旧状态标签也不应出现。
    c.goto(base + "/library?doc=" + multi_doc)
    c.wait_for("!!document.querySelector('.detail-row')", 15); time.sleep(1.4)
    detail_text = c.eval("document.body.innerText") or ""
    check("知识库展开多版本文件后仍无『效力未核实』且版本信息正常加载", bool(multi_doc) and "效力未核实" not in detail_text and "历史版本" in detail_text, multi_doc or "未找到文档")
    c.shot(str(OUT / "02-library-no-status-badge.png"), full=False)

    # ④ 问答欢迎区用最新版 LogoMark。
    c.goto(base + "/ask"); c.wait_for("!!document.querySelector('.composer-box textarea')", 15); time.sleep(.6)
    logo = c.eval("""(() => ({ hello:!!document.querySelector('.hello'), logo:!!document.querySelector('.hello .logo-mark svg'), label:document.querySelector('.hello .logo-mark svg')?.getAttribute('aria-label') || '', old:!!document.querySelector('.hello-mark') }))()""")
    check("问答欢迎区已换新版 LogoMark，不再显示旧『知』字块", logo["hello"] and logo["logo"] and "你的校园政策理解助手" in logo["label"] and not logo["old"], str(logo))
    c.shot(str(OUT / "03-ask-new-logo.png"), full=False)
    # 真问一次，确认模型回答里 / 渲染层也不会出现旧标签。
    q = "申请国家励志奖学金需要满足哪些条件？"
    c.eval("""((value) => { const el=document.querySelector('.composer-box textarea'); el.value=value;
      el.dispatchEvent(new Event('input',{bubbles:true})); return true; })(%r)""" % q)
    c.eval("document.querySelector('.send').click(); true")
    answered = c.wait_for("!!document.querySelector('.answer-text') && !document.querySelector('.thinking')", 180)
    time.sleep(.5)
    answer_body = c.eval("document.body.innerText") or ""
    check("智能问答正文及页面也不显示旧标签『效力未核实』", bool(answered) and "效力未核实" not in answer_body, "answered=" + str(bool(answered)))

    # ⑤ 日历：点击一个“年份待确认”的可编辑任务，日期补填区只保留上方说明，不再重复红框文字。
    # R38 已把全部既有任务补齐起止时间，不再有可点的无日期旧任务；本回归自行创建一条两端留空的
    # 任务（R38 新建允许），验证原“待确认日期→补完整年月日”编辑器仍工作，结束按 id 清理。
    st_tmp, tmp_task = api(base, "POST", "/api/v1/tasks",
                           payload={"title": "R28临时无日期任务",
                                    "description": "用于回归日期补填编辑器；上方保留未给出年份的一次性说明"}, token=token)
    tmp_task_id = (tmp_task.get("data") or {}).get("id") if st_tmp == 201 else ""
    check("R38后仍能创建两端留空的待办供日历待确认日期使用", bool(tmp_task_id), str(tmp_task)[:160])
    c.goto(base + "/calendar"); c.wait_for("!!document.querySelector('.ugroup')", 15); time.sleep(1.0)
    # R29 新增两份政策的截止时间也会进入“年份待确认”，第一项可能是只读的「政策节点」
    # （kind=policy，不渲染日期编辑器）。找一条真正可补年份的任务/个人日程。
    if c.eval("!!document.querySelector('.more-link')"):
        c.eval("document.querySelector('.more-link').click(); true"); time.sleep(.3)
    picked = False
    cal = {"picked": False, "side": "", "editor": "", "inputType": "", "dateValue": "", "noteStill": False}
    for idx in range(40):
        clicked = c.eval("""(() => { const rows=[...document.querySelectorAll('.urow')];
          const row=rows[%d]; if(!row) return false; row.click(); return true; })()""" % idx)
        if not clicked:
            break
        time.sleep(.35)
        cal = c.eval("""(() => { const side=document.querySelector('.side-card'); const ed=document.querySelector('.date-editor'); const inp=ed?.querySelector('input[type=date]');
          return { picked:!!ed, side:side?.innerText||'', editor:ed?.innerText||'', inputType:inp?.type||'', dateValue:inp?.value||'', noteStill: side?.innerText.includes('未给出年份')||false }; })()""")
        if cal["picked"]:
            picked = True
            break
    check("能在年份待确认列表找到可编辑的任务并打开日期编辑器", bool(picked), str(cal["side"][:160]))
    check("日历年份待确认详情已删除重复的红框文字", bool(picked) and bool(cal["picked"]) and "原文只写了" not in cal["editor"] and "年份需要你来确认" not in cal["editor"], cal["editor"][:160])
    check("上方的一次性说明仍保留，未误删必要上下文", cal["noteStill"] and cal["editor"].count("未给出年份") == 0, "noteStill=" + str(cal["noteStill"]))
    check("日期输入仍是原生 date 字段，可从空白填完整年月日", cal["inputType"] == "date" and cal["dateValue"] == "", str({k: cal[k] for k in ("inputType", "dateValue")}))
    c.shot(str(OUT / "04-calendar-hint-deduplicated.png"), full=False)
    if tmp_task_id:
        api(base, "DELETE", f"/api/v1/tasks/{tmp_task_id}", token=token)

    # ⑥ 管理员页面也做一次全站文案扫描（含政策内容核对页签）。
    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123")); time.sleep(.4)
    admin_hits: list[str] = []
    for route in ("/", "/admin", "/admin/manage", "/rules", "/library"):
        c.goto(base + route); time.sleep(1.0)
        if route == "/admin/manage":
            c.eval("(() => { const b=[...document.querySelectorAll('.tabs button')].find(x=>x.innerText.includes('政策内容核对')); if(b){b.click();} return true; })()")
            time.sleep(.5)
        if c.eval("document.body.innerText.includes('效力未核实')"):
            admin_hits.append(route)
    check("管理员端页面/政策内容核对也不再显示『效力未核实』", not admin_hits, str(admin_hits))
    c.shot(str(OUT / "05-admin-no-status-badge.png"), full=False)

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:"); [print(" -", x) for x in failures]
        return 1
    print("R28_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
