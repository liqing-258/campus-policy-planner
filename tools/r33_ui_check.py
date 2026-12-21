"""R33 真实浏览器回归：个人页文案/留白 + 全系统所有模块小标题字号放大。

在隔离 data/app.db 副本启动 5001 后运行：
    python tools/r33_ui_check.py http://127.0.0.1:5001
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

OUT = ROOT / ".build" / "r33-qa" / "shots"


def px(value: str) -> float:
    return float(value.replace("px", "").strip())


STUDENT_ROUTES = [
    ("/", "工作台"), ("/guides", "校园事务指南"), ("/guides/inspiring-scholarship", "指南详情"),
    ("/ask", "智能问答"), ("/library", "政策知识库"), ("/favorites", "我的收藏"),
    ("/account", "个人资料与设置"), ("/match", "资格匹配"), ("/plans", "计划与任务"),
    ("/calendar", "校园日历"),
]
ADMIN_ROUTES = [("/admin", "数据中心"), ("/admin/manage", "用户与内容管理"), ("/rules", "规则管理")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9498)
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
           {"width": 1722, "height": 1008, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))

    # ------------------------------------------------ 黄框/蓝框/红框：个人资料页
    c.goto(base + "/account")
    c.wait_for("!!document.querySelector('.student-record-card .record-grid')", 15)
    time.sleep(.8)
    acc = c.eval("""(() => {
      const rec=document.querySelector('.student-record-card'), por=document.querySelector('.student-portrait-card');
      const g=document.querySelector('.account-auth-grid'), ac=g.children[0], pw=g.children[1];
      const ar=ac.getBoundingClientRect(), pr=pw.getBoundingClientRect(), gr=g.getBoundingClientRect();
      const lab=[...rec.querySelectorAll('.record-field > span')].map(x=>x.innerText.trim());
      const sel=rec.querySelector('#record-political-status');
      const body=document.body.innerText;
      const blank=Math.round(ar.bottom-Math.max(...[...ac.children].map(e=>e.getBoundingClientRect().bottom)));
      return {labels:lab, selectedLabel:sel?.previousElementSibling?.innerText.trim()||'',
        oldLabel:body.includes('身份（政治面貌）'),
        oldRecordCopy:body.includes('个人基本资料，由本人填写并独立保存')||body.includes('与账号显示名称、下方“我的学生画像”（用于资格匹配）互不混用'),
        oldPortraitCopy:body.includes('只用于下次在“资格匹配”里复用')||body.includes('留空的字段会作为缺少信息处理，不会被当成“不符合”')||body.includes('不存在自动提交或资格认定'),
        recordP:rec.querySelectorAll('p').length, portraitP:por.querySelectorAll('p').length,
        recordTitle:rec.querySelector('h3')?.innerText||'', portraitTitle:por.querySelector('h3')?.innerText||'',
        fields:rec.querySelectorAll('.record-field').length,
        widths:[Math.round(ar.width*100)/100,Math.round(pr.width*100)/100],
        heights:[Math.round(ar.height*100)/100,Math.round(pr.height*100)/100],
        sameTop:Math.abs(ar.top-pr.top)<1, cols:getComputedStyle(g).gridTemplateColumns.split(' ').length,
        gridWidth:Math.round(gr.width), rightGap:Math.round(innerWidth-gr.right), blank,
        overflow:document.documentElement.scrollWidth-innerWidth,
        h2:getComputedStyle(document.querySelector('.page-head h2')).fontSize,
        h3:[...document.querySelectorAll('.account-page h3')].map(e=>getComputedStyle(e).fontSize),
        selectValue:sel?.value||''
      };
    })()""")
    check("黄框：字段名已改为“政治面貌”，旧“身份（政治面貌）”不再出现",
          acc["selectedLabel"] == "政治面貌" and "政治面貌" in acc["labels"]
          and not acc["oldLabel"] and "身份（政治面貌）" not in acc["labels"],
          str({"selectedLabel": acc["selectedLabel"], "labels": acc["labels"]}))
    check("蓝框：学生资料与我的学生画像的两段说明文字全部删除，控件/标签仍保留",
          not acc["oldRecordCopy"] and not acc["oldPortraitCopy"]
          and acc["recordP"] == 0 and acc["portraitP"] == 0 and acc["fields"] == 11
          and "学籍基本资料" in acc["recordTitle"] and "资格匹配用" in acc["portraitTitle"],
          str({k: acc[k] for k in ("oldRecordCopy", "oldPortraitCopy", "recordP", "portraitP", "fields")}))
    check("红框：账号信息卡按内容收紧（不等高拉伸）、底部留白回到普通内边距，两列仍等宽",
          acc["cols"] == 2 and acc["sameTop"] and abs(acc["widths"][0] - acc["widths"][1]) < 1
          and acc["heights"][0] < acc["heights"][1] - 30 and acc["blank"] <= 36
          and acc["gridWidth"] >= 1400 and 0 <= acc["rightGap"] <= 55 and acc["overflow"] <= 2,
          str({k: acc[k] for k in ("widths", "heights", "blank", "gridWidth", "rightGap", "cols", "overflow")}))
    check("个人页 H2=21px、所有 H3=18px（R32 的17→21 / 14.5→18）",
          acc["h2"] == "21px" and acc["h3"] == ["18px"] * 4, str(acc["h3"]))
    c.shot(str(OUT / "01-account-final-1722.png"), full=False)

    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    c.goto(base + "/account")
    c.wait_for("!!document.querySelector('.account-auth-grid')", 15)
    time.sleep(.5)
    mob = c.eval("""(() => ({cols:getComputedStyle(document.querySelector('.account-auth-grid')).gridTemplateColumns.split(' ').length,
      overflow:document.documentElement.scrollWidth-innerWidth,
      label:document.querySelector('#record-political-status')?.previousElementSibling?.innerText.trim()}))()""")
    check("390px 个人页回落单列、无横向溢出，政治面貌标签仍在",
          mob["cols"] == 1 and mob["overflow"] <= 2 and mob["label"] == "政治面貌", str(mob))

    # ------------------------------------------------ 全系统：学生所有页面
    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 1680, "height": 1002, "deviceScaleFactor": 1, "mobile": False})
    sweep: list[dict] = []
    bad: list[str] = []
    overflows: list[str] = []
    for path, label in STUDENT_ROUTES:
        c.goto(base + path)
        c.wait_for("!!document.querySelector('h2')", 15)
        time.sleep(.85)
        rows = c.eval("""(() => {
          const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!=='hidden'&&s.display!=='none'};
          return [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(vis).map(e=>({tag:e.tagName,size:getComputedStyle(e).fontSize,
            text:(e.innerText||'').replace(/\\s+/g,' ').slice(0,35),cls:typeof e.className==='string'?e.className.slice(0,30):''}));
        })()""") or []
        for row in rows:
            if row["tag"] == "H2" and px(row["size"]) < 21:
                bad.append(f"{label}/H2 {row['size']} {row['text']}")
            if row["tag"] == "H3" and px(row["size"]) < 18:
                bad.append(f"{label}/H3 {row['size']} {row['text']}")
            if row["tag"] == "H4" and px(row["size"]) < 15:
                bad.append(f"{label}/H4 {row['size']} {row['text']}")
        ov = c.eval("document.documentElement.scrollWidth-innerWidth")
        if ov > 2:
            overflows.append(f"{label}:{ov}")
        sweep.append({"route": path, "H2": sorted({x["size"] for x in rows if x["tag"] == "H2"}),
                      "H3": sorted({x["size"] for x in rows if x["tag"] == "H3"}),
                      "H4": sorted({x["size"] for x in rows if x["tag"] == "H4"})})
        if path in ("/", "/match", "/plans"):
            c.shot(str(OUT / ("02-" + label + "-1680.png").replace("/", "-")), full=False)
    check("全系统学生 10 个功能页面：全部可见 H2≥21px、H3≥18px、H4≥15px，无一遗漏",
          not bad, ("; ".join(bad[:12]) if bad else str(sweep)))
    check("全系统学生 10 个功能页面在 1680×1002 下全部无横向溢出",
          not overflows, str(overflows))

    # 首页各层小标题具体值（不仅基础 h 标签）
    c.goto(base + "/"); c.wait_for("!!document.querySelector('.rec-row h4')", 15); time.sleep(.8)
    dash = c.eval("""(() => {const s=x=>getComputedStyle(document.querySelector(x)).fontSize;return {
      hero:s('.hero-text h2'),reco:s('.rec-row h4'),agenda:s('.agenda-h'),atitle:s('.atitle'),
      task:s('.row .item-title'),update:s('.update-title')}})()""")
    check("工作台：问候24/推荐标题17/日程组15.5/日程标题15.5/待办行标题16/更新标题15.5px",
          px(dash["hero"]) == 24 and px(dash["reco"]) == 17 and px(dash["agenda"]) == 15.5
          and px(dash["atitle"]) == 15.5 and px(dash["task"]) == 16 and px(dash["update"]) == 15.5,
          str(dash))

    # 指南主页（R32 已放大，R33 再升一档）
    c.goto(base + "/guides")
    c.wait_for("document.querySelectorAll('.item-head strong').length>0", 15); time.sleep(.7)
    gd = c.eval("""(() => {const s=x=>getComputedStyle(document.querySelector(x)).fontSize;return {
      h2:s('.page-head h2'),block:s('.block-title'),cat:s('.category-body strong'),compact:s('.item-card.compact .item-title'),item:s('.item-head strong')}})()""")
    check("指南主页：H2=21/区块标题19/分类标题18/常用事项16.5/事项卡标题18.5px（均在R32基础上再放大）",
          px(gd["h2"]) == 21 and px(gd["block"]) == 19 and px(gd["cat"]) == 18
          and px(gd["compact"]) == 16.5 and px(gd["item"]) == 18.5, str(gd))
    c.goto(base + "/guides/inspiring-scholarship")
    c.wait_for("document.querySelectorAll('.section-card h3').length>=2", 15); time.sleep(.5)
    gdd = c.eval("""(() => {const hs=[...document.querySelectorAll('.section-card h3,.action-card h3')].map(e=>getComputedStyle(e).fontSize);
      return {h2:getComputedStyle(document.querySelector('.item-head h2')).fontSize,sizes:[...new Set(hs)],
        policy:getComputedStyle(document.querySelector('.policy-name')).fontSize,rel:getComputedStyle(document.querySelector('.related-item')).fontSize}})()""")
    check("指南详情：主标题24/全部分区h3=19/依据文件名15.5/同类事项15.5px",
          px(gdd["h2"]) == 24 and gdd["sizes"] == ["19px"] and px(gdd["policy"]) == 15.5 and px(gdd["rel"]) == 15.5,
          str(gdd))

    # 各功能专有小标题
    c.goto(base + "/ask"); c.wait_for("!!document.querySelector('.hello h3')", 15)
    has_hot = c.wait_for("!!document.querySelector('.h-title')", 30); time.sleep(.4)
    ask = c.eval("""(() => ({h2:getComputedStyle(document.querySelector('.chat-title h2')).fontSize,
      hello:getComputedStyle(document.querySelector('.hello h3')).fontSize,
      hot:document.querySelector('.h-title')?getComputedStyle(document.querySelector('.h-title')).fontSize:''}))()""")
    check("智能问答：页面H2=21/欢迎H3=22/最近提问标题15.5px",
          px(ask["h2"]) == 21 and px(ask["hello"]) == 22 and (not has_hot or px(ask["hot"]) == 15.5), str(ask))

    c.goto(base + "/match"); c.wait_for("!!document.querySelector('.sub')", 15); time.sleep(.4)
    match = c.eval("""(() => ({sub:getComputedStyle(document.querySelector('h3.sub')).fontSize,
      label:getComputedStyle(document.querySelector('.group-label')).fontSize}))()""")
    check("资格匹配：我的画像H3=18/分组小标题15px", px(match["sub"]) == 18 and px(match["label"]) == 15, str(match))

    c.goto(base + "/favorites"); c.wait_for("!!document.querySelector('.fav-title')", 15); time.sleep(.4)
    fav = c.eval("""(() => ({block:getComputedStyle(document.querySelector('.block-title')).fontSize,
      title:getComputedStyle(document.querySelector('.fav-title')).fontSize}))()""")
    check("我的收藏：区块标题18/收藏条目标题17px", px(fav["block"]) == 18 and px(fav["title"]) == 17, str(fav))

    c.goto(base + "/plans"); c.wait_for("document.querySelectorAll('.plan-list li').length>0", 15); time.sleep(.4)
    c.eval("([...document.querySelectorAll('.plan-list li')].find(li=>li.querySelector('.plan-progress'))||document.querySelector('.plan-list li')).click(); true")
    c.wait_for("document.querySelectorAll('.group-head').length>0", 15); time.sleep(.4)
    pl = c.eval("""(() => ({list:getComputedStyle(document.querySelector('.plan-title')).fontSize,
      group:getComputedStyle(document.querySelector('.group-head')).fontSize,
      task:getComputedStyle(document.querySelector('.task-title')).fontSize}))()""")
    check("计划与任务：计划标题16/任务分组16/任务标题16px", px(pl["list"]) == 16 and px(pl["group"]) == 16 and px(pl["task"]) == 16, str(pl))

    # 资料库详情（点击首个文件）
    c.goto(base + "/library"); c.wait_for("document.querySelectorAll('.doc-table tbody tr').length>0", 15); time.sleep(.5)
    c.eval("[...document.querySelectorAll('.doc-table tbody button.link')].find(b=>b.innerText.trim().length>2).click(); true")
    c.wait_for("document.querySelectorAll('.summary-block h4').length>0", 15); time.sleep(.5)
    lib = c.eval("""(() => ({h3:[...document.querySelectorAll('.library-page h3, .page h3')].map(e=>getComputedStyle(e).fontSize),
      h4:[...document.querySelectorAll('.summary-block h4,.version-block h4,.link-block h4,.related-block h4,.chunk-list>h4')].map(e=>getComputedStyle(e).fontSize)}))()""")
    check("政策库详情：文件h3=18px、摘要/版本/关联/片段所有h4=18px",
          all(px(x) == 18 for x in lib["h3"]) and len(lib["h4"]) >= 1 and all(px(x) == 18 for x in lib["h4"]), str(lib))

    # ------------------------------------------------ 全系统：管理员 3 个页面 + 专有小标题
    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123"))
    admin_sweep: list[dict] = []
    admin_bad: list[str] = []
    admin_overflows: list[str] = []
    for path, label in ADMIN_ROUTES:
        c.goto(base + path)
        c.wait_for("!!document.querySelector('h2')", 15)
        time.sleep(1.0)
        rows = c.eval("""(() => {const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!=='hidden'&&s.display!=='none'};
          return [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(vis).map(e=>({tag:e.tagName,size:getComputedStyle(e).fontSize,text:(e.innerText||'').replace(/\\s+/g,' ').slice(0,32)}));})()""") or []
        for row in rows:
            if row["tag"] == "H2" and px(row["size"]) < 21: admin_bad.append(f"{label}/H2 {row['size']}")
            if row["tag"] == "H3" and px(row["size"]) < 18: admin_bad.append(f"{label}/H3 {row['size']}")
            if row["tag"] == "H4" and px(row["size"]) < 15: admin_bad.append(f"{label}/H4 {row['size']}")
        admin_sweep.append({"route": path, "H2": sorted({x["size"] for x in rows if x["tag"] == "H2"}),
                            "H3": sorted({x["size"] for x in rows if x["tag"] == "H3"}),
                            "H4": sorted({x["size"] for x in rows if x["tag"] == "H4"})})
        aov = c.eval("document.documentElement.scrollWidth-innerWidth")
        if aov > 2:
            admin_overflows.append(f"{label}:{aov}")
        c.shot(str(OUT / ("03-" + label + "-admin-1680.png")), full=False)
    check("全系统管理员 3 个模块：全部可见 H2≥21/H3≥18/H4≥15px",
          not admin_bad, ("; ".join(admin_bad) if admin_bad else str(admin_sweep)))
    check("全系统管理员 3 个模块在 1680×1002 下全部无横向溢出", not admin_overflows, str(admin_overflows))

    c.goto(base + "/admin"); c.wait_for("!!document.querySelector('.sub-title')", 15); time.sleep(.7)
    ad = c.eval("""(() => ({h2:getComputedStyle(document.querySelector('.page-head h2')).fontSize,
      h3:getComputedStyle(document.querySelector('.card-head h3')).fontSize,
      sub:getComputedStyle(document.querySelector('.sub-title')).fontSize,
      kpi:getComputedStyle(document.querySelector('.kpi-label')).fontSize}))()""")
    check("数据中心：H2=21/卡片H3=18/子标题15.5/KPI标签14px", px(ad["h2"]) == 21 and px(ad["h3"]) == 18 and px(ad["sub"]) == 15.5 and px(ad["kpi"]) == 14, str(ad))

    # 规则编辑态的 H4
    c.goto(base + "/rules")
    c.wait_for("document.querySelectorAll('.rule-list li').length>0", 20); time.sleep(.7)
    c.eval("[...document.querySelectorAll('.rule-list button')].find(b=>b.innerText.trim()==='编辑规则')?.click(); true")
    c.wait_for("!!document.querySelector('.rule-editor h4')", 10); time.sleep(.3)
    rule = c.eval("getComputedStyle(document.querySelector('.rule-editor h4')).fontSize")
    check("规则管理：编辑态结构化判定小标题 H4=16.5px", px(rule) == 16.5, str(rule))
    c.goto(base + "/admin/manage")
    c.wait_for("document.body.innerText.includes('政策内容核对')", 15); time.sleep(.4)
    c.eval("[...document.querySelectorAll('.tabs button')].find(b=>b.innerText.trim()==='政策内容核对')?.click(); true")
    c.wait_for("!!document.querySelector('.review-head strong')", 15); time.sleep(.4)
    am = c.eval("""(() => ({h2:getComputedStyle(document.querySelector('.page-head h2')).fontSize,
      h3:getComputedStyle(document.querySelector('.card h3')).fontSize,
      review:getComputedStyle(document.querySelector('.review-head strong')).fontSize}))()""")
    check("用户与内容管理：H2=21/卡片H3=18/政策核对条目标题16.5px", px(am["h2"]) == 21 and px(am["h3"]) == 18 and px(am["review"]) == 16.5, str(am))

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("R33_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
