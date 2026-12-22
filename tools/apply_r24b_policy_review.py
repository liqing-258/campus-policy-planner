"""R24-B：把演示库的元数据纠偏、清理检索版式噪声并生成可审阅的政策辅助文件。

只对 hash 与 `demo/` 原件一致的文档生效，不碰普通用户上传的文件。运行前先备份
`data/app.db`（本轮备份在 `.build/r24b-backup-*`）。不修改 `demo/` 原文件。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.bootstrap import DEMO_POLICY_NOTE  # noqa: E402
from app.chunking import estimate_tokens  # noqa: E402
from app.indexing import rebuild_index  # noqa: E402
from app.models import Document, DocumentChunk, db  # noqa: E402
from app.policy_text import normalize_search_text  # noqa: E402

KN = ROOT / "knowledge"
CURATED = KN / "curated"
_YEAR = re.compile(r"（(\d{4})年版）")


def _title_label(name: str) -> str | None:
    m = _YEAR.search(name)
    return f"{m.group(1)}年版（仅文件名标注）" if m else None


def main() -> int:
    CURATED.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for path in sorted((ROOT / "demo").iterdir()):
        if path.is_file() and path.suffix.lower() in (".pdf", ".docx", ".txt", ".md"):
            hashes[hashlib.sha256(path.read_bytes()).hexdigest()] = path.name

    app = create_app()
    with app.app_context():
        docs = db.session.execute(
            db.select(Document).where(Document.deleted_at.is_(None)).order_by(Document.file_name)
        ).scalars().all()
        matched = [d for d in docs if d.file_hash in hashes]
        print(f"active={len(docs)} matched_demo={len(matched)}")
        if len(matched) != 18:
            raise SystemExit(f"期望 18 份活动 demo 文档，实际 {len(matched)}；拒绝部分迁移")

        changed_chunks = 0
        removed_footers = 0
        joined_numbers = 0
        for doc in matched:
            source_name = hashes[doc.file_hash]
            before = {
                "effective_status": doc.effective_status,
                "published_at": doc.published_at.isoformat() if doc.published_at else None,
                "academic_year": doc.academic_year,
                "version_label": doc.version_label,
                "supersedes_id": doc.supersedes_id,
            }
            doc.effective_status = "unknown"
            doc.published_at = None
            doc.academic_year = None
            doc.supersedes_id = None
            doc.version_label = _title_label(source_name)
            doc.scope_note = DEMO_POLICY_NOTE
            print("META", source_name, before, "->", doc.effective_status, doc.version_label)
            for chunk in doc.chunks:
                new = normalize_search_text(chunk.content)
                if new != chunk.content:
                    removed_footers += ("第" in chunk.content and "页 / 共" in chunk.content)
                    joined_numbers += bool(re.search(r"\d\s*\n\s*\d", chunk.content))
                    changed_chunks += 1
                    chunk.content = new
                    chunk.token_count = estimate_tokens(new)
            # skip already-deleted docs; active docs should all be indexed
        db.session.commit()
        # load relationship after commit: query explicit
        stat = rebuild_index()
        print("NORMALIZED_CHUNKS", changed_chunks, "footer_affected", removed_footers,
              "digit_join_affected", joined_numbers, "INDEX", stat)

        # Generate one curated retrieval copy per document from the ACTUAL chunks.
        manifest_docs = []
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for doc in matched:
            chunks = db.session.execute(
                db.select(DocumentChunk)
                .where(DocumentChunk.document_id == doc.id)
                .order_by(DocumentChunk.chunk_index)
            ).scalars().all()
            original = ROOT / "demo" / hashes[doc.file_hash]
            slug = original.stem
            rel_curated = f"knowledge/curated/{slug}.md"
            lines = [
                f"# {doc.title}（规范化检索稿）",
                "",
                "> 由当前 `document_chunks` 直接导出；原始文件未改。",
                f"> 原件：`demo/{source_name}` ｜ SHA-256：`{doc.file_hash}`",
                f"> 文档 ID：`{doc.id}` ｜ 效力：**未核实（unknown）** ｜ 版本标签：{doc.version_label or '原文未载明'}",
                *([f"> 说明：{DEMO_POLICY_NOTE}"] if DEMO_POLICY_NOTE else []),
                "> 本稿只清除 PDF 页脚、合并版式换行拆开的数字；可能存在的原文冲突/错误仍保留，见 `knowledge/policy_issues.json`。",
                "",
            ]
            for c in chunks:
                loc = f"第{c.page_number}页" if c.page_number else "无可靠页码（DOCX，按章节）"
                lines += [f"<!-- chunk_index={c.chunk_index} page={c.page_number} section={c.section_title or ''} -->",
                          f"## chunk {c.chunk_index} · {loc} · {c.section_title or '未分节'}", "",
                          c.content, ""]
            (ROOT / rel_curated).write_text("\n".join(lines), encoding="utf-8")
            manifest_docs.append({
                "document_id": doc.id, "source_file": f"demo/{source_name}", "curated_file": rel_curated,
                "sha256": doc.file_hash, "bytes": doc.file_size, "file_type": doc.file_type,
                "title": doc.title, "version_label": doc.version_label,
                "effective_status": doc.effective_status, "published_at": None,
                "academic_year": None, "supersedes_id": None,
                "source_kind": "ai_generated_demo", "scope_note": doc.scope_note,
                "chunks": len(chunks), "pages": max((c.page_number or 0 for c in chunks), default=None) or None,
            })
        manifest = {
            "schema_version": "r24b-1", "generated_at": now,
            "note": "18 份示例政策语料的历史检索审计清单。",
            "documents": manifest_docs,
            "totals": {"documents": len(manifest_docs), "chunks": sum(d["chunks"] for d in manifest_docs)},
        }
        (KN / "policy_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("WROTE", KN / "policy_manifest.json", "and", len(manifest_docs), "curated files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
