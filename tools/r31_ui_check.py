"""R31 真实浏览器回归：个人资料页的学生资料（学籍基本资料）独立填写/保存/回显。

需先在隔离 data/app.db 副本（含 bootstrap 的演示学生资料、student_profiles 为空）上
启动 5001 服务：
    python tools/r31_ui_check.py http://127.0.0.1:5001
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
from r25_ui_check import api, api_login, set_query, ui_login  # noqa: E402

OUT = ROOT / ".build" / "r31-qa" / "shots"
RECORD_FIELDS = (
    "full_name", "student_no", "gender", "grade", "enrollment_year", "college",
    "major", "class_name", "hometown", "political_status", "birth_date",
)
LABELS = ("姓名", "学号", "性别", "年级", "入学年份", "学院", "专业", "班级", "籍贯", "身份（政治面貌）", "出生日期")
NEW_RECORD = {
    "full_name": "林晓雨",
    "student_no": "20230318",
    "gender": "女",
    "grade": "2023级",
    "enrollment_year": "2023",
    "college": "信息工程学院",
    "major": "软件工程",
    "class_name": "2023级软件工程2班",
    "hometown": "浙江省杭州市",
    "political_status": "中共党员",
    "birth_date": "2005-09-18",
}
SELECTORS = {
    "full_name": "#record-full-name",
    "student_no": "#record-student-no",
    "gender": "#record-gender",
    "grade": "#record-grade",
    "enrollment_year": "#record-enrollment-year",
    "college": "#record-college",
    "major": "#record-major",
    "class_name": "#record-class-name",
    "hometown": "#record-hometown",
    "political_status": "#record-political-status",
    "birth_date": "#record-birth-date",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:5001")
    ap.add_argument("--port", type=int, default=9450)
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

    st, login = api_login(base, "student", "student123")
    token = (login.get("data") or {}).get("token", "") if st == 200 else ""
    st, me_before = api(base, "GET", "/api/v1/auth/me", token=token)
    me = (me_before.get("data") or {}) if st == 200 else {}
    st, seed = api(base, "GET", "/api/v1/student-record", token=token)
    seed_record = ((seed.get("data") or {}).get("record") or {}) if st == 200 else {}
    st, prof_before = api(base, "GET", "/api/v1/student-profile", token=token)
    check("前置：学生资料已由 bootstrap 写入 11 项演示资料，资格匹配画像仍为空",
          set(RECORD_FIELDS) == set(seed_record) and seed_record.get("full_name") == "演示学生"
          and (prof_before.get("data") or {}).get("profile") == {},
          str({"seed": seed_record, "profile": (prof_before.get("data") or {}).get("profile")}))

    check("学生 UI 登录", ui_login(c, base, "student", "student123"))
    c.clear_events()
    c.goto(base + "/account")
    c.wait_for("!!document.querySelector('.student-record-card .record-grid')", 15)
    time.sleep(.8)

    data = c.eval("""(() => {
      const record=document.querySelector('.student-record-card');
      const portrait=document.querySelector('.student-portrait-card');
      const labels=[...record.querySelectorAll('.record-field > span')].map(x=>x.innerText.trim());
      const recordFields=[...record.querySelectorAll('.record-field')];
      const values=Object.fromEntries(recordFields.map(l=>{
        const e=l.querySelector('input,select'); return [e.id, e.value];
      }));
      return {
        labels, values, recordFields:recordFields.length,
        recordTitle:record.querySelector('h3')?.innerText||'',
        portraitTitle:portrait?.querySelector('h3')?.innerText||'',
        portraitFields:portrait?.querySelectorAll('.profile-fields .pf-field').length||0,
        recordHasGpa:record.innerText.includes('平均学分绩点') || !!record.querySelector('[id*="gpa"],[placeholder*="3.2"]'),
        portraitGpa:portrait?.querySelector('input[placeholder*="3.2"]')?.value||'',
        portraitMajor:portrait?.querySelector('.pf-field:nth-child(7) input')?.value ?? null,
        notice:record.querySelector('p.muted')?.innerText||'',
        overflow:document.documentElement.scrollWidth-window.innerWidth,
      };
    })()""")
    check("个人资料页新增独立“学生资料”卡，含全部指定字段及身份选项",
          data["recordTitle"].startswith("学生资料") and "学籍基本资料" in data["recordTitle"]
          and all(x in data["labels"] for x in LABELS) and data["recordFields"] == 11
          and data["labels"].index("身份（政治面貌）") >= 0,
          str(data["labels"]))
    id_to_field = {
        "record-full-name": "full_name", "record-student-no": "student_no",
        "record-gender": "gender", "record-grade": "grade",
        "record-enrollment-year": "enrollment_year", "record-college": "college",
        "record-major": "major", "record-class-name": "class_name",
        "record-hometown": "hometown", "record-political-status": "political_status",
        "record-birth-date": "birth_date",
    }
    shown = {k: data["values"].get(sel) for sel, k in id_to_field.items()}
    check("学生资料回显 bootstrap 的演示数据（姓名/学号/年级/入学年份/专业/班级/籍贯/身份/出生日期）",
          shown["full_name"] == "演示学生" and shown["student_no"] == "20240001"
          and shown["enrollment_year"] == "2024" and shown["birth_date"] == "2006-05-20"
          and shown["political_status"] == "共青团员" and shown["class_name"] == "2024级计算机科学与技术1班",
          str(shown))
    options = c.eval("[...document.querySelectorAll('#record-political-status option')].map(x=>x.value).filter(Boolean)")
    check("身份下拉恰为群众、共青团员、中共党员三项（另有未填写空项）",
          options == ["群众", "共青团员", "中共党员"], str(options))
    check("学生资料与下方我的学生画像分区明确、数据不混用",
          "我的学生画像" in data["portraitTitle"] and "资格匹配用" in data["portraitTitle"]
          and data["portraitFields"] == 9 and not data["recordHasGpa"]
          and data["portraitGpa"] == "" and data["portraitMajor"] == ""
          and "独立保存" in data["notice"], str({k: data[k] for k in ("portraitTitle", "portraitFields", "portraitGpa", "portraitMajor")}))
    check("1440×900 个人资料页无横向溢出", data["overflow"] <= 2, str(data["overflow"]))
    c.shot(str(OUT / "01-account-student-record.png"), full=False)
    c.eval("document.querySelector('.student-record-card')?.scrollIntoView({block:'start'}); true")
    time.sleep(.3)
    c.shot(str(OUT / "02-account-student-record-fields.png"), full=False)

    # ---------------------------------------------------------------- 在线编辑并保存
    for field in RECORD_FIELDS:
        set_query(c, SELECTORS[field], NEW_RECORD[field])
    time.sleep(.2)
    c.eval("[...document.querySelectorAll('.student-record-card button')].find(b=>b.innerText.trim()==='保存学生资料').click(); true")
    saved_ok = c.wait_for("document.querySelector('.student-record-card')?.innerText.includes('学生资料已保存')", 15)
    check("修改全部 11 项后点击“保存学生资料”出现成功提示", bool(saved_ok))
    st, rec_after = api(base, "GET", "/api/v1/student-record", token=token)
    rec = (rec_after.get("data") or {}).get("record") or {}
    expect = dict(NEW_RECORD)
    expect["enrollment_year"] = 2023
    check("保存真实写入后端（全部 11 项、年份为数值、出生日期ISO）",
          st == 200 and rec == expect, str(rec))
    st, prof_after = api(base, "GET", "/api/v1/student-profile", token=token)
    check("保存学生资料没有写入或改动学生画像（profile 仍为{}）",
          (prof_after.get("data") or {}).get("profile") == {}, str(prof_after.get("data")))
    st, me_after = api(base, "GET", "/api/v1/auth/me", token=token)
    check("学生资料与账号显示名称独立：auth.display_name 仍为演示学生",
          ((me_after.get("data") or {}).get("display_name") == me.get("display_name") == "演示学生"),
          str((me_after.get("data") or {}).get("display_name")))
    c.shot(str(OUT / "03-account-student-record-saved.png"), full=False)

    # 刷新整页：应回显新保存值
    c.goto(base + "/account")
    c.wait_for("!!document.querySelector('.student-record-card .record-grid')", 15)
    time.sleep(.8)
    shown2 = c.eval("""(() => Object.fromEntries([...document.querySelectorAll('.student-record-card .record-field')].map(l=>{
      const e=l.querySelector('input,select'); return [e.id, e.value];
    })))()""")
    shown2_fields = {k: shown2.get(sel) for sel, k in id_to_field.items()}
    check("刷新页面后学生资料 11 项全部回显新保存的值",
          shown2_fields == NEW_RECORD, str(shown2_fields))
    check("刷新后“上次保存”时间及成功提示所在卡片仍保留学生资料结构",
          "上次保存" in (c.eval("document.querySelector('.student-record-card')?.innerText") or ""),
          "saved time visible")
    c.shot(str(OUT / "04-account-student-record-reloaded.png"), full=False)

    # 反向：保存画像不改变学生资料
    st, prof_save = api(base, "PUT", "/api/v1/student-profile", payload={"gpa": 3.55, "grade": 3, "major": "数字媒体技术"}, token=token)
    st2, rec_same = api(base, "GET", "/api/v1/student-record", token=token)
    rec_same_data = (rec_same.get("data") or {}).get("record") or {}
    check("反向也不混用：保存学画像的 GPA/专业后，学生资料仍保持新保存值",
          str(prof_save.get("code")) == "0" and rec_same_data == expect, str(rec_same_data))

    # ---------------------------------------------------------------- 移动端与管理员隔离
    c.goto(base + "/account")
    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
    c.wait_for("!!document.querySelector('.student-record-card')", 15)
    time.sleep(.5)
    overflow = c.eval("document.documentElement.scrollWidth-window.innerWidth")
    cols = c.eval("getComputedStyle(document.querySelector('.student-record-card .record-grid')).gridTemplateColumns.split(' ').length")
    check("390px 移动端学生资料单列展示且无横向溢出", overflow <= 2 and cols == 1, str({"overflow": overflow, "cols": cols}))
    c.send("Emulation.setDeviceMetricsOverride",
           {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})

    check("管理员 UI 登录", ui_login(c, base, "admin", "admin123"))
    c.clear_events()
    c.goto(base + "/account")
    c.wait_for("document.body.innerText.includes('账号信息')", 15)
    time.sleep(.4)
    admin_account = c.eval("""(() => ({
      record:!!document.querySelector('.student-record-card'),
      portrait:!!document.querySelector('.student-portrait-card'),
      text:document.body.innerText.includes('学生资料'),
      loginOk:location.pathname==='/account',
    }))()""")
    check("管理员账号页不显示学生资料/学生画像（只有账号信息与密码）",
          not admin_account["record"] and not admin_account["portrait"] and admin_account["loginOk"],
          str(admin_account))
    st, admin_get = api(base, "GET", "/api/v1/student-record", token=((api_login(base, "admin", "admin123")[1].get("data") or {}).get("token") or ""))
    check("管理员直接请求学生资料接口被拒绝（403 学生专属）", st == 403, f"HTTP {st}")

    errs = c.errors() if hasattr(c, "errors") else []
    check("全程无 JS 异常（含请求错误）", not errs, str(errs[:3]))
    c.close()
    print("SHOTS", OUT.resolve())
    if failures:
        print("\nFAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("R31_UI_ALL_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
