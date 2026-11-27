"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Card, ErrorState, Spinner, StatusBadge } from "@/components/ui";
import { request } from "@/lib/api";
import { ENGLISH_LEVELS, LEARNING_GOALS, STATUS_ZH, type Plan } from "@/lib/types";

export default function PlanDetailPage() {
  const params = useParams<{ planId: string }>();
  const planId = params.planId;
  const { data: plan, isLoading, error, refetch } = useQuery({
    queryKey: ["plan", planId],
    queryFn: async () => (await request<Plan>(`/learning-plans/${planId}`)).data,
  });

  if (isLoading) return <Spinner />;
  if (error || !plan) return <ErrorState message={(error as Error)?.message || "课程计划不存在"} onRetry={() => refetch()} />;

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <Link href={`/projects/${plan.project_id}`} className="text-xs text-slate-400 hover:underline">
          ← 返回项目
        </Link>
        <h1 className="mt-1 text-xl font-bold text-slate-900">{plan.title}</h1>
        <p className="mt-1 text-xs text-slate-500">
          {LEARNING_GOALS.find((g) => g.value === plan.learning_goal)?.label} ·{" "}
          {ENGLISH_LEVELS.find((l) => l.value === plan.english_level)?.label} · 共 {plan.lessons?.length ?? 0} 课 · 约{" "}
          {plan.estimated_minutes} 分钟
        </p>
      </div>

      <div className="space-y-3">
        {(plan.lessons || []).map((lesson) => (
          <Card key={lesson.id} className="flex items-center justify-between">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold text-brand-600">第 {lesson.order_index} 课</span>
                <StatusBadge status={lesson.status} zh={STATUS_ZH[lesson.status] || lesson.status} />
              </div>
              <p className="mt-1 text-sm font-medium text-slate-800">{lesson.title}</p>
              <p className="mt-0.5 text-xs text-slate-400">约 {lesson.estimated_minutes} 分钟</p>
            </div>
            <Link href={`/lessons/${lesson.id}`} className="rounded-lg bg-brand-600 px-4 py-2 text-xs text-white hover:bg-brand-700">
              {lesson.status === "completed" ? "复习本课" : lesson.status === "in_progress" ? "继续学习" : "开始学习"}
            </Link>
          </Card>
        ))}
      </div>
    </div>
  );
}
