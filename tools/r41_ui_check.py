"""R41：智能问答界面整体字号放大（仅问答页）与三档布局/真实模型回答检查。"""
from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402
from r25_ui_check import ui_login  # noqa: E402

QUESTION = "申请国家励志奖学金需要满足哪些条件？"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9680)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    out = Path(a.out) if a.out else Path(tempfile.gettempdir()) / "zhixiao-r41-shots"
    out.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failed: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failed.append(name)

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1680, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    c.goto(base + "/ask")
    c.wait_for("!!document.querySelector('.composer-box textarea')", 20); time.sleep(.8)
    welcome = c.eval("""(() => {const g=s=>{const el=document.querySelector(s);return el?parseFloat(getComputedStyle(el).fontSize):null};
      return {h2:g('.chat-title h2'),hello:g('.hello h3'),helloP:g('.hello p'),input:g('.composer-input'),send:g('.send'),
        sideHead:g('.side-head'),hTitle:g('.h-title'),hTime:g('.h-time'),toggle:g('.history-toggle')};})()""")
    expected_welcome = {"h2":24,"hello":25,"helloP":14,"input":16,"send":15,"sideHead":14,"hTitle":17.5,"hTime":12.5,"toggle":15}
    check("R41已放大问答页整套字号阶梯：标题24/欢迎25/辅助14/输入16/发送15/历史标题17.5/时间12.5/头部按钮15",
          welcome == expected_welcome, str(welcome))
    wlayout = c.eval("({oh:document.documentElement.scrollHeight-innerHeight,ow:document.documentElement.scrollWidth-innerWidth,b:Math.round(document.querySelector('.composer-box').getBoundingClientRect().bottom),h:innerHeight})")
    check("欢迎态1680×1000仍一屏、无横向溢出、输入区仍贴底",
          wlayout["oh"] <= 1 and wlayout["ow"] <= 2 and wlayout["b"] <= wlayout["h"], str(wlayout))
    c.eval("document.querySelector('.composer-box textarea').focus(); true"); time.sleep(.45)
    sug = c.eval("({label:parseFloat(getComputedStyle(document.querySelector('.suggest-label')).fontSize),chip:parseFloat(getComputedStyle(document.querySelector('.suggest .chip')).fontSize)})")
    check("聚焦建议条文字也放大：标题15/chip14", sug == {"label":15,"chip":14}, str(sug))
    c.eval("document.querySelector('.composer-box textarea').blur(); true"); time.sleep(.15)
    c.shot(str(out / "01-ask-welcome-larger-fonts.png"), full=False)

    c.eval(f"""(() => {{const el=document.querySelector('.composer-box textarea');el.value={QUESTION!r};el.dispatchEvent(new Event('input',{{bubbles:true}}));return true;}})()""")
    time.sleep(.2); c.eval("document.querySelector('.send').click(); true")
    appeared = c.wait_for("!!document.querySelector('.answer-text.answer-reveal')", 150)
    check("真实模型问答成功返回（用于最终字号/布局测量）", bool(appeared))
    if not appeared:
        print("页面摘要:", str(c.eval("document.body.innerText"))[:500]); c.close(); return 1
    ready = c.eval("""(async()=>{const sec=document.querySelector('.answer-reply-enter');await Promise.all(sec.getAnimations({subtree:true}).map(a=>a.finished.catch(()=>{})));await new Promise(r=>setTimeout(r,120));return true})()""")
    # 展开引用首条以测引用标题/正文
    c.eval("document.querySelector('.sec-toggle')?.click(); true"); time.sleep(.35)
    citeOpened = c.eval("(() => {const b=document.querySelector('.cite-head'); if(!b)return false; b.click(); return true})()")
    time.sleep(.35)
    got = c.eval("""(() => {const g=s=>{const el=document.querySelector(s);return el?parseFloat(getComputedStyle(el).fontSize):null};
      return {user:g('.turn-user p'),answer:g('.answer-text'),kicker:g('.bot-head .kicker'),sec:g('.sec-title'),cite:g('.cite-head'),
        citeBody:g('.cite-body'),citeToggle:g('.cite-toggle'),source:g('.source-list li'),srcLink:g('.src-link'),related:g('.related'),
        small:g('.answer-tail .small'),tinyChip:g('.tiny-chip'),secToggle:g('.sec-toggle'),newChat:g('.new-chat'),
        citeCount:document.querySelectorAll('.cite-list li').length,citeBodyCount:document.querySelectorAll('.cite-body').length};})()""")
    exp = {"user":16,"answer":16.5,"kicker":13.5,"sec":18.5,"cite":14.5,"citeBody":14.5,"citeToggle":13,"source":14.5,"srcLink":14,"related":14,"small":14,"tinyChip":13.5,"secToggle":13,"newChat":15}
    check("回答/提问/引用/原文/相关操作/反馈文字全部上调：主解答14.5→16.5、提问14→16、小节16.5→18.5、引用13→14.5",
          all(got.get(k)==v for k,v in exp.items()) and got["citeCount"]>=1 and got["citeBodyCount"]>=1, str(got))
    minfont = c.eval("""(() => {const root=document.querySelector('.chat'); const els=[...root.querySelectorAll('*')].filter(e=>e.getClientRects().length && [...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())); 
      const vals=els.map(e=>({s:e.tagName+'.'+(e.className&&typeof e.className==='string'?e.className.split(' ').join('.'):''),f:parseFloat(getComputedStyle(e).fontSize),t:e.innerText.trim().slice(0,20)})).filter(x=>x.f>0); vals.sort((a,b)=>a.f-b.f); return {min:vals[0],smallest:vals.slice(0,4),count:vals.length};})()""")
    check("问答页全量文本实测最小字号已从原来11px提升到12.5px，未遗漏辅文",
          minfont["min"]["f"] >= 12.5 and minfont["count"] >= 15, str(minfont))
    l1680 = c.eval("({ow:document.documentElement.scrollWidth-innerWidth,oh:document.documentElement.scrollHeight-innerHeight,box:Math.round(document.querySelector('.composer-box').getBoundingClientRect().bottom),h:innerHeight,mainOverflow:getComputedStyle(document.querySelector('.chat-main')).overflowY})")
    check("放大后1680×1000无横向溢出、页面仍一屏、正文内部滚动且输入框完整可见",
          l1680["ow"] <= 2 and l1680["oh"] <= 1 and l1680["box"] <= l1680["h"] and l1680["mainOverflow"] == "auto", str(l1680))
    c.shot(str(out / "02-ask-answer-larger-fonts.png"), full=False)

    responsive = {}
    for w,h in ((1440,900),(390,844)):
        c.send("Emulation.setDeviceMetricsOverride", {"width":w,"height":h,"deviceScaleFactor":1,"mobile":w<500}); time.sleep(.6)
        m = c.eval("""(() => {const g=s=>parseFloat(getComputedStyle(document.querySelector(s)).fontSize);const b=document.querySelector('.composer-box').getBoundingClientRect();
          return {ow:document.documentElement.scrollWidth-innerWidth,oh:document.documentElement.scrollHeight-innerHeight,box:Math.round(b.bottom),h:innerHeight,answer:g('.answer-text'),input:g('.composer-input'),send:g('.send')};})()""")
        responsive[f"{w}x{h}"] = m
        check(f"{w}×{h}：放大字号后仍无横向溢出/一屏、输入框与主解答保持可见",
              m["ow"] <= 2 and m["oh"] <= 1 and m["box"] <= m["h"] and m["answer"] == 16.5 and m["input"] == 16 and m["send"] == 15, str(m))
        c.shot(str(out / f"03-ask-{w}x{h}.png"), full=False)
    errs = c.errors()
    check("R41全程无 JS 异常/请求错误", not errs, str(errs[:2]))
    c.close()
    print("SCREENSHOTS", out)
    if failed:
        print("FAILURES:", " | ".join(failed)); return 1
    print("R41_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
