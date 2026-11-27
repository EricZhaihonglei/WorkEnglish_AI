"""AI 流水线测试（阶段 5/6）：课程生成（D3 幂等）、练习评分、Dashboard。"""
from __future__ import annotations


async def _generate_plan(client, ctx):
    headers, project, doc = ctx["headers"], ctx["project"], ctx["document"]
    r = await client.post(f"/api/v1/projects/{project['id']}/analyze", headers=headers)
    job_id = r.json()["data"]["id"]
    r = await client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert r.json()["data"]["status"] == "completed"
    r = await client.post(
        "/api/v1/learning-plans/generate",
        json={
            "project_id": project["id"],
            "document_ids": [doc["id"]],
            "learning_goal": "project_presentation",
            "english_level": "intermediate",
            "minutes_per_lesson": 12,
        },
        headers=headers,
    )
    assert r.status_code == 202, r.text
    gen_job_id = r.json()["data"]["id"]
    r = await client.get(f"/api/v1/jobs/{gen_job_id}", headers=headers)
    assert r.status_code == 200
    return r.json()["data"]


async def test_generate_course_and_practice(client, project_with_document):
    ctx = await project_with_document()
    headers, project = ctx["headers"], ctx["project"]
    job = await _generate_plan(client, ctx)
    assert job["status"] == "completed", job
    plan_id = job["result_ref"]["plan_id"]

    # D3 幂等：相同配置重复生成返回同一任务
    r = await client.post(
        "/api/v1/learning-plans/generate",
        json={
            "project_id": project["id"],
            "document_ids": [ctx["document"]["id"]],
            "learning_goal": "project_presentation",
            "english_level": "intermediate",
            "minutes_per_lesson": 12,
        },
        headers=headers,
    )
    assert r.json().get("meta", {}).get("existing") is True, r.text
    assert r.json()["data"]["id"] == job["id"]

    r = await client.get(f"/api/v1/learning-plans/{plan_id}", headers=headers)
    plan = r.json()["data"]
    assert len(plan["lessons"]) == 3

    lesson_id = plan["lessons"][0]["id"]
    r = await client.get(f"/api/v1/lessons/{lesson_id}", headers=headers)
    lesson = r.json()["data"]
    assert lesson["content_json"]["vocabulary"], "课程应包含词汇"
    assert lesson["source_references"], "课程应带来源引用"
    assert len(lesson["exercises"]) >= 4

    r = await client.post(f"/api/v1/lessons/{lesson_id}/start", headers=headers)
    assert r.json()["data"]["status"] == "in_progress"

    choice = next(e for e in lesson["exercises"] if e["exercise_type"] == "choice")
    r = await client.post(
        f"/api/v1/exercises/{choice['id']}/submit",
        json={"answer_json": {"selected": (choice["content_json"] or {}).get("correct_index", 0)}},
        headers=headers,
    )
    assert r.status_code == 201
    assert r.json()["data"]["response_correct"] is True

    fill = next(e for e in lesson["exercises"] if e["exercise_type"] == "fill")
    r = await client.post(f"/api/v1/exercises/{fill['id']}/submit", json={"answer_text": "  Inference  Latency "}, headers=headers)
    assert r.json()["data"]["response_correct"] is True

    writing = next(e for e in lesson["exercises"] if e["exercise_type"] == "writing")
    r = await client.post(
        f"/api/v1/exercises/{writing['id']}/submit",
        json={"answer_text": "I am responsible for deploying the model and optimizing inference latency.", "duration_seconds": 60},
        headers=headers,
    )
    assert r.status_code == 201
    record = r.json()["data"]
    assert record["model_name"] == "mock-llm-v1"
    assert set(record["score_json"].keys()) == {
        "task_completion",
        "technical_accuracy",
        "grammar_accuracy",
        "naturalness",
        "technical_vocabulary",
    }
    assert record["feedback_json"]["fact_check"]["status"] in ("consistent", "inconsistent", "unverified")

    r = await client.get("/api/v1/practice/records", headers=headers)
    assert r.json()["meta"]["total"] >= 3

    r = await client.post(f"/api/v1/lessons/{lesson_id}/complete", headers=headers)
    assert r.json()["data"]["status"] == "completed"

    r = await client.get("/api/v1/dashboard/summary", headers=headers)
    stats = r.json()["data"]["stats"]
    assert stats["projects"] == 1
    assert stats["lessons_completed"] == 1
    assert stats["practice_count"] >= 3


async def test_project_pitch_standalone(client, project_with_document):
    ctx = await project_with_document()
    headers, project = ctx["headers"], ctx["project"]
    r = await client.post("/api/v1/practice/project-pitch", json={"project_id": project["id"]}, headers=headers)
    assert r.status_code == 201
    exercise = r.json()["data"]
    r = await client.post(
        f"/api/v1/exercises/{exercise['id']}/submit",
        json={"answer_text": "Our project deploys LLMs on Ascend NPUs. I led the adaptation work."},
        headers=headers,
    )
    assert r.status_code == 201
    assert r.json()["data"]["score_json"]["task_completion"]["score"] == 4


async def test_plan_ownership(client, project_with_document, make_user):
    ctx = await project_with_document()
    headers_b, _ = await make_user()
    r = await client.post(
        "/api/v1/learning-plans/generate",
        json={
            "project_id": ctx["project"]["id"],
            "document_ids": [ctx["document"]["id"]],
            "learning_goal": "project_presentation",
            "english_level": "beginner",
        },
        headers=headers_b,
    )
    assert r.status_code == 404
