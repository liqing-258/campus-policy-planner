"""R24 全 18 文档与版本/冲突场景的真实模型评测（不改旧 eval）。

以当前工作库的临时 SQLite backup 启动 Flask test client，避免改写演示库。
判分规则更严格：所有 must_contain_all 关键词都需出现；引用必须属于引用的文档；
版本提问的引用状态必须为 unknown。--out 保存完整原始结果（含回答与引用）。
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402


def _flat(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def judge(case: dict, http: int, body: dict) -> tuple[bool, list[str]]:
    notes: list[str] = []
    code = body.get("code")
    data = body.get("data") or {}
    if case["expect"] == "refuse":
        ok = code == 4001
        return ok, ([] if ok else [f"应拒答4001，实际code={code}"])
    if code != 0:
        return False, [f"应code=0，实际code={code}: {str(body.get('message'))[:100]}"]
    answer = _flat(data.get("answer") or "")
    cites = data.get("citations") or []
    if not cites:
        notes.append("无引用")
    for term in case.get("must_contain_all", []):
        if _flat(term) not in answer:
            notes.append(f"缺少关键词:{term}")
    titles = [str(c.get("document_title") or "") for c in cites]
    if case.get("must_cite") and not any(case["must_cite"] in t for t in titles):
        notes.append(f"未引用目标文件:{case['must_cite']}")
    for key in case.get("must_cite_both", []):
        if not any(key in t for t in titles):
            notes.append(f"未同时引用:{key}")
    if case.get("must_not_cite") and any(case["must_not_cite"] in t for t in titles):
        notes.append(f"不应引用:{case['must_not_cite']}")
    if case.get("must_status") and any(c.get("effective_status") != case["must_status"] for c in cites):
        notes.append(f"引用状态不是{case['must_status']}: {[c.get('effective_status') for c in cites]}")
    return not notes, notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="eval/r24_report.json")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", default="", help="逗号分隔的用例 id；用于只重跑失败项")
    args = ap.parse_args()
    cases = [json.loads(line) for line in (ROOT / "eval" / "r24_qa_set.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.limit:
        cases = cases[:args.limit]
    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        cases = [c for c in cases if c["id"] in wanted]

    work = Path(tempfile.mkdtemp(prefix="zhixiao-r24-eval-"))
    src = sqlite3.connect(str(ROOT / "data" / "app.db"))
    dst = sqlite3.connect(str(work / "app.db"))
    src.backup(dst); dst.close(); src.close()
    app = create_app({
        "database_url": f"sqlite:///{(work / 'app.db').as_posix()}",
        "upload_dir": str(work / "uploads"), "data_dir": str(work),
        "login_rate_limit_per_minute": 0,
    })
    client = app.test_client()
    login = client.post("/api/v1/auth/login", json={"username": "student", "password": "student123"})
    if login.status_code != 200:
        raise SystemExit(f"login failed {login.get_data(as_text=True)[:200]}")
    token = login.get_json()["data"]["token"]
    h = {"Authorization": "Bearer " + token}
    rows = []
    for c in cases:
        started = time.time()
        r = client.post("/api/v1/qa/ask", headers=h, json={"question": c["question"]})
        body = r.get_json() or {}
        elapsed = int((time.time() - started) * 1000)
        ok, notes = judge(c, r.status_code, body)
        data = body.get("data") or {}
        row = {**c, "ok": ok, "notes": notes, "http": r.status_code, "code": body.get("code"),
               "ms": elapsed, "answer": data.get("answer"), "message": body.get("message"),
               "citations": data.get("citations") or [],
               "has_version_conflict": bool(data.get("conflicts")),
               "message_id": data.get("message_id")}
        rows.append(row)
        print(("PASS " if ok else "FAIL ") + f"{c['id']:4} {elapsed:6}ms " + ("; ".join(notes) or ""), flush=True)
    passed = sum(1 for x in rows if x["ok"])
    report = {"model": app.extensions["settings"].llm_model, "total": len(rows), "passed": passed,
              "failed": len(rows) - passed, "rows": rows, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    dest = ROOT / args.out
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"RESULT {passed}/{len(rows)} -> {dest}")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
