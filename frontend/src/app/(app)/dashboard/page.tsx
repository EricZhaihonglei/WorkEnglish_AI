"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { useAuth } from "@/components/providers";
import { Card, ErrorState, Spinner, StatusBadge } from "@/components/ui";
import { request } from "@/lib/api";
import { STATUS_ZH, type DashboardSummary } from "@/lib/types";

export default function DashboardPage() {
  const { profile } = useAuth();
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard"],
    queryFn: async () => (await request<DashboardSummary>("/dashboard/summary")).data,
    refetchInterval: 15000,
  });

  if (isLoading) return <Spinner />;
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />;
  if (!data) return null;

  const { stats, resume_task, recommended_task, recent_records, recent_documents } = data;
  const isNew = stats.projects === 0 && stats.documents_completed === 0 && stats.practice_count === 0;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          你好，{profile?.display_name || "同学"} 👋
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          {isNew ? "从创建第一个学习项目开始，让 AI 基于你的真实工作资料生成英语课程。" : "继续今天的学习任务，保持连续性最重要。"}
        </p>
      </div>

      {isNew ? (
        <Card className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-slate-700">三步开始：创建项目 → 上传资料 → 生成课程</p>
            <p className="mt-1 text-xs text-slate-400">支持 PDF / Word / PPT / TXT / Markdown，资料默认私有。</p>
          </div>
          <Link href="/projects" className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700">
            新建项目
          </Link>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {resume_task && (
            <Card>
              <p className="text-xs text-slate-400">继续学习</p>
              <p className="mt-1 text-sm font-medium text-slate-800">{resume_task.plan_title} · {resume_task.lesson_title}</p>
              <Link href={`/lessons/${resume_task.lesson_id}`} className="mt-3 inline-block rounded-lg bg-brand-600 px-4 py-1.5 text-xs text-white hover:bg-brand-700">
                继续学习（约 {resume_task.estimated_minutes} 分钟）
              </Link>
            </Card>
          )}
          {recommended_task && (
            <Card>
              <p className="text-xs text-slate-400">推荐下一步</p>
              <p className="mt-1 text-sm font-medium text-slate-800">{recommended_task.plan_title} · {recommended_task.lesson_title}</p>
              <Link href={`/lessons/${recommended_task.lesson_id}`} className="mt-3 inline-block rounded-lg border border-slate-300 px-4 py-1.5 text-xs hover:bg-slate-100">
                开始新课程
              </Link>
            </Card>
          )}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {[
          ["项目", stats.projects],
          ["已解析资料", stats.documents_completed],
          ["课程计划", stats.plans],
          ["完成课程", stats.lessons_completed],
          ["练习次数", stats.practice_count],
        ].map(([label, value]) => (
          <Card key={label as string} className="text-center">
            <p className="text-2xl font-bold text-brand-600">{value as number}</p>
            <p className="mt-1 text-xs text-slate-400">{label as string}</p>
          </Card>
        ))}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <p className="mb-3 text-sm font-semibold text-slate-700">最近学习记录</p>
          {recent_records.length === 0 ? (
            <p className="text-xs text-slate-400">还没有练习记录，完成一次练习后会出现在这里。</p>
          ) : (
            <ul className="space-y-2">
              {recent_records.map((r) => (
                <li key={r.id} className="flex items-center justify-between text-xs">
                  <span className="truncate text-slate-600">{r.answer_text || r.exercise_type}</span>
                  <span className="ml-2 shrink-0 text-slate-400">{new Date(r.submitted_at).toLocaleString("zh-CN")}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <p className="mb-3 text-sm font-semibold text-slate-700">最近上传资料</p>
          {recent_documents.length === 0 ? (
            <p className="text-xs text-slate-400">还没有上传资料。</p>
          ) : (
            <ul className="space-y-2">
              {recent_documents.map((d) => (
                <li key={d.id} className="flex items-center justify-between text-xs">
                  <Link href={`/projects/${d.project_id}`} className="truncate">
                    {d.original_filename}
                  </Link>
                  <StatusBadge status={d.status} zh={STATUS_ZH[d.status] || d.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
