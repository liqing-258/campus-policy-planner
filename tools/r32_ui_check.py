"""R32 真实浏览器回归：个人页两栏、推荐去掉排除提示、指南搜索不闪/字号/清空按钮。

在隔离 data/app.db 副本启动 5001 后运行：
    python tools/r32_ui_check.py http://127.0.0.1:5001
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

OUT = ROOT / ".build" / "r32-qa" / "shots"
PROFILE_TO_EXCLUDE = {
    "student_type": "全日制在校本科生", "grade": 2, "gpa": 3.2,
    "major": "计算机科学与技术", "poverty_certified": "no",
    "disciplinary_record": "none", "enrollment_status": "enrolled",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9480)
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
           {"width": 1680, "height": 1002, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})

    st, login = api_login(base, "student", "student123")
    token = (login.get("data") or {}).get("token", "") if st == 200 else ""
    # 制造出截图中的 excluded 场景：画像满足触发：有 1 条因年级不满足适用对象未列入。
    st, prof = api(base, "PUT", "/api/v1/student-profile", payload=PROFILE_TO_EXCLUDE, token=token)
    st, rd = api(base, "GET", "/api/v1/recommendations", token=token)
    rec_data = (rd.get("data") or {}) if st == 200 else {}
    raw_good = (
        (prof.get("code") == 0) and len(rec_data.get("excluded") or []) >= 1
        and len(rec_data.get("coverage") or []) >= 1
        and any(n.get("code") == "excluded" for n in (rec_data.get("notices") or []))
        and bool(rec_data.get("disclaimer")) and len(rec_data.get("items") or []) >= 1
    )
    check("前置：后端确实返回 excluded/coverage/disclaimer，页面前提为无匹配项场景",
          raw_good, str({"excluded": len(rec_data.get("excluded") or []),
                         "coverage": len(rec_data.get("coverage") or []),
                         "notices": [n.get("code") for n in rec_data.get("notices") or []]}))

    check("学生 UI 登录", ui_login(c, base, "student", "student123"))

    # ------------------------------------------------------- 1. 账号信息 + 修改密码两列
    c.goto(base + "/account")
    c.wait_for("!!document.querySelector('.account-auth-grid')", 15)
    time.sleep(.8)
    account = c.eval("""(() => {
      const g=document.querySelector('.account-auth-grid');
      const a=[...g.children].map(e=>{const r=e.getBoundingClientRect(); return {title:e.querySelector('h3')?.innerText.trim(),left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height};});
      const gr=g.getBoundingClientRect(), page=document.querySelector('.account-page').getBoundingClientRect();
      const ac=g.children[0], ar=ac.getBoundingClientRect();
      const accountBlank=Math.round(ar.bottom-Math.max(...[...ac.children].map(e=>e.getBoundingClientRect().bottom)));
      return {cards:a, gap: Math.round(window.innerWidth-gr.right), pageWidth:page.width,
              accountBlank,
              gridWidth:gr.width, cols:getComputedStyle(g).gridTemplateColumns.split(' ').length,
              overflow:document.documentElement.scrollWidth-window.innerWidth,
              recordBelow:document.querySelector('.student-record-card').getBoundingClientRect().top >= Math.max(...a.map(x=>x.bottom))-1};
    })()""")
    ac = account["cards"]
    check("1680 宽个人页：账号信息、修改密码同排两列等宽；账号信息卡按内容收紧、不被拉高",
          len(ac) == 2 and ac[0]["title"] == "账号信息" and ac[1]["title"] == "修改密码"
          and abs(ac[0]["top"] - ac[1]["top"]) <= 1 and ac[0]["right"] < ac[1]["left"]
          and abs(ac[0]["width"] - ac[1]["width"]) <= 1 and ac[0]["width"] > 600
          and ac[0]["height"] < ac[1]["height"] - 30 and account["accountBlank"] <= 36,
          str({"cards": ac, "accountBlank": account["accountBlank"]}))
    check("个人页向右铺满原空白区，下方学生资料仍顺排且无横向溢出",
          account["cols"] == 2 and account["gridWidth"] > 1300 and 0 <= account["gap"] <= 40
          and account["recordBelow"] and account["overflow"] <= 2,
          str({k: account[k] for k in ("gap", "pageWidth", "gridWidth", "cols", "overflow", "recordBelow")}))
    c.shot(str(OUT / "01-account-two-columns-1680.png"), full=False)

    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(.4)
    mid = c.eval("""(() => ({cols:getComputedStyle(document.querySelector('.account-auth-grid')).gridTemplateColumns.split(' ').length,
      overflow:document.documentElement.scrollWidth-window.innerWidth,
      width:document.querySelector('.account-auth-grid > .card').getBoundingClientRect().width}))()""")
    check("1440 宽仍为两列、卡片自适应且无横向溢出",
          mid["cols"] == 2 and mid["overflow"] <= 2 and mid["width"] > 500, str(mid))
    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 1680, "height": 1002, "deviceScaleFactor": 1, "mobile": False})

    # ------------------------------------------------------- 2. 推荐：排除/覆盖/免责声明不显示
    c.goto(base + "/")
    c.wait_for("!!document.querySelector('.rec .rec-row')", 20)
    time.sleep(.9)
    rec = c.eval("""(() => {
      const r=document.querySelector('.rec'); const text=r.innerText;
      return {cards:r.querySelectorAll('.rec-row').length, details:r.querySelectorAll('details,.rec-more').length,
        foot:r.querySelectorAll('.rec-foot').length, notices:r.querySelectorAll('.rec-notice').length,
        bad:['未推荐','没有推荐给你的政策','需求点名的政策落在哪','覆盖范围','不构成资格认定',
             '未通过复核的规则不参与判定','可展开查看原因','推荐依据你最近一次资格匹配提交的画像'].filter(x=>text.includes(x)),
        textTail:text.slice(-160), hasTitle:text.includes('为你推荐')};
    })()""")
    excluded_title = ((rec_data.get("excluded") or [{}])[0].get("title") or "")
    rec_bad = list(rec["bad"])
    if excluded_title and excluded_title in c.eval("document.querySelector('.rec').innerText"):
        rec_bad.append("excluded-title")
    check("工作台推荐只保留推荐列表：排除说明/覆盖范围/免责声明全部不显示",
          rec["hasTitle"] and rec["cards"] == len(rec_data.get("items") or [])
          and rec["details"] == 0 and rec["foot"] == 0 and rec["notices"] == 0 and not rec_bad,
          str({"cards": rec["cards"], "notices": rec["notices"], "bad": rec_bad}))
    c.eval("document.querySelector('.rec')?.scrollIntoView({block:'center'}); true")
    time.sleep(.4)
    c.shot(str(OUT / "02-dashboard-recommendation-clean.png"), full=False)

    # ------------------------------------------------------- 3. 指南搜索：首字不闪、稳定焦点
    c.goto(base + "/guides")
    c.wait_for("document.querySelectorAll('.category-card').length === 8 && document.querySelectorAll('.item-head strong').length > 0", 20)
    time.sleep(.7)
    before_cards = c.eval("document.querySelectorAll('.item-head strong').length")
    initial_type = c.eval("""(() => {
      const one=s=>getComputedStyle(document.querySelector(s)).fontSize;
      const titles=[...document.querySelectorAll('.block-title')].map(e=>getComputedStyle(e).fontSize);
      const h3=document.querySelectorAll('.section-card h3');
      return {block:titles, blockSizes:[...new Set(titles)], item:one('.item-head strong'),
        category:one('.category-body strong'), compact:one('.item-card.compact .item-title')};
    })()""")
    check("指南首页小标题已放大（不低于 R32 的17/16.5/16/14.5；R33 后继续加大）",
          all(float(x.replace("px", "")) >= 17 for x in initial_type["blockSizes"])
          and float(initial_type["item"].replace("px", "")) >= 16.5
          and float(initial_type["category"].replace("px", "")) >= 16
          and float(initial_type["compact"].replace("px", "")) >= 14.5,
          str(initial_type))

    # 延迟 /guides/items 的响应，使 loading 窗口可观测；同时用 MutationObserver 监视是否曾撤掉列表/出现 loading 文案。
    c.eval("""(() => {
      const orig=window.fetch.bind(window); window.__r32origFetch=orig; window.__r32hits=0;
      window.__r32sawLoading=false; window.__r32gridGone=false;
      window.fetch=(input,init)=>{
        const url=typeof input==='string'?input:(input&&input.url)||'';
        if(url.includes('/api/v1/guides/items')){ window.__r32hits++; return new Promise((resolve,reject)=>{
          setTimeout(()=>orig(input,init).then(resolve,reject), 900);
        });}
        return orig(input,init);
      };
      window.__r32mo?.disconnect();
      window.__r32mo=new MutationObserver(()=>{
        if(document.body.innerText.includes('正在读取政策原文')) window.__r32sawLoading=true;
        if(!document.querySelector('.item-grid')) window.__r32gridGone=true;
      });
      window.__r32mo.observe(document.querySelector('.guide-page'),{childList:true,subtree:true});
      const i=document.querySelector('input[type=search]'); i.focus(); i.value='奖';
      i.dispatchEvent(new Event('input',{bubbles:true}));
      return document.activeElement===i;
    })()""")
    in_flight = c.wait_for("window.__r32hits >= 1", 5)
    during = c.eval("""(() => {const i=document.querySelector('input[type=search]'); return {
      loadingText:document.body.innerText.includes('正在读取政策原文'),
      sawLoading:window.__r32sawLoading, gridGone:window.__r32gridGone,
      grid:!!document.querySelector('.item-grid'), cards:document.querySelectorAll('.item-head strong').length,
      categories:!!document.querySelector('.category-grid'), focus:document.activeElement===i, value:i.value,
      title:[...document.querySelectorAll('.block-title')].at(-1)?.innerText||''
    }})()""")
    check("输入首字请求在途中：不出现 loading 空块、不丢原列表/分类、输入焦点保持",
          bool(in_flight) and not during["loadingText"] and not during["sawLoading"]
          and not during["gridGone"] and during["grid"] and during["cards"] == before_cards
          and during["categories"] and during["focus"] and during["value"] == "奖",
          str(during))
    got_first = c.wait_for("document.body.innerText.includes('搜索「奖」')", 10)
    time.sleep(.3)
    after_first = c.eval("""(() => ({
      title:[...document.querySelectorAll('.block-title')].at(-1)?.innerText||'',
      cards:document.querySelectorAll('.item-head strong').length,
      focus:document.activeElement===document.querySelector('input[type=search]'),
      loadingText:document.body.innerText.includes('正在读取政策原文'),
    }))()""")
    check("响应回来后按“奖”显示14项结果（新增评奖评优指南也匹配）；全程没有一闪而过的 loading/空列表",
          bool(got_first) and "14 项" in after_first["title"] and after_first["cards"] == 14
          and after_first["focus"] and not after_first["loadingText"],
          str(after_first))
    c.shot(str(OUT / "03-guides-search-one-char-no-flash.png"), full=False)

    # 恢复真实 fetch，再搜完整关键词；检查清空按钮尺寸与结果
    c.eval("""(() => {
      window.fetch=window.__r32origFetch;
      const i=document.querySelector('input[type=search]'); i.focus(); i.value='奖学金';
      i.dispatchEvent(new Event('input',{bubbles:true})); return true;
    })()""")
    c.wait_for("document.body.innerText.includes('搜索「奖学金」')", 15)
    time.sleep(.5)
    full = c.eval("""(() => {
      const b=document.querySelector('.search-row .btn'); const r=b.getBoundingClientRect();
      return {title:[...document.querySelectorAll('.block-title')].at(-1)?.innerText||'',
        cards:document.querySelectorAll('.item-head strong').length,
        btnW:r.width,btnH:r.height,btnFont:getComputedStyle(b).fontSize,btnText:b.innerText.trim(),
        blockFont:getComputedStyle(document.querySelector('.block-title')).fontSize,
        itemFont:getComputedStyle(document.querySelector('.item-head strong')).fontSize,
        overflow:document.documentElement.scrollWidth-window.innerWidth};
    })()""")
    check("“奖学金”6项结果出现；清空按钮已加大到约88×42、文字14px",
          "6 项" in full["title"] and full["cards"] == 6 and full["btnText"] == "清空"
          and full["btnW"] >= 80 and full["btnH"] >= 40 and float(full["btnFont"].replace("px", "")) >= 14
          and full["overflow"] <= 2, str(full))
    check("搜索结果页区块标题≥17px、事项标题≥16.5px保持放大",
          float(full["blockFont"].replace("px", "")) >= 17
          and float(full["itemFont"].replace("px", "")) >= 16.5)
    c.shot(str(OUT / "04-guides-search-scholarship-button-and-fonts.png"), full=False)

    # 清空按钮可点击，回到全部事项/分类总览
    c.eval("document.querySelector('.search-row .btn').click(); true")
    got_clear = c.wait_for("[...document.querySelectorAll('.block-title')].some(e=>e.innerText.includes('全部事项')) && !!document.querySelector('.category-grid')", 12)
    time.sleep(.3)
    cleared = c.eval("""(() => ({val:document.querySelector('input[type=search]').value,
      cats:document.querySelectorAll('.category-card').length, cards:document.querySelectorAll('.item-head strong').length,
      overflow:document.documentElement.scrollWidth-window.innerWidth}))()""")
    check("点清空后回全部事项与8个分类总览，输入框清空且无横向溢出",
          bool(got_clear) and cleared["val"] == "" and cleared["cats"] == 8
          and cleared["cards"] == before_cards and cleared["overflow"] <= 2,
          str(cleared))

    # ------------------------------------------------------- 4. 详情页全部分区小标题
    c.goto(base + "/guides/inspiring-scholarship")
    c.wait_for("document.querySelectorAll('.section-card h3').length >= 2", 20)
    time.sleep(.5)
    detail = c.eval("""(() => {
      const hs=[...document.querySelectorAll('.section-card h3, .action-card h3')].map(e=>getComputedStyle(e).fontSize);
      const rel=[...document.querySelectorAll('.related-item')].map(e=>getComputedStyle(e).fontSize);
      return {count:hs.length, sizes:[...new Set(hs)], h2:getComputedStyle(document.querySelector('.item-head h2')).fontSize,
        meta:getComputedStyle(document.querySelector('.section-meta')).fontSize, rel:[...new Set(rel)],
        overflow:document.documentElement.scrollWidth-window.innerWidth};
    })()""")
    check("指南详情所有分区小标题≥17.5px、主标题≥22px并保持统一",
          detail["count"] >= 4 and all(float(x.replace("px", "")) >= 17.5 for x in detail["sizes"])
          and float(detail["h2"].replace("px", "")) >= 22
          and float(detail["meta"].replace("px", "")) >= 12
          and all(float(x.replace("px", "")) >= 14 for x in detail["rel"])
          and detail["overflow"] <= 2,
          str(detail))
    c.shot(str(OUT / "05-guide-detail-all-headings-larger.png"), full=False)

    # ------------------------------------------------------- 5. 390 移动端回归抽查
    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    c.goto(base + "/account")
    c.wait_for("!!document.querySelector('.account-auth-grid')", 15)
    time.sleep(.5)
    mobile_account = c.eval("""(() => ({cols:getComputedStyle(document.querySelector('.account-auth-grid')).gridTemplateColumns.split(' ').length,
      overflow:document.documentElement.scrollWidth-window.innerWidth}))()""")
    check("390px 个人页两栏回落单列且无横向溢出", mobile_account["cols"] == 1 and mobile_account["overflow"] <= 2, str(mobile_account))
    c.goto(base + "/guides")
    c.wait_for("document.querySelectorAll('.category-card').length === 8", 15)
    time.sleep(.5)
    c.eval("""(() => {const i=document.querySelector('input[type=search]'); i.value='奖学金'; i.dispatchEvent(new Event('input',{bubbles:true})); return true})()""")
    c.wait_for("document.body.innerText.includes('搜索「奖学金」')", 15)
    time.sleep(.4)
    mobile_guides = c.eval("""(() => ({overflow:document.documentElement.scrollWidth-window.innerWidth,
      btns:[...document.querySelectorAll('.search-row .btn')].map(e=>{const r=e.getBoundingClientRect();return [r.width,r.height]}),
      titleFont:getComputedStyle(document.querySelector('.item-head strong')).fontSize}))()""")
    check("390px 指南搜索含放大按钮无横向溢出（标题≥16.5px保持）",
          mobile_guides["overflow"] <= 2
          and float(mobile_guides["titleFont"].replace("px", "")) >= 16.5, str(mobile_guides))
    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 1680, "height": 1002, "deviceScaleFactor": 1, "mobile": False})

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("R32_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
