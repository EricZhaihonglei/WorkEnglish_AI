"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { Badge, Card, EmptyState, ErrorState, Spinner } from "@/components/ui";
import { request } from "@/lib/api";
import type { AnalyticsOverview, AnalyticsProgress, AnalyticsTrends } from "@/lib/types";

const DIM_ZH: Record<string, string> = {
  task_completion: "任务完成度",
  technical_accuracy: "技术准确性",
  grammar_accuracy: "语法准确性",
  naturalness: "自然度",
  technical_vocabulary: "专业词汇",
};

export default function ReportsPage() {
  const overview = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: async () => (await request<AnalyticsOverview>("/analytics/overview")).data,
  });
  const trends = useQuery({
    queryKey: ["analytics-trends"],
    queryFn: async () => (await request<AnalyticsTrends>("/analytics/trends?days=30")).data,
  });
  const progress = useQuery({
    queryKey: ["analytics-progress"],
    queryFn: async () => (await request<AnalyticsProgress>("/analytics/progress")).data,
  });
  const weaknesses = useQuery({
    queryKey: ["analytics-weaknesses"],
    queryFn: async () => (await request<{ items: { issue: string; count: number }[]; has_data: boolean }>("/analytics/weaknesses")).data,
  });

  const isLoading = overview.isLoading || trends.isLoading || progress.isLoading;
  const error = overview.error || trends.error || progress.error;
  const data = overview.data;

  if (isLoading) return <Spinner />;
  if (error) return <ErrorState message={(error as Error).message} />;

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">学习报告</h1>
        <p className="mt-1 text-sm text-slate-500">
          统计口径：全部数字从练习记录、课程进度、词库与复习记录实时复算；无数据时不展示图表。
        </p>
      </div>

      {data && !data.has_data ? (
        <EmptyState
          title="还没有学习数据"
          hint="完成课程、练习或添加词汇后，这里会显示你的学习趋势与能力分布。"
          action={<Link href="/projects" className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700">去创建项目</Link>}
        />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {[
              ["完成课程", `${data?.stats.lessons_completed || 0} / ${data?.stats.lessons_total || 0}`],
              ["练习次数", data?.stats.practice_count || 0],
              ["场景对话", data?.stats.conversations_completed || 0],
              ["掌握词汇", data?.stats.vocabulary_mastered || 0],
            ].map(([label, value]) => (
              <Card key={label as string} className="text-center">
                <p className="text-2xl font-bold text-brand-600">{value as string | number}</p>
                <p className="mt-1 text-xs text-slate-400">{label as string}</p>
              </Card>
            ))}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <p className="mb-3 text-sm font-semibold text-slate-700">近 30 天练习趋势</p>
              {trends.data && trends.data.has_data ? (
                <div className="flex h-32 items-end gap-1">
                  {trends.data.series.map((point) => {
                    const max = Math.max(1, ...trends.data.series.map((p) => p.count));
                    return (
                      <div key={point.date} className="group flex flex-1 flex-col items-center justify-end" title={`${point.date}: ${point.count} 次`}>
                        <div className="w-full rounded-t bg-brand-500" style={{ height: `${Math.max(2, (point.count / max) * 100)}%` }} />
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-xs text-slate-400">近 30 天没有练习记录。</p>
              )}
              <p className="mt-2 text-xs text-slate-400">按 UTC 日期统计 practice_records 提交次数。</p>
            </Card>

            <Card>
              <p className="mb-3 text-sm font-semibold text-slate-700">五维能力分布</p>
              {data && Object.keys(data.dimensions).length > 0 ? (
                <div className="space-y-2">
                  {Object.entries(data.dimensions).map(([key, score]) => (
                    <div key={key} className="flex items-center gap-2">
                      <span className="w-24 shrink-0 text-xs text-slate-500">{DIM_ZH[key] || key}</span>
                      <div className="h-2 flex-1 rounded-full bg-slate-100">
                        <div className="h-2 rounded-full bg-brand-500" style={{ width: `${((score || 0) / 5) * 100}%` }} />
                      </div>
                      <span className="w-8 text-right text-xs text-slate-600">{score ?? "—"}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">还没有主观题评分，无法计算五维均分。</p>
              )}
              <p className="mt-2 text-xs text-slate-400">取所有已评估主观题的 0~5 分平均值；无数据不评分。</p>
            </Card>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <p className="mb-3 text-sm font-semibold text-slate-700">课程进度</p>
              {progress.data?.courses.length ? (
                <ul className="space-y-2">
                  {progress.data.courses.map((c) => (
                    <li key={c.plan_id} className="flex items-center justify-between text-xs">
                      <span className="truncate text-slate-600">{c.title}</span>
                      <Badge tone={c.total > 0 && c.completed === c.total ? "green" : "slate"}>
                        {c.completed} / {c.total}
                      </Badge>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400">还没有课程计划。</p>
              )}
            </Card>

            <Card>
              <p className="mb-3 text-sm font-semibold text-slate-700">词汇掌握情况</p>
              {progress.data && Object.keys(progress.data.vocabulary_mastery).length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {Object.entries(progress.data.vocabulary_mastery).map(([status, count]) => (
                    <Badge key={status}>{status}：{count}</Badge>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">词库还没有内容。</p>
              )}
              {progress.data?.reviews_due && (
                <p className="mt-3 text-xs text-amber-600">有词汇待复习，<Link href="/vocabulary">前往词库 →</Link></p>
              )}
            </Card>
          </div>

          <Card>
            <p className="mb-3 text-sm font-semibold text-slate-700">常见错误</p>
            {weaknesses.data?.has_data ? (
              <ul className="space-y-2">
                {weaknesses.data.items.map((item) => (
                  <li key={item.issue} className="flex items-center justify-between text-xs">
                    <span className="text-slate-600">{item.issue}</span>
                    <Badge tone="amber">{item.count} 次</Badge>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-slate-400">暂无汇总的常见错误。</p>
            )}
            <p className="mt-2 text-xs text-slate-400">统计口径：主观题反馈中 critical_errors 的出现次数。</p>
          </Card>
        </>
      )}
    </div>
  );
}
