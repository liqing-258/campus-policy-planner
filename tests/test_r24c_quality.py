"""R24-C 问答可信度修复的回归测试。"""
from __future__ import annotations

import json

from app import versions
from app.auth import hash_password
from app.contract import new_ulid
from app.errors import LlmUpstreamError
from app.models import (
    Conversation, Document, DocumentChunk, Message, User, db,
)


def _doc(app, title: str, status: str, contents: list[str]) -> str:
    with app.app_context():
        uploader = db.session.execute(db.select(User.id).where(User.username == "admin")).scalar_one()
        doc = Document(
            id=new_ulid(), title=title, file_name=title + ".pdf",
            stored_name=f"{new_ulid()}.pdf", file_type="pdf", file_size=100,
            parse_status="indexed", chunk_count=len(contents), uploader_id=uploader,
            effective_status=status,
        )
        db.session.add(doc)
        for i, content in enumerate(contents):
            db.session.add(DocumentChunk(
                id=new_ulid(), document_id=doc.id, chunk_index=i, content=content,
                char_start=0, char_end=len(content), page_number=i + 1,
                section_title="申请条件", token_count=10,
            ))
        db.session.commit()
        from app.indexing import rebuild_index
        rebuild_index()
        return doc.id


def test_anchor_keeps_superseded_status(app):
    old = _doc(app, "2025年本科生奖学金评审办法", "superseded",
               ["第一条 申请奖学金须提交申请表、成绩单，学年平均学分绩点不低于2.8。"])
    from app.retrieval import retrieve
    with app.app_context():
        outcome = retrieve("《2025年本科生奖学金评审办法》里成绩要求是什么？")
    assert outcome.candidates and {c.document_id for c in outcome.candidates} == {old}
    assert outcome.candidates[0].effective_status == "superseded"


def test_superseded_is_demoted_before_top_k(app):
    old = _doc(app, "2025年本科生奖学金评审办法", "superseded",
               ["奖学金申请条件：学年平均学分绩点不低于3.0，专业排名前30%，提交申请表、成绩单与困难认定材料。"])
    new = _doc(app, "2026年本科生奖学金评审办法", "active",
               ["奖学金申请条件：学年平均学分绩点不低于3.0，专业排名前30%。"])
    from app.retrieval import retrieve
    with app.app_context():
        outcome = retrieve("奖学金申请条件 平均学分绩点 专业排名 申请表 成绩单 困难认定", top_k=1)
    assert outcome.candidates
    assert outcome.candidates[0].document_id == new, (
        "旧版综合得分即使更高，也应在截断前被后移；不能在 Top-1 压过现行标注版"
    )


def test_unverified_status_is_visible_and_conflict_does_not_pick_version(app):
    from app.qa import build_evidence, build_user_prompt
    from app.retrieval import Candidate, retrieve

    old = _doc(app, "2025年本科生奖学金评审办法", "unknown", ["奖学金申请条件与材料。"])
    new = _doc(app, "2026年本科生奖学金评审办法", "unknown", ["奖学金申请条件与材料。"])
    with app.app_context():
        candidates = retrieve("奖学金申请条件与材料").candidates
        assert len({c.document_id for c in candidates}) == 2
        ev = build_evidence(candidates)
        prompt = build_user_prompt("奖学金申请条件与材料", candidates)
        conflict = versions.detect(candidates)[0]
    # R35：unknown 不再向模型注入“未标注日期/无法确认现行有效/不作为依据”的模板化免责声明。
    assert "未标注正式发布日期与生效/替代依据" not in ev
    assert "不能作为实际办事依据" not in ev
    assert "效力未核实" not in ev  # R28：界面不再使用这个旧标签
    assert "【版本冲突提示】" in prompt
    assert "不能仅按文件名年份自行选择" in conflict["hint"]
    assert "较新且有效的一份为准" not in conflict["hint"]
    assert "【资料性质】" not in prompt and "演示语料" not in prompt and "示例大学" not in prompt


def test_retrieval_mode_never_claims_vector_just_because_env_set(app):
    from app.retrieval import retrieval_mode
    with app.app_context():
        s = app.extensions["settings"]
        s.embedding_api_key = "fake"
        s.embedding_model = "fake-embed"
        assert retrieval_mode() == "bm25_only"


def test_foreign_conversation_is_rejected_before_model_call(
    app, client, student_headers, seeded_policy, llm_on, monkeypatch
):
    with app.app_context():
        other = User(id=new_ulid(), username="other", display_name="他人", password_hash=hash_password("other123"), role="student")
        conv = Conversation(id=new_ulid(), user_id=other.id, title="私密会话")
        db.session.add(other)
        db.session.flush()
        db.session.add(conv)
        db.session.flush()
        db.session.add(Message(id=new_ulid(), conversation_id=conv.id, role="user", content="PRIVATE-HISTORY-MARKER", mode="llm"))
        db.session.commit()
        cid = conv.id
    llm_on()

    def boom(*args, **kwargs):
        raise AssertionError("归属校验不能在任何模型调用之后")

    monkeypatch.setattr("app.llm._post", boom)
    resp = client.post("/api/v1/qa/ask", headers=student_headers,
                       json={"question": "奖学金申请条件是什么？", "conversation_id": cid})
    assert resp.status_code == 403 and resp.get_json()["code"] == 3002


def test_degraded_followup_writes_exactly_one_turn(app, client, student_headers, seeded_policy):
    with app.app_context():
        uid = db.session.execute(db.select(User.id).where(User.username == "student")).scalar_one()
        conv = Conversation(id=new_ulid(), user_id=uid, title="已有会话")
        db.session.add(conv)
        db.session.commit()
        cid = conv.id
    body = client.post("/api/v1/qa/ask", headers=student_headers,
                       json={"question": "奖学金申请条件是什么？", "conversation_id": cid}).get_json()
    assert body["code"] == 4006, body
    with app.app_context():
        n = db.session.execute(
            db.select(db.func.count()).select_from(Message).where(Message.conversation_id == cid)
        ).scalar_one()
        assert n == 2, "一轮降级续聊只应写 user + assistant 各 1 条"


def test_index_excludes_documents_no_longer_indexed(app, seeded_policy):
    from app.indexing import get_index, rebuild_index
    with app.app_context():
        assert get_index().size == 3
        doc = db.session.get(Document, seeded_policy)
        doc.parse_status = "empty"
        db.session.commit()
        rebuild_index()
        assert get_index().size == 0


def test_chat_json_retries_transient_upstream(app, llm_on, monkeypatch):
    from app import llm
    calls = {"n": 0}
    def fake_post(body):
        calls["n"] += 1
        if calls["n"] == 1:
            raise LlmUpstreamError("临时 503")
        return {"model": "fake", "choices": [{"message": {"content": "{\"answer\":\"ok\"}"}, "finish_reason": "stop"}], "usage": {}}, 3
    monkeypatch.setattr("app.llm._post", fake_post)
    with app.app_context():
        llm_on()
        parsed, result = llm.chat_json("system", "user")
    assert parsed == {"answer": "ok"} and calls["n"] == 2
    assert result.attempts == 2
