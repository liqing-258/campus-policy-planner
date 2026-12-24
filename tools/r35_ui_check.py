"""R35 真实浏览器/API 回归：统一下拉、政策/问答模板声明清理、奖项扁平化、工作台文案与字号。

在隔离 data/app.db 副本（由 tools/r35_clean_policy_text.py 清理）的 5001 服务上运行：
    python tools/r35_ui_check.py http://127.0.0.1:5001
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402
from r25_ui_check import api, api_login, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r35-qa" / "shots"
BANNED = ["示例大学", "演示语料", "AI 撰写", "AI撰写", "虚构政策", "AI生成", "非正式政策",
          "不是任何真实院校", "不作为实际", "不作为办事依据", "【资料性质】", "课程项目"]
QA_BANNED = BANNED + ["未标注正式发布日期", "无法确认其是否现行有效", "不能作为实际办事依据"]
STUDENT_ROUTES = ["/", "/guides", "/ask", "/library", "/favorites", "/account", "/match", "/plans", "/calendar"]
ADMIN_ROUTES = ["/admin", "/admin/manage", "/rules"]
AWARD_LABELS = {
    "国家励志奖学金申请人", "优秀学生标兵申请人", "校级助学金申请人", "优秀毕业生申请人",
    "优秀学生干部申请人", "优秀共青团员申请人", "校园十佳学生申请人", "三好学生申请人",
}
NON_AWARDS = {"家庭经济困难的全日制本专科学生", "未办理生源地贷款的家庭经济困难学生", "申请推免的应届本科毕业生"}


def hits(text: str, terms=BANNED) -> list[str]:
    return [x for x in terms if x in text]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9560)
    a = ap.parse_args()
    base = a.base.rstrip("/")
    OUT.mkdir(parents=True, exist_ok=True)
    launch(port=a.port)
    c = Cdp(a.port)
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failures.append(name + (f" · {detail}" if detail else ""))

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1680, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    st, login = api_login(base, "student", "student123")
    token = (login.get("data") or {}).get("token", "") if st == 200 else ""
    api_headers_ok = st == 200 and bool(token)

    # ---------------------------------------------- 1. API：全库文件/chunk/scope_note 无模板文字
    st, ds = api(base, "GET", "/api/v1/documents?page=1&page_size=100", token=token)
    docs = (ds.get("data") or {}).get("items", []) if st == 200 else []
    all_chunk_text: list[str] = []
    chunk_total = 0
    per_doc = {}
    for d in docs:
        st2, cr = api(base, "GET", f"/api/v1/documents/{d['id']}/chunks?page=1&page_size=100", token=token)
        items = (cr.get("data") or {}).get("items", []) if st2 == 200 else []
        per_doc[d["title"]] = len(items)
        chunk_total += len(items)
        all_chunk_text.extend(x.get("content") or "" for x in items)
    scope_text = "\n".join(d.get("scope_note") or "" for d in docs)
    chunk_text = "\n".join(all_chunk_text)
    combined = chunk_text + "\n" + scope_text
    h = hits(combined)
    check("25份活动文档的全部159个片段与scope_note已无示例/AI/虚构/非正式/不作为等文字",
          st == 200 and len(docs) == 25 and chunk_total == 159 and not h
          and all((d.get("chunk_count") == per_doc.get(d["title"])) for d in docs),
          str({"docs": len(docs), "chunks": chunk_total, "hits": h}))
    check("清理后正文仍保留关键政策数字（3.5/15%/3.0/30%/3.3/20%）和章节",
          all(x in chunk_text for x in ["3.5", "15%", "3.0", "30%", "3.3", "20%", "第一章 总则", "第四条"]))
    check("知识库文档标题/文件名均不再带示例大学前缀",
          all("示例大学" not in d.get("title", "") and "示例大学" not in d.get("file_name", "") for d in docs))
    check("文档摘要区 scope_note 全部为空，不再把免责声明当政策摘要展示",
          all(not (d.get("scope_note") or "").strip() for d in docs))
    manifest = json.loads((ROOT / "knowledge" / "policy_manifest.json").read_text(encoding="utf-8"))
    check("policy_manifest.json 的 totals/hash 与清理后文件一致，无模板声明",
          manifest["totals"] == {"documents": 25, "chunks": 159} and not hits(json.dumps(manifest, ensure_ascii=False))
          and all(d["chunks"] == per_doc.get(d["title"]) for d in manifest["documents"]))

    # 指南39项全部详情均无这些文字
    st, gs = api(base, "GET", "/api/v1/guides", token=token)
    gstats = (gs.get("data") or {}).get("stats", {}) if st == 200 else {}
    guide_hits: list[str] = []
    for item in (gs.get("data") or {}).get("items", []) if st == 200 else []:
        st3, gd = api(base, "GET", f"/api/v1/guides/items/{item['key']}", token=token)
        if st3 != 200:
            guide_hits.append(f"HTTP{st3}:{item['key']}")
            continue
        found = hits(json.dumps(gd.get("data") or {}, ensure_ascii=False))
        if found:
            guide_hits.append(f"{item['key']}:{found}")
    check("校园事务指南39项（评奖评优8项）详情与原文摘录不再含模板免责文字",
          st == 200 and gstats.get("item_count") == 39 and gstats.get("available_count") == 39 and not guide_hits,
          str({"stats": gstats, "hits": guide_hits[:5]}))
    st, g1 = api(base, "GET", "/api/v1/guides/items/top-ten-students", token=token)
    g1 = (g1.get("data") or {})
    check("校园十佳学生指南仍正常展示原文条件（含3.5/前15%），可用匹配",
          st == 200 and g1.get("availability") == "ok" and g1.get("actions", {}).get("match", {}).get("available") is True
          and "3.5" in json.dumps(g1, ensure_ascii=False) and "15%" in json.dumps(g1, ensure_ascii=False))

    # ---------------------------------------------- 2. API：历史回答和真实LLM新回答都不含模板声明
    st, cv = api(base, "GET", "/api/v1/conversations?page=1&page_size=30", token=token)
    convs = (cv.get("data") or {}).get("items", []) if st == 200 else []
    target_conv = next((x for x in convs if x.get("title") == "什么是校园十佳学生？"), None)
    old_answer = ""
    old_cits = ""
    if target_conv:
        stm, msgs = api(base, "GET", f"/api/v1/conversations/{target_conv['id']}/messages?page=1&page_size=50", token=token)
        rows = (msgs.get("data") or {}).get("items", []) if stm == 200 else []
        old_messages = [m for m in rows if m.get("role") == "assistant" and "荣誉称号" in (m.get("content") or "")]
        if old_messages:
            old_answer = old_messages[0].get("content") or ""
            old_cits = json.dumps(old_messages[0].get("citations") or [], ensure_ascii=False)
    check("已有历史提问“什么是校园十佳学生？”的旧回答已清理，不再出现红框模板句",
          bool(old_answer) and "是本校的一项荣誉称号" in old_answer
          and not hits(old_answer, QA_BANNED) and not hits(old_cits) and "本办法为课程项目" not in old_answer,
          old_answer[:170])

    qa_questions = ["什么是校园十佳学生？", "三好学生评选条件是什么？", "新生入学报到时间是什么时候？"]
    for q in qa_questions:
        stq, qr = api(base, "POST", "/api/v1/qa/ask", payload={"question": q}, token=token)
        d = qr.get("data") or {}
        ans = d.get("answer") or ""
        cits_text = json.dumps(d.get("citations") or [], ensure_ascii=False)
        bad = hits(ans + "\n" + cits_text, QA_BANNED)
        check(f"真实LLM新回答无免责套话：「{q}」", stq == 200 and qr.get("code") == 0 and d.get("mode") == "llm"
              and len(ans) > 40 and not bad, str({"hits": bad, "answer": ans[:160]}))
        if q == qa_questions[0]:
            check("新回答直接描述校园十佳学生（不再把“示例大学（AI虚构声明）”插进句子）",
                  ans.lstrip("“\"「\n ").startswith("校园十佳学生") and "本校" in ans and "AI" not in ans and "虚构" not in ans,
                  ans[:130])
            c.shot(str(OUT / "04-ask-clean-new-answer.png"), full=False)

    # ---------------------------------------------- 3. 浏览器：全站无 datalist，年级/学籍状态同款标准 select
    no_datalist_pages = []
    for path in STUDENT_ROUTES:
        c.goto(base + path); time.sleep(.8)
        no_datalist_pages.append((path, c.eval("document.querySelectorAll('datalist,input[list]').length")))
    check("学生9个功能路由均无 input+datalist 深色下拉建议浮层",
          all(n == 0 for _, n in no_datalist_pages), str(no_datalist_pages))
    c.goto(base + "/match"); c.wait_for("!!document.querySelector('.profile-grid select')", 15); time.sleep(.6)
    m0 = c.eval("""(() => {const f=(label)=>[...document.querySelectorAll('.profile-grid .field')].find(el=>el.querySelector('span')?.textContent.trim()===label)?.querySelector('select');
      const g=f('年级'), e=f('学籍状态'); const cs=(el)=>{const s=getComputedStyle(el);return {tag:el.tagName,class:el.className,height:s.height,bg:s.backgroundColor,border:s.borderColor,radius:s.borderRadius,font:s.fontSize}};
      return {grade:g?{...cs(g),options:[...g.options].map(o=>o.textContent.trim()),list:g.getAttribute('list'),size:g.size,multiple:g.multiple}:null,
        status:e?cs(e):null,datalists:document.querySelectorAll('datalist,input[list]').length,allSelectClass:[...document.querySelectorAll('.profile-grid select')].map(x=>x.className)};})()""")
    check("年级为标准 select；R43后未选学生类型时只有未填写（不再默认展示1–8）",
          bool(m0["grade"]) and m0["grade"]["tag"] == "SELECT" and m0["grade"]["options"] == ["未填写"]
          and m0["grade"]["list"] is None and m0["grade"]["size"] == 0 and not m0["grade"]["multiple"],
          str(m0["grade"]))
    same_style = bool(m0["grade"] and m0["status"]) and all(m0["grade"][k] == m0["status"].get(k) for k in ("height", "bg", "border", "radius", "font"))
    check("年级下拉与学籍状态下拉的样式完全一致（高/底色/边框/圆角/字号）", same_style, str({"grade": {k: m0["grade"].get(k) for k in ("height", "bg", "border", "radius", "font")} if m0["grade"] else None, "status": m0["status"]}))
    # R43：新增 是否有挂科 / 政治面貌 两个标准下拉（7 = 原5 + 新2；门数输入框条件显示）。
    check("匹配画像区全部7个下拉都是同一个标准 .select 控件（R43新增2个；无其它下拉实现）",
          m0["datalists"] == 0 and len(m0["allSelectClass"]) == 7 and all(x == "select" for x in m0["allSelectClass"]), str(m0["allSelectClass"]))
    c.eval("""(() => {const el=[...document.querySelectorAll('.profile-grid .field')].find(x=>x.querySelector('span')?.textContent.trim()==='学生类型').querySelector('select'); el.value='全日制在校本科生'; el.dispatchEvent(new Event('change',{bubbles:true})); return true;})()""")
    time.sleep(.3)
    g4 = c.eval("""(() => {let el=[...document.querySelectorAll('.profile-grid .field')].find(x=>x.querySelector('span')?.textContent.trim()==='年级').querySelector('select'); return [...el.options].map(o=>o.textContent.trim());})()""")
    check("选本科后年级标准下拉动态只剩未填写+1–4年级", g4 == ["未填写", "1 年级", "2 年级", "3 年级", "4 年级"], str(g4))
    c.shot(str(OUT / "01-match-grade-standard-select.png"), full=False)

    # ---------------------------------------------- 4. 申请奖项：无政策文件名、无optgroup、只8个奖项
    aw = c.eval("""(() => {const s=document.querySelector('.field.award select');return {n:s?.options.length||0,labels:[...s?.options||[]].map(o=>o.textContent.trim()),optgroups:s?.querySelectorAll('optgroup').length||0,html:s?.innerHTML.slice(0,160)};})()""")
    check("R35申请奖项下拉仅8个可匹配奖项+不区分奖项，无任何政策文件分组标题/optgroup",
          aw["n"] == 9 and set(aw["labels"][1:]) == AWARD_LABELS and aw["optgroups"] == 0 and not any("办法" in x for x in aw["labels"]),
          str({"n": aw["n"], "labels": aw["labels"], "optgroups": aw["optgroups"]}))
    check("非奖项适用对象不混入申请奖项下拉（仍可通过原匹配能力按原参数使用）",
          not any(x in aw["labels"] for x in NON_AWARDS), str([x for x in aw["labels"] if x in NON_AWARDS]))
    c.shot(str(OUT / "02-match-awards-flat-only.png"), full=False)

    # ---------------------------------------------- 5. 工作台：删年份待确认说明、四个快捷入口字号放大
    c.goto(base + "/"); c.wait_for("!!document.querySelector('.quick-card')", 15); time.sleep(.8)
    dash = c.eval("""(() => ({text:document.body.innerText,heads:document.querySelectorAll('.undated-head').length,chips:document.querySelectorAll('.uchip').length,
      quicks:[...document.querySelectorAll('.quick-card')].map(x=>({text:x.querySelector('strong')?.innerText||'',size:getComputedStyle(x.querySelector('strong')).fontSize,href:x.getAttribute('href')})),
      overflow:document.documentElement.scrollWidth-innerWidth}))()""")
    check("工作台已删除“年份待确认 N 条”和“政策原文只给月日…补完才会进入日历”整段说明",
          "年份待确认" not in dash["text"] and "政策原文只给了月日" not in dash["text"]
          and "系统不替你补" not in dash["text"] and dash["heads"] == 0, str({"heads": dash["heads"], "chips": dash["chips"]}))
    check("仅删说明文字，年份待确认的待补日期快捷芯片仍保留可点",
          dash["chips"] > 0, str(dash["chips"]))
    check("四个快捷跳转框标题字号由13.5px调大到16px，仍为同一行4个",
          len(dash["quicks"]) == 4 and all(q["size"] == "16px" for q in dash["quicks"])
          and [q["text"] for q in dash["quicks"]] == ["智能政策问答", "资格条件匹配", "校园事务指南", "我的校园日历"],
          str(dash["quicks"]))
    check("放大后工作台无横向溢出", dash["overflow"] <= 2, str(dash["overflow"]))
    c.shot(str(OUT / "03-dashboard-clean-quick-cards.png"), full=False)

    # ---------------------------------------------- 6. 浏览器：历史回答、知识库页面无模板文字
    c.goto(base + "/library"); c.wait_for("document.querySelectorAll('.doc-table tbody tr').length>0 && document.body.innerText.includes('159')", 20); time.sleep(.7)
    libtext = c.eval("document.body.innerText") or ""
    check("政策知识库列表页不再显示“示例大学/AI生成的示例大学演示语料…”摘要，仍显示25份/159片段",
          not hits(libtext) and len(libtext) > 500 and "159" in libtext and "25" in libtext,
          str({"len": len(libtext), "hits": hits(libtext)}))
    c.goto(base + "/ask"); c.wait_for("!!document.querySelector('.composer-box textarea')", 20); time.sleep(.8)
    c.eval("document.querySelector('.composer-box textarea').focus(); true"); time.sleep(.3)
    c.shot(str(OUT / "05-ask-clean-input.png"), full=False)

    # ---------------------------------------------- 7. 管理员：规则编辑器已移除 datalist；页面无模板文字
    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123")); c.clear_events()
    for path in ADMIN_ROUTES:
        c.goto(base + path); time.sleep(.8)
        if path == "/rules":
            c.wait_for("document.querySelectorAll('.rule-list li').length > 0", 15)
            c.eval("[...document.querySelectorAll('button')].find(b=>b.innerText.trim()==='编辑规则')?.click(); true")
            c.wait_for("!!document.querySelector('.rule-editor')", 10); time.sleep(.3)
            rr = c.eval("""(() => {const ed=document.querySelector('.rule-editor');const inputs=[...ed.querySelectorAll('input')].map(x=>({list:x.getAttribute('list'),ph:x.getAttribute('placeholder')}));return {datalists:document.querySelectorAll('datalist,input[list]').length,inputs};})()""")
            check("规则编辑器的预期值输入已无 datalist/input[list]（统一原生控件，仍可自由输入阈值）",
                  rr["datalists"] == 0 and all(x["list"] is None for x in rr["inputs"]) and any((x["ph"] or "").startswith("如：3.0") for x in rr["inputs"]), str(rr))
            c.shot(str(OUT / "06-rules-editor-no-datalist.png"), full=False)
        else:
            check(f"管理员页面 {path} 无 datalist/input[list] 且无旧AI声明",
                  c.eval("document.querySelectorAll('datalist,input[list]').length") == 0
                  and not hits(c.eval("document.body.innerText") or ""), "")

    errs = c.errors()
    check("R35全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("R35_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
