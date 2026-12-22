"""R30 真实浏览器回归：规则复核不跳顶、知识库版本提示清理、管理员工作台重排、侧栏放大。

运行前需在隔离的 data/app.db 副本上启动 5001 服务：
    python tools/r30_ui_check.py http://127.0.0.1:5001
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
from r25_ui_check import api, api_login, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r30-qa" / "shots"
REMOVED_LIBRARY_HINTS = (
    "只改这三项",
    "不会重新解析文件",
    "确认后：所选旧文件标记",
    "建立关联会把所选旧文件",
    "请确认新旧关系",
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9424)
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
           {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})

    # ================================================================ 管理员工作台
    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123"))
    c.clear_events()
    c.goto(base + "/")
    c.wait_for("!!document.querySelector('.updates-card') && !!document.querySelector('.admin-overview')", 20)
    time.sleep(.8)
    dash = c.eval("""(() => {
      const updates = document.querySelector('.updates-card');
      const uh = updates?.querySelector('.list-head h3');
      const us = updates?.querySelector('.inline-stat');
      const oh = document.querySelector('.admin-overview .list-head h3');
      const os = document.querySelector('.admin-overview .inline-stat');
      const ug = updates?.querySelector('.update-grid');
      const rows = [...document.querySelectorAll('.update-row')];
      const main = rows[0]?.querySelector('.update-main');
      const btn = rows[0]?.querySelector('.btn');
      const og = document.querySelector('.admin-overview .overview-grid');
      const scroll = document.querySelector('.admin-overview .scroll-box');
      const orows = [...(og?.children || [])];
      const body = document.body.innerText;
      return {
        statNearTitle: us && uh ? Math.round(us.getBoundingClientRect().left - uh.getBoundingClientRect().right) : null,
        overviewStatNearTitle: os && oh ? Math.round(os.getBoundingClientRect().left - oh.getBoundingClientRect().right) : null,
        updateCols: ug ? getComputedStyle(ug).gridTemplateColumns.split(' ').length : 0,
        overviewCols: og ? getComputedStyle(og).gridTemplateColumns.split(' ').length : 0,
        overviewRows: orows.length,
        firstRowTop: Math.round(rows[0]?.getBoundingClientRect().top || 0),
        secondRowLeft: Math.round(rows[1]?.getBoundingClientRect().left || 0),
        firstRowRight: Math.round(rows[0]?.getBoundingClientRect().right || 0),
        mainToButton: btn && main ? Math.round(btn.getBoundingClientRect().left - main.getBoundingClientRect().right) : null,
        scrollTop: scroll?.scrollTop || 0, clientHeight: scroll?.clientHeight || 0, scrollHeight: scroll?.scrollHeight || 0,
        scrollLive: (scroll?.className || '').includes('live'),
        overviewFirstTop: Math.round(orows[0]?.getBoundingClientRect().top || 0),
        overviewLastBottom: Math.round(orows[orows.length - 1]?.getBoundingClientRect().bottom || 0),
        scrollBottom: Math.round(scroll?.getBoundingClientRect().bottom || 0),
        noticeGone: !body.includes('系统只提示版本与状态变化') && !body.includes('不比对条款内容'),
        viewportOverflow: document.documentElement.scrollWidth - window.innerWidth,
        docHeight: document.documentElement.scrollHeight,
      };
    })()""")
    check("黄框提示语句已删除", dash["noticeGone"], str(dash["noticeGone"]))
    check("“近30天/份文件·片段”统计移到各自标题右侧并紧邻标题",
          dash["statNearTitle"] is not None and 0 <= dash["statNearTitle"] <= 30
          and dash["overviewStatNearTitle"] is not None and 0 <= dash["overviewStatNearTitle"] <= 30,
          str({k: dash[k] for k in ("statNearTitle", "overviewStatNearTitle")}))
    check("管理员政策更新改为两列，两个条目横向铺满原空白区",
          dash["updateCols"] == 2 and dash["secondRowLeft"] > dash["firstRowRight"],
          str({k: dash[k] for k in ("updateCols", "firstRowRight", "secondRowLeft")}))
    check("“查看新版本”不再被推到行尾，紧跟该条文字内容",
          dash["mainToButton"] is not None and 0 <= dash["mainToButton"] <= 30
          and dash["mainToButton"] < 50, str(dash["mainToButton"]))
    check("管理员政策速览两列展示10条文件",
          dash["overviewCols"] == 2 and dash["overviewRows"] == 10,
          str({k: dash[k] for k in ("overviewCols", "overviewRows")}))
    check("政策速览不再因268px高度裁切首行：内容整体可见、不自动滚动",
          dash["scrollTop"] == 0 and dash["clientHeight"] >= dash["scrollHeight"] - 1
          and not dash["scrollLive"] and dash["overviewFirstTop"] > 0
          and dash["overviewLastBottom"] <= dash["scrollBottom"] + 1,
          str({k: dash[k] for k in ("scrollTop", "clientHeight", "scrollHeight", "scrollLive",
                                    "overviewFirstTop", "overviewLastBottom", "scrollBottom")}))
    # R34：新增五份评优政策后政策更新由1行增到3行、速览变为25份，R30 当时“恰好900px一屏”
    # 的严格阈值放开到1040px（仍无横向溢出、只需少量纵向滚动）。保留横向与高度上限检查，
    # 不把新增内容强行裁掉或压小 R33 已放大的标题。
    check("管理员工作台 1440×900 无横向溢出，新增政策后纵向高度仍受控（≤1040px）",
          dash["viewportOverflow"] <= 2 and dash["docHeight"] <= 1040, str({k: dash[k] for k in ("viewportOverflow", "docHeight")}))
    c.shot(str(OUT / "01-admin-dashboard-reflow.png"), full=False)

    # ================================================================ 侧栏（管理员）
    side = c.eval("""(() => {
      const items=[...document.querySelectorAll('.nav-item')];
      const logo=document.querySelector('.brand .logo-mark svg')?.getBoundingClientRect();
      const title=document.querySelector('.brand-text strong');
      const sub=document.querySelector('.brand-text small');
      return { n:items.length, sizes:[...new Set(items.map(x=>getComputedStyle(x).fontSize))],
        icons:[...new Set([...document.querySelectorAll('.nav-icon')].map(x=>Math.round(x.getBoundingClientRect().width)))],
        logo:logo?Math.round(logo.width):0, title:title?getComputedStyle(title).fontSize:'',
        sub:sub?getComputedStyle(sub).fontSize:'', side:document.querySelector('.side').getBoundingClientRect().width };
    })()""")
    check("管理员侧栏各功能按钮字号放大为15px，图标18px",
          side["sizes"] == ["15px"] and side["icons"] == [18], str(side))
    check("品牌Logo放大为36px，字标也同步变大",
          side["logo"] == 36 and side["title"] == "16px" and side["sub"] == "12px", str(side))
    c.shot(str(OUT / "02-sidebar-typography.png"), full=False)

    # ================================================================ 知识库：清提示
    st, login = api_login(base, "admin", "admin123")
    token = (login.get("data") or {}).get("token", "") if st == 200 else ""
    st, docs_payload = api(base, "GET", "/api/v1/documents?page_size=100", token=token)
    docs = (docs_payload.get("data") or {}).get("items", []) if st == 200 else []
    d26 = next((d for d in docs if d["title"] == "本科生奖学金评审办法（2026年版）"), {})
    c.goto(base + "/library?doc=" + d26.get("id", ""))
    c.wait_for("!!document.querySelector('.doc-table .detail-row')", 15)
    time.sleep(1.0)
    # 打开版本信息编辑行
    c.eval("document.querySelector('.doc-table .doc-admin-actions .link')?.click(); true")
    c.wait_for("!!document.querySelector('.doc-table .detail-row .edit-grid')", 10)
    time.sleep(.4)
    library_text = c.eval("document.body.innerText") or ""
    hint_hits = [x for x in REMOVED_LIBRARY_HINTS if x in library_text]
    check("版本信息编辑区及展开详情不再出现任何“只改这三项/关联前说明”类提示语句",
          not hint_hits, str(hint_hits))
    check("版本信息编辑表单仍完整（学年/发布日期/有效状态/保存/取消）",
          all(x in library_text for x in ("学年", "发布日期", "有效状态", "保存", "取消")),
          "form fields intact")
    c.shot(str(OUT / "03-library-version-form-no-hints.png"), full=False)

    # ================================================================ 规则复核：滚动不跳顶
    c.goto(base + "/rules")
    c.wait_for("document.querySelectorAll('.rule-list li').length >= 5", 20)
    time.sleep(.6)
    c.eval("window.scrollTo(0, 900); true")
    time.sleep(.4)
    before = c.eval("({y:Math.round(scrollY), h:document.documentElement.scrollHeight})")
    picked = c.eval("""(() => {
      const lis=[...document.querySelectorAll('.rule-list li')];
      for (let i=0;i<lis.length;i++){
        const r=lis[i].getBoundingClientRect();
        if (r.top < 80 || r.bottom > innerHeight - 10) continue;
        const b=[...lis[i].querySelectorAll('.rule-actions button')].find(b=>b.innerText.trim()==='拒绝' && !b.disabled);
        if (b) return {i, code:lis[i].querySelector('.rule-head .mono')?.innerText.trim() || ''};
      }
      return null;
    })()""")
    check("规则页滚动到中段并找到屏幕内可操作的“拒绝”按钮",
          bool(picked) and before["y"] > 100, str({"before": before, "picked": picked}))
    if picked:
        code = picked["code"]
        top_before = c.eval("""(() => { const li=[...document.querySelectorAll('.rule-list li')].find(x=>x.querySelector('.rule-head .mono')?.innerText.trim()===%s); return li ? Math.round(li.getBoundingClientRect().top) : null; })()""" % repr(code))
        c.eval("""(i=>{const li=document.querySelectorAll('.rule-list li')[i]; [...li.querySelectorAll('.rule-actions button')].find(b=>b.innerText.trim()==='拒绝' && !b.disabled).click(); return true;})(%d)""" % picked["i"])
        changed = c.wait_for(
            "(() => { const li=[...document.querySelectorAll('.rule-list li')].find(x=>x.querySelector('.rule-head .mono')?.innerText.trim()===%s); return !!li && li.innerText.includes('已拒绝'); })()" % repr(code),
            15,
        )
        time.sleep(.3)
        after = c.eval("""(() => { const li=[...document.querySelectorAll('.rule-list li')].find(x=>x.querySelector('.rule-head .mono')?.innerText.trim()===%s); return {y:Math.round(scrollY), top:li?Math.round(li.getBoundingClientRect().top):null, status:li?.querySelector('.tag.met,.tag.not_met,.tag.unknown')?.innerText.trim()||'', n:document.querySelectorAll('.rule-list li').length}; })()""" % repr(code))
        check("点击“拒绝”后滚动位置保持，原规则仍在原视区、状态已变为已拒绝",
              changed and after["top"] is not None and abs(after["top"] - top_before) <= 2
              and abs(after["y"] - before["y"]) <= 2 and after["status"] == "已拒绝",
              str({"before": before, "topBefore": top_before, "after": after}))
        c.shot(str(OUT / "04-rules-review-keep-position.png"), full=False)
        # 复核回已通过，恢复副本数据
        c.eval("""(() => { const li=[...document.querySelectorAll('.rule-list li')].find(x=>x.querySelector('.rule-head .mono')?.innerText.trim()===%s); [...li.querySelectorAll('.rule-actions button')].find(b=>b.innerText.trim()==='通过' && !b.disabled)?.click(); return true; })()""" % repr(code))
        restored = c.wait_for(
            "(() => { const li=[...document.querySelectorAll('.rule-list li')].find(x=>x.querySelector('.rule-head .mono')?.innerText.trim()===%s); return !!li && li.innerText.includes('已通过') && Math.abs(Math.round(scrollY)-%d)<=2; })()" % (repr(code), before["y"]),
            15,
        )
        check("再点“通过”同样不跳顶，规则可恢复为已通过", bool(restored),
              str(c.eval("({y:Math.round(scrollY), n:document.querySelectorAll('.rule-list li').length})")))

    # ================================================================ 学生侧栏使用同一外壳
    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    c.goto(base + "/")
    c.wait_for("!!document.querySelector('.side')", 15)
    time.sleep(.5)
    sside = c.eval("""(() => ({
      sizes:[...new Set([...document.querySelectorAll('.nav-item')].map(x=>getComputedStyle(x).fontSize))],
      logo:Math.round(document.querySelector('.brand .logo-mark svg')?.getBoundingClientRect().width || 0),
      overflow:document.documentElement.scrollWidth-window.innerWidth,
      updates:!!document.querySelector('.updates-card'), studentPlan:!!document.querySelector('.admin-overview')
    }))()""")
    check("学生侧栏同样使用放大的15px按钮与36px Logo，且未把管理员双列布局误用到学生页",
          sside["sizes"] == ["15px"] and sside["logo"] == 36 and sside["overflow"] <= 2
          and not sside["studentPlan"], str(sside))
    c.shot(str(OUT / "05-student-sidebar.png"), full=False)

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("R30_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
