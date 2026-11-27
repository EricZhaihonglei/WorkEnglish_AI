"""项目与文档测试（阶段 2/3）。"""
from __future__ import annotations

import io

import fitz


async def test_project_crud(client, make_user):
    headers, _ = await make_user()
    r = await client.post("/api/v1/projects", json={"name": "Demo", "domain": "AI"}, headers=headers)
    assert r.status_code == 201
    pid = r.json()["data"]["id"]

    r = await client.get(f"/api/v1/projects/{pid}", headers=headers)
    assert r.status_code == 200
    assert r.json()["data"]["name"] == "Demo"

    r = await client.patch(f"/api/v1/projects/{pid}", json={"name": "Demo2"}, headers=headers)
    assert r.json()["data"]["name"] == "Demo2"

    r = await client.get("/api/v1/projects?q=demo2", headers=headers)
    assert r.json()["meta"]["total"] == 1

    r = await client.delete(f"/api/v1/projects/{pid}", headers=headers)
    assert r.status_code == 200
    r = await client.get(f"/api/v1/projects/{pid}", headers=headers)
    assert r.status_code == 404


async def test_project_ownership_isolation(client, make_user):
    headers_a, _ = await make_user()
    headers_b, _ = await make_user()
    r = await client.post("/api/v1/projects", json={"name": "A 的项目"}, headers=headers_a)
    pid = r.json()["data"]["id"]
    # 用户 B 访问用户 A 的项目 → 404（不泄露存在性）
    r = await client.get(f"/api/v1/projects/{pid}", headers=headers_b)
    assert r.status_code == 404
    r = await client.patch(f"/api/v1/projects/{pid}", json={"name": "hack"}, headers=headers_b)
    assert r.status_code == 404


async def test_upload_md_parse_and_preview(client, project_with_document):
    ctx = await project_with_document()
    headers, project, doc = ctx["headers"], ctx["project"], ctx["document"]
    assert doc["status"] == "completed"
    assert doc["extracted_char_count"] > 100

    r = await client.get(f"/api/v1/documents/{doc['id']}/status", headers=headers)
    assert r.json()["data"]["status"] == "completed"

    r = await client.get(f"/api/v1/documents/{doc['id']}/preview", headers=headers)
    assert r.status_code == 200
    assert len(r.json()["data"]["chunks_preview"]) > 0

    r = await client.get(f"/api/v1/documents/{doc['id']}/chunks", headers=headers)
    assert r.status_code == 200
    assert r.json()["data"]["total"] > 0

    # 下载鉴权与内容一致
    r = await client.get(f"/api/v1/documents/{doc['id']}/download", headers=headers)
    assert r.status_code == 200
    assert b"Inference Latency" in r.content


async def test_upload_rejects_bad_type_and_mismatch(client, make_user):
    headers, _ = await make_user()
    r = await client.post("/api/v1/projects", json={"name": "P"}, headers=headers)
    pid = r.json()["data"]["id"]
    r = await client.post(
        f"/api/v1/projects/{pid}/documents",
        files={"files": ("evil.exe", b"MZ...", "application/octet-stream")},
        headers=headers,
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "UNSUPPORTED_TYPE"

    # 伪造 PDF（内容与扩展名不符）
    r = await client.post(
        f"/api/v1/projects/{pid}/documents",
        files={"files": ("fake.pdf", b"not a real pdf", "application/pdf")},
        headers=headers,
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "FILE_CONTENT_MISMATCH"


async def test_duplicate_upload_skipped(client, project_with_document):
    ctx = await project_with_document()
    headers, project, doc = ctx["headers"], ctx["project"], ctx["document"]
    r = await client.get(f"/api/v1/documents/{doc['id']}/download", headers=headers)
    content = r.content
    r = await client.post(
        f"/api/v1/projects/{project['id']}/documents",
        files={"files": ("deployment-again.md", content, "text/markdown")},
        headers=headers,
    )
    assert r.status_code == 201
    assert r.json()["data"]["duplicates"] == ["deployment-again.md"]
    assert r.json()["data"]["documents"] == []


async def test_upload_pdf_parse(client, make_user):
    headers, _ = await make_user()
    r = await client.post("/api/v1/projects", json={"name": "PDF Project"}, headers=headers)
    pid = r.json()["data"]["id"]

    pdf_bytes = io.BytesIO()
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Model Deployment on Ascend NPU with operator compatibility checks.")
    pdf.save(pdf_bytes)
    pdf.close()

    r = await client.post(
        f"/api/v1/projects/{pid}/documents",
        files={"files": ("report.pdf", pdf_bytes.getvalue(), "application/pdf")},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    payload = r.json()["data"]
    doc_id = payload["documents"][0]["id"]
    r = await client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    doc = r.json()["data"]
    assert doc["status"] == "completed", doc
    assert doc["page_count"] == 1
    assert doc["extracted_char_count"] > 20


async def test_document_ownership(client, project_with_document, make_user):
    ctx = await project_with_document()
    doc_id = ctx["document"]["id"]
    headers_b, _ = await make_user()
    r = await client.get(f"/api/v1/documents/{doc_id}", headers=headers_b)
    assert r.status_code == 404
    r = await client.get(f"/api/v1/documents/{doc_id}/download", headers=headers_b)
    assert r.status_code == 404
    r = await client.delete(f"/api/v1/documents/{doc_id}", headers=headers_b)
    assert r.status_code == 404


async def test_document_delete(client, project_with_document):
    ctx = await project_with_document()
    headers, doc = ctx["headers"], ctx["document"]
    r = await client.delete(f"/api/v1/documents/{doc['id']}", headers=headers)
    assert r.status_code == 200
    r = await client.get(f"/api/v1/documents/{doc['id']}", headers=headers)
    assert r.status_code == 404
