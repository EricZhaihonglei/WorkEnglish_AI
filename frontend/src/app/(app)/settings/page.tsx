"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/providers";
import { Button, Card, FieldError, Input, Label, Select } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import { ENGLISH_LEVELS, LEARNING_GOALS, type Profile } from "@/lib/types";

export default function SettingsPage() {
  const { profile, setAuth, user, clearAuth } = useAuth();
  const qc = useQueryClient();
  const router = useRouter();
  const [form, setForm] = useState({
    display_name: profile?.display_name || "",
    job_role: profile?.job_role || "",
    english_level: profile?.english_level || "intermediate",
    primary_goal: profile?.primary_goal || "project_presentation",
  });
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [pwMessage, setPwMessage] = useState<string | null>(null);
  const [pwError, setPwError] = useState<string | null>(null);
  const [showDelete, setShowDelete] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState("");

  const save = useMutation({
    mutationFn: async () => {
      const { data } = await request<Profile>("/profile", { method: "PUT", json: form });
      return data;
    },
    onSuccess: (data) => {
      if (user) setAuth(user, data);
      setSaved(true);
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "保存失败"),
  });

  const changePassword = useMutation({
    mutationFn: async () => {
      await request("/auth/password/change", { method: "POST", json: { old_password: oldPassword, new_password: newPassword } });
    },
    onSuccess: () => {
      setPwMessage("密码已更新，请重新登录（会话已全部吊销）。");
      setPwError(null);
    },
    onError: (e) => setPwError(e instanceof ApiError ? e.message : "修改失败"),
  });

  const deleteAccount = useMutation({
    mutationFn: async () => {
      await request("/profile/account", { method: "DELETE", json: { confirmation: deleteConfirm } });
    },
    onSuccess: () => {
      clearAuth();
      router.replace("/login");
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "删除失败"),
  });

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <h1 className="text-xl font-bold text-slate-900">个人设置</h1>

      <Card className="space-y-4">
        <h2 className="text-sm font-semibold text-slate-700">学习档案</h2>
        <div>
          <Label>昵称</Label>
          <Input value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
        </div>
        <div>
          <Label>技术岗位 / 方向</Label>
          <Input value={form.job_role} onChange={(e) => setForm({ ...form, job_role: e.target.value })} />
        </div>
        <div>
          <Label>英语等级</Label>
          <Select value={form.english_level} onChange={(e) => setForm({ ...form, english_level: e.target.value })}>
            {ENGLISH_LEVELS.map((l) => (
              <option key={l.value} value={l.value}>
                {l.label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label>主要学习目标</Label>
          <Select value={form.primary_goal} onChange={(e) => setForm({ ...form, primary_goal: e.target.value })}>
            {LEARNING_GOALS.map((g) => (
              <option key={g.value} value={g.value}>
                {g.label}
              </option>
            ))}
          </Select>
        </div>
        {error && <FieldError message={error} />}
        {saved && <p className="text-xs text-emerald-600">已保存。</p>}
        <Button
          loading={save.isPending}
          onClick={() => {
            setSaved(false);
            setError(null);
            save.mutate();
          }}
        >
          保存
        </Button>
      </Card>

      <Card className="space-y-4">
        <h2 className="text-sm font-semibold text-slate-700">账号安全 · 修改密码</h2>
        <div>
          <Label>原密码</Label>
          <Input type="password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} />
        </div>
        <div>
          <Label>新密码（至少 8 位）</Label>
          <Input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
        </div>
        {pwError && <FieldError message={pwError} />}
        {pwMessage && <p className="text-xs text-emerald-600">{pwMessage}</p>}
        <Button
          variant="outline"
          loading={changePassword.isPending}
          disabled={!oldPassword || newPassword.length < 8}
          onClick={() => {
            setPwMessage(null);
            setPwError(null);
            changePassword.mutate();
          }}
        >
          修改密码（将退出所有会话）
        </Button>
      </Card>

      <Card className="space-y-2">
        <h2 className="text-sm font-semibold text-slate-700">数据与隐私</h2>
        <p className="text-xs text-slate-400">
          你可以随时删除单个资料、项目和学习记录。删除账号将停用账号并吊销全部会话，关联数据由管理员在备份后按运维流程清理。
          详见<a href="https://github.com/EricZhaihonglei/WorkEnglish_AI/blob/main/docs/PRIVACY_POLICY.md" target="_blank" rel="noreferrer" className="mx-1">隐私政策</a>。
        </p>
        {!showDelete ? (
          <Button variant="danger" size="sm" onClick={() => setShowDelete(true)}>删除账号</Button>
        ) : (
          <div className="space-y-2 rounded-lg border border-red-200 bg-red-50 p-3">
            <p className="text-xs text-red-700">此操作不可撤销。请输入 DELETE 确认删除账号：</p>
            <Input placeholder="输入 DELETE" value={deleteConfirm} onChange={(e) => setDeleteConfirm(e.target.value)} />
            <div className="flex gap-2">
              <Button variant="danger" size="sm" loading={deleteAccount.isPending} disabled={deleteConfirm !== "DELETE"} onClick={() => deleteAccount.mutate()}>
                确认删除
              </Button>
              <Button variant="ghost" size="sm" onClick={() => { setShowDelete(false); setDeleteConfirm(""); }}>取消</Button>
            </div>
            {error && <FieldError message={error} />}
          </div>
        )}
      </Card>
    </div>
  );
}
