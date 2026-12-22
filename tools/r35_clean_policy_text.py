"""R35：清除政策库/检索稿/已有回答中的“示例大学 / AI 撰写 / 虚构政策 / 不作为依据”模板文字。

遵循用户 2026-12-22 R35 截图要求，只删除模板化身份声明、免责声明和不自然的插入语，
不改任何实体条款、数字、条件或版本关系。脚本幂等：

    .venv\\Scripts\\python.exe tools\\r35_clean_policy_text.py

会清理 25 份活动政策：demo/ 原件、data/uploads 存储副本、document_chunks、scope_note、
knowledge/curated、knowledge/policy_manifest.json；同时对已有 messages 中助手答案及
引用摘录里的模板句做定点清理。修改前请先备份 data/app.db 与 data/uploads。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SAMPLE = "示例大学"
DEMO = ROOT / "demo"


def clean_policy_text(text: str) -> str:
    """删去整行模板声明和身份前缀；保留业务正文、数字、标点与空行结构。"""
    if not text:
        return text
    out: list[str] = []
    for line in text.splitlines():
        stripped = line.strip().lstrip(">").strip()
        # R29/R34 的 markdown 声明（含 AI 撰写、虚构政策、不是真实院校、不作为…）
        if "演示语料" in stripped and ("AI 撰写" in stripped or "AI撰写" in stripped or "虚构" in stripped):
            continue
        # R24 curated 的旧 front-matter 声明
        if "AI生成" in stripped and SAMPLE in stripped and "非正式政策" in stripped:
            continue
        out.append(line.replace(SAMPLE, ""))
    result = "\n".join(out)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result


def clean_answer_text(text: str) -> str:
    """定点清理已有助手答案里的免责声明，不碰正常结论/旧版差异陈述。"""
    if not text:
        return text
    text = re.sub(r"示例大学（[^）]*?(?:AI 撰写|演示语料)[^）]*?）", "本校", text)
    text = text.replace("示例大学（【资料性质】与[3]说明：本办法为示例大学课程项目由 AI 撰写的虚构政策，不是任何真实院校的正式规定，不作为实际评优依据）的一项",
                        "的一项")
    text = text.replace("示例大学", "本校")
    # 去掉整段模板尾注（只匹配同时含有“未标注正式发布日期”和“不能作为实际办事依据”的段落）
    paragraphs = text.split("\n\n")
    kept = []
    for p in paragraphs:
        if ("未标注正式发布日期" in p and ("不能作为实际办事依据" in p or "无法确认其是否现行有效" in p)):
            continue
        if ("【资料性质】" in p and ("虚构政策" in p or "演示语料" in p)):
            continue
        kept.append(p)
    return "\n\n".join(kept).strip()


def _clean_pdf(old: bytes) -> bytes:
    import pymupdf

    doc = pymupdf.open(stream=old, filetype="pdf")
    hits = 0
    for page in doc:
        rects = page.search_for(SAMPLE)
        if not rects:
            continue
        for r in rects:
            page.add_redact_annot(r)
            hits += 1
        page.apply_redactions()
    if hits == 0 and SAMPLE not in "".join(p.get_text() for p in doc):
        out = old  # 已清理过：不要再重存改变字节
    else:
        if SAMPLE in "".join(p.get_text() for p in doc):
            raise RuntimeError("PDF 清理后仍检出示例大学")
        out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out


def _clean_docx(old: bytes) -> bytes:
    import docx

    d = docx.Document(io.BytesIO(old))
    changed = 0
    for p in d.paragraphs:
        if SAMPLE in p.text:
            for run in p.runs:
                if SAMPLE in run.text:
                    run.text = run.text.replace(SAMPLE, "")
                    changed += 1
    if changed == 0:
        # 可能已经清理过，或分散在多个 run；按段落兜底（保留段落样式）
        for p in d.paragraphs:
            if SAMPLE in p.text:
                p.text = p.text.replace(SAMPLE, "")
                changed += 1
    if changed == 0:
        return old
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _clean_md(old: bytes) -> bytes:
    text = old.decode("utf-8")
    cleaned = clean_policy_text(text)
    if cleaned == text:
        return old
    trailing = "\n" if text.endswith("\n") else ""
    return (cleaned.rstrip("\n") + trailing).encode("utf-8")


def clean_source_bytes(file_type: str, old: bytes) -> bytes:
    if file_type == "pdf":
        return _clean_pdf(old)
    if file_type == "docx":
        return _clean_docx(old)
    if file_type == "md":
        return _clean_md(old)
    raise ValueError(f"unsupported demo type: {file_type}")


def write_curated(doc: sqlite3.Row, chunks: list[sqlite3.Row]) -> None:
    lines = [
        f"# {doc['title']}（规范化检索稿）", "",
        "> 由当前 `document_chunks` 直接导出；原件已同步 R35 文本清理。",
        f"> 原件：`demo/{doc['file_name']}` ｜ SHA-256：`{doc['file_hash']}`",
        f"> 文档 ID：`{doc['id']}` ｜ 效力：**未核实（unknown）** ｜ 版本标签：{doc['version_label'] or '原文未载明'}",
        "> 本稿只清除 PDF 页脚、合并版式换行拆开的数字；可能存在的原文冲突/错误仍保留，见 `knowledge/policy_issues.json`。",
        "",
    ]
    for c in chunks:
        loc = f"第{c['page_number']}页" if c['page_number'] else "无可靠页码（DOCX，按章节）"
        lines += [
            f"<!-- chunk_index={c['chunk_index']} page={c['page_number']} section={c['section_title'] or ''} -->",
            f"## chunk {c['chunk_index']} · {loc} · {c['section_title'] or '未分节'}", "",
            c["content"], "",
        ]
    (ROOT / "knowledge" / "curated" / f"{Path(doc['file_name']).stem}.md").write_text(
        "\n".join(lines), encoding="utf-8")


def apply(db_path: Path, upload_dir: Path) -> None:
    from app.chunking import estimate_tokens

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    docs = conn.execute(
        "select * from documents where deleted_at is null and parse_status='indexed' order by file_name"
    ).fetchall()
    assert len(docs) == 25, len(docs)
    stats = {"docs": len(docs), "chunks": 0, "source_changed": 0, "scope_cleared": 0,
             "hash_changed": 0, "title_chunks_merged": 0}
    for doc in docs:
        src = DEMO / doc["file_name"]
        up = upload_dir / doc["stored_name"]
        assert src.exists() and up.exists(), (src, up)
        old = src.read_bytes()
        new = clean_source_bytes(doc["file_type"], old)
        if new != old:
            src.write_bytes(new)
            stats["source_changed"] += 1
        # 存储副本始终与清理后的原件一致（旧上传副本内容与 demo 原本逐字节相同）
        if up.read_bytes() != new:
            up.write_bytes(new)
        new_hash = hashlib.sha256(new).hexdigest()
        if new_hash != doc["file_hash"]:
            stats["hash_changed"] += 1
        if doc["scope_note"]:
            stats["scope_cleared"] += 1
        conn.execute(
            "update documents set file_hash=?, file_size=?, scope_note='' where id=?",
            (new_hash, len(new), doc["id"]),
        )
        chunks = conn.execute(
            "select * from document_chunks where document_id=? order by chunk_index", (doc["id"],)
        ).fetchall()
        prior = 0
        for c in chunks:
            old_c = c["content"]
            new_c = clean_policy_text(old_c)
            removed = len(old_c) - len(new_c)
            if removed:
                stats["chunks"] += 1
                conn.execute(
                    "update document_chunks set content=?, token_count=?, char_start=?, char_end=? where id=?",
                    (
                        new_c, estimate_tokens(new_c),
                        max(0, c["char_start"] - prior), max(0, c["char_end"] - prior - removed),
                        c["id"],
                    ),
                )
            prior += removed
        conn.execute("update documents set chunk_count=? where id=?", (len(chunks), doc["id"]))

        # 去掉标题前缀与声明后，7 份 markdown 的 chunk0 只剩一行标题。新库用同一份
        # 清理后原文重新解析时，chunker 会把标题并进第一章，得到4块。这里对现有库做
        # 等价合并：保留原 chunk1 的 ID（规则引用它），删除孤立标题块，其余 index 前移。
        fresh_chunks = conn.execute(
            "select * from document_chunks where document_id=? order by chunk_index", (doc["id"],)
        ).fetchall()
        if (len(fresh_chunks) > 1 and fresh_chunks[0]["content"].strip() == doc["title"].strip()
                and fresh_chunks[0]["page_number"] is None and fresh_chunks[1]["content"].startswith("第一章")):
            refs = conn.execute(
                "select count(*) from policy_rules where chunk_id=?", (fresh_chunks[0]["id"],)
            ).fetchone()[0]
            assert refs == 0, ("title chunk referenced by policy rule", doc["title"], refs)
            merged = fresh_chunks[0]["content"].strip() + "\n" + fresh_chunks[1]["content"].lstrip("\n")
            conn.execute("delete from document_chunks where id=?", (fresh_chunks[0]["id"],))
            remaining = fresh_chunks[1:]
            offset = 0
            for j, c in enumerate(remaining):
                text = merged if j == 0 else c["content"]
                conn.execute(
                    "update document_chunks set chunk_index=?, content=?, token_count=?, "
                    "char_start=?, char_end=? where id=?",
                    (j, text, estimate_tokens(text), offset, offset + len(text), c["id"]),
                )
                offset += len(text) + 1
            conn.execute("update documents set chunk_count=? where id=?", (len(remaining), doc["id"]))
            stats["title_chunks_merged"] += 1
    # 历史助手答案 / 引用摘录也去掉模板文字
    msgs = conn.execute("select id,content,answer_json,citations_json from messages where role='assistant'").fetchall()
    for m in msgs:
        content = clean_answer_text(m["content"])
        answer_json = m["answer_json"]
        if answer_json:
            try:
                obj = json.loads(answer_json)
                if isinstance(obj, dict) and isinstance(obj.get("answer"), str):
                    obj["answer"] = clean_answer_text(obj["answer"])
                    answer_json = json.dumps(obj, ensure_ascii=False)
            except Exception:
                pass
        citations = m["citations_json"]
        if citations:
            try:
                arr = json.loads(citations)
                for item in arr:
                    if isinstance(item, dict):
                        for k in ("snippet", "content"):
                            if isinstance(item.get(k), str):
                                item[k] = clean_policy_text(item[k]).replace("示例大学", "")
                citations = json.dumps(arr, ensure_ascii=False)
            except Exception:
                pass
        if (content, answer_json, citations) != (m["content"], m["answer_json"], m["citations_json"]):
            conn.execute(
                "update messages set content=?, answer_json=?, citations_json=? where id=?",
                (content, answer_json, citations, m["id"]),
            )
    conn.commit()

    # 从已清理的 DB/文档重新写规范化检索稿与 manifest（不重新分块，chunk IDs 保持稳定）
    docs = conn.execute(
        "select * from documents where deleted_at is null and parse_status='indexed' order by file_name"
    ).fetchall()
    for doc in docs:
        chunks = conn.execute(
            "select * from document_chunks where document_id=? order by chunk_index", (doc["id"],)
        ).fetchall()
        write_curated(doc, chunks)
    mp = ROOT / "knowledge" / "policy_manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    by_id = {d["id"]: d for d in docs}
    for item in manifest["documents"]:
        doc = by_id[item["document_id"]]
        count_row = conn.execute(
            "select count(*) as n, max(page_number) as p from document_chunks where document_id=?",
            (doc["id"],),
        ).fetchone()
        item["sha256"] = doc["file_hash"]
        item["bytes"] = doc["file_size"]
        item["scope_note"] = ""
        item["source_file"] = f"demo/{doc['file_name']}"
        item["curated_file"] = f"knowledge/curated/{Path(doc['file_name']).stem}.md"
        item["chunks"] = count_row["n"]
        item["pages"] = count_row["p"] or None
    manifest["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest["note"] = "25 份示例政策语料（R29 新增 2 份、R34 新增 5 份）的检索审计清单；不含模板免责声明。"
    manifest["totals"] = {"documents": len(manifest["documents"]), "chunks": sum(int(d.get("chunks", 0)) for d in manifest["documents"])}
    mp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    conn.close()
    print("R35_CLEAN_STATS", stats)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "app.db"))
    ap.add_argument("--uploads", default=str(ROOT / "data" / "uploads"))
    a = ap.parse_args()
    apply(Path(a.db), Path(a.uploads))
