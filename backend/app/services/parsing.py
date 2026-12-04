"""文档解析：PDF/DOCX/PPTX/TXT/MD → 结构化块 → 分段（保留来源定位）。"""
from __future__ import annotations

import hashlib
import io
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import get_settings

logger = logging.getLogger(__name__)

PARSER_VERSION = "py-parser-1.0.0"

Block = Dict[str, Any]
ChunkDict = Dict[str, Any]

_SENTENCE_SPLIT = re.compile(r"(?<=[。！？.!?；;])\s*")
_MD_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


# ---------- 类型检测（内容优先，扩展名辅助） ----------
def detect_extension_kind(ext: str, head: bytes) -> Optional[str]:
    ext = (ext or "").lower()
    if ext == ".pdf":
        return "pdf" if head[:5] == b"%PDF-" else None
    if ext in (".docx", ".pptx"):
        return ext[1:] if head[:4] == b"PK\x03\x04" else None
    if ext == ".txt":
        return "txt"
    if ext == ".md":
        return "md"
    return None


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def normalize_text(text: str) -> str:
    """统一换行与空白；保留代码、命令、数字、单位、否定词。"""
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    lines = [ln.rstrip() for ln in t.split("\n")]
    return "\n".join(lines).strip()


# ---------- 各格式提取 ----------
def extract_pdf(data: bytes) -> Tuple[List[Block], Dict[str, Any]]:
    import fitz  # PyMuPDF

    settings = get_settings()
    doc = fitz.open(stream=data, filetype="pdf")
    blocks: List[Block] = []
    total_chars = 0
    try:
        page_count = min(doc.page_count, settings.parser_max_pages)
        for i in range(page_count):
            text = doc[i].get_text("text")
            total_chars += len(text.strip())
            blocks.append({"source_type": "page", "locator": {"page": i + 1}, "heading_path": [], "text": text})
        warning: Optional[str] = None
        if page_count >= 1 and total_chars < max(100, page_count * 20):
            warning = "可能为扫描件或图片型 PDF，当前版本暂不支持 OCR，请上传可复制文本的版本。"
        return blocks, {
            "page_count": page_count,
            "truncated": doc.page_count > page_count,
            "warning": warning,
        }
    finally:
        doc.close()


def extract_docx(data: bytes) -> Tuple[List[Block], Dict[str, Any]]:
    from docx import Document as DocxDocument
    from docx.oxml.ns import qn
    from docx.table import Table as DocxTable
    from docx.text.paragraph import Paragraph as DocxParagraph

    doc = DocxDocument(io.BytesIO(data))
    blocks: List[Block] = []
    heading_path: List[str] = []
    para_idx = 0
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            p = DocxParagraph(child, doc)
            text = p.text.strip()
            style = (p.style.name or "") if p.style is not None else ""
            if style.startswith("Heading") and text:
                try:
                    level = int(style.split()[-1])
                except ValueError:
                    level = 1
                heading_path = heading_path[: max(0, level - 1)] + [text]
                blocks.append(
                    {"source_type": "section", "locator": {"paragraph": para_idx}, "heading_path": list(heading_path), "text": text}
                )
            elif text:
                blocks.append(
                    {"source_type": "paragraph", "locator": {"paragraph": para_idx}, "heading_path": list(heading_path), "text": text}
                )
            para_idx += 1
        elif child.tag == qn("w:tbl"):
            tbl = DocxTable(child, doc)
            rows = [" | ".join(c.text.strip() for c in row.cells) for row in tbl.rows]
            rows = [r for r in rows if r.strip(" |")]
            if rows:
                blocks.append(
                    {"source_type": "section", "locator": {"paragraph": para_idx}, "heading_path": list(heading_path), "text": "\n".join(rows)}
                )
            para_idx += 1
    return blocks, {"page_count": None}


def extract_pptx(data: bytes) -> Tuple[List[Block], Dict[str, Any]]:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    blocks: List[Block] = []
    slides = list(prs.slides)
    for idx, slide in enumerate(slides, start=1):
        title: Optional[str] = None
        texts: List[str] = []
        for shape in slide.shapes:
            if not getattr(shape, "has_text_frame", False):
                continue
            text = (shape.text_frame.text or "").strip()
            if not text:
                continue
            try:
                is_title = shape == slide.shapes.title
            except Exception:
                is_title = False
            if is_title:
                title = text
            else:
                texts.append(text)
        parts = ([title] if title else []) + texts
        if parts:
            blocks.append(
                {"source_type": "slide", "locator": {"slide": idx}, "heading_path": [title] if title else [], "text": "\n".join(parts)}
            )
    return blocks, {"page_count": len(slides)}


