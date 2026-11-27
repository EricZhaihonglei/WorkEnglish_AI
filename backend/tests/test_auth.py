"""认证与档案测试（阶段 1）。"""
from __future__ import annotations


async def test_health(client):
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["data"]["database"] == "ok"


async def test_register_login_me(client, make_user):
    headers, data = await make_user()
    assert data["access_token"]
    assert data["profile"]["onboarding_completed"] is False

    r = await client.get("/api/v1/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["data"]["user"]["email"].endswith("@test.dev")


async def test_me_requires_auth(client):
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "NOT_AUTHENTICATED"


async def test_login_wrong_password(client, make_user):
    headers, data = await make_user()
    email = data["user"]["email"]
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "INVALID_CREDENTIALS"


async def test_register_duplicate_email(client, make_user):
    _, data = await make_user()
    r = await client.post("/api/v1/auth/register", json={"email": data["user"]["email"], "password": "Passw0rd!123"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_TAKEN"


async def test_refresh_rotation_and_reuse_detection(client, make_user):
    _, data = await make_user()
    # 取当前 refresh cookie
    old_cookie = client.cookies.get("we_refresh")
    assert old_cookie
    r = await client.post("/api/v1/auth/refresh")
    assert r.status_code == 200
    new_access = r.json()["data"]["access_token"]
    assert new_access
    # 旧 refresh token 已被轮换吊销：手动回放旧 cookie 应 401
    client.cookies.set("we_refresh", old_cookie)
    r = await client.post("/api/v1/auth/refresh")
    assert r.status_code == 401


async def test_logout_invalidates_refresh(client, make_user):
    await make_user()
    r = await client.post("/api/v1/auth/logout")
    assert r.status_code == 200
    r = await client.post("/api/v1/auth/refresh")
    assert r.status_code == 401


async def test_password_change_revokes_sessions(client, make_user):
    _, data = await make_user()
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    r = await client.post(
        "/api/v1/auth/password/change",
        json={"old_password": "Passw0rd!123", "new_password": "NewPass0rd!456"},
        headers=headers,
    )
    assert r.status_code == 200
    # refresh token 已全部吊销
    r = await client.post("/api/v1/auth/refresh")
    assert r.status_code == 401
    # 新密码可登录
    r = await client.post("/api/v1/auth/login", json={"email": data["user"]["email"], "password": "NewPass0rd!456"})
    assert r.status_code == 200


async def test_profile_update_and_onboarding(client, make_user):
    headers, _ = await make_user()
    r = await client.put(
        "/api/v1/profile",
        json={"job_role": "AI 应用开发工程师", "english_level": "intermediate", "primary_goal": "project_presentation"},
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["data"]["job_role"] == "AI 应用开发工程师"
    r = await client.post("/api/v1/profile/onboarding/complete", headers=headers)
    assert r.status_code == 200
    r = await client.get("/api/v1/auth/me", headers=headers)
    assert r.json()["data"]["profile"]["onboarding_completed"] is True


async def test_invalid_english_level_rejected(client, make_user):
    headers, _ = await make_user()
    r = await client.put("/api/v1/profile", json={"english_level": "native"}, headers=headers)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
