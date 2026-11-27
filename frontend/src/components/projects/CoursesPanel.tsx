"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Button, Card, EmptyState, Label, Select, Spinner } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import { ENGLISH_LEVELS, LEARNING_GOALS, type DocumentItem, type Job, type Plan, type Project } from "@/lib/types";

export function CoursesPanel({ project }: { project: Project }) {
  const qc = useQueryClient();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [goal, setGoal] = useState("project_presentation");
  const [level, setLevel] = useState("intermediate");
  const [minutes, setMinutes] = useState("12");

  const { data: docs } = useQuery({
    queryKey: ["documents", project.id],
    queryFn: async () => (await request<DocumentItem[]>(`/projects/${project.id}/documents?page_size=100`)).data,
  });
  const { data: plans, isLoading } = useQuery({
    queryKey: ["plans", project.id],
    queryFn: async () => (await request<Plan[]>(`/learning-plans?project_id=${project.id}`)).data,
  });

  const completedDocs = (docs || []).filter((d) => d.status === "completed");

  const generate = useMutation({
    mutationFn: async () => {
      const { data } = await request<Job>("/learning-plans/generate", {
        method: "POST",
        json: {
          project_id: project.id,
          document_ids: completedDocs.map((d) => d.id),
          learning_goal: goal,
          english_level: level,
          minutes_per_lesson: Number(minutes),
        },
      });
      return data;
    },
    onSuccess: (j) => {
      setJob(j);
      void pollJob(j.id);
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "生成失败"),
  });

  const pollJob = async (jobId: string) => {
    for (let i = 0; i < 240; i++) {
      await new Promise((r) => setTimeout(r, 1500));
      const { data } = await request<Job>(`/jobs/${jobId}`);
      setJob(data);
      if (data.status === "completed" || data.status === "failed") break;
    }
    qc.invalidateQueries({ queryKey: ["plans", project.id] });
  };

  const generating = !!job && (job.status === "queued" || job.status === "running");

  return (
    <div className="space-y-4">
      <Card>
        <h2 className="text-sm font-semibold text-slate-700">生成新课程计划</h2>
        <p className="mt-1 text-xs text-slate-400">
          基于已解析的 {completedDocs.length} 份资料生成。生成过程按“大纲 → 逐课”分步调用 AI，单课失败不影响其他课。
        </p>
        {!project.has_ai_summary && (
          <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-700">
            建议先在“项目概览”完成 AI 项目理解，课程会更贴合项目上下文。
          </p>
        )}
        {completedDocs.length === 0 && (
          <p className="mt-2 text-xs text-slate-400">请先上传并等待至少一份资料解析完成。</p>
        )}
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <div>
            <Label>学习目标</Label>
            <Select value={goal} onChange={(e) => setGoal(e.target.value)}>
              {LEARNING_GOALS.map((g) => (
                <option key={g.value} value={g.value}>
                  {g.label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label>英语等级</Label>
            <Select value={level} onChange={(e) => setLevel(e.target.value)}>
              {ENGLISH_LEVELS.map((l) => (
                <option key={l.value} value={l.value}>
                  {l.label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label>每节课时长</Label>
            <Select value={minutes} onChange={(e) => setMinutes(e.target.value)}>
              {["8", "10", "12", "15", "20"].map((m) => (
                <option key={m} value={m}>
                  {m} 分钟
                </option>
              ))}
            </Select>
          </div>
        </div>
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
        <Button
          className="mt-3"
          disabled={completedDocs.length === 0 || generating}
          loading={generate.isPending || generating}
          onClick={() => generate.mutate()}
        >
          {generating ? `生成中 ${job?.progress ?? 0}%` : "生成课程计划"}
        </Button>
        {generating && <Spinner label={`AI 正在生成课程（${job?.progress ?? 0}%），请勿关闭页面…`} />}
        {job?.status === "failed" && <p className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">生成失败：{job.error_message}</p>}
      </Card>

      {isLoading ? (
        <Spinner />
      ) : !plans || plans.length === 0 ? (
        <EmptyState title="还没有课程计划" hint="选择学习目标与难度后生成；同一资料在不同目标下会生成不同侧重的课程。" />
      ) : (
        plans.map((p) => (
          <Card key={p.id}>
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-800">{p.title}</h3>
                <p className="mt-1 text-xs text-slate-400">
                  {LEARNING_GOALS.find((g) => g.value === p.learning_goal)?.label} ·{" "}
                  {ENGLISH_LEVELS.find((l) => l.value === p.english_level)?.label} · 约 {p.estimated_minutes} 分钟
                </p>
              </div>
              <Link href={`/courses/${p.id}`} className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs text-white hover:bg-brand-700">
                进入课程
              </Link>
            </div>
          </Card>
        ))
      )}
    </div>
  );
}
