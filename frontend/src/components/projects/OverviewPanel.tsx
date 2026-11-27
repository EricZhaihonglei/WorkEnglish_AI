"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button, Card, Spinner } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import type { AnalysisSummary, Job, Project } from "@/lib/types";

interface Props {
  project: Project;
}

export function OverviewPanel({ project }: Props) {
  const qc = useQueryClient();
  const [job, setJob] = useState<Job | null>(null);
  const [editing, setEditing] = useState(false);
  const [editedTitle, setEditedTitle] = useState("");
  const [editedSummary, setEditedSummary] = useState("");
  const [error, setError] = useState<string | null>(null);

  const summary = project.ai_summary;

  const analyze = useMutation({
    mutationFn: async () => {
      const { data } = await request<Job>(`/projects/${project.id}/analyze`, { method: "POST" });
      return data;
    },
    onSuccess: (j) => {
      setJob(j);
      void pollJob(j.id);
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "触发失败"),
  });

  const pollJob = async (jobId: string) => {
    for (let i = 0; i < 120; i++) {
      await new Promise((r) => setTimeout(r, 1500));
      const { data } = await request<Job>(`/jobs/${jobId}`);
      setJob(data);
      if (data.status === "completed" || data.status === "failed") break;
    }
    qc.invalidateQueries({ queryKey: ["project", project.id] });
  };

  const saveSummary = useMutation({
    mutationFn: async () => {
      if (!summary) throw new Error("no summary");
      const data = {
        ...summary.data,
        project_title: editedTitle || summary.data.project_title,
        project_summary_zh: editedSummary,
      };
      await request(`/projects/${project.id}/ai-summary`, {
        method: "PATCH",
        json: { expected_version: project.ai_summary_version, ai_summary: data },
      });
    },
    onSuccess: () => {
      setEditing(false);
      qc.invalidateQueries({ queryKey: ["project", project.id] });
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "保存失败"),
  });

  const analyzeRunning = !!job && (job.status === "queued" || job.status === "running");

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-700">AI 项目理解</h2>
          {!summary && (
            <Button size="sm" loading={analyze.isPending || analyzeRunning} disabled={analyzeRunning} onClick={() => analyze.mutate()}>
              {analyzeRunning ? `分析中 ${job?.progress ?? 0}%` : "触发项目理解"}
            </Button>
          )}
        </div>
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
        {!summary && !analyzeRunning && (
          <p className="mt-2 text-xs text-slate-400">
            触发后 AI 将基于已解析的文档提取项目背景、技术栈、主题与挑战，并附来源引用。请先在“工作资料”页上传并等待解析完成。
          </p>
        )}
        {analyzeRunning && <Spinner label={`AI 正在分析项目（${job?.progress ?? 0}%）…`} />}
        {job?.status === "failed" && (
          <p className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">分析失败：{job.error_message}</p>
        )}
        {summary && !editing && (
          <div className="mt-3 space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <span>模型：{summary.generated_by}</span>
              <span>· 引用 {summary.citation_stats.verified}/{summary.citation_stats.total} 已验证</span>
              {summary.edited_by === "user" && <span className="text-emerald-600">· 用户已编辑</span>}
            </div>
            <h3 className="text-base font-bold text-slate-900">{summary.data.project_title}</h3>
            <p className="text-sm text-slate-600">{summary.data.project_summary_zh}</p>
            <p className="text-xs italic text-slate-400">{summary.data.project_summary_en}</p>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setEditedTitle(summary.data.project_title);
                  setEditedSummary(summary.data.project_summary_zh);
                  setEditing(true);
                }}
              >
                编辑摘要
              </Button>
              <Button size="sm" variant="ghost" disabled={analyzeRunning} loading={analyze.isPending || analyzeRunning} onClick={() => analyze.mutate()}>
                重新分析
              </Button>
            </div>
          </div>
        )}
        {summary && editing && (
          <div className="mt-3 space-y-3">
            <input
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={editedTitle}
              onChange={(e) => setEditedTitle(e.target.value)}
            />
            <textarea
              className="h-28 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={editedSummary}
              onChange={(e) => setEditedSummary(e.target.value)}
            />
            <div className="flex gap-2">
              <Button size="sm" loading={saveSummary.isPending} onClick={() => saveSummary.mutate()}>
                保存（版本 {project.ai_summary_version} → {project.ai_summary_version + 1}）
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
                取消
              </Button>
            </div>
          </div>
        )}
      </Card>
      {summary && <SummarySections summary={summary} />}
    </div>
  );
}

function SummarySections({ summary }: { summary: AnalysisSummary }) {
  const d = summary.data;
  const section = (
    title: string,
    items: { name: string; description_zh: string; evidence: { verified: boolean | null }[] }[],
    emptyZh: string
  ) => (
    <Card>
      <h3 className="text-sm font-semibold text-slate-700">{title}</h3>
      {items.length === 0 ? (
        <p className="mt-2 text-xs text-slate-400">{emptyZh}</p>
      ) : (
        <ul className="mt-2 space-y-2">
          {items.map((item, i) => (
            <li key={i} className="text-xs">
              <span className="font-medium text-slate-700">{item.name}</span>
              {item.description_zh && <span className="text-slate-500"> — {item.description_zh}</span>}
              {item.evidence.length > 0 && (
                <span className="ml-2 text-[10px] text-emerald-600">
                  来源 {item.evidence.length} 条
                  {item.evidence.every((e) => e.verified) ? "（已验证）" : "（含未验证）"}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {section("技术栈", d.technologies, "资料中未识别到明确技术栈")}
      {section("主要主题", d.topics, "资料中未识别到主题")}
      {section("技术挑战", d.challenges, "资料未明确记载")}
      {section("解决方案", d.solutions, "资料未明确记载")}
      {section("项目成果（仅展示有来源依据的内容）", d.outcomes, "资料未明确记载，系统不会编造成果")}
      <Card>
        <h3 className="text-sm font-semibold text-slate-700">不确定 / 待确认</h3>
        {d.unknowns.length === 0 ? (
          <p className="mt-2 text-xs text-slate-400">无</p>
        ) : (
          <ul className="mt-2 list-disc pl-4 text-xs text-amber-600">
            {d.unknowns.map((u, i) => (
              <li key={i}>{u}</li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
