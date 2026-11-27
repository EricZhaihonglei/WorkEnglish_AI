"""测试环境：SQLite + 本地存储 + EAGER 任务 + Mock LLM，无需 Docker。"""
from __future__ import annotations

import os
import tempfile
import uuid

# 必须在导入 app 之前设置环境变量
_TMP = tempfile.mkdtemp(prefix="wai_test_")
os.environ["APP_ENV"] = "test"
os.environ["APP_SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789abcdef"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP}/test.db"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["STORAGE_LOCAL_DIR"] = f"{_TMP}/storage"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["BACKEND_CORS_ORIGINS"] = "http://testclient"
os.environ["MAX_UPLOADS_PER_DAY"] = "50"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

import app.models  # noqa: F401 注册模型
from app.db.base import Base
from app.db.session import get_engine


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _setup_database():
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    from app.db.session import dispose_engine

    await dispose_engine()


@pytest_asyncio.fixture
async def client():
    from app.main import create_app

    app = create_app(lifespan_enabled=False)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def make_user(client):
    """注册并登录一个新用户，返回 (headers, data)。"""

    async def _make(email: str | None = None):
        email = email or f"{uuid.uuid4().hex[:10]}@test.dev"
        resp = await client.post("/api/v1/auth/register", json={"email": email, "password": "Passw0rd!123"})
        assert resp.status_code == 201, resp.text
        data = resp.json()["data"]
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        return headers, data

    return _make


@pytest_asyncio.fixture
async def project_with_document(client, make_user):
    """注册用户 → 建项目 → 上传 md 文档并等待解析完成。返回 dict 上下文。"""

    async def _make():
        headers, data = await make_user()
        r = await client.post(
            "/api/v1/projects",
            json={"name": "AI Model Deployment", "domain": "AI", "tech_stack": ["Ascend NPU", "Docker"]},
            headers=headers,
        )
        assert r.status_code == 201, r.text
        project = r.json()["data"]
        md = (
            "# InternVL2.5 Ascend NPU Adaptation\n\n"
            "This document describes the Model Deployment process on Ascend NPU devices.\n\n"
            "## Inference Latency\n\n"
            "We measured Inference Latency under different batch sizes. The operator compatibility "
            "check is mandatory before deployment. Root cause analysis showed memory consumption spikes.\n\n"
            "## Benchmarking\n\n"
            "Performance benchmarking uses 1000 samples. We reduced inference latency by 30%."
        )
        files = {"files": ("deployment.md", md.encode("utf-8"), "text/markdown")}
        r = await client.post(f"/api/v1/projects/{project['id']}/documents", files=files, headers=headers)
        assert r.status_code == 201, r.text
        payload = r.json()["data"]
        assert payload["duplicates"] == []
        doc = payload["documents"][0]
        job = payload["jobs"][0]
        # EAGER 模式：后台任务在请求周期内完成，主动查询最新状态
        r = await client.get(f"/api/v1/documents/{doc['id']}/status", headers=headers)
        assert r.status_code == 200
        doc_status = r.json()["data"]
        assert doc_status["status"] == "completed", doc_status
        r = await client.get(f"/api/v1/jobs/{job['id']}", headers=headers)
        assert r.json()["data"]["status"] == "completed", r.text
        r = await client.get(f"/api/v1/documents/{doc['id']}", headers=headers)
        doc = r.json()["data"]
        return {"headers": headers, "user": data, "project": project, "document": doc, "job": r.json() and payload["jobs"][0]}

    return _make
