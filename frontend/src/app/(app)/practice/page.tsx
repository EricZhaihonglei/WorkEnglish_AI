"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { ResultView, TYPE_ZH } from "@/components/lessons/ExerciseRunner";
import { Badge, Card, EmptyState, ErrorState, Spinner } from "@/components/ui";
import { request } from "@/lib/api";
import type { RecordItem } from "@/lib/types";

function averageScore(record: RecordItem): number | null {
  if (!record.score_json || record.response_correct !== null) return null;
  const scores = Object.values(record.score_json)
    .filter((v) => v && v.score !== null && v.score !== undefined)
    .map((v) => v.score as number);
  if (scores.length === 0) return null;
  return Math.round((scores.reduce((sum, s) => sum + s, 0) / scores.length) * 10) / 10;
}

export default function PracticePage() {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["practice-records"],
    queryFn: async () => (await request<RecordItem[]>("/practice/records?page_size=50")).data,
  });

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <h1 className="text-xl font-bold text-slate-900">练习记录</h1>
        <p className="mt-1 text-sm text-slate-500">按提交时间倒序查看每次练习的答案与 AI 反馈。</p>
      </div>

      {isLoading && <Spinner />}
      {error && <ErrorState message={(error as Error).message} onRetry={() => refetch()} />}
      {data && data.length === 0 && (
        <EmptyState
          title="还没有练习记录"
          hint="完成一次课程练习后，答案与 AI 反馈会保存在这里。"
          action={
            <Link href="/courses" className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700">
              查看英语课程
            </Link>
          }
        />
      )}

      {data?.map((record) => {
        const open = expandedId === record.id;
        const avg = averageScore(record);
        const typeLabel = TYPE_ZH[record.exercise_type || ""] || record.exercise_type || "练习";
        return (
          <Card key={record.id} className="space-y-3">
            <button
              type="button"
              className="flex w-full items-start justify-between gap-3 text-left"
              onClick={() => setExpandedId(open ? null : record.id)}
              aria-expanded={open}
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="brand">{typeLabel}</Badge>
                  {record.response_correct !== null && record.response_correct !== undefined ? (
                    <Badge tone={record.response_correct ? "green" : "red"}>
                      {record.response_correct ? "回答正确" : "回答不正确"}
                    </Badge>
                  ) : (
                    avg !== null && <Badge tone={avg >= 4 ? "green" : avg >= 3 ? "amber" : "red"}>平均 {avg}/5</Badge>
                  )}
                </div>
                <p className="mt-2 truncate text-sm text-slate-600">
                  {record.answer_text || (record.exercise_type === "choice" ? "（选择题作答）" : "（无答案文本）")}
                </p>
                <p className="mt-1 text-xs text-slate-400">{new Date(record.submitted_at).toLocaleString("zh-CN")}</p>
              </div>
              <span className="shrink-0 pt-1 text-xs text-brand-600">{open ? "收起" : "展开详情"}</span>
            </button>

            {open && (
              <div className="space-y-3 border-t border-slate-100 pt-3">
                <div>
                  <p className="text-xs font-semibold text-slate-500">我的答案</p>
                  <p className="mt-1 whitespace-pre-wrap rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
                    {record.answer_text || "（无答案文本）"}
                  </p>
                </div>
                <ResultView record={record} />
                {(record.model_name || record.prompt_version) && (
                  <p className="text-[11px] text-slate-400">
                    评价模型：{record.model_name || "未知"} · Prompt：{record.prompt_version || "未知"}
                  </p>
                )}
              </div>
            )}
          </Card>
        );
      })}
    </div>
  );
}
