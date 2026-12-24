"""R43：学生画像类型—年级、政治面貌、是否有挂科/门数、保存回显与三档布局。"""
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

HELP = r"""
(() => {
  window.__r43F = (label) => [...document.querySelectorAll('.profile-grid .field')]
    .find((el) => el.querySelector('span')?.textContent.trim() === label);
  window.__r43Info = (label) => {
    const f = window.__r43F(label); if (!f) return null;
    const el = f.querySelector('select,input'); const r = f.getBoundingClientRect();
    return { value: el ? el.value : null,
      options: el && el.tagName === 'SELECT' ? [...el.options].map(o => o.textContent.trim()) : [],
      visible: r.width > 0 && r.height > 0, display: getComputedStyle(f).display,
      inputmode: el?.getAttribute('inputmode') || null, width: Math.round(r.width),
      left: Math.round(r.left), right: Math.round(r.right) };
  };
  window.__r43State = () => {
    const m = document.body.innerText.match(/已填写\s*(\d+)\s*\/\s*(\d+)\s*项/);
    const invalid = document.querySelector('.invalid-line');
    const btn = document.querySelector('.actions > button.btn');
    return { type: window.__r43Info('学生类型'), grade: window.__r43Info('年级'),
      political: window.__r43Info('政治面貌'), failed: window.__r43Info('是否有挂科'),
      count: window.__r43Info('挂科门数'),
      progress: m ? [Number(m[1]), Number(m[2])] : null,
      invalid: invalid ? invalid.innerText.trim() : '', disabled: btn ? btn.disabled : null,
      selects: [...document.querySelectorAll('.profile-grid select')].map(e => e.className),
      overflow: document.documentElement.scrollWidth - innerWidth };
  };
  window.__r43SetSelect = (label, value) => {
    const el = window.__r43F(label).querySelector('select'); el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true })); return el.value;
  };
  window.__r43SetInput = (label, value) => {
    const el = window.__r43F(label).querySelector('input'); el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true })); return el.value;
  };
  return true;
})()
"""

