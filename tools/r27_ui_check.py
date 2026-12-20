"""R27 截图指定UI回归：工作台微调、问答定位与去详情、匹配/计划表单精简、新图标与欢迎页。

需先启动隔离DB副本的 5001 服务，再运行：
    python tools/r27_ui_check.py http://127.0.0.1:5001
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
from r25_ui_check import ui_login  # noqa: E402

OUT = ROOT / ".build" / "r27-qa" / "shots"
QUESTION = "申请国家励志奖学金需要满足哪些条件？"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9370)
    a = ap.parse_args()
    base = a.base.rstrip("/")
    OUT.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failures.append(name + (f" · {detail}" if detail else ""))

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})

    # ---------- 欢迎页：删收录数、换话术、新Logo/favicon ----------
    c.goto(base + "/"); c.eval("localStorage.clear(); sessionStorage.clear(); true")
    c.goto(base + "/login"); c.wait_for("!!document.querySelector('.tagline')", 10); time.sleep(.5)
    w = c.eval("""(() => ({
      tagline: (document.querySelector('.tagline')?.innerText || '').trim(),
      badge: !!document.querySelector('.scale'),
      body: document.body.innerText,
      logo: document.querySelector('.brand-logo svg')?.getAttribute('aria-label') || '',
      logoPaths: document.querySelectorAll('.brand-logo svg path').length,
      starGradient: [...document.querySelectorAll('.brand-logo svg [id]')].some(e => e.id.startsWith('logo-star-')),
      favicon: new URL(document.querySelector('link[rel="icon"]')?.getAttribute('href') || '/', location.href).pathname,
    }))()""")
    check("欢迎页话术已替换为“你的校园政策理解助手”", w["tagline"] == "你的校园政策理解助手", w["tagline"])
    check("欢迎页已删“已收录18份示例政策”计数", not w["badge"] and "已收录" not in w["body"] and "把散在文件里的规定" not in w["body"])
    check("主Logo已换新图形（书页+金色启明星）", "你的校园政策理解助手" in w["logo"] and w["logoPaths"] >= 4 and w["starGradient"], str(w["logoPaths"]))
    check("favicon 使用新 logo SVG", w["favicon"] == "/favicon.svg", w["favicon"])
    c.shot(str(OUT / "01-welcome-redesigned.png"), full=False)

    # ---------- 学生：工作台微调 + 新图标 ----------
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.wait_for("!!document.querySelector('.todo-heading .muted')", 15); time.sleep(.6)
    d = c.eval("""(() => {
      const head = document.querySelector('.todo-heading');
      const h = head?.querySelector('h3'), n = head?.querySelector('.muted');
      const more = head?.parentElement?.querySelector(':scope > .more');
      if (!h || !n) return null;
      const hr = h.getBoundingClientRect(), nr = n.getBoundingClientRect();
      return {
        title: h.innerText.trim(), count: n.innerText.trim(),
        gap: Math.round(nr.left - hr.right), vertical: Math.round(Math.abs(nr.top - hr.top)),
        moreAfter: !!more && more.getBoundingClientRect().left > nr.right,
        agendaHead: (document.querySelector('.agenda-card .list-head')?.innerText || '').trim(),
        navItems: document.querySelectorAll('.nav-item').length,
        navSvg: document.querySelectorAll('.nav-item .nav-icon svg').length,
        quickCards: document.querySelectorAll('.quick-card').length,
        quickSvg: document.querySelectorAll('.quick-icon svg').length,
        iconText: [...document.querySelectorAll('.nav-icon,.quick-icon')].map(e => e.innerText.trim()).filter(Boolean),
        logoLabel: document.querySelector('.brand .logo-mark svg')?.getAttribute('aria-label') || '',
      };
    })()""")
    check("“8项在办”已挪到“我的待办”标题旁", bool(d) and d["title"] == "我的待办" and d["count"].endswith("项在办") and 0 <= d["gap"] <= 24 and d["vertical"] <= 10, str(d))
    check("待办右侧仍有“去任务中心”入口", bool(d) and d["moreAfter"])
    check("日程卡已删“未来7天…逾期…”汇总", bool(d) and "未来 7 天" not in d["agendaHead"] and "逾" not in d["agendaHead"], d["agendaHead"] if d else "")
    check("全部侧栏导航使用新SVG图标，无Unicode旧字形", bool(d) and d["navSvg"] == d["navItems"] and not d["iconText"], str(d and d["iconText"]))
    check("工作台四个快捷入口均换新SVG图标", bool(d) and d["quickCards"] == 4 and d["quickSvg"] == 4)
    check("顶栏主Logo同步换新", bool(d) and "你的校园政策理解助手" in d["logoLabel"])
    c.shot(str(OUT / "02-dashboard-tuned-icons.png"), full=False)

    # ---------- 资格匹配：缩短文件下拉；清掉所有点名提示 ----------
    c.goto(base + "/match")
    c.wait_for("document.querySelectorAll('.row select').length >= 1 && document.querySelector('.row select').options.length > 1", 15)
    time.sleep(.5)
    m = c.eval("""(() => {
      const sel = document.querySelector('.row select'), row = document.querySelector('.row');
      const f = document.querySelector('.fill-hint')?.innerText.trim() || '';
      const ph = [...document.querySelectorAll('input[placeholder]')].map(i => i.getAttribute('placeholder') || '');
      const btn = [...document.querySelectorAll('.actions button')].find(b => b.innerText.includes('开始匹配'));
      const body = document.body.innerText;
      return {
        width: Math.round(sel?.getBoundingClientRect().width || 0), rowWidth: Math.round(row?.getBoundingClientRect().width || 0),
        hasDoc: !!sel?.value, buttonDisabled: btn?.disabled ?? null, fill: f,
        placeholders: ph,
        ruleState: !!document.querySelector('.rule-state'), versionWarn: !!document.querySelector('.version-pre-warn'),
        body,
      };
    })()""")
    check("政策文件下拉明显缩短（≤640px）且仍有选项", 500 <= m["width"] <= 640 and m["hasDoc"], f"{m['width']}px")
    check("“可开始比对”整块已删除", not m["ruleState"] and "可开始比对" not in m["body"] and "填写画像后，会逐条核对已复核的政策条件" not in m["body"])
    check("已删“建议选择你申请的奖项”提示", "建议选择你申请的奖项" not in m["body"])
    check("已删“全部选填…”说明", "全部选填" not in m["body"] and "不会被判为“不符合”" not in m["body"])
    check("进度只保留已填写数，删“还有N项未填”", "已填写" in m["fill"] and "还有" not in m["fill"] and "项未填" not in m["fill"], m["fill"])
    check("排名placeholder删“越小越靠前”", not any("越小越靠前" in x for x in m["placeholders"]) and any(x == "0–100" for x in m["placeholders"]))
    check("已删匹配前版本效力提示（含查看版本列表）", not m["versionWarn"] and "该政策在知识库有" not in m["body"] and "查看版本列表" not in m["body"])
    check("开始匹配按钮仍可用（文件已选、无非法输入）", m["buttonDisabled"] is False)
    c.shot(str(OUT / "03-match-shortened-clean.png"), full=False)

    # ---------- 计划：筛选器移到“计划（N）”之后 ----------
    c.goto(base + "/plans"); c.wait_for("!!document.querySelector('.plan-list-head')", 15); time.sleep(.5)
    p = c.eval("""(() => {
      const head = document.querySelector('.plan-list-head'); const h = head?.querySelector('h3'), s = head?.querySelector('select');
      if (!h || !s) return null;
      const hr=h.getBoundingClientRect(), sr=s.getBoundingClientRect();
      return { title:h.innerText.trim(), options:[...s.options].map(o=>o.textContent), before: s.getBoundingClientRect().left - hr.right,
        topDelta: Math.round(((sr.top+sr.bottom)/2) - ((hr.top+hr.bottom)/2)), pageSelect: !!document.querySelector('.page-head select'),
        value: s.value };
    })()""")
    check("计划筛选下拉已移到“计划（N）”标题之后", bool(p) and p["title"].startswith("计划（") and p["before"] >= 0 and p["before"] <= 80 and abs(p["topDelta"]) <= 14, str(p))
    check("页面右上已无筛选，筛选选项与值保留", bool(p) and not p["pageSelect"] and p["options"] == ["全部计划", "草稿", "已确认", "已归档"] and p["value"] == "")
    c.shot(str(OUT / "04-plans-filter-moved.png"), full=False)

    # ---------- 智能问答：无详情/版本块；回答出现后滚到本轮开头 ----------
    c.goto(base + "/ask"); c.wait_for("!!document.querySelector('.composer-box textarea')", 15); time.sleep(.5)
    if c.eval("!!document.querySelector('.new-chat')"):
        c.eval("document.querySelector('.new-chat').click(); true"); time.sleep(.4)
    c.eval("""(() => { const el = document.querySelector('.composer-box textarea');
      el.value = %s; el.dispatchEvent(new Event('input', { bubbles: true })); return true; })()""" % repr(QUESTION))
    c.eval("document.querySelector('.send').click(); true")
    got = c.wait_for("!!document.querySelector('.answer-text') && !document.querySelector('.thinking')", 180)
    check("智能问答成功返回解答（未卡在思考）", bool(got))
    if got:
        last = -1
        for _ in range(20):
            time.sleep(.2)
            cur = c.eval("Math.round(document.querySelector('.chat-main').scrollTop)")
            if cur == last:
                break
            last = cur
        a = c.eval("""(() => {
          const main = document.querySelector('.chat-main'), q = [...document.querySelectorAll('.turn-user')].find(x => !x.classList.contains('past'));
          const ans = document.querySelector('.answer-text');
          if (!main || !q || !ans) return null;
          const mr=main.getBoundingClientRect(), qr=q.getBoundingClientRect(), ar=ans.getBoundingClientRect();
          return { qTop: Math.round(qr.top-mr.top), ansTop: Math.round(ar.top-mr.top),
            scrollTop: Math.round(main.scrollTop), maxScroll: Math.round(main.scrollHeight-main.clientHeight),
            viewport: Math.round(mr.height), body: document.body.innerText,
            citations: !!document.querySelector('.sec-head .sec-title') };
        })()""")
        check("回答出现后视图定位到本轮提问开头（不是停在最底下）", bool(a) and -4 <= a["qTop"] <= 24 and a["qTop"] < a["ansTop"] < min(300, a["viewport"]), str(a and {k:a[k] for k in ("qTop","ansTop","scrollTop","maxScroll","viewport")}))
        check("回答从顶部开始展示且未滚到最底部", bool(a) and a["ansTop"] >= 40 and a["scrollTop"] < a["maxScroll"] - 20)
        check("已删“检索与校验详情（可选）”节点轨迹块", bool(a) and "检索与校验详情" not in a["body"])
        check("已删“同一政策存在多个版本”告警块", bool(a) and "同一政策存在多个版本" not in a["body"])
        check("解答正文、引用片段与政策原文链接仍保留", bool(a) and a["citations"] and "引用片段" in a["body"] and "政策原文" in a["body"])
        c.shot(str(OUT / "05-ask-answer-from-top.png"), full=False)

    # ---------- 管理员：新图标同样生效 ----------
    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123")); time.sleep(.6)
    ad = c.eval("""(() => ({ nav: document.querySelectorAll('.nav-item').length,
      navSvg: document.querySelectorAll('.nav-item .nav-icon svg').length,
      quick: document.querySelectorAll('.quick-card').length,
      quickSvg: document.querySelectorAll('.quick-icon svg').length }))()""")
    check("管理员导航/快捷入口也全部使用新SVG图标", ad["navSvg"] == ad["nav"] and ad["quickSvg"] == ad["quick"] and ad["quick"] > 0, str(ad))
    c.shot(str(OUT / "06-admin-icons.png"), full=False)

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:"); [print(" -", x) for x in failures]
        return 1
    print("R27_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
