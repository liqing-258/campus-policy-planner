"""R24-D/E 的浏览器巡检：重点页去噪、新页面可用性、窄屏与历史抽屉。"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402


def login(c: Cdp, user: str, pwd: str) -> bool:
    c.eval("""(() => {
      const set = (el, v) => { el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); };
      set(document.querySelector('input[autocomplete="username"]'), %s);
      set(document.querySelector('input[autocomplete="current-password"]'), %s);
      document.querySelector('form .submit').click(); return true;
    })()""" % (repr(user).replace("'", '"'), repr(pwd).replace("'", '"')))
    return bool(c.wait_for("location.pathname === '/' && !!document.querySelector('.side')", 25))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--out", default=".workbuddy/shots-r24")
    ap.add_argument("--port", type=int, default=9335)
    a = ap.parse_args()
    base = a.base.rstrip("/"); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failures: list[str] = []
    c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    c.goto(base + "/"); c.eval("localStorage.clear(); sessionStorage.clear(); true")
    c.goto(base + "/login?open=1"); c.wait_for("!!document.querySelector('input[autocomplete=\"username\"]')", 20)
    if not login(c, "student", "student123"):
        failures.append("学生登录失败")
    checks = {
        "/": (["待办"], ["带引用、会拒答", "三态判定、不猜", "先看指南再办事", "日程与待办同步", "来自 /health"]),
        "/ask": (["智能问答"], ["解答只依据知识库里的政策原文", "把握度", "事项：", "覆盖率"]),
        "/match": (["资格匹配", "我的画像"], ["已具备匹配条件", "已复核条件 0 条", "不调用模型", "输 9 得 4"]),
        "/account": (["个人资料与设置", "我的学生画像", "修改密码"], []),
    }
    for idx, (path, (need, forbid)) in enumerate(checks.items(), 1):
        c.goto(base + path); time.sleep(1.2)
        body = c.eval("document.body ? document.body.innerText : ''") or ""
        for w in need:
            if w not in body: failures.append(f"{path} 缺少页面内容「{w}」")
        for w in forbid:
            if w in body: failures.append(f"{path} 仍显示已移除文案「{w}」")
        over = c.eval("document.documentElement.scrollWidth - window.innerWidth")
        if over > 2: failures.append(f"{path} 1440 横向溢出 {over}")
        c.shot(str(out / f"{idx:02d}-{path.strip('/').replace('/', '-') or 'dashboard'}.png"))
        print("[check]", path, "len", len(body), "overflow", over)

    # 窄屏：问答页 + 历史抽屉可用；新页面/管理页不横向溢出
    c.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    for path in ("/ask", "/account", "/match"):
        c.goto(base + path); time.sleep(0.8)
        over = c.eval("document.documentElement.scrollWidth - window.innerWidth")
        if over > 2: failures.append(f"{path} 390 横向溢出 {over}")
        print("[check 390]", path, "overflow", over)
    c.goto(base + "/ask"); time.sleep(0.8)
    shown_check = "(() => { const el=document.querySelector('.chat-side'); if(!el) return false; const s=getComputedStyle(el); return s.display !== 'none' && el.getBoundingClientRect().width > 100; })()"
    shown = c.eval(shown_check)
    if not shown:
        # 页面默认展开时不能反过来点成关闭；仅默认关闭时才点击打开。
        c.eval("document.querySelector('.history-toggle') && document.querySelector('.history-toggle').click(); true")
        time.sleep(0.3)
        shown = c.eval(shown_check)
    if not shown: failures.append("390 宽度下点击最近提问后历史栏仍不可用")
    c.shot(str(out / "06-ask-390-history.png"))

    # 切管理员：新管理页、内容核对标签、原有数据中心
    c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    c.goto(base + "/"); c.eval("localStorage.clear(); sessionStorage.clear(); true")
    c.goto(base + "/login?open=1"); c.wait_for("!!document.querySelector('input[autocomplete=\"username\"]')", 20)
    if not login(c, "admin", "admin123"): failures.append("管理员登录失败")
    c.goto(base + "/admin/manage"); time.sleep(1.3)
    body = c.eval("document.body.innerText") or ""
    for w in ("用户与内容管理", "用户管理", "政策内容核对", "学生画像管理", "演示学生"):
        if w not in body: failures.append(f"/admin/manage 缺少「{w}」")
    c.shot(str(out / "07-admin-manage.png"))
    # 点击内容核对标签
    c.eval("(() => { const b=[...document.querySelectorAll('.tabs button')].find(x=>x.textContent.includes('政策内容核对')); if(b) b.click(); return true; })()")
    time.sleep(.4); body2 = c.eval("document.body.innerText") or ""
    if "待核对" not in body2: failures.append("政策内容核对标签未显示 18 份待核对状态")
    if "效力未核实" in body2: failures.append("R28：政策内容核对页不应再显示“效力未核实”")
    c.shot(str(out / "08-admin-reviews.png"))
    for path in ("/admin", "/rules", "/library"):
        c.goto(base + path); time.sleep(1.0)
        over = c.eval("document.documentElement.scrollWidth - window.innerWidth")
        if over > 2: failures.append(f"{path} 管理员 1440 横向溢出 {over}")
        print("[check admin]", path, "overflow", over)
    errs = c.errors() if hasattr(c, "errors") else []
    if errs:
        for e in errs[:5]: failures.append(f"JS 错误：{e}")
    c.close()
    print("SHOTS", out.resolve())
    if failures:
        print("FAILURES"); [print(" -", x) for x in failures]; return 1
    print("R24_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
