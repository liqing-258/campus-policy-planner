"""R40 回归：回答不是瞬间整块出现；仅当轮成功解答按句/行渐进显现，历史/复制/降级可用。

运行前：在隔离数据库副本启动服务（真实模型问答可用），例如
    python tools/r40_ui_check.py http://127.0.0.1:5001
不向工作库写测试数据；截图/日志默认放系统临时目录，不在仓库留下构建产物。
"""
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
    ap.add_argument("--port", type=int, default=9670)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    out = Path(a.out) if a.out else Path(tempfile.gettempdir()) / "zhixiao-r40-shots"
    out.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failed: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failed.append(name)

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1680, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    c.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    c.goto(base + "/ask")
    c.wait_for("!!document.querySelector('.composer-box textarea')", 20); time.sleep(.6)
    check("到达问答页且起始无残留答案动画", c.eval("document.querySelectorAll('.answer-reveal-seg').length") == 0)

    # 浏览器内 50ms 采样可视片段数（opacity>0.05）；从片段第一次进入 DOM 开始计时。
    c.eval("""(() => {
      window.__r40 = {first:0, samples:[]};
      window.__r40.timer = setInterval(() => {
        const segs=[...document.querySelectorAll('.answer-text.answer-reveal .answer-reveal-seg')];
        if (!segs.length) return;
        const now=performance.now(); if(!window.__r40.first) window.__r40.first=now;
        const ops=segs.map(s=>parseFloat(getComputedStyle(s).opacity)||0);
        window.__r40.samples.push({t:Math.round(now-window.__r40.first), n:segs.length,
          vis:ops.filter(x=>x>0.05).length, max:Math.max(...ops), min:Math.min(...ops)});
      }, 50); return true;
    })()""")
    c.eval(f"""(() => {{ const el=document.querySelector('.composer-box textarea');
      el.value={QUESTION!r}; el.dispatchEvent(new Event('input',{{bubbles:true}})); return true; }})()""")
    time.sleep(.15)
    c.eval("document.querySelector('.send').click(); true")
    appeared = c.wait_for("document.querySelectorAll('.answer-text.answer-reveal .answer-reveal-seg').length > 0", 150)
    check("问题提交后出现 R40 渐进显示回答（等待真实模型返回）", bool(appeared))
    if not appeared:
        print("页面摘要:", str(c.eval("document.body.innerText"))[:500])
        c.close(); return 1

    early = c.eval("""(() => {
      const text=document.querySelector('.answer-text.answer-reveal');
      const segs=[...text.querySelectorAll('.answer-reveal-seg')];
      const anims=text.getAnimations({subtree:true}).map(a=>({name:a.animationName||'',state:a.playState,
        delay:Math.round(a.effect.getTiming().delay||0), duration:Math.round(Number(a.effect.getTiming().duration)||0)}));
      return {textLen:text.innerText.length, innerText:text.innerText, htmlLen:text.innerHTML.length,
        segCount:segs.length, segTexts:segs.map(s=>s.innerText),
        opacityNow:segs.map(s=>Number((parseFloat(getComputedStyle(s).opacity)||0).toFixed(2))),
        anims, shell:document.querySelector('.answer-reply-enter')!==null,
        height:Math.round(text.getBoundingClientRect().height)};
    })()""")
    check("成功回答进入带渐进动画的容器（仅当前轮 .answer-reply-enter）",
          early["shell"] and early["segCount"] >= 3 and early["textLen"] >= 80,
          f"segments={early['segCount']} chars={early['textLen']} height={early['height']}")
    check("早期采样存在尚未显现的片段：不是整块答案瞬间全部可见",
          min(early["opacityNow"]) < 0.99 and max(early["opacityNow"]) < 0.999,
          f"opacity range={min(early['opacityNow'])}..{max(early['opacityNow'])}; n={len(early['opacityNow'])}")
    seg_names = [x for x in early["anims"] if x["name"].startswith("answer-segment-in")]
    delays = sorted({x["delay"] for x in seg_names})
    check("逐段动画：每段淡入去模糊420ms，延迟按阅读顺序递增且总进入窗口受控≤1200ms",
          len(seg_names) == early["segCount"] and len(delays) >= 3 and all(x["duration"] == 420 for x in seg_names)
          and delays[0] == 0 and delays[-1] <= 1200, f"delays={delays}")
    check("渐进不丢字/不重复：所有 inline 片段 innerText 拼接等于完整答案",
          "".join(early["segTexts"]) == early["innerText"], f"seg={sum(map(len,early['segTexts']))} full={early['textLen']}")
    c.shot(str(out / "01-answer-revealing.png"), full=False)

    final = c.eval("""(async () => {
      const sec=document.querySelector('.answer-reply-enter');
      await Promise.all(sec.getAnimations({subtree:true}).map(a=>a.finished.catch(()=>{})));
      await new Promise(r=>setTimeout(r,80));
      clearInterval(window.__r40.timer);
      const text=sec.querySelector('.answer-text');
      const segs=[...text.querySelectorAll('.answer-reveal-seg')];
      return {ops:segs.map(s=>Number((parseFloat(getComputedStyle(s).opacity)||0).toFixed(2))),
        height:Math.round(text.getBoundingClientRect().height), innerText:text.innerText,
        visSeq:window.__r40.samples.map(x=>x.vis), samples:window.__r40.samples,
        running:sec.getAnimations({subtree:true}).filter(a=>a.playState==='running').length,
        stillAnimating:document.querySelector('.thinking')!==null};
    })()""")
    seq = []
    for v in final["visSeq"]:
        if not seq or seq[-1] != v:
            seq.append(v)
    check("动画结束后所有片段完全可见、无仍在运行的动画、无 thinking 残留",
          all(x == 1 for x in final["ops"]) and final["running"] == 0 and not final["stillAnimating"], str(final["ops"]))
    check("浏览器真实采样显示可见片段数逐步上升（至少3个中间状态），非瞬间完成",
          len([x for x in seq if x > 0]) >= 3 and seq[-1] == early["segCount"]
          and any(0 < x < early["segCount"] for x in seq), f"visible sequence={seq}")
    check("所有片段一开始就占位，动画只改透明/模糊，不会让答案块高度跳动",
          early["height"] == final["height"] and final["innerText"] == early["innerText"], f"{early['height']}→{final['height']}")
    check("最终回答文字完整保留原文内容（含政策名称/条款关键信息）",
          "国家励志奖学金" in final["innerText"] and len(final["innerText"]) >= 80, final["innerText"][:100].replace("\n", " / "))
    c.shot(str(out / "02-answer-revealed.png"), full=False)

    # 减少动效偏好：当前轮的动画应被媒体查询关闭，片段/外层立即完全可见。
    c.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}); time.sleep(.2)
    rm = c.eval("""(() => { const a=document.querySelector('.answer-reveal-seg'); const s=document.querySelector('.answer-reply-enter');
      return {prefers:matchMedia('(prefers-reduced-motion: reduce)').matches, segName:getComputedStyle(a).animationName,
        segOpacity:getComputedStyle(a).opacity, shellName:getComputedStyle(s).animationName};})()""")
    check("prefers-reduced-motion=reduce 时当前轮动画名被关闭，片段立即完全可见",
          rm["prefers"] and rm["segName"] == "none" and rm["shellName"] == "none" and float(rm["segOpacity"]) == 1, str(rm))
    c.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]}); time.sleep(.15)

    # 历史回放：离页再回，答案还在但不再播放动画。
    c.goto(base + "/library"); c.wait_for("location.pathname === '/library'", 15); time.sleep(.35)
    c.goto(base + "/ask"); c.wait_for("!!document.querySelector('.answer-text')", 20); time.sleep(.7)
    hist = c.eval("""(() => { const as=[...document.querySelectorAll('.answer-text')];
      const txt=as.length?as[0].innerText:''; return {count:as.length,reveal:document.querySelectorAll('.answer-reveal-seg').length,
        shell:document.querySelectorAll('.answer-reply-enter').length,len:txt.length,op:as.length?getComputedStyle(as[0]).opacity:'0'};})()""")
    check("历史/切页回来仍显示完整回答，但不重播动画且文字保持可读（历史轮次原0.86对比度）",
          hist["count"] >= 1 and hist["reveal"] == 0 and hist["shell"] == 0 and hist["len"] >= 80 and float(hist["op"]) >= 0.85, str(hist))
    errs = c.errors()
    check("R40全程无 JS 异常/请求错误", not errs, str(errs[:2]))
    c.close()
    print("SCREENSHOTS", out)
    if failed:
        print("FAILURES:", " | ".join(failed)); return 1
    print("R40_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
