"""解析器与引用校验单元测试。"""
from __future__ import annotations

from app.services.citation import normalize_for_match, verify_evidence_items
from app.services.parsing import build_chunks, detect_extension_kind, normalize_text


def test_detect_extension_kind():
    assert detect_extension_kind(".pdf", b"%PDF-1.4 rest") == "pdf"
    assert detect_extension_kind(".pdf", b"not-pdf") is None
    assert detect_extension_kind(".docx", b"PK\x03\x04...") == "docx"
    assert detect_extension_kind(".docx", b"not-zip") is None
    assert detect_extension_kind(".md", b"any") == "md"
    assert detect_extension_kind(".exe", b"MZ") is None


def test_normalize_text_keeps_numbers_and_negation():
    raw = "Latency did NOT improve. Accuracy = 95.5% (v2.1).\r\n\r\n\r\nNext line."
    out = normalize_text(raw)
    assert "NOT" in out
    assert "95.5%" in out
    assert "v2.1" in out
    assert "\n\n\n" not in out


def test_build_chunks_groups_and_locators():
    blocks = [
        {"source_type": "section", "locator": {"paragraph": i}, "heading_path": ["H"], "text": f"para {i} " + "x" * 300}
        for i in range(10)
    ]
    chunks = build_chunks(blocks, max_len=1200, overlap=100)
    assert len(chunks) >= 2
    assert all(c["content_hash"] for c in chunks)
    assert chunks[0]["source_type"] == "section"
    # 相邻分段存在重叠
    assert chunks[1]["content"].startswith(chunks[0]["content"][-100:])


def test_citation_exact_and_fuzzy():
    chunks_by_doc = {"doc-1": ["We measured inference latency under different batch sizes on Ascend NPU."]}
    evidence = [
        {"document_id": "doc-1", "quote": "We measured inference latency under different batch sizes."},
        {"document_id": "doc-1", "quote": "This sentence does not exist in the source at all."},
        {"document_id": "doc-unknown", "quote": "We measured inference latency."},
    ]
    verify_evidence_items(evidence, chunks_by_doc)
    assert evidence[0]["verified"] is True
    assert evidence[1]["verified"] is False
    assert evidence[2]["verified"] is False  # 归属失败 → 未验证


def test_normalize_for_match_ignores_case_and_punctuation():
    assert normalize_for_match("Inference Latency!") == normalize_for_match("inference latency")
    assert normalize_for_match("95.5%") == normalize_for_match("95 5")
