"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { CoursesPanel } from "@/components/projects/CoursesPanel";
import { DocumentsPanel } from "@/components/projects/DocumentsPanel";
import { OverviewPanel } from "@/components/projects/OverviewPanel";
import { ErrorState, Spinner } from "@/components/ui";
import { request } from "@/lib/api";
import type { Project } from "@/lib/types";

const TABS = [
  { key: "overview", label: "项目概览" },
  { key: "documents", label: "工作资料" },
  { key: "courses", label: "英语课程" },
] as const;

export default function ProjectDetailPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params.projectId;
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("documents");

  const { data: project, isLoading, error, refetch } = useQuery({
    queryKey: ["project", projectId],
    queryFn: async () => (await request<Project>(`/projects/${projectId}`)).data,
  });

  if (isLoading) return <Spinner />;
  if (error || !project) return <ErrorState message={(error as Error)?.message || "项目不存在"} onRetry={() => refetch()} />;

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div>
        <Link href="/projects" className="text-xs text-slate-400 hover:underline">
          ← 我的项目
        </Link>
        <h1 className="mt-1 text-xl font-bold text-slate-900">{project.name}</h1>
        <p className="mt-1 text-sm text-slate-500">{project.description || "暂无简介"}</p>
      </div>

      <div className="flex gap-1 border-b border-slate-200">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`px-4 py-2 text-sm ${
              tab === t.key ? "border-b-2 border-brand-600 font-medium text-brand-700" : "text-slate-500 hover:text-slate-700"
            }`}
          >
            {t.label}
            {t.key === "courses" && project.lesson_count ? `（${project.lesson_count} 课）` : ""}
          </button>
        ))}
      </div>

      {tab === "overview" && <OverviewPanel project={project} />}
      {tab === "documents" && <DocumentsPanel project={project} />}
      {tab === "courses" && <CoursesPanel project={project} />}
    </div>
  );
}
