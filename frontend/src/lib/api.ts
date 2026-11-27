"use client";

// API 客户端：统一响应格式 {data, meta, error}；401 时用 Refresh Cookie 自动重试一次（A1 决策）。
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

let accessToken: string | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export class ApiError extends Error {
  code: string;
  status: number;
  details: Record<string, unknown>;

  constructor(code: string, message: string, status: number, details: Record<string, unknown> = {}) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

interface RequestOptions {
  method?: string;
  json?: unknown;
  form?: FormData;
  skipAuth?: boolean;
  _retried?: boolean;
}

async function refreshAccessToken(): Promise<string | null> {
  const res = await fetch(`${BASE}/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) return null;
  const body = await res.json();
  accessToken = body.data.access_token;
  return accessToken;
}

export async function request<T = unknown>(path: string, opts: RequestOptions = {}): Promise<{ data: T; meta: Record<string, unknown> }> {
  const { method = "GET", json, form, skipAuth } = opts;
  const headers: Record<string, string> = {};
  if (json !== undefined) headers["Content-Type"] = "application/json";
  if (accessToken && !skipAuth) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${BASE}${path}`, {
    method,
    headers,
    credentials: "include",
    body: form ? form : json !== undefined ? JSON.stringify(json) : undefined,
  });

  if (res.status === 401 && !skipAuth && !opts._retried) {
    const token = await refreshAccessToken();
    if (token) {
      return request<T>(path, { ...opts, _retried: true });
    }
  }

  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = body?.error || {};
    throw new ApiError(err.code || "UNKNOWN", err.message || `请求失败（${res.status}）`, res.status, err.details || {});
  }
  return { data: body.data, meta: body.meta || {} };
}

export async function login(email: string, password: string): Promise<AuthPayloadResponse> {
  const { data } = await request<AuthPayloadResponse>("/auth/login", { method: "POST", json: { email, password } });
  setAccessToken(data.access_token);
  return data;
}

export async function register(email: string, password: string, display_name?: string): Promise<AuthPayloadResponse> {
  const { data } = await request<AuthPayloadResponse>("/auth/register", { method: "POST", json: { email, password, display_name } });
  setAccessToken(data.access_token);
  return data;
}

export async function logout() {
  try {
    await request("/auth/logout", { method: "POST" });
  } finally {
    setAccessToken(null);
  }
}

export async function tryRestoreSession(): Promise<AuthPayloadResponse | null> {
  const token = await refreshAccessToken();
  if (!token) return null;
  const { data } = await request<AuthPayloadResponse>("/auth/me");
  return data;
}

interface AuthPayloadResponse {
  access_token: string;
  user: import("./types").User;
  profile: import("./types").Profile;
}
