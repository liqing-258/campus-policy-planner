"""R29 真实浏览器回归：知识库表格与详情、问答回复区、新增可匹配政策与最终版本。

运行前须在**隔离的 data/app.db 副本**上启动 5001 服务（该副本初始应无最终版本）：
    python tools/r29_ui_check.py http://127.0.0.1:5001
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
from r25_ui_check import api, api_login, set_query, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r29-qa" / "shots"
BASE_TITLE = "本科生奖学金评审办法"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9392)
    a = ap.parse_args()
    base = a.base.rstrip("/")
    OUT.mkdir(parents=True, exist_ok=True)
    launch(port=a.port)
    c = Cdp(a.port)
    failures: list[str] = []

    def fresh_login(user: str, pwd: str) -> bool:
        c.goto(base + "/")
        c.eval("localStorage.clear(); sessionStorage.clear(); true")
        return ui_login(c, base, user, pwd)

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failures.append(name + (f" · {detail}" if detail else ""))

    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})

    # 先经 API 拿文档 ID 与“选择最终版本前”的准确状态
    st, login = api_login(base, "student", "student123")
    token = (login.get("data") or {}).get("token", "") if st == 200 else ""
    st, docs_payload = api(base, "GET", "/api/v1/documents?page_size=100", token=token)
    docs = (docs_payload.get("data") or {}).get("items", []) if st == 200 else []
    by_title = {d["title"]: d for d in docs}
    d25 = by_title.get("本科生奖学金评审办法（2025年版）", {})
    d26 = by_title.get("本科生奖学金评审办法（2026年版）", {})
    new_titles = [
        "优秀学生标兵评选办法（2026年版）", "校级助学金评审办法（2026年版）",
        "校园十佳学生评选办法（2026年版）", "优秀共青团员评选办法（2026年版）",
        "优秀学生干部评选办法（2026年版）", "三好学生评选办法（2026年版）",
        "优秀毕业生评选办法（2026年版）",
    ]
    check("新克隆/升级后的知识库为25份，含R29新增两份与R34新增五份评优政策",
          len(docs) == 25 and all(t in by_title for t in new_titles),
          f"{len(docs)} 份 / " + str([t for t in new_titles if t in by_title]))

    # ================================================================ 管理员：表格
    admin_login_ok = fresh_login("admin", "admin123")
    check("管理员 UI 登录", admin_login_ok)
    # 同一个 CDP profile 可能带着上一次未关闭标签的旧会话；启动后的首次
    # 自动恢复若指向已不存在的会话，会在我们清完缓存之前留下一条 404 日志。
    # 从业务断言开始重新计数，不把这条迁移残留当成 R29 页面错误。
    c.clear_events()
    if d26:
        c.goto(base + "/library?doc=" + d26["id"])
    else:
        c.goto(base + "/library")
    c.wait_for("!!document.querySelector('.doc-table .detail-row')", 15)
    time.sleep(2.0)
    table = c.eval("""(() => {
      const table = document.querySelector('.doc-table');
      const ths = [...table.querySelectorAll('thead th')].map(x => x.innerText.trim());
      const rows = [...table.querySelectorAll('tbody tr:not(.detail-row)')];
      const cols = [...table.querySelectorAll('thead th')].map(x => Math.round(x.getBoundingClientRect().width));
      return {
        ths, cols, layout: getComputedStyle(table).tableLayout,
        firstWidths: cols, totalWidth: Math.round(table.getBoundingClientRect().width),
        deptAlign: getComputedStyle(table.querySelector('td.dept-cell')).textAlign,
        deptHeadAlign: getComputedStyle(table.querySelectorAll('thead th')[1]).textAlign,
        hasDoc25: !!document.querySelector('#doc-%s'),
        hasDoc26: !!document.querySelector('#doc-%s'),
        buttons: [...document.querySelectorAll('.final-version-btn')].map(x => x.innerText.trim()),
      };
    })()""" % (d25.get("id", ""), d26.get("id", "")))
    check("知识库表头只剩7列（版本/片段两列已删）",
          table["ths"] == ["标题", "部门", "类型", "大小", "状态", "上传时间", ""], str(table["ths"]))
    check("知识库表格固定布局、列宽铺满且不再拥挤",
          table["layout"] == "fixed" and sum(table["firstWidths"]) >= table["totalWidth"] - 3
          and min(table["firstWidths"]) >= 80 and table["cols"][-1] >= 180, str(table["firstWidths"]))
    check("部门列的表头和数据统一居中（占位—也居中）",
          table["deptAlign"] == "center" and table["deptHeadAlign"] == "center",
          str({k: table[k] for k in ("deptAlign", "deptHeadAlign")}))

    selected = c.eval("""(() => {
      const td = document.querySelector('.doc-table tr.active td');
      const normal = [...document.querySelectorAll('.doc-table tbody tr:not(.active):not(.detail-row) td')][0];
      return { bg: td ? getComputedStyle(td).backgroundColor : '', normalBg: normal ? getComputedStyle(normal).backgroundColor : '',
               shadow: td ? getComputedStyle(td).boxShadow : '', allShadows: [...document.querySelectorAll('.doc-table tr.active td')]
                 .filter(x => getComputedStyle(x).boxShadow !== 'none').length };
    })()""")
    check("选中行只保留整行浅底色，不再有每格深绿隔断",
          bool(selected["bg"]) and selected["bg"] != selected["normalBg"]
          and selected["shadow"] == "none" and selected["allShadows"] == 0, str(selected))

    detail = c.eval("""(() => {
      const root = document.querySelector('.detail-row');
      const text = root?.innerText || '';
      return {
        text,
        h4: [...root.querySelectorAll('h4')].map(x => ({ t: x.innerText.trim(), size: parseFloat(getComputedStyle(x).fontSize) })),
        chunkHead: [...root.querySelectorAll('.chunk header')].slice(0, 2).map(x => parseFloat(getComputedStyle(x).fontSize)),
        chunkTitle: parseFloat(getComputedStyle(root.querySelector('.chunk header .muted')).fontSize),
        vis: document.body.innerText.includes('政策摘要') && document.body.innerText.includes('历史版本') && document.body.innerText.includes('原文片段'),
      };
    })()""")
    check("红框四处文字已删除：版本日期行、无现行提示、片段计数提示",
          "发布日期未知" not in detail["text"] and "没有任何一版被标注" not in detail["text"]
          and "共 4 个片段" not in detail["text"] and "按顺序展示" not in detail["text"]
          and "历史版本" in detail["text"] and "当前查看" in detail["text"], "red-box text absent")
    check("知识库详情的小标题字号已放大（h4≥15.5px，片段小标题≥14px）",
          detail["h4"] and all(x["size"] >= 15.5 for x in detail["h4"])
          and bool(detail["chunkHead"]) and all(x >= 14 for x in detail["chunkHead"])
          and detail["chunkTitle"] >= 14,
          str({"h4": detail["h4"], "chunk": detail["chunkHead"], "chunkTitle": detail["chunkTitle"]}))
    check("多版本的两份文件都显示“最终版本”选择按钮（文字为全句）",
          table["hasDoc25"] and table["hasDoc26"] and len(table["buttons"]) >= 2
          and all(x == "将该份文件作为该文件的最终版本" for x in table["buttons"][:2]),
          str(table["buttons"]))
    c.shot(str(OUT / "01-library-table-detail-r29.png"), full=False)

    # ================================================================ 管理员：选最终版本
    clicked = c.eval("""(() => {
      const target = document.querySelector('#doc-%s .final-version-btn');
      if (!target) return false;
      target.click(); return true;
    })()""" % d26.get("id", ""))
    check("点击2026年版的“将该份文件作为该文件的最终版本”按钮", bool(clicked))
    set_ok = c.wait_for(
        "document.body.innerText.includes('已将《本科生奖学金评审办法（2026年版）》设为该文件的最终版本')",
        20,
    )
    time.sleep(1.2)
    final_ui = c.eval("""(() => {
      const r25=document.querySelector('#doc-%s'), r26=document.querySelector('#doc-%s');
      return { r25: r25?.innerText || '', r26: r26?.innerText || '',
               tags25: [...(r25?.querySelectorAll('.doc-admin-actions .tag.met') || [])].map(x=>x.innerText.trim()),
               tags26: [...(r26?.querySelectorAll('.doc-admin-actions .tag.met') || [])].map(x=>x.innerText.trim()),
               buttons: [...document.querySelectorAll('.final-version-btn')].map(x=>x.innerText.trim()),
               banner: document.querySelector('.detail-row .version-banner')?.innerText || '' };
    })()""" % (d25.get("id", ""), d26.get("id", "")))
    check("选定后2026行出现「最终版本」标记，旧版仍保留且其按钮可改选",
          set_ok and "最终版本" in final_ui["tags26"] and "最终版本" not in final_ui["tags25"]
          and "最终版本" in final_ui["banner"] and len(final_ui["buttons"]) >= 1,
          str({"ok": set_ok, "banner": final_ui["banner"], "buttons": final_ui["buttons"],
               "tags25": final_ui["tags25"], "tags26": final_ui["tags26"]}))
    st, vers = api(base, "GET", f"/api/v1/documents/{d26.get('id', '')}/versions", token=token)
    versions = ((vers.get("data") or {}).get("versions") or []) if st == 200 else []
    v2025 = next((x for x in versions if x["title"].endswith("（2025年版）")), None)
    v2026 = next((x for x in versions if x["title"].endswith("（2026年版）")), None)
    check("最终版本已持久化：2026为最终版、2025不是",
          bool(v2025) and bool(v2026)
          and v2026.get("is_final_version") is True and v2025.get("is_final_version") is False,
          str({"st": st, "versions": [(x["title"], x.get("is_final_version")) for x in versions],
               "raw": str(vers)[:200] if not versions else ""}))
    c.shot(str(OUT / "02-library-final-version-selected.png"), full=False)

    # ================================================================ 学生：匹配下拉
    student_login_ok = fresh_login("student", "student123")
    check("学生 UI 登录", student_login_ok)
    c.clear_events()
    c.goto(base + "/match")
    c.wait_for("!!document.querySelector('.row select.select') && document.querySelectorAll('.row select.select option').length >= 2", 15)
    time.sleep(1.0)
    match_opts = c.eval("""(() => {
      const sel = [...document.querySelectorAll('.row label')].find(x => x.innerText.includes('政策文件'))?.querySelector('select');
      return { options: [...(sel?.options || [])].map(x => x.textContent.trim()), value: sel?.value || '',
               hasPlaceholder: [...(sel?.options || [])].some(x => x.textContent.includes('选择一份可用于匹配的政策')) };
    })()""")
    check("匹配政策下拉不再有“选择一份可用于匹配的政策”占位选项，且默认已有选中项",
          not match_opts["hasPlaceholder"] and len(match_opts["options"]) >= 5 and bool(match_opts["value"]),
          str(match_opts))
    check("匹配下拉新增两项（优秀学生标兵/校级助学金），旧版2025不在最终版下拉中，仍保留2026",
          any("优秀学生标兵评选办法" in x for x in match_opts["options"])
          and any("校级助学金评审办法" in x for x in match_opts["options"])
          and any("本科生奖学金评审办法（2026年版）" in x for x in match_opts["options"])
          and not any("本科生奖学金评审办法（2025年版）" in x for x in match_opts["options"]),
          str(match_opts["options"]))
    c.shot(str(OUT / "03-match-options.png"), full=False)

    # ================================================================ 学生：指南可查询
    for query, key in (("优秀学生标兵", "outstanding-student-model"),
                       ("校级助学金", "school-grant")):
        c.goto(base + "/guides")
        c.wait_for("!!document.querySelector('input[aria-label=\"搜索校园事务\"]')", 15)
        set_query(c, 'input[aria-label="搜索校园事务"]', query)
        ok = c.wait_for(
            "!!document.querySelector('.item-card') && document.body.innerText.includes(%r)" % query,
            20,
        )
        time.sleep(.5)
        cards = c.eval("[...document.querySelectorAll('.item-card')].map(x=>x.innerText.trim())") or []
        check(f"校园事务指南可搜索到「{query}」", bool(ok) and any(query in x for x in cards), str(cards)[:500])
        c.shot(str(OUT / f"04-guides-{key}.png"), full=False)
        # 进入详情，应当能取到新文件的原文，且有已复核规则可做匹配
        c.eval("document.querySelector('.item-card')?.click(); true")
        c.wait_for(f"location.pathname === '/guides/{key}' && document.body.innerText.includes('第四条')", 20)
        time.sleep(.8)
        detail = c.eval("document.body.innerText") or ""
        needle = "3.7" if key == "outstanding-student-model" else "3000"
        check(f"指南「{query}」详情已收录新文件原文与申请条件",
              "第四条" in detail and needle in detail, detail[:200])

    # 指南作为最终版的跟随者：与 API 返回的文档一致（2026 而不是 2025）
    st, gi = api(base, "GET", "/api/v1/guides/items/inspiring-scholarship", token=token)
    gdoc = ((gi.get("data") or {}).get("document") or {}) if st == 200 else {}
    check("已选最终版本后，原有奖学金指南也跟随到2026年版",
          gdoc.get("title") == "本科生奖学金评审办法（2026年版）", str(gdoc.get("title")))

    # ================================================================ 学生：智能问答回复区
    c.goto(base + "/ask")
    c.wait_for("!!document.querySelector('.composer-box textarea')", 15)
    time.sleep(.6)
    c.eval("""(() => { const el=document.querySelector('.composer-box textarea');
      el.value='申请国家励志奖学金需要满足哪些条件？'; el.dispatchEvent(new Event('input',{bubbles:true})); return true; })()""")
    c.eval("document.querySelector('.send').click(); true")
    answered = c.wait_for("!!document.querySelector('.answer-text') && !document.querySelector('.thinking')", 180)
    time.sleep(1)
    if not answered:
        check("智能问答成功返回正文（用于验证回复区布局）", False, c.eval("document.body.innerText")[:600])
    else:
        body = c.eval("document.body.innerText") or ""
        old_disclaimer = ("链接指向本站知识库中的文件" in body
                          or "系统不提供、也不编造外部网站地址" in body)
        head = c.eval("""(() => { const sec=document.querySelector('.answer-text').closest('.turn-bot');
          const kicker=sec.querySelector('.bot-head .kicker');
          const fav=sec.querySelector('.bot-head .fav-btn');
          const oldFav=sec.querySelector('.fav-row');
          const foot=sec.querySelector('.answer-tail .feedback');
          const footer=sec.querySelector('.answer-tail');
          const s=sec.getBoundingClientRect(), f=foot?.getBoundingClientRect();
          return { kicker:kicker?.innerText||'', favInHead:!!fav, favAfterKicker: fav ? fav.compareDocumentPosition(kicker) & Node.DOCUMENT_POSITION_PRECEDING : false,
            oldFav:!!oldFav,
            feedbackAtTail:foot&&footer?sec.lastElementChild===footer:false,
            feedbackRightGap:f?s.right-f.right:null, justify:foot?getComputedStyle(foot).justifyContent:'',
            tailAlign:footer?getComputedStyle(footer).alignItems:'' }; })()""")
        check("收藏按钮已移到「解答」标签旁边，旧的独立收藏行已删除",
              head["kicker"] == "解答" and head["favInHead"] and not head["oldFav"]
              and head["favAfterKicker"], str(head))
        check("知识库链接说明红框文字已删除", not old_disclaimer, str(old_disclaimer))
        check("反馈区成为解答回复框最后一个区块，靠右下角对齐",
              head["feedbackAtTail"] and str(head["justify"]).endswith("end")
              and str(head["tailAlign"]).endswith("end")
              and head["feedbackRightGap"] is not None and 0 <= head["feedbackRightGap"] <= 40,
              str({k: head[k] for k in ("feedbackAtTail", "feedbackRightGap", "justify", "tailAlign")}))
        sources = c.eval("[...document.querySelectorAll('.source-list .src-name')].map(x=>x.innerText.trim())") or []
        check("问答只用选定的最终版本：奖学金来源为2026版且正文不含2025旧版",
              "本科生奖学金评审办法（2026年版）" in sources
              and all("2025年版" not in x for x in sources) and "2025年版" not in body,
              str(sources) + " / legacy=" + str("2025年版" in body))
        check("问答正文仍保留原有回答与引用（不是错误/空答）", len(body.strip()) > 100, f"len={len(body.strip())}")
        c.shot(str(OUT / "05-ask-answer-r29.png"), full=False)

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("R29_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
