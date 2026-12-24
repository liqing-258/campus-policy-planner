"""R36：智能问答提问框上移；确认三档视口下仍在一屏内、贴底提示不断、可输入可聚焦。"""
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

OUT = ROOT / ".build" / "r36-qa" / "shots"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9590)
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

    def measure() -> dict:
        return c.eval("""(() => {
          const q=(s)=>document.querySelector(s)?.getBoundingClientRect(), w=innerHeight;
          const box=q('.composer-box'), bar=q('.composer'), foot=q('.composer-foot'), main=q('.chat-main');
          return {w,h:innerHeight,boxTop:Math.round(box.top),boxBottom:Math.round(box.bottom),
            barTop:Math.round(bar.top),barBottom:Math.round(bar.bottom),footBottom:Math.round(foot.bottom),
            gapBottom:w-Math.round(bar.bottom),gapTextBottom:w-Math.round(foot.bottom),
            boxToBottom:w-Math.round(box.bottom),padBottom:getComputedStyle(document.querySelector('.composer')).paddingBottom,
            mainW:Math.round(main.width),boxL:Math.round(box.left),boxR:Math.round(box.right),mainL:Math.round(main.left),mainR:Math.round(main.right),
            overflow:document.documentElement.scrollWidth-innerWidth,docH:document.documentElement.scrollHeight,
            welcome:!!document.querySelector('.welcome, .hello')};
        })()""")

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1680, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    c.goto(base + "/ask"); c.wait_for("!!document.querySelector('.composer-box textarea')", 20); time.sleep(.8)
    m = measure()
    # R35 为 padding-bottom:10px；R36=32px，即输入框/提示文字整体上移22px。
    # R41 问答页字号放大后输入框高度53→允许boxTop略上移（实测889，底部仍942），底部留白与贴底关系不变。
    check("1680×1000：提问框仍保留R36新底部留白（padding-bottom 32px；R41字号放大后实测top889/bottom942）",
          m["padBottom"] == "32px" and 884 <= m["boxTop"] <= 902 and 938 <= m["boxBottom"] <= 949 and m["boxToBottom"] >= 52,
          str(m))
    check("输入区仍贴视口底部、提示行下方留出32px，不再紧贴底边",
          m["gapBottom"] == 0 and m["gapTextBottom"] == 32 and m["barBottom"] == 1000, str(m))
    check("1680×1000：一屏无滚动、无横向溢出，尚未输入仍显示欢迎区",
          m["docH"] <= m["h"] + 1 and m["overflow"] <= 2 and m["welcome"], str(m))
    check("输入框仍与左侧解答区左右对齐",
          abs(m["boxL"] - m["mainL"]) <= 2 and abs(m["boxR"] - m["mainR"]) <= 2,
          f"{m['boxL']}–{m['boxR']} / {m['mainL']}–{m['mainR']}")
    c.shot(str(OUT / "1680x1000-ask-input-up.png"), full=False)

    # 聚焦出现“你可以这样问”建议条（绝对定位在 footer 内部上方）不应把框压回去或溢出
    c.eval("document.querySelector('.composer-box textarea').focus(); true"); time.sleep(.5)
    focused = c.eval("""(() => {const b=document.querySelector('.composer-box').getBoundingClientRect(),br=document.querySelector('.composer').getBoundingClientRect();return {val:!!document.querySelector('.suggest'),bottom:Math.round(b.bottom),barBottom:Math.round(br.bottom),overflow:document.documentElement.scrollWidth-innerWidth,docH:document.documentElement.scrollHeight,inner:innerHeight}})()""")
    check("聚焦出现建议条后输入框仍在原新位置，底部留白不变，不溢出",
          focused["val"] and focused["bottom"] == m["boxBottom"] and focused["barBottom"] == 1000
          and focused["overflow"] <= 2 and focused["docH"] <= focused["inner"] + 1, str(focused))
    c.shot(str(OUT / "1680x1000-ask-focused.png"), full=False)
    c.eval("document.querySelector('.composer-box textarea').blur(); true"); time.sleep(.2)

    for width, height, tag in ((1440, 900, "1440x900"), (390, 844, "390x844")):
        c.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": width < 500})
        time.sleep(.7)
        mm = measure()
        gap_ok = mm["gapTextBottom"] == 32 if width >= 500 else 32 <= mm["gapTextBottom"] <= 40
        check(f"{tag}：提问框仍上移且完整可见、无横向溢出、仍一屏",
              mm["padBottom"] == "32px" and gap_ok and 0 <= mm["gapBottom"] <= 6 and mm["boxTop"] >= 0
              and mm["boxBottom"] <= mm["h"] and mm["overflow"] <= 2 and mm["docH"] <= mm["h"] + 1,
              str(mm))
        c.shot(str(OUT / f"{tag}-ask-input-up.png"), full=False)
    errs = c.errors()
    check("全程无 JS 异常", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failed:
        print("FAILURES:", " | ".join(failed))
        return 1
    print("R36_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
