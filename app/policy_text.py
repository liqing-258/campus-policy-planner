"""政策检索文本的版式规范化（R24-B）。

原则：只处理版式噪声，不改写政策字词、数值或条件。

- PDF 页脚 ``第 N 页 / 共 N 页`` 是版式信息，页码已由 ``DocumentChunk.page_number``
  保存，留在检索正文里只会污染 BM25 与引用摘录。
- PDF 生成时可能把数字断成两行（如 ``8\\n9``、``2\\n00``）。跨换行紧邻的数字
  属于同一个排版 token，合并它们不改变含义。

本模块在写入 ``document_chunks`` 前调用，原始 PDF/DOCX 文件保持不动。审计用的
逐份规范化稿也从同一函数产出，保证“看到的检索文本”和“入库文本”同源。
"""

from __future__ import annotations

import re

# 页码可能单独成行，也可能因段落 packing 被粘到上一句末尾。
_PAGE_FOOTER = re.compile(r"\s*第\s*\d+\s*页\s*/\s*共\s*\d+\s*页?\s*")
# 只合并「数字-换行-数字」；不合并列表序号、逐年列举等正常换行。
_BROKEN_DIGITS = re.compile(r"(?<=\d)\s*\n\s*(?=\d)")


def normalize_search_text(text: str) -> str:
    """清除页脚并合并被换行劈开的数字，其他字符原样保留。"""
    if not text:
        return ""

    cleaned = _PAGE_FOOTER.sub("\n", text)
    cleaned = _BROKEN_DIGITS.sub("", cleaned)
    # 页脚替换后可能留下多余空行；只压缩空白行，不压缩句中空格。
    cleaned = re.sub(r"\s*\n\s*(?=\n)", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()
