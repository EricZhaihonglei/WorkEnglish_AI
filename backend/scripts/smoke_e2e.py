"""端到端冒烟测试：注册 → 项目 → 上传/解析 → 项目理解 → 课程生成 → 练习 → 反馈 → Dashboard。

用法：后端运行后执行  python scripts/smoke_e2e.py [base_url]
"""
from __future__ import annotations

import sys
import time
import uuid

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000/api/v1"
MD = """# InternVL2.5 Ascend NPU Adaptation

This document describes the Model Deployment process on Ascend NPU devices for production services.

## Inference Latency

We measured Inference Latency under different batch sizes. The operator compatibility
check is mandatory before deployment. Root cause analysis showed memory consumption spikes
during warmup.

## Benchmarking

Performance benchmarking uses 1000 samples. We reduced inference latency by 30% after
operator optimization.
"""


def wait_job(client: httpx.Client, headers: dict, job_id: str, timeout_s: int = 60) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = client.get(f"{BASE}/jobs/{job_id}", headers=headers)
        job = r.json()["data"]
        if job["status"] in ("completed", "failed"):
            return job
        time.sleep(1)
    raise TimeoutError(f"job {job_id} timeout")


def main() -> None:
    with httpx.Client(timeout=30) as c:
        # 1. 注册 + onboarding
        email = f"smoke-{uuid.uuid4().hex[:8]}@test.dev"
        r = c.post(f"{BASE}/auth/register", json={"email": email, "password": "Passw0rd!123"})
        assert r.status_code == 201, r.text
        token = r.json()["data"]["access_token"]
        h = {"Authorization": f"Bearer {token}"}
        r = c.post(f"{BASE}/profile/onboarding/complete", headers=h)
        assert r.status_code == 200
        print("✓ 注册 + onboarding")

        # 2. 创建项目
        r = c.post(f"{BASE}/projects", json={"name": "Smoke AI Deployment", "domain": "AI"}, headers=h)
        assert r.status_code == 201, r.text
        project_id = r.json()["data"]["id"]
        print("✓ 创建项目")

        # 3. 上传并等待解析
        r = c.post(
            f"{BASE}/projects/{project_id}/documents",
            files={"files": ("deployment.md", MD.encode(), "text/markdown")},
            headers=h,
        )
        assert r.status_code == 201, r.text
        doc_id = r.json()["data"]["documents"][0]["id"]
        job_id = r.json()["data"]["jobs"][0]["id"]
        job = wait_job(c, h, job_id)
        assert job["status"] == "completed", job
        print("✓ 上传 + 解析（chunks:", job["result_ref"]["chunk_count"], "）")

        # 4. 项目理解
        r = c.post(f"{BASE}/projects/{project_id}/analyze", headers=h)
        assert r.status_code == 202, r.text
        job = wait_job(c, h, r.json()["data"]["id"], timeout_s=120)
        assert job["status"] == "completed", job
        print("✓ AI 项目理解（引用验证:", job["result_ref"]["verified_citations"], "条）")

        r = c.get(f"{BASE}/projects/{project_id}", headers=h)
        summary = r.json()["data"]["ai_summary"]
        assert summary and summary["data"]["project_title"]
        print("✓ 项目摘要:", summary["data"]["project_title"])

        # 5. 生成课程
        r = c.post(
            f"{BASE}/learning-plans/generate",
            json={
                "project_id": project_id,
                "document_ids": [doc_id],
                "learning_goal": "project_presentation",
                "english_level": "intermediate",
                "minutes_per_lesson": 12,
            },
            headers=h,
        )
        assert r.status_code == 202, r.text
        job = wait_job(c, h, r.json()["data"]["id"], timeout_s=180)
        assert job["status"] == "completed", job
        plan_id = job["result_ref"]["plan_id"]
        print("✓ 课程生成（", job["result_ref"]["lesson_count"], "课）")

        # 6. 学习 + 练习
        r = c.get(f"{BASE}/learning-plans/{plan_id}", headers=h)
        lesson_id = r.json()["data"]["lessons"][0]["id"]
        r = c.post(f"{BASE}/lessons/{lesson_id}/start", headers=h)
        assert r.json()["data"]["status"] == "in_progress"

        r = c.get(f"{BASE}/lessons/{lesson_id}", headers=h)
        lesson = r.json()["data"]
        assert lesson["content_json"]["vocabulary"]
        choice = next(e for e in lesson["exercises"] if e["exercise_type"] == "choice")
        r = c.post(
            f"{BASE}/exercises/{choice['id']}/submit",
            json={"answer_json": {"selected": choice["content_json"]["correct_index"]}},
            headers=h,
        )
        assert r.status_code == 201 and r.json()["data"]["response_correct"] is True
        writing = next(e for e in lesson["exercises"] if e["exercise_type"] == "writing")
        r = c.post(
            f"{BASE}/exercises/{writing['id']}/submit",
            json={"answer_text": "I deploy models on Ascend NPUs and optimize inference latency."},
            headers=h,
        )
        assert r.status_code == 201
        scores = r.json()["data"]["score_json"]
        assert len(scores) == 5
        print("✓ 练习提交（客观题 + AI 五维反馈）")

        r = c.post(f"{BASE}/lessons/{lesson_id}/complete", headers=h)
        assert r.json()["data"]["status"] == "completed"

        # 7. Dashboard
        r = c.get(f"{BASE}/dashboard/summary", headers=h)
        stats = r.json()["data"]["stats"]
        assert stats["lessons_completed"] >= 1 and stats["practice_count"] >= 2
        print("✓ Dashboard 聚合:", stats)
        print("\n端到端冒烟全部通过 ✅")


if __name__ == "__main__":
    main()
