"""R25 真实浏览器操作回归：个人资料表单、管理员用户/政策核对/学生画像、规则编辑、
移动端菜单、跳转主内容链接与减少动效。

运行前需已启动一个**隔离数据库副本**的服务（勿对真实库跑），例如：
    python tools/r25_ui_check.py http://127.0.0.1:5001
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path.home() / ".workbuddy" / "skills" / "headless-browser-verify-cdp" / "scripts"))
from cdp import Cdp, launch  # noqa: E402


def api(base: str, method: str, path: str, payload: dict | None = None, token: str | None = None):
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(base + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def api_login(base: str, username: str, password: str) -> tuple[int, dict]:
    return api(base, "POST", "/api/v1/auth/login", {"username": username, "password": password})


def jsval(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def set_query(c: Cdp, selector: str, value: str) -> bool:
    return bool(c.eval(
        "(() => { const el=document.querySelector(%s); if(!el) return false;"
        " el.value=%s; el.dispatchEvent(new Event('input',{bubbles:true}));"
        " el.dispatchEvent(new Event('change',{bubbles:true})); return true; })()"
        % (jsval(selector), jsval(value))
    ))


def click_text(c: Cdp, text: str, root: str = "document") -> bool:
    return bool(c.eval(
        "(() => { const el=[...%s.querySelectorAll('button,a')].find(x=>x.textContent.trim()===%s);"
        " if(!el) return false; el.click(); return true; })()" % (root, jsval(text))
    ))


def ui_login(c: Cdp, base: str, user: str, pwd: str) -> bool:
    # sessionStorage 里还有问答/推荐页的会话态；换账号前不清掉，旧标签页的
    # 恢复请求可能在新登录后发出并得到一个与业务无关的 401 控制台日志。
    c.goto(base + "/"); c.eval("localStorage.clear(); sessionStorage.clear(); true")
    c.goto(base + "/login?open=1")
    c.wait_for("!!document.querySelector('input[autocomplete=\"username\"]')", 20)
    c.eval("""(() => {
      const set=(el,v)=>{el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      set(document.querySelector('input[autocomplete="username"]'), %s);
      set(document.querySelector('input[autocomplete="current-password"]'), %s);
      document.querySelector('form .submit').click(); return true;
    })()""" % (jsval(user), jsval(pwd)))
    return bool(c.wait_for("location.pathname === '/' && !!document.querySelector('.side')", 25))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--out", default=r"D:\私人\学习\dsh-review-tools\shots-r25")
    ap.add_argument("--port", type=int, default=9336)
    a = ap.parse_args()
    base = a.base.rstrip("/"); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    launch(port=a.port); c = Cdp(a.port)
    failures: list[str] = []

    def expect(name: str, ok: bool, detail: str = "") -> None:
        print(("OK   " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))
        if not ok:
            failures.append(name + (f" · {detail}" if detail else ""))

    c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    c.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
    expect("学生真实登录", ui_login(c, base, "student", "student123"))

    # ---------- 桌面：跳转主内容链接存在、移动菜单按钮隐藏 ----------
    skip = c.eval("(() => { const a=document.querySelector('.skip-link'); return a ? {href:a.getAttribute('href'), top:getComputedStyle(a).top} : null; })()")
    expect("有跳到主内容链接且默认移出视口", bool(skip and skip["href"] == "#main-content" and skip["top"].startswith("-")), str(skip))
    expect("桌面隐藏菜单按钮、侧栏可见", c.eval("getComputedStyle(document.querySelector('.nav-toggle')).display==='none' && getComputedStyle(document.querySelector('.side')).display!=='none'"))

    # ---------- 390px：菜单默认收起，点开后跳转并自动关闭 ----------
    c.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    c.goto(base + "/"); time.sleep(.7)
    expect("390px 导航默认收起", c.eval("getComputedStyle(document.querySelector('.side')).display==='none' && document.querySelector('.nav-toggle').getAttribute('aria-expanded')==='false'"))
    c.eval("document.querySelector('.nav-toggle').click(); true"); time.sleep(.3)
    expect("点击菜单后展开并更新 aria-expanded", c.eval("getComputedStyle(document.querySelector('.side')).display!=='none' && document.querySelector('.nav-toggle').getAttribute('aria-expanded')==='true'"))
    c.shot(str(out / "01-mobile-nav-open.png"))
    c.eval("document.querySelector('.nav-item[href=\"/ask\"]').click(); true")
    expect("移动端点导航后到达目标并自动收起", c.wait_for("location.pathname==='/ask' && getComputedStyle(document.querySelector('.side')).display==='none' && document.querySelector('.nav-toggle').getAttribute('aria-expanded')==='false'", 10))
    expect("390px /ask 无横向溢出", c.eval("document.documentElement.scrollWidth - window.innerWidth <= 2"))
    c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})

    # ---------- 学生：/account 真实表单 ----------
    c.goto(base + "/account"); c.wait_for("!!document.querySelector('#account-name')", 15); time.sleep(.5)
    set_query(c, "#account-name", "R25测试学生")
    click_text(c, "保存名称")
    expect("账号信息：保存显示名称成功提示", c.wait_for("document.body.innerText.includes('显示名称已保存')", 10))
    st, me = api_login(base, "student", "student123")
    token = me.get("data", {}).get("token", "") if st == 200 else ""
    st2, me2 = api(base, "GET", "/api/v1/auth/me", token=token)
    expect("显示名称真实写入后端", st2 == 200 and me2.get("data", {}).get("display_name") == "R25测试学生", str(me2.get("data", {}).get("display_name")))

    # 画像：通过真实控件填 3 个字段即可（其他空=缺少信息）
    c.eval("""(() => {
      const set=(el,v)=>{el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      const labels=[...document.querySelectorAll('.profile-fields label')];
      const pick=(txt)=>labels.find(x=>x.textContent.includes(txt));
      set(pick('年级').querySelector('input'), '2');
      set(pick('平均学分绩点').querySelector('input'), '3.25');
      set(pick('专业排名百分比').querySelector('input'), '20');
      set(pick('学生类型').querySelector('select'), '全日制在校本科生');
      return true;
    })()""")
    click_text(c, "保存我的画像")
    expect("个人资料：保存画像成功提示", c.wait_for("document.body.innerText.includes('保存成功')", 15))
    stp, sp = api(base, "GET", "/api/v1/student-profile", token=token)
    prof = sp.get("data", {}).get("profile", {})
    expect("画像真实写入：gpa=3.25/grade=2/rank=20", stp == 200 and prof.get("gpa") == 3.25 and prof.get("grade") == 2 and prof.get("rank_percent") == 20, str(prof))

    c.goto(base + "/match"); time.sleep(1.0)
    vals = c.eval("""(() => { const v={}; const labels=[...document.querySelectorAll('.profile-form label')];
      (labels.length?labels:[...document.querySelectorAll('label')]).forEach(l=>{const i=l.querySelector('input,select'); if(i) v[l.textContent.trim().slice(0,20)]=i.value;}); return v; })()""")
    # 页面标签可能带范围，改用 placeholder 找 gpa 输入
    gpa_value = c.eval("[...document.querySelectorAll('input')].find(i=>(i.placeholder||'').includes('3.2'))?.value || ''")
    expect("进入匹配页能用已保存画像（gpa 3.25）", str(gpa_value) == "3.25", str(vals)[:200])
    c.eval("(() => { const i=[...document.querySelectorAll('input')].find(i=>(i.placeholder||'').includes('3.2')); if(i){i.value='1.0'; i.dispatchEvent(new Event('input',{bubbles:true}));} const b=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='载入已保存画像'); if(b)b.click(); return true; })()")
    expect("匹配页点『载入已保存画像』恢复 3.25", c.wait_for("[...document.querySelectorAll('input')].find(i=>(i.placeholder||'').includes('3.2'))?.value==='3.25'", 5))
    c.shot(str(out / "02-account-saved-profile-match.png"))

    # ---------- 改密码：两次不一致的客户端错误 + 成功修改 + 旧密码失效/新密码可登 + 恢复 ----------
    c.goto(base + "/account"); c.wait_for("!!document.querySelector('#pwd-old')", 15); time.sleep(.4)
    set_query(c, "#pwd-old", "student123"); set_query(c, "#pwd-new", "studentR25x"); set_query(c, "#pwd-confirm", "studentR25y")
    click_text(c, "更新密码")
    expect("改密码：两次不一致提示", c.wait_for("document.body.innerText.includes('两次输入的新密码不一致')", 5))
    set_query(c, "#pwd-confirm", "studentR25x"); click_text(c, "更新密码")
    expect("改密码：成功提示", c.wait_for("document.body.innerText.includes('密码已更新')", 15))
    old_st, _ = api_login(base, "student", "student123")
    new_st, new_me = api_login(base, "student", "studentR25x")
    expect("改密后旧密码被拒、新密码可登录", old_st == 401 and new_st == 200, f"old={old_st}, new={new_st}")
    new_token = new_me.get("data", {}).get("token", "") if new_st == 200 else ""
    if new_token:
        st_restore, body_restore = api(base, "POST", "/api/v1/auth/change-password", {"current_password": "studentR25x", "new_password": "student123"}, token=new_token)
        expect("恢复学生演示口令", st_restore == 200 and body_restore.get("code") == 0)

    # ---------- 管理员真实登录 + 管理表单 ----------
    expect("管理员真实登录", ui_login(c, base, "admin", "admin123"))
    c.goto(base + "/admin/manage"); c.wait_for("document.body.innerText.includes('用户与内容管理')", 15); time.sleep(.8)

    c.eval("""(() => {
      const set=(el,v)=>{el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      const sec=[...document.querySelectorAll('section.card')].find(s=>s.querySelector('h3')?.textContent.includes('新建用户'));
      const ins=sec.querySelectorAll('input');
      set(ins[0],'r25ui'); set(ins[1],'R25界面测试'); set(ins[2],'r25pass88');
      return true;
    })()""")
    expect("管理员：填完合法字段后创建按钮启用", c.wait_for("(() => { const sec=[...document.querySelectorAll('section.card')].find(s=>s.querySelector('h3')?.textContent.includes('新建用户')); const b=sec && [...sec.querySelectorAll('button')].find(b=>b.textContent.trim()==='创建用户'); return !!b && !b.disabled; })()", 5))
    click_text(c, "创建用户")
    expect("管理员：创建用户成功提示", c.wait_for("document.body.innerText.includes('用户已创建')", 15))
    admin_st, admin_login = api_login(base, "admin", "admin123")
    admin_token = admin_login.get("data", {}).get("token", "") if admin_st == 200 else ""
    st_u, us = api(base, "GET", "/api/v1/admin/users?page=1&page_size=100&q=r25ui", token=admin_token)
    created = next((u for u in us.get("data", {}).get("items", []) if u["username"] == "r25ui"), None)
    expect("新建用户真实入库且不返回密码", bool(created and created["display_name"] == "R25界面测试" and "password" not in created and "password_hash" not in created), str(created))

    # 编辑：改显示名 + 重置密码
    c.eval("""(() => { const tr=[...document.querySelectorAll('tbody tr')].find(t=>t.textContent.includes('R25界面测试'));
      if(tr) [...tr.querySelectorAll('button')].find(b=>b.textContent.trim()==='编辑').click(); return true; })()""")
    expect("管理员：进入编辑用户表单", c.wait_for("[...document.querySelectorAll('h3')].some(h=>h.textContent.includes('编辑用户：r25ui'))", 8))
    c.eval("""(() => {
      const set=(el,v)=>{el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      const card=[...document.querySelectorAll('section.edit-card')].find(s=>s.textContent.includes('编辑用户：r25ui'));
      const ins=card.querySelectorAll('input'); set(ins[0],'R25界面已改'); set(ins[1],'r25pass99');
      [...card.querySelectorAll('button')].find(b=>b.textContent.trim()==='保存用户').click(); return true;
    })()""")
    expect("管理员：编辑用户成功提示", c.wait_for("document.body.innerText.includes('用户资料已更新')", 15))
    st_new, login_new = api_login(base, "r25ui", "r25pass99")
    expect("被编辑用户可用重置后的密码登录", st_new == 200 and login_new.get("data", {}).get("user", {}).get("display_name") == "R25界面已改", str(login_new.get("data", {}).get("user", {}))[:100])

    # 政策内容核对：真实填说明并保存
    click_text(c, "政策内容核对"); time.sleep(.5)
    c.eval("""(() => { const row=[...document.querySelectorAll('.review-row')].find(r=>[...r.querySelectorAll('button')].some(b=>b.textContent.trim()==='核对')); if(!row) return false; row.querySelector('button').click(); return true; })()""")
    expect("管理员：打开政策内容核对表单", c.wait_for("!!document.querySelector('section.edit-card textarea')", 8))
    c.eval("""(() => { const set=(el,v)=>{el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      const card=document.querySelector('section.edit-card'); set(card.querySelector('select'),'reviewed');
      set(card.querySelector('textarea'),'R25界面实测：已人工对照演示语料原文，非官方效力认定'); return true; })()""")
    click_text(c, "保存核对状态")
    expect("管理员：政策内容核对状态保存成功", c.wait_for("document.body.innerText.includes('政策内容核对状态已保存')", 15))
    st_r, rev = api(base, "GET", "/api/v1/admin/policies/review", token=admin_token)
    reviewed = [r for r in rev.get("data", {}).get("items", []) if r["content_review_status"] == "reviewed" and "R25界面实测" in (r.get("content_review_note") or "")]
    expect("政策内容核对真实写入 reviewed+note", len(reviewed) == 1, str(len(reviewed)))

    # 学生画像管理：给 student 改为 3.55，并核对学生本人读取
    click_text(c, "学生画像管理"); time.sleep(.5)
    c.eval("""(() => {
      const set=(el,v)=>{el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      const card=[...document.querySelectorAll('section.card')].find(s=>(s.querySelector('h3')?.textContent||'').includes('（student）'));
      if(!card) return false; const det=card.querySelector('details'); if(det && !det.open) det.querySelector('summary').click();
      const lab=[...card.querySelectorAll('.profile-fields label')].find(l=>l.textContent.includes('平均学分绩点'));
      set(lab.querySelector('input'),'3.55');
      [...card.querySelectorAll('button')].find(b=>b.textContent.trim()==='保存画像').click(); return true; })()""")
    expect("管理员：保存学生画像成功提示", c.wait_for("document.body.innerText.includes('画像已保存（由管理员更新）')", 15))
    stp2, sp2 = api(base, "GET", "/api/v1/student-profile", token=new_token if new_token else token)
    # new_token 对应改密前签发的 token 仍有效；若恢复密码不影响 token。fallback 重新登录。
    if stp2 != 200:
        _, fresh = api_login(base, "student", "student123"); stp2, sp2 = api(base, "GET", "/api/v1/student-profile", token=fresh.get("data", {}).get("token", ""))
    expect("管理员改画像后学生本人读到 gpa=3.55", stp2 == 200 and sp2.get("data", {}).get("profile", {}).get("gpa") == 3.55, str(sp2.get("data", {}).get("profile", {})))

    # ---------- 规则：编辑已通过规则 -> 自动退回待复核 -> 重新通过 ----------
    c.goto(base + "/rules"); time.sleep(1.0)
    picked = c.eval("""(() => {
      const sel=[...document.querySelectorAll('select.select')].find(s=>[...s.options].some(o=>o.textContent.includes('本科生奖学金评审办法（2026年版）')));
      if(!sel) return 'no-select'; const opt=[...sel.options].find(o=>o.textContent.includes('本科生奖学金评审办法（2026年版）')); sel.value=opt.value;
      sel.dispatchEvent(new Event('change',{bubbles:true})); return opt.textContent; })()""")
    expect("规则页选到2026版奖学金", bool(picked and picked != "no-select"), str(picked))
    expect("规则列表加载 R-4", c.wait_for("!![...document.querySelectorAll('.rule-list li')].find(li=>li.querySelector('.mono')?.textContent.trim()==='R-4')", 15))
    c.eval("""(() => { const li=[...document.querySelectorAll('.rule-list li')].find(li=>li.querySelector('.rule-head .mono')?.textContent.trim()==='R-4');
      const b=[...li.querySelectorAll('button')].find(b=>b.textContent.trim()==='编辑规则'); if(!b) return false; b.click(); return true; })()""")
    expect("规则编辑器展开", c.wait_for("!!document.querySelector('.rule-editor')", 8))
    c.eval("""(() => {
      const set=(el,v)=>{el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));};
      const ed=document.querySelector('.rule-editor');
      const lab=[...ed.querySelectorAll('label')].find(l=>l.textContent.includes('预期值'));
      set(lab.querySelector('input'),'3.1');
      [...ed.querySelectorAll('button')].find(b=>b.textContent.trim()==='保存修改').click(); return true; })()""")
    expect("已通过规则编辑后自动退回待复核", c.wait_for("document.body.innerText.includes('原「已通过」已撤销并回到「待复核」')", 15))
    expect("R-4 状态标签确为待复核且配置已更新", c.wait_for("(() => { const li=[...document.querySelectorAll('.rule-list li')].find(li=>li.querySelector('.rule-head .mono')?.textContent.trim()==='R-4'); return !!li && li.innerText.includes('待复核') && li.innerText.includes('3.1'); })()", 10))
    c.shot(str(out / "03-rule-editor-needs-review.png"))
    st_rules, docs = api(base, "GET", "/api/v1/documents?page=1&page_size=100", token=admin_token)
    doc2026 = next((d for d in docs.get("data", {}).get("items", []) if "2026年版" in d.get("title", "") and "奖学金" in d.get("title", "")), None)
    expect("后端找到2026奖学金文档", bool(doc2026), str(docs.get("data", {}).get("total")))
    rule4_after_edit = None
    if doc2026:
        st_rl, rl = api(base, "GET", f"/api/v1/documents/{doc2026['id']}/rules?page=1&page_size=100", token=admin_token)
        rule4_after_edit = next((r for r in rl.get("data", {}).get("items", []) if r["rule_code"] == "R-4"), None)
        expect("API核实 R-4 expected=3.1 且 needs_review", bool(rule4_after_edit and rule4_after_edit["expected_value"] == "3.1" and rule4_after_edit["review_status"] == "needs_review"), str(rule4_after_edit and (rule4_after_edit["expected_value"], rule4_after_edit["review_status"])))
    # 重新通过
    c.eval("""(() => { const li=[...document.querySelectorAll('.rule-list li')].find(li=>li.querySelector('.rule-head .mono')?.textContent.trim()==='R-4');
      const b=[...li.querySelectorAll('button')].find(b=>b.textContent.trim()==='通过'); if(!b) return false; b.click(); return true; })()""")
    expect("编辑后的 R-4 重新点通过可回到已通过", c.wait_for("(() => { const li=[...document.querySelectorAll('.rule-list li')].find(li=>li.querySelector('.rule-head .mono')?.textContent.trim()==='R-4'); return !!li && li.innerText.includes('已通过'); })()", 15))

    # ---------- 减少动效：自动滚动列表不启动 RAF；列表仍可人工滚动 ----------
    c.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    c.goto(base + "/"); time.sleep(.8)
    motion = c.eval("(() => { const a=document.querySelector('.scroll-box'); return a ? {held:a.classList.contains('held'), live:a.classList.contains('live')} : null; })()")
    # 只有列表元素确实需要的页面/无列表时可为 null；有列表则必须 held（暂停）
    expect("reduced-motion 下自动滚动列表被暂停", (motion is None) or (motion.get("held") is True), str(motion))
    if motion is not None:
        first = c.eval("document.querySelector('.scroll-box').scrollTop")
        time.sleep(1.0)
        second = c.eval("document.querySelector('.scroll-box').scrollTop")
        expect("reduced-motion 下 1 秒内不发生自动位移", first == second, f"{first} -> {second}")
    c.send("Emulation.setEmulatedMedia", {"features": []})

    errs = c.errors() if hasattr(c, "errors") else []
    expect("全程无 JS 异常", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", out.resolve())
    if failures:
        print("\nFAILURES:"); [print(" -", x) for x in failures]
        return 1
    print("R25_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
