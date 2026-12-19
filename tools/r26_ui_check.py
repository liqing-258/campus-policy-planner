"""R26 截图指定UI回归：学生工作台精简、指南、资料库说明与间距、管理员角色裁剪。

需先在隔离DB副本上启动 5001 服务，运行：
    python tools/r26_ui_check.py http://127.0.0.1:5001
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

OUT = ROOT / ".build" / "r26-qa" / "shots"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9338)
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

    # 先构造“只填 2/9 项”的画像，让后端会发 partial_profile 通知；确认UI不再显示该通知。
    st, login_student = api_login(base, "student", "student123")
    token = (login_student.get("data") or {}).get("token", "")
    if st == 200 and token:
        api(base, "PUT", "/api/v1/student-profile", {"grade": 2, "gpa": 3.25}, token=token)
    st_rec, rec = api(base, "GET", "/api/v1/recommendations", token=token)
    notice_codes = [n.get("code") for n in rec.get("data", {}).get("notices", [])]
    check("测试前置：后端存在 partial_profile 通知", st_rec == 200 and "partial_profile" in notice_codes, str(notice_codes))

    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.wait_for("document.querySelectorAll('.rec-row').length > 0", 15)
    time.sleep(.3)

    rows = c.eval("""(() => [...document.querySelectorAll('.rec-row')].map(r => ({
      title: (r.querySelector('h4')?.innerText || '').trim(),
      buttons: [...r.querySelectorAll('.rec-actions button')].map(b => b.textContent.trim()),
    })))()""") or []
    check("工作台存在推荐且每条仅一行紧凑卡", len(rows) > 0, f"{len(rows)} 条")
    expect_buttons = ["查看详情", "进行资格匹配", "生成办理计划", "问 AI"]
    check("每条推荐仅保留政策名+四个动作", bool(rows) and all(r["title"] and r["buttons"] == expect_buttons for r in rows), str(rows[:1]))
    body = c.eval("document.body.innerText") or ""
    check("红帧：画像完整度提示已删", "画像已填" not in body and "这些字段相关的条件只能判成" not in body)
    check("旧推荐详情/理由/条件/提示不再显示", c.eval("[...document.querySelectorAll('.rec-meta,.rec-fields,.rec-cond,.rec-missing,.rec-note,.rec-hint')].length === 0"))
    check("第三张图：工作台最近提问已删除", "最近提问" not in body and "还没有提问记录" not in body)
    c.shot(str(OUT / "01-dashboard-simplified.png"))

    # 指南分类：把「N项」放到分类名称后
    c.goto(base + "/guides"); c.wait_for("document.querySelectorAll('.category-card').length === 8", 15)
    cats = c.eval("""(() => [...document.querySelectorAll('.category-card')].map(c => ({
      title: (c.querySelector('.category-title')?.innerText || '').replace(/\\s+/g, ' ').trim(),
      hasCountAfterName: !!c.querySelector('.category-title .category-count'),
      footCount: !!c.querySelector('.category-foot .tag'),
    })))()""") or []
    check("指南8个分类项数移到类别名称之后", len(cats) == 8 and all(x["hasCountAfterName"] for x in cats), str(cats[:2]))
    check("指南分类卡片底部旧项数标签已移除", all(not x["footCount"] for x in cats))
    c.shot(str(OUT / "02-guides-categories.png"))

    # 事项详情：下一步整块删除，其余原文仍保留
    c.goto(base + "/guides/excellent-scholarship"); c.wait_for("document.body.innerText.includes('申请条件')", 15); time.sleep(.3)
    detail = c.eval("document.body.innerText") or ""
    check("第五张图：指南详情『下一步』整块已删", "下一步" not in detail and "加入事务计划" not in detail and "将带入问题" not in detail)
    check("指南详情仍保留原文/同类事项/纠错收藏", "申请条件" in detail and "同类事项" in detail and "报告此处有误" in detail)
    c.shot(str(OUT / "03-guide-detail-no-next.png"))

    # 资料库：删说明；拉开下架与收藏间距
    check("管理员 UI 登录（资料库）", ui_login(c, base, "admin", "admin123"))
    c.goto(base + "/library"); c.wait_for("document.querySelector('.doc-actions .link.danger')", 15); time.sleep(.5)
    libtext = c.eval("document.body.innerText") or ""
    check("第七张图：已删扫描件/无OCR/未核实说明/重复格式提示", "扫描件" not in libtext and "本系统不含 OCR" not in libtext and "没有正式依据的学年" not in libtext and "支持 PDF / DOCX / TXT / MD" in libtext, "保留一处格式提示")
    # 格式提示出现次数（正则转义斜杠）
    count_fmt = c.eval("(document.body.innerText.match(/支持 PDF \\/ DOCX \\/ TXT \\/ MD/g) || []).length")
    check("格式提示只剩一处", count_fmt == 1, str(count_fmt))
    gap = c.eval("""(() => { const d=document.querySelector('.doc-actions .link.danger'); const f=document.querySelector('.doc-actions .fav-btn'); if(!d||!f) return null;
      const a=d.getBoundingClientRect(), b=f.getBoundingClientRect(); return {gap: Math.round(b.left-a.right), sameRow: Math.abs(a.top-b.top)<24}; })()""")
    check("第七张图：下架与收藏明显分开", bool(gap and gap["sameRow"] and gap["gap"] >= 18), str(gap))
    c.eval("document.querySelector('.table')?.scrollIntoView({block:'start'}); true"); time.sleep(.4)
    c.shot(str(OUT / "04-library-actions-spaced.png"))

    # 管理员：没有画像卡/无资格匹配/无计划任务入口；直输URL被送回工作台
    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123")); time.sleep(.5)
    admin_text = c.eval("document.body.innerText") or ""
    h3s = c.eval("[...document.querySelectorAll('h3')].map(h => h.textContent.trim())") or []
    navs = c.eval("[...document.querySelectorAll('.side .nav-item')].map(x => x.textContent.trim())") or []
    quick_hrefs = c.eval("[...document.querySelectorAll('.quick-actions a')].map(a => a.getAttribute('href'))") or []
    quick_titles = c.eval("[...document.querySelectorAll('.quick-actions strong')].map(x => x.textContent.trim())") or []
    check("管理员导航不再含资格匹配/计划与任务", "资格匹配" not in navs and "计划与任务" not in navs, str(navs))
    check("管理员仍有数据中心/用户与内容/规则管理", all(x in "\n".join(navs) for x in ("数据中心", "用户与内容", "规则管理")))
    check("管理员工作台不再有学生任务/计划/推荐区", not any(x in h3s for x in ("我的待办", "我的计划", "近期重要日程", "为你推荐")), str(h3s))
    check("管理员快捷入口无 /match 或 /plans", all(x not in (quick_hrefs or []) for x in ("/match", "/plans")), str(quick_titles))
    check("管理员工作台仍有政策速览", "政策速览" in h3s)
    c.shot(str(OUT / "05-admin-dashboard.png"))

    c.goto(base + "/account"); c.wait_for("document.body.innerText.includes('个人资料与设置')", 10); time.sleep(.3)
    atext = c.eval("document.body.innerText") or ""
    check("管理员账号页：我的学生画像卡已删除", "我的学生画像" not in atext and "保存我的画像" not in atext)
    check("管理员账号页仍可改显示名/密码", "账号信息" in atext and "修改密码" in atext and "保存名称" in atext)
    c.shot(str(OUT / "06-admin-account.png"))

    for path in ("/match", "/plans"):
        try:
            c.goto(base + path)
        except Exception:
            # 路由守卫把管理员送回 /：CDP 的 goto 会因最终 URL 不同抛导航超时，
            # 这是预期行为，下面直接确认最终路径与页面即可。
            pass
        time.sleep(.7)
        ok = c.wait_for("location.pathname === '/'", 5)
        check(f"管理员直输 {path} 被送回工作台", bool(ok), str(c.eval("location.pathname")))

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:"); [print(" -", x) for x in failures]
        return 1
    print("R26_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