def extract_text_file(data: bytes, is_markdown: bool) -> Tuple[List[Block], Dict[str, Any]]:
    text = _decode_text(data)
    blocks: List[Block] = []
    heading_path: List[str] = []
    para_idx = 0
    for raw_para in re.split(r"\n\s*\n", text):
        para = normalize_text(raw_para)
        if not para:
            continue
        m = _MD_HEADING.match(para) if is_markdown else None
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            heading_path = heading_path[: max(0, level - 1)] + [title]
            blocks.append(
                {"source_type": "section", "locator": {"paragraph": para_idx}, "heading_path": list(heading_path), "text": para}
            )
        else:
            blocks.append(
                {"source_type": "paragraph", "locator": {"paragraph": para_idx}, "heading_path": list(heading_path), "text": para}
            )
        para_idx += 1
    return blocks, {"page_count": None}


def enforce_parser_limits(data: bytes) -> None:
    """V1.1 S10：解析前强制内存上限，阻止超大文件进入解析器导致 OOM。"""
    settings = get_settings()
    max_bytes = settings.parser_max_memory_mb * 1024 * 1024
    if len(data) > max_bytes:
        from app.core.errors import AppError

        raise AppError(
            "FILE_TOO_LARGE_FOR_PARSER",
            f"文件内容超过解析器内存上限（{settings.parser_max_memory_mb} MB），请精简资料后重试。",
            413,
        )


def extract_blocks(data: bytes, kind: str) -> Tuple[List[Block], Dict[str, Any]]:
    enforce_parser_limits(data)
    if kind == "pdf":
        return extract_pdf(data)
    if kind == "docx":
        return extract_docx(data)
    if kind == "pptx":
        return extract_pptx(data)
    if kind in ("txt", "md"):
        return extract_text_file(data, is_markdown=(kind == "md"))
    raise ValueError(f"unsupported kind: {kind}")


# ---------- 分段 ----------
def _split_long(text: str, max_len: int) -> List[str]:
    """按句子边界切分超长块；保留否定词/数字/单位（不做噪声删除）。"""
    parts: List[str] = []
    sentences = [s for s in _SENTENCE_SPLIT.split(text) if s.strip()]
    buf = ""
    for s in sentences:
        if len(buf) + len(s) + 1 <= max_len or not buf:
            buf = f"{buf} {s}".strip() if buf else s
            while len(buf) > max_len:  # 单句仍超长时硬切
                parts.append(buf[:max_len])
                buf = buf[max_len:]
        else:
            parts.append(buf)
            buf = s
    if buf:
        parts.append(buf)
    return parts


def build_chunks(
    blocks: List[Block],
    target_min: int = 200,
    max_len: int = 1200,
    overlap: int = 100,
) -> List[ChunkDict]:
    """先按结构块组装，再按长度切分；相邻分段携带约 overlap 字符重叠。"""
    chunks: List[ChunkDict] = []
    buf_texts: List[str] = []
    buf_len = 0
    buf_head: List[Block] = []
    offset = 0

    def flush() -> None:
        nonlocal buf_texts, buf_len, buf_head, offset
        if not buf_texts:
            return
        content = "\n\n".join(buf_texts).strip()
        if not content:
            buf_texts, buf_len, buf_head = [], 0, []
            return
        head = buf_head[0]
        chunks.append(
            {
                "content": content,
                "normalized_content": normalize_text(content),
                "source_type": head.get("source_type", "paragraph"),
                "source_locator": head.get("locator", {}),
                "heading_path": head.get("heading_path", []),
                "char_start": offset,
                "char_end": offset + len(content),
                "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            }
        )
        offset += len(content)
        tail = content[-overlap:] if overlap > 0 and len(content) > overlap else ""
        buf_texts = [tail] if tail else []
        buf_len = len(tail)
        buf_head = []

    for block in blocks:
        text = normalize_text(str(block.get("text", "")))
        if not text:
            continue
        pieces = [text] if len(text) <= max_len else _split_long(text, max_len)
        for piece in pieces:
            if buf_len + len(piece) + 2 > max_len and buf_len >= target_min:
                flush()
            buf_texts.append(piece)
            buf_len += len(piece) + 2
            if not buf_head:
                buf_head = [block]
    flush()
    return chunks
