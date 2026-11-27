"""AI 流水线测试（阶段 4）：项目理解与摘要编辑（D4 乐观锁）。"""
from __future__ import annotations


async def test_analyze_project_and_summary_editing(client, project_with_document):
    ctx = await project_with_document()
    headers, project = ctx["headers"], ctx["project"]

    r = await client.post(f"/api/v1/projects/{project['id']}/analyze", headers=headers)
    assert r.status_code == 202, r.text
    job_id = r.json()["data"]["id"]
    r = await client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    job = r.json()["data"]
    assert job["status"] == "completed", job  # EAGER 模式下后台任务随请求周期完成

    r = await client.get(f"/api/v1/projects/{project['id']}", headers=headers)
    detail = r.json()["data"]
    assert detail["has_ai_summary"] is True
    summary = detail["ai_summary"]
    assert summary["schema"] == "workenglish.project_analysis.v1"
    assert summary["citation_stats"]["verified"] >= 1, summary["citation_stats"]
    assert summary["data"]["project_title"]

    # D4 乐观锁：正确版本可编辑
    r = await client.patch(
        f"/api/v1/projects/{project['id']}/ai-summary",
        json={"expected_version": 1, "ai_summary": {"project_title": "Edited Title", "project_summary_zh": "用户修改后的摘要"}},
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["data"]["ai_summary_version"] == 2
    # 错误版本 → 409
    r = await client.patch(
        f"/api/v1/projects/{project['id']}/ai-summary",
        json={"expected_version": 1, "ai_summary": {"x": 1}},
        headers=headers,
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "SUMMARY_VERSION_CONFLICT"

    # 进行中的 analyze 会去重（meta.existing）；完成后再次触发会创建新任务（允许基于新资料重新分析）
    r = await client.post(f"/api/v1/projects/{project['id']}/analyze", headers=headers)
    assert r.status_code == 202


async def test_analyze_requires_parsed_document(client, make_user):
    headers, _ = await make_user()
    r = await client.post("/api/v1/projects", json={"name": "Empty"}, headers=headers)
    pid = r.json()["data"]["id"]
    r = await client.post(f"/api/v1/projects/{pid}/analyze", headers=headers)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "NO_DOCUMENT_TEXT"


async def test_analyze_job_ownership(client, project_with_document, make_user):
    ctx = await project_with_document()
    headers_b, _ = await make_user()
    r = await client.post(f"/api/v1/projects/{ctx['project']['id']}/analyze", headers=ctx["headers"])
    job_id = r.json()["data"]["id"]
    r = await client.get(f"/api/v1/jobs/{job_id}", headers=headers_b)
    assert r.status_code == 404
