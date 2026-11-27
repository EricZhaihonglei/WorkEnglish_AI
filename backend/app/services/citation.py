"""引用校验（V1.1 S3）：归属校验在编排层完成；本模块做 quote 与 chunk 的内容匹配。"""
from __future__ import annotations

import difflib
import re
from typing import Any, Dict, List

_KEEP = re.compile(r"[^0-9a-z\u4e00-\u9fff]+")


def normalize_for_match(text: str) -> str:
    """小写化并去除标点/多余空白，保留字母、数字与中日韩字符。"""
    return _KEEP.sub(" ", (text or "").lower()).strip()


def _quote_in_chunk(quote_n: str, chunk_text: str) -> bool:
    chunk_n = normalize_for_match(chunk_text)
    if not quote_n or not chunk_n:
        return False
    if quote_n in chunk_n:
        return True
    # 模糊匹配：仅当长度相近时计算相似度，控制开销
    if abs(len(chunk_n) - len(quote_n)) > max(400, len(quote_n) * 3):
        return False
    ratio = difflib.SequenceMatcher(None, quote_n, chunk_n[: len(quote_n) + 400]).quick_ratio()
    return ratio >= 0.85


def verify_evidence_items(evidence: List[Dict[str, Any]], chunks_by_document: Dict[str, List[str]]) -> List[Dict[str, Any]]:
    """为每条 evidence 写入 verified 布尔值。归属校验由编排层负责（document_id 不在 map 中视为未验证）。"""
    for ev in evidence:
        doc_id = str(ev.get("document_id") or "")
        chunks = chunks_by_document.get(doc_id, [])
        quote_n = normalize_for_match(str(ev.get("quote") or ""))
        verified = False
        if quote_n and chunks:
            for content in chunks:
                if _quote_in_chunk(quote_n, content):
                    verified = True
                    break
        ev["verified"] = verified
    return evidence
