"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Card, ErrorState, Spinner } from "@/components/ui";
import { request } from "@/lib/api";
import { ENGLISH_LEVELS, LEARNING_GOALS, type Plan } from "@/lib/types";

export default function CoursesPage() {
  const { data: plans, isLoading, error, refetch } = useQuery({
    queryKey: ["plans"],
    queryFn: async () => (await request<Plan[]>("/learning-plans?page_size=50")).data,
  });

  if (isLoading) return <Spinner />;
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />;
  if (!plans || plans.length === 0)
    return (
      <div className="mx-auto max-w-3xl">
        <h1 className="text-xl font-bold text-slate-900">英语课程</h1>
        <Card className="mt-5 text-center text-sm text-slate-500">
          还没有课程计划。到<a href="/projects" className="mx-1 text-brand-600">项目</a>里上传资料并生成课程吧。
        </Card>
      </div>
    );

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h1 className="text-xl font-bold text-slate-900">英语课程</h1>
      {plans.map((p) => (
        <Card key={p.id} className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-800">{p.title}</h2>
            <p className="mt-1 text-xs text-slate-400">
              {LEARNING_GOALS.find((g) => g.value === p.learning_goal)?.label} ·{" "}
              {ENGLISH_LEVELS.find((l) => l.value === p.english_level)?.label}
            </p>
          </div>
          <Link href={`/courses/${p.id}`} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs hover:bg-slate-100">
            查看课程
          </Link>
        </Card>
      ))}
    </div>
  );
}
