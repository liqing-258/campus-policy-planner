"""R34 真实浏览器/API 回归：八页副标题删除、收藏搜索比例、五项新评优与问答/指南/匹配闭环。

需在隔离 data/app.db 副本（已运行 tools/add_r34_awards.py）的 5001 服务上运行：
    python tools/r34_ui_check.py http://127.0.0.1:5001
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402
from r25_ui_check import api, api_login, set_query, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r34-qa" / "shots"
REMOVED = [
    ("/", "dashboard", "待办、近期安排和校园事务都从这里开始。"),
    ("/guides", "guides", "按事项查看条件、材料与办理步骤。"),
    ("/match", "match", "逐条核对已复核的政策条件，分清符合、不符合与无法判定。"),
    ("/plans", "plans", "计划由匹配结果生成，确认后才保存；在这里安排步骤、截止时间和完成进度。"),
    ("/calendar", "calendar", "把待办、个人日程和政策时间节点放在一起。原文未给年份的日期会先放在「待确认日期」，由你确认后再进入日历。"),
    ("/library", "library", "浏览政策文件与原文片段，查看版本和效力说明。"),
    ("/favorites", "favorites", "常用的政策、指南、问答和办理事项会保存在这里，状态与原文以知识库当前内容为准。"),
    ("/account", "account", "管理显示名称、登录密码、学生资料和可复用的学生画像。"),
]
AWARDS = [
    ("校园十佳学生", "校园十佳学生评选办法（2026年版）", "top-ten-students", "校园十佳学生申请人", "3.5"),
    ("优秀共青团员", "优秀共青团员评选办法（2026年版）", "outstanding-league-member", "优秀共青团员申请人", "3.0"),
    ("优秀学生干部", "优秀学生干部评选办法（2026年版）", "outstanding-student-cadre", "优秀学生干部申请人", "3.0"),
    ("三好学生", "三好学生评选办法（2026年版）", "three-good-student", "三好学生申请人", "3.3"),
    ("优秀毕业生", "优秀毕业生评选办法（2026年版）", "outstanding-graduate", "优秀毕业生申请人", "3.3"),
]
PROFILE = {
    "student_type": "全日制在校本科生", "grade": 4, "gpa": 3.8, "rank_percent": 8,
    "disciplinary_record": "none", "enrollment_status": "enrolled",
    "poverty_certified": "yes", "major": "计算机科学与技术", "credits_earned": 150,
}
QUESTION_BY_AWARD = {
    "校园十佳学生": "校园十佳学生评选需要哪些条件？",
    "优秀共青团员": "优秀共青团员的申请材料有哪些？",
    "优秀学生干部": "优秀学生干部怎么申请？",
    "三好学生": "三好学生评选条件是什么？",
    "优秀毕业生": "优秀毕业生评选需要满足哪些条件？",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9500)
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

    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 1680, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    st, login = api_login(base, "student", "student123")
    token = (login.get("data") or {}).get("token", "") if st == 200 else ""

    # ------------------------------------------------ 1. 八张截图红框副标题全删
    for idx, (path, name, removed) in enumerate(REMOVED, 1):
        c.goto(base + path)
        c.wait_for("!!document.querySelector('h2')", 15)
        time.sleep(.9)
        page = c.eval("""(() => ({text:document.body.innerText,
          pageHeadPs:document.querySelectorAll('.page-head p').length,
          heroHint:document.querySelectorAll('.hero-hint').length,
          h2:document.querySelector('h2')?.innerText||''}))()""")
        check(f"第{idx}张图红框副标题已删除：{name}",
              removed not in page["text"] and page["pageHeadPs"] == 0 and page["heroHint"] == 0
              and bool(page["h2"]), str({"pageHeadPs": page["pageHeadPs"], "heroHint": page["heroHint"]}))
        c.shot(str(OUT / f"01-{name}-subtitle-removed.png"), full=False)

    # 管理员账号页同样不显示旧的登录/显示名副标题（与学生共用同一模板）
    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123"))
    c.clear_events()
    c.goto(base + "/account")
    c.wait_for("!!document.querySelector('h2')", 15)
    time.sleep(.4)
    admin_account = c.eval("({text:document.body.innerText, ps:document.querySelectorAll('.page-head p').length})")
    check("管理员个人页也不再显示被删副标题（账号页共用模板）",
          "管理显示名称与登录密码。" not in admin_account["text"] and admin_account["ps"] == 0,
          str(admin_account["ps"]))
    check("管理员工作台问候区旧服务提示也随组件删除",
          not c.eval("!!document.querySelector('.hero-hint')"))
    c.goto(base + "/"); c.wait_for("!!document.querySelector('.hero-text h2')", 15); time.sleep(.4)
    check("管理员工作台副标题旧文案不再出现",
          "在这里查看数据、管理用户，维护政策与规则。" not in (c.eval("document.body.innerText") or ""))
    check("切回学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()

    # ------------------------------------------------ 2. 我的收藏：搜索框与搜索按钮比例
    c.goto(base + "/favorites")
    c.wait_for("!!document.querySelector('.search-row .btn')", 15)
    time.sleep(.5)
    fav = c.eval("""(() => {const row=document.querySelector('.search-row'), i=row.querySelector('input'),
      bs=[...row.querySelectorAll('.btn')]; const ir=i.getBoundingClientRect(), rr=row.getBoundingClientRect();
      return {rowW:rr.width, inputW:ir.width, inputH:ir.height, flex:getComputedStyle(i).flexGrow,
        buttons:bs.map(b=>{const r=b.getBoundingClientRect();return {text:b.innerText.trim(),w:r.width,h:r.height,
          ws:getComputedStyle(b).whiteSpace,fs:getComputedStyle(b).fontSize,oneLine:r.height<=44}}),
        overflow:row.scrollWidth-row.clientWidth, docOverflow:document.documentElement.scrollWidth-innerWidth};})()""")
    search_btn = next((b for b in fav["buttons"] if b["text"] == "搜索"), None)
    check("收藏页搜索框自动占剩余宽度，搜索按钮不再被挤成竖排",
          bool(search_btn) and fav["flex"] == "1" and fav["inputW"] > fav["rowW"] * .8
          and 70 <= search_btn["w"] <= 120 and search_btn["h"] >= 40
          and search_btn["ws"] == "nowrap" and search_btn["oneLine"]
          and fav["overflow"] <= 0 and fav["docOverflow"] <= 2,
          str(fav))
    fav_before = c.eval("document.querySelectorAll('.fav-card').length")
    set_query(c, ".search-row input", "计算机")
    time.sleep(.3)
    with_kw = c.eval("""(() => {const row=document.querySelector('.search-row');
      return [...row.querySelectorAll('.btn')].map(b=>{const r=b.getBoundingClientRect();return {t:b.innerText.trim(),w:r.width,h:r.height,ws:getComputedStyle(b).whiteSpace,top:r.top};})})()""")
    search_with_clear = next((b for b in with_kw if b["t"] == "搜索"), None)
    clear_btn = next((b for b in with_kw if b["t"] == "清空"), None)
    check("输入关键词后“搜索/清空”按钮同排横排、不折行且保持至少40px高",
          bool(search_with_clear and clear_btn)
          and abs(search_with_clear["top"] - clear_btn["top"]) <= 2
          and all(b["h"] >= 40 and b["ws"] == "nowrap" for b in with_kw),
          str(with_kw))
    c.shot(str(OUT / "02-favorites-search-proportioned.png"), full=False)
    c.eval("[...document.querySelectorAll('.search-row .btn')].find(b=>b.innerText.trim()==='搜索').click(); true")
    filtered_ok = c.wait_for("document.querySelectorAll('.fav-card').length < " + str(fav_before), 10)
    time.sleep(.3)
    fav_after = c.eval("({rows:document.querySelectorAll('.fav-card').length,text:document.body.innerText.slice(-300)})")
    check("收藏搜索按钮横排后仍能正常触发搜索（3条收藏筛选后只剩计算机相关）",
          bool(filtered_ok) and 0 < fav_after["rows"] < fav_before and "计算机" in fav_after["text"],
          str({"before": fav_before, **fav_after})[:300])

    # ------------------------------------------------ 3. 资料库/指南/匹配的新增五项
    st, docs_body = api(base, "GET", "/api/v1/documents?page=1&page_size=100", token=token)
    docs = (docs_body.get("data") or {}).get("items", []) if st == 200 else []
    titles = {d["title"] for d in docs}
    new_docs = {t: next((d for d in docs if d["title"] == t), None) for _, t, _, _, _ in AWARDS}
    new_rows = [new_docs[t] for _, t, _, _, _ in AWARDS]
    check("知识库新增五份政策文档（总25份）、均已索引且各4个片段（R35清理后与全新解析一致）",
          st == 200 and len(docs) == 25
          and all(d and d.get("parse_status") == "indexed" and d.get("chunk_count") == 4
                  and d.get("effective_status") == "unknown" for d in new_rows),
          str({"docs": len(docs), "found": [t for t, d in new_docs.items() if d]}))
    st, gd = api(base, "GET", "/api/v1/guides", token=token)
    gstats = (gd.get("data") or {}).get("stats", {}) if st == 200 else {}
    honors = next((x for x in (gd.get("data") or {}).get("categories", []) if x["id"] == "honors"), {})
    check("校园事务指南：34→39 项已收录，评奖评优 3→8 项且全部有政策依据",
          st == 200 and gstats.get("item_count") == 39 and gstats.get("available_count") == 39
          and gstats.get("category_count") == 8 and honors.get("item_count") == 8
          and honors.get("available_count") == 8, str({"stats": gstats, "honors": honors}))

    for award, title, key, group, threshold in AWARDS:
        st, res = api(base, "GET", "/api/v1/guides/items?q=" + urllib.parse.quote(award), token=token)
        items = (res.get("data") or {}).get("items", []) if st == 200 else []
        st2, detail_body = api(base, "GET", f"/api/v1/guides/items/{key}", token=token)
        detail = detail_body.get("data") or {}
        check(f"指南可搜索并查看「{title}」原文（{key}）",
              st == 200 and any(i["key"] == key for i in items)
              and st2 == 200 and detail.get("availability") == "ok"
              and detail.get("document", {}).get("title") == title
              and detail.get("actions", {}).get("match", {}).get("available") is True
              and any(threshold in (b.get("text") or "") for b in detail.get("blocks", [])),
              str({"q": len(items), "avail": detail.get("availability"), "doc": detail.get("document", {}).get("title")}))
        # 浏览器实际搜索走一遍（只取首个命中卡片进入详情）
        c.goto(base + "/guides")
        c.wait_for("!!document.querySelector('input[aria-label=\"搜索校园事务\"]')", 15)
        set_query(c, 'input[aria-label="搜索校园事务"]', award)
        found = c.wait_for(
            f"[...document.querySelectorAll('.item-head strong')].some(x=>x.innerText.includes({award!r}))", 15)
        cards = c.eval("[...document.querySelectorAll('.item-card')].map(x=>x.innerText.trim())") or []
        check(f"浏览器搜索「{award}」出现对应指南卡", bool(found) and any(award in x for x in cards), str(cards)[:300])

    # API：已复核资格规则、匹配入口与课程门类
    st, md = api(base, "GET", "/api/v1/documents?page=1&page_size=50&match_ready=1", token=token)
    match_docs = (md.get("data") or {}).get("items", []) if st == 200 else []
    for award, title, key, group, threshold in AWARDS:
        row = next((d for d in match_docs if d["title"] == title), None)
        check(f"「{title}」已进入可匹配政策并暴露申请奖项「{group}」",
              bool(row and group in row.get("rule_summary", {}).get("target_groups", [])
                   and row.get("rule_summary", {}).get("approved_conditions", 0) >= 4),
              str(row.get("rule_summary") if row else None))
        st2, mb = api(base, "POST", "/api/v1/matches",
                      payload={"document_id": row["id"] if row else "", "profile": PROFILE, "target_group": group},
                      token=token)
        rr = (mb.get("data") or {}) if st2 == 200 else {}
        check(f"「{title}」按奖项匹配返回资格条件结果（非2008/空）",
              st2 == 200 and mb.get("code") == 0 and rr.get("target_group") == group
              and (rr.get("summary") or {}).get("total", 0) >= 4
              and (rr.get("summary") or {}).get("met", 0) >= 3,
              str({"summary": rr.get("summary"), "message": mb.get("message")}))

    # ------------------------------------------------ 4. 匹配页申请奖项：去括号 + 只列可匹配奖项（R35 无政策分组）+ 自动切政策
    c.goto(base + "/match")
    c.wait_for("!!document.querySelector('.field.award select')", 15)
    time.sleep(.8)
    opts = c.eval("""(() => {
      const s=document.querySelector('.field.award select');
      return {first:s.options[0]?.innerText.trim()||'', labels:[...s.options].map(o=>o.innerText.trim()),
        groups:[...s.querySelectorAll('optgroup')].map(g=>({label:g.label,names:[...g.children].map(o=>o.innerText.trim())})),
        selected:s.selectedOptions[0]?.innerText.trim()||'', policy:document.querySelector('.field.grow select')?.selectedOptions[0]?.innerText.trim()||''};
    })()""")
    new_groups = [group for _, _, _, group, _ in AWARDS]
    old_awards = ["国家励志奖学金申请人", "校级助学金申请人", "优秀学生标兵申请人"]
    non_awards = ["家庭经济困难的全日制本专科学生", "未办理生源地贷款的家庭经济困难学生", "申请推免的应届本科毕业生"]
    check("申请奖项首项严格为“不区分奖项”，不再带括号说明",
          opts["first"] == "不区分奖项" and "（" not in opts["first"], str(opts["first"]))
    check("申请奖项下拉只列可匹配奖项：8项（含5新+3旧），顺带说明可自动切政策",
          set(opts["labels"][1:]) == set(new_groups + old_awards)
          and len(opts["labels"]) == 9, str(opts["labels"]))
    check("R35：申请奖项无 optgroup 政策文件标题，也不混入非奖项适用对象",
          len(opts["groups"]) == 0 and not any(x in opts["labels"] for x in non_awards)
          and not any("办法" in x for x in opts["labels"]),
          str({"optgroups": len(opts["groups"]), "labels": opts["labels"]}))

    chosen = c.eval("""(() => {
      const s=document.querySelector('.field.award select');
      const o=[...s.options].find(x=>x.innerText.trim()==='校园十佳学生申请人');
      if(!o) return false; s.value=o.value; s.dispatchEvent(new Event('change',{bubbles:true})); return true;
    })()""")
    okay_switch = c.wait_for("document.querySelector('.field.grow select')?.selectedOptions[0]?.innerText.includes('校园十佳学生评选办法') && document.querySelector('.field.award select')?.selectedOptions[0]?.innerText.trim()==='校园十佳学生申请人'", 10)
    time.sleep(.4)
    check("选择“校园十佳学生申请人”会自动切换政策文件为该评选办法，并保持选中奖项",
          bool(chosen and okay_switch), str(c.eval("({p:document.querySelector('.field.grow select')?.selectedOptions[0]?.innerText,a:document.querySelector('.field.award select')?.selectedOptions[0]?.innerText})")))
    c.shot(str(OUT / "03-match-new-award-selected.png"), full=False)

    # 用 UI 真正跑一次新奖项匹配（后续纯读结果，不写计划）
    c.eval("""(() => {
      window.__f=(label)=>[...document.querySelectorAll('.profile-grid .field')].find(el=>el.querySelector('span')?.textContent.trim()===label);
      const set=(label,value)=>{const el=window.__f(label)?.querySelector('input,select'); if(!el) throw new Error('no field '+label);
        if(el.tagName==='SELECT'){const o=[...el.options].find(x=>x.value===value||x.textContent.trim()===value); if(!o) throw new Error('no option '+value); el.value=o.value;}
        else el.value=value;
        el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      set('学生类型','全日制在校本科生'); set('年级','4'); set('平均学分绩点','3.8'); set('专业排名百分比','8');
      set('纪律处分记录','none'); set('学籍状态','enrolled'); set('家庭经济困难认定','yes'); set('专业','计算机科学与技术'); set('已修学分','150');
      return true;
    })()""")
    time.sleep(.6)
    c.eval("[...document.querySelectorAll('button.btn')].find(b=>b.textContent.trim()==='开始匹配').click(); true")
    got_match = c.wait_for("!!document.querySelector('.group-title') && document.body.innerText.includes('匹配结论')", 60)
    result_text = c.eval("document.body.innerText") or ""
    check("从聚合下拉选校园十佳学生后可由 UI 完成匹配并出现结论",
          bool(got_match) and "校园十佳学生" in result_text and "匹配结论" in result_text
          and "已按「校园十佳学生申请人」过滤" in result_text,
          result_text[-300:])
    c.shot(str(OUT / "04-match-new-award-result.png"), full=False)

    # ------------------------------------------------ 5. 智能问答：检索+真实 LLM+UI发送
    st, health = api(base, "GET", "/api/v1/health")
    h = (health.get("data") or {}) if st == 200 else {}
    # /health 的 chunk_count 沿用全表计法（含历史软删除文件留下的3个旧片段）。
    # R35 合并7份markdown的孤立标题块后活动片段合计159（全表行162）。
    check("健康检查确认文档25份、chunk计数162（含3个历史软删片段；活动=159）",
          h.get("document_count") == 25 and h.get("chunk_count") == 162
          and sum(d.get("chunk_count", 0) for d in docs) == 159,
          str({"document_count": h.get("document_count"), "chunk_count": h.get("chunk_count")}))
    qa_checks: list[str] = []
    for award, title, key, group, threshold in AWARDS:
        question = QUESTION_BY_AWARD[award]
        st, qbody = api(base, "POST", "/api/v1/qa/ask", payload={"question": question}, token=token)
        d = qbody.get("data") or {}
        cites = d.get("citations") or []
        cited_titles = {c.get("document_title") for c in cites}
        answer = d.get("answer") or ""
        ok = (st == 200 and qbody.get("code") == 0 and title in cited_titles
              and award in answer and len(answer) > 40)
        check(f"智能问答真实解答「{question}」，引用来自新政策且答案包含奖项",
              ok, str({"citations": sorted(x for x in cited_titles if x), "answer": answer[:120]}))
        if ok:
            qa_checks.append(award)

    # UI 真正发一条新奖项问题
    c.eval("localStorage.clear(); sessionStorage.clear(); true")
    check("重新学生 UI 登录（准备智能问答）", ui_login(c, base, "student", "student123"))
    c.clear_events()
    c.goto(base + "/ask")
    c.wait_for("!!document.querySelector('.composer-box textarea')", 20); time.sleep(1.0)
    question = QUESTION_BY_AWARD["校园十佳学生"]
    c.eval(f"""(() => {{const el=document.querySelector('.composer-box textarea');
      el.value={question!r}; el.dispatchEvent(new Event('input',{{bubbles:true}})); return true;}})()""")
    time.sleep(.2)
    c.eval("[...document.querySelectorAll('button')].find(b=>b.innerText.trim()==='发送')?.click(); true")
    got_answer = c.wait_for("!!document.querySelector('.answer-text')", 120)
    time.sleep(.6)
    ans = c.eval("document.querySelector('.answer-text')?.innerText || ''") if got_answer else ""
    check("智能问答页面可直接提问新增奖项，显示解答而非拒答",
          bool(got_answer) and "校园十佳学生" in ans and "3.5" in ans, ans[:220])
    c.shot(str(OUT / "05-ask-new-award-answer.png"), full=False)

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("R34_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
