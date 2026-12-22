"""R34：五份新评优评奖政策的入库、指南、检索与匹配闭环。"""

from __future__ import annotations

from app.models import Document, PolicyRule, db


def _apply(app):
    from tools.add_r34_awards import apply_policies

    with app.app_context():
        return apply_policies()


def test_r34_five_award_policies_fill_documents_guides_and_retrieval(app, client, student_headers):
    result = _apply(app)
    assert result == {"documents": 5, "rules": 59}
    with app.app_context():
        docs = db.session.execute(db.select(Document).order_by(Document.title)).scalars().all()
        # R35 清理掉模板标题声明后，markdown 首块与第一章合并，每份4块（共20）。
        assert len(docs) == 5 and sum(d.chunk_count for d in docs) == 20
        assert all(d.chunk_count == 4 for d in docs)
        assert db.session.execute(db.select(db.func.count(PolicyRule.id))).scalar_one() == 59
        assert all(
            db.session.execute(
                db.select(PolicyRule).where(
                    PolicyRule.document_id == d.id,
                    PolicyRule.review_status == "approved",
                )
            ).scalars().all()
            for d in docs
        )

    guides = client.get("/api/v1/guides", headers=student_headers).get_json()["data"]
    assert guides["stats"]["item_count"] == 39  # 原34 + 新增5项
    honors = next(c for c in guides["categories"] if c["id"] == "honors")
    assert honors["item_count"] == 8 and honors["available_count"] == 5
    expected = {
        "top-ten-students": "校园十佳学生评选办法（2026年版）",
        "outstanding-league-member": "优秀共青团员评选办法（2026年版）",
        "outstanding-student-cadre": "优秀学生干部评选办法（2026年版）",
        "three-good-student": "三好学生评选办法（2026年版）",
        "outstanding-graduate": "优秀毕业生评选办法（2026年版）",
    }
    for key, title in expected.items():
        body = client.get(f"/api/v1/guides/items/{key}", headers=student_headers).get_json()
        assert body["code"] == 0
        detail = body["data"]
        assert detail["availability"] == "ok"
        assert detail["document"]["title"] == title
        assert detail["actions"]["match"]["available"] is True
        assert detail["blocks"]

    ready = client.get(
        "/api/v1/documents?page=1&page_size=50&match_ready=1", headers=student_headers
    ).get_json()["data"]["items"]
    assert {d["title"] for d in ready} == set(expected.values())

    search = client.post(
        "/api/v1/retrieval/search",
        headers=student_headers,
        json={"query": "校园十佳学生 评选条件", "top_k": 3},
    ).get_json()
    assert search["code"] == 0
    assert search["data"]["candidates"][0]["document_title"] == "校园十佳学生评选办法（2026年版）"


def test_r34_each_new_award_can_be_matched_by_target_group(app, client, student_headers):
    _apply(app)
    docs = client.get(
        "/api/v1/documents?page=1&page_size=50&match_ready=1", headers=student_headers
    ).get_json()["data"]["items"]
    profile = {
        "student_type": "全日制在校本科生", "grade": 4, "gpa": 3.8,
        "rank_percent": 8, "disciplinary_record": "none", "enrollment_status": "enrolled",
        "poverty_certified": "yes", "major": "计算机科学与技术", "credits_earned": 150,
    }
    expected = {
        "校园十佳学生申请人": "校园十佳学生评选办法（2026年版）",
        "优秀共青团员申请人": "优秀共青团员评选办法（2026年版）",
        "优秀学生干部申请人": "优秀学生干部评选办法（2026年版）",
        "三好学生申请人": "三好学生评选办法（2026年版）",
        "优秀毕业生申请人": "优秀毕业生评选办法（2026年版）",
    }
    for group, title in expected.items():
        doc = next(d for d in docs if d["title"] == title)
        assert group in doc["rule_summary"]["target_groups"]
        response = client.post(
            "/api/v1/matches", headers=student_headers,
            json={"document_id": doc["id"], "profile": profile, "target_group": group},
        )
        body = response.get_json()
        assert response.status_code == 200 and body["code"] == 0, body
        data = body["data"]
        assert data["target_group"] == group
        # 共青团/学生干部/毕业生含需要人工核验或成绩单外信息的条件，至少保证有可自动判定的符合项。
        assert data["summary"]["total"] >= 4
        assert data["summary"]["met"] >= 3
        assert all(item["evidence"]["quote"] for item in data["items"])
