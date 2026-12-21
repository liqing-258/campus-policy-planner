"""R29：管理员选定“同主题最终版本”后，检索、匹配与指南只走选定版本。"""

from __future__ import annotations

from app import versions
from app.contract import new_ulid
from app.models import AuditLog, Document, DocumentChunk, PolicyRule, User, db


def _doc(app, title: str, content: str, *, final: bool = False) -> dict:
    with app.app_context():
        uploader = db.session.execute(
            db.select(User.id).where(User.username == "admin")
        ).scalar_one()
        doc = Document(
            id=new_ulid(), title=title, file_name=f"{title}.txt",
            stored_name=f"{new_ulid()}.txt", file_type="txt", file_size=100,
            parse_status="indexed", chunk_count=1, uploader_id=uploader,
            is_final_version=final,
        )
        db.session.add(doc)
        db.session.flush()
        chunk = DocumentChunk(
            id=new_ulid(), document_id=doc.id, chunk_index=0, content=content,
            char_start=0, char_end=len(content), page_number=1,
            section_title="第二章 申请条件", token_count=20,
        )
        db.session.add(chunk)
        rule = PolicyRule(
            id=new_ulid(), document_id=doc.id, chunk_id=chunk.id,
            rule_code="R-1", rule_type="eligibility",
            description="学年平均学分绩点不低于 3.0",
            field_key="gpa", operator="gte", expected_value="3.0",
            original_quote="学年平均学分绩点不低于 3.0", quote_verified=1,
            extraction_status="verified", review_status="approved",
            target_group="测试申请人",
        )
        db.session.add(rule)
        db.session.commit()
        return {"id": doc.id, "chunk_id": chunk.id, "rule_id": rule.id}


def _rebuild(app):
    with app.app_context():
        from app.indexing import rebuild_index
        rebuild_index()


def test_admin_final_version_marks_only_chosen_in_family(app, client, admin_headers,
                                                          student_headers):
    old = _doc(app, "（R29）示范管理办法（2025年版）", "奖学金申请条件：学年平均学分绩点不低于 3.0。")
    new = _doc(app, "（R29）示范管理办法（2026年版）", "奖学金申请条件：学年平均学分绩点不低于 3.0。")
    unrelated = _doc(app, "（R29）另一个 unrelated 办法（2026年版）", "其他内容")

    denied = client.post(f"/api/v1/documents/{old['id']}/final-version",
                         headers=student_headers)
    assert denied.status_code == 403

    resp = client.post(f"/api/v1/documents/{old['id']}/final-version",
                       headers=admin_headers)
    body = resp.get_json()
    assert resp.status_code == 200 and body["code"] == 0
    assert body["data"]["final_document_id"] == old["id"]
    with app.app_context():
        rows = {d.id: d for d in db.session.execute(db.select(Document)).scalars()}
        assert rows[old["id"]].is_final_version is True
        assert rows[new["id"]].is_final_version is False
        assert rows[unrelated["id"]].is_final_version is False
        # 这是“使用哪一版”的选择，不篡改“效力依据是否载明”的事实字段
        assert rows[old["id"]].effective_status == "unknown"
        audit = db.session.execute(
            db.select(AuditLog).where(AuditLog.action == "document.final-version")
        ).scalars().all()
        assert len(audit) == 1 and audit[0].resource_id == old["id"]

    # 再点一次同一个文件是幂等的，不会把标记挪走或复制
    again = client.post(f"/api/v1/documents/{old['id']}/final-version",
                        headers=admin_headers)
    assert again.status_code == 200
    with app.app_context():
        finals = db.session.execute(
            db.select(Document).where(Document.is_final_version.is_(True))
        ).scalars().all()
        assert {d.id for d in finals} == {old["id"]}

    # 没有同主题版本的孤本不允许被标为“最终版本”
    lonely = _doc(app, "（R29）孤本办法（2026年版）", "其他内容")
    rejected = client.post(f"/api/v1/documents/{lonely['id']}/final-version",
                           headers=admin_headers)
    assert rejected.get_json()["code"] == 1001


def test_final_version_filters_match_ready_and_blocks_old_match(
        app, client, admin_headers, student_headers):
    old = _doc(app, "（R29）匹配选用办法（2025年版）", "奖学金申请条件：学年平均学分绩点不低于 3.0。")
    new = _doc(app, "（R29）匹配选用办法（2026年版）", "奖学金申请条件：学年平均学分绩点不低于 3.0。")

    both = client.get("/api/v1/documents?match_ready=1&page_size=100",
                      headers=student_headers).get_json()["data"]
    assert both["total"] == 2

    client.post(f"/api/v1/documents/{new['id']}/final-version", headers=admin_headers)
    only_final = client.get("/api/v1/documents?match_ready=1&page_size=100",
                            headers=student_headers).get_json()["data"]
    assert only_final["total"] == 1
    assert only_final["items"][0]["id"] == new["id"]
    # 知识库仍保留旧版本供查阅
    all_docs = client.get("/api/v1/documents?page_size=100",
                          headers=student_headers).get_json()["data"]
    assert {old["id"], new["id"]} <= {x["id"] for x in all_docs["items"]}

    blocked = client.post("/api/v1/matches", headers=student_headers,
                          json={"document_id": old["id"], "profile": {"gpa": 3.6}})
    assert blocked.get_json()["code"] == 1001
    assert "最终版本" in blocked.get_json()["message"]
    allowed = client.post("/api/v1/matches", headers=student_headers,
                          json={"document_id": new["id"], "profile": {"gpa": 3.6}})
    assert allowed.get_json()["code"] == 0


def test_final_version_restricts_retrieval_including_named_old_version(app):
    old = _doc(app, "（R29）检索选用办法（2025年版）",
               "奖学金申请条件：学年平均学分绩点不低于 3.0，专业排名位于前 30%。")
    new = _doc(app, "（R29）检索选用办法（2026年版）",
               "奖学金申请条件：学年平均学分绩点不低于 3.5，专业排名位于前 20%。")
    _rebuild(app)
    with app.app_context():
        # 选择 2026 为最终版（直接写库，跳过 HTTP；接口行为由上一测试覆盖）
        chosen = db.session.get(Document, new["id"])
        chosen.is_final_version = True
        db.session.commit()
        assert versions.nonfinal_document_ids() == {old["id"]}

        from app.retrieval import retrieve
        outcome = retrieve("奖学金申请条件 学年平均学分绩点 专业排名", min_coverage=0.0)
        assert outcome.candidates
        assert {c.document_id for c in outcome.candidates} == {new["id"]}
        assert outcome.conflicts == []

        anchored = retrieve("《（R29）检索选用办法（2025年版）》里奖学金申请条件是什么？",
                            min_coverage=0.0)
        assert all(c.document_id != old["id"] for c in anchored.candidates)
        assert all(c.document_title == "（R29）检索选用办法（2026年版）"
                   for c in anchored.candidates) or not anchored.candidates

    # 指南的版本选择函数也优先选最终版本
    with app.app_context():
        from app.guides import _pick_document
        docs = db.session.execute(db.select(Document)).scalars().all()
        assert _pick_document(docs, "（R29）检索选用办法").id == new["id"]