TYPES = [
    ("全日制在校本科生", 4), ("全日制在校专科生", 3), ("全日制在校硕士研究生", 3),
    ("全日制在校博士研究生", 4), ("非全日制研究生", 3), ("交换生", 4), ("旁听生", 4),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9697)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    out = Path(a.out) if a.out else Path(tempfile.gettempdir()) / "zhixiao-r43-shots"
    out.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failed: list[str] = []
    def check(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok: failed.append(name)
    def ev(js: str):
        return c.eval(js)
    def help_() -> None:
        ev(HELP)
    def state():
        return ev("window.__r43State()")
    def sel(label: str, value: str) -> None:
        ev(f"window.__r43SetSelect({label!r}, {value!r})"); time.sleep(.18)
    def inp(label: str, value: str) -> None:
        ev(f"window.__r43SetInput({label!r}, {value!r})"); time.sleep(.18)
    def open_match():
        c.goto(base + "/match")
        c.wait_for("!!document.querySelector('.profile-grid')", 25)
        help_(); time.sleep(1.1)

    c.send("Emulation.setDeviceMetricsOverride", {"width":1680,"height":1000,"deviceScaleFactor":1,"mobile":False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled":True})
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events(); open_match()
    c.wait_for("!!document.querySelector('.field.award select') && document.querySelector('.actions > button.btn')?.disabled === false", 20)
    time.sleep(.3); s = state()
    check("R43新下拉齐全：学生类型8项(含未填写)、是否有挂科[未填写/无/有]、政治面貌5项",
          s["type"] and len(s["type"]["options"]) == 8 and s["type"]["options"][0] == "未填写"
          and s["failed"]["options"] == ["未填写", "无", "有"]
          and s["political"]["options"] == ["未填写", "中共党员", "中共预备党员", "共青团员", "群众"], str(s)[:650])
    check("未选学生类型时年级只有未填写；挂科门数默认隐藏；进度分母12；全页7个标准select",
          s["grade"]["options"] == ["未填写"] and s["count"]["visible"] is False and s["count"]["value"] == ""
          and s["progress"] == [0, 12] and len(s["selects"]) == 7 and all(x == "select" for x in s["selects"]), str(s)[:650])

    sel("学生类型", "全日制在校本科生"); s = state()
    check("选本科生后：年级只显示未填写+1–4年级", s["grade"]["options"] == ["未填写"] + [f"{i} 年级" for i in range(1,5)], str(s["grade"]["options"]))
    sel("年级", "4"); s = state()
    check("本科生可选4年级", s["grade"]["value"] == "4", str(s["grade"]["value"]))
    sel("学生类型", "全日制在校硕士研究生"); s = state()
    check("本科4年级切为硕士：年级选项只剩1–3，并自动夹为3年级",
          s["grade"]["options"] == ["未填写", "1 年级", "2 年级", "3 年级"] and s["grade"]["value"] == "3",
          str({"options": s["grade"]["options"], "value": s["grade"]["value"]}))
    c.shot(str(out / "01-r43-master-grade-options.png"), full=False)
    got_maps: dict[str, int] = {}
    for typ, mx in TYPES:
        sel("学生类型", typ); r = state()
        got_maps[typ] = len(r["grade"]["options"]) - 1
        if r["grade"]["options"] != ["未填写"] + [f"{i} 年级" for i in range(1, mx + 1)]:
            got_maps[typ] = -999
    check("全部7类学生类型—年级范围对应：本科/博士/交换/旁听1–4；专科/硕士/非全日制1–3",
          got_maps == dict(TYPES), str(got_maps))
    sel("学生类型", "全日制在校本科生"); sel("年级", "4")

    sel("政治面貌", "共青团员"); s = state()
    check("政治面貌可选并存为共青团员", s["political"]["value"] == "共青团员", str(s["political"]["value"]))
    sel("是否有挂科", "no"); s = state()
    check("选“无挂科”：门数输入隐藏且内部归0，合法可提交，进度计入12项口径",
          s["failed"]["value"] == "no" and s["count"]["visible"] is False and s["count"]["value"] == "0"
          and not s["invalid"] and s["disabled"] is False and s["progress"] == [5, 12], str(s)[:500])
    sel("是否有挂科", "yes"); s = state()
    check("改选“有挂科”：立即显示挂科门数且旧0被清空；必填未满足标红并禁用开始匹配",
          s["failed"]["value"] == "yes" and s["count"]["visible"] is True and s["count"]["value"] == ""
          and "挂科门数" in s["invalid"] and s["disabled"] is True, str(s)[:500])
    bad_states = []
    for bad in ("0", "2.5", "51"):
        inp("挂科门数", bad); r = state()
        bad_states.append((bad, r["count"]["value"], "挂科门数" in r["invalid"], r["disabled"]))
    check("门数为0、1.5等小数、51均被指出错误并禁用提交", all(x[2] and x[3] for x in bad_states), str(bad_states))
    inp("挂科门数", "2"); s = state()
    check("挂科门数=2合法：错误消失、可提交，进度5/12", s["count"]["value"] == "2" and not s["invalid"]
          and s["disabled"] is False and s["progress"] == [5, 12], str(s)[:500])
    sel("学生类型", "全日制在校硕士研究生"); s = state()
    check("保存前切为硕士：本科4自动夹为硕士3，其他新字段保持不变",
          s["type"]["value"] == "全日制在校硕士研究生" and s["grade"]["value"] == "3"
          and s["political"]["value"] == "共青团员" and s["count"]["value"] == "2", str(s)[:440])
    ev("[...document.querySelectorAll('.saved-profile-row button')].find(b => b.textContent.includes('保存当前画像')).click()")
    c.wait_for("document.body.innerText.includes('保存成功')", 15)
    s = state()
    check("保存当前画像成功（硕士3年级、共青团员、有挂科2门）", "保存成功" in c.eval("document.body.innerText"), str(s)[:350])
    c.shot(str(out / "02-r43-profile-filled.png"), full=False)

    # 清空前端会话缓存再重进：onMounted应自动从后端载入刚保存的画像，证明确实持久化且回显正确。
    ev("sessionStorage.clear()"); open_match()
    c.wait_for("window.__r43F('学生类型')?.querySelector('select').value === '全日制在校硕士研究生'", 20)
    time.sleep(.3); s = state()
    check("清空sessionStorage重进后从后端自动回显：硕士/3年级/共青团员/有挂科/2门/门数可见",
          s["type"]["value"] == "全日制在校硕士研究生" and s["grade"]["value"] == "3"
          and s["grade"]["options"] == ["未填写", "1 年级", "2 年级", "3 年级"]
          and s["political"]["value"] == "共青团员" and s["failed"]["value"] == "yes"
          and s["count"]["visible"] is True and s["count"]["value"] == "2" and s["progress"] == [5, 12], str(s)[:680])

    for w, h in ((1440, 900), (390, 844)):
        c.send("Emulation.setDeviceMetricsOverride", {"width":w,"height":h,"deviceScaleFactor":1,"mobile":w<500}); time.sleep(.55)
        s = state()
        inside = all(x and x["visible"] and x["left"] >= 0 and x["right"] <= w + 1 for x in
                     (s["type"], s["grade"], s["political"], s["failed"], s["count"]))
        check(f"{w}×{h}：新字段含门数均完整可见、无横向溢出、仍只有硕士1–3可选项",
              inside and s["overflow"] <= 2 and s["count"]["value"] == "2"
              and s["grade"]["options"] == ["未填写", "1 年级", "2 年级", "3 年级"], str(s)[:430])
        c.shot(str(out / f"03-r43-profile-{w}x{h}.png"), full=False)
    c.send("Emulation.setDeviceMetricsOverride", {"width":1680,"height":1000,"deviceScaleFactor":1,"mobile":False}); time.sleep(.4)
    errs = c.errors()
    check("R43全程无 JS 异常/请求错误", not errs, str(errs[:2]))
    c.close()
    print("SCREENSHOTS", out)
    if failed:
        print("FAILURES:", " | ".join(failed)); return 1
    print("R43_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
