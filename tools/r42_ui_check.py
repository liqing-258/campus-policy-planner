"""R42：校园事务指南右上角“39项已收录…”“政策知识库”两个入口放大与三档布局回归。"""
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9690)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    out = Path(a.out) if a.out else Path(tempfile.gettempdir()) / "zhixiao-r42-shots"
    out.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failed: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failed.append(name)

    def measure():
        return c.eval("""(() => {
          const page=document.querySelector('.guide-page'); const tail=page.querySelector('.page-head .tail');
          const stat=tail.querySelector('.tag'), btn=tail.querySelector('.btn');
          const info=el=>{const s=getComputedStyle(el),r=el.getBoundingClientRect();return {text:el.innerText.trim().replace(/\\s+/g,' '),w:Math.round(r.width),h:Math.round(r.height),fs:parseFloat(s.fontSize),pl:s.paddingLeft,pr:s.paddingRight,fw:s.fontWeight,l:Math.round(r.left),r:Math.round(r.right),top:Math.round(r.top),bottom:Math.round(r.bottom)};};
          const h2=page.querySelector('h2'); const hr=h2.getBoundingClientRect(), tr=tail.getBoundingClientRect();
          return {stat:info(stat),btn:info(btn),h2:{h:Math.round(hr.height),top:Math.round(hr.top),bottom:Math.round(hr.bottom)},tailRight:Math.round(tr.right),pageRight:Math.round(page.getBoundingClientRect().right),gap:getComputedStyle(tail).columnGap,overflow:document.documentElement.scrollWidth-innerWidth};
        })()""")

    c.send("Emulation.setDeviceMetricsOverride", {"width":1680,"height":1000,"deviceScaleFactor":1,"mobile":False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled":True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    c.goto(base + "/guides")
    c.wait_for("!!document.querySelector('.guide-page .page-head .tail .tag') && document.querySelector('.guide-page .page-head .tail .tag').innerText.includes('39')", 20)
    time.sleep(.7)
    m = measure()
    check("红框入口内容未变：39 项已收录·覆盖8类 + 政策知识库",
          m["stat"]["text"].startswith("39 项已收录") and "覆盖 8 类" in m["stat"]["text"] and m["btn"]["text"] == "政策知识库", str(m)[:380])
    check("两个入口都放大为42px高，明显大于原旧值（链接30px/统计约24px）",
          m["stat"]["h"] == 42 and m["btn"]["h"] == 42 and m["stat"]["w"] >= 180 and m["btn"]["w"] >= 110,
          f"stat {m['stat']['w']}×{m['stat']['h']}, link {m['btn']['w']}×{m['btn']['h']}")
    check("文字/内边距同步增大：统计14px、知识库按钮15px、左右内边距18px、字重500",
          m["stat"]["fs"] == 14 and m["btn"]["fs"] == 15 and m["stat"]["pl"] == m["stat"]["pr"] == m["btn"]["pl"] == m["btn"]["pr"] == "18px" and m["stat"]["fw"] == m["btn"]["fw"] == "500", str(m)[:450])
    check("1680×1000：两个入口与标题同一行右侧对齐、间距12px、无溢出",
          abs(m["stat"]["top"] - m["btn"]["top"]) <= 1 and m["tailRight"] <= m["pageRight"] + 1 and m["gap"] == "12px"
          and min(m["stat"]["bottom"], m["h2"]["bottom"]) - max(m["stat"]["top"], m["h2"]["top"]) >= 14 and m["overflow"] <= 2, str(m)[:500])
    c.shot(str(out / "01-guides-header-buttons-1680.png"), full=False)
    check("点击放大后的「政策知识库」仍可正常跳转", bool(c.eval("(()=>{const a=document.querySelector('.guide-page .page-head .tail .btn'); const h=a.getAttribute('href'); a.click(); return h;})()")))
    c.wait_for("location.pathname === '/library'", 10); time.sleep(.35)
    check("政策知识库按钮实际到达 /library", c.eval("location.pathname") == "/library")

    for w,h in ((1440,900),(390,844)):
        c.goto(base + "/guides")
        c.wait_for("!!document.querySelector('.guide-page .page-head .tail .tag')", 15); time.sleep(.5)
        c.send("Emulation.setDeviceMetricsOverride", {"width":w,"height":h,"deviceScaleFactor":1,"mobile":w<500}); time.sleep(.5)
        r = measure()
        check(f"{w}×{h}：两个放大入口完整在视口内、42px高且无横向溢出",
              r["stat"]["h"] == 42 and r["btn"]["h"] == 42 and r["stat"]["l"] >= 0 and r["btn"]["r"] <= w and r["overflow"] <= 2, str(r)[:380])
        c.shot(str(out / f"02-guides-header-buttons-{w}x{h}.png"), full=False)
    errs = c.errors()
    check("R42全程无 JS 异常/请求错误", not errs, str(errs[:2]))
    c.close()
    print("SCREENSHOTS", out)
    if failed:
        print("FAILURES:", " | ".join(failed)); return 1
    print("R42_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
