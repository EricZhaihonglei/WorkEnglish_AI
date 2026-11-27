"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/providers";
import { Button, Card, Label, Select } from "@/components/ui";
import { request } from "@/lib/api";
import { ENGLISH_LEVELS, LEARNING_GOALS, type Profile, type User } from "@/lib/types";

export default function OnboardingPage() {
  const router = useRouter();
  const { profile, setAuth } = useAuth();
  const [jobRole, setJobRole] = useState("");
  const [level, setLevel] = useState("intermediate");
  const [goal, setGoal] = useState("project_presentation");
  const [minutes, setMinutes] = useState("20");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    setSaving(true);
    setError(null);
    try {
      const daily = Number(minutes) || null;
      await request("/profile", {
        method: "PUT",
        json: { job_role: jobRole, english_level: level, primary_goal: goal, daily_goal_minutes: daily },
      });
      await request("/profile/onboarding/complete", { method: "POST" });
      // 重新获取最新用户与档案，避免本地状态与后端不一致
      const me = await request<{ user: User; profile: Profile }>("/auth/me");
      setAuth(me.data.user, me.data.profile);
      router.replace("/dashboard");
    } catch (e) {
      setError(e instanceof Error ? e.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center px-6">
      <Card className="w-full max-w-md">
        <h1 className="text-lg font-bold text-slate-900">完善学习档案</h1>
        <p className="mt-1 text-xs text-slate-400">这些信息用于个性化你的课程难度与内容方向，之后可在“个人设置”中修改。</p>
        <div className="mt-5 space-y-4">
          <div>
            <Label>技术岗位 / 方向</Label>
            <Select value={jobRole} onChange={(e) => setJobRole(e.target.value)}>
              <option value="">请选择</option>
              <option value="AI 算法工程师">AI 算法工程师</option>
              <option value="AI 应用开发工程师">AI 应用开发工程师</option>
              <option value="后端工程师">后端工程师</option>
              <option value="运维/SRE">运维 / SRE</option>
              <option value="技术产品经理">技术产品经理</option>
              <option value="其他">其他</option>
            </Select>
          </div>
          <div>
            <Label>当前英语水平</Label>
            <Select value={level} onChange={(e) => setLevel(e.target.value)}>
              {ENGLISH_LEVELS.map((l) => (
                <option key={l.value} value={l.value}>
                  {l.label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label>主要学习目标</Label>
            <Select value={goal} onChange={(e) => setGoal(e.target.value)}>
              {LEARNING_GOALS.map((g) => (
                <option key={g.value} value={g.value}>
                  {g.label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label>每天可学习时间（分钟）</Label>
            <Select value={minutes} onChange={(e) => setMinutes(e.target.value)}>
              {["10", "15", "20", "30", "60"].map((m) => (
                <option key={m} value={m}>
                  {m} 分钟
                </option>
              ))}
            </Select>
          </div>
          {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">{error}</p>}
          <Button className="w-full" onClick={submit} loading={saving}>
            保存并进入学习首页
          </Button>
        </div>
      </Card>
    </main>
  );
}
