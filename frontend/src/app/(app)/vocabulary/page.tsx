"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Badge, Button, Card, EmptyState, ErrorState, Input, Select, Spinner } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import { MASTERY_ZH, RATING_ZH, type ReviewSchedule, type VocabularyItem } from "@/lib/types";

const ITEM_TYPES = [
  { value: "technical_term", label: "专业术语" },
  { value: "work_expression", label: "工作表达" },
  { value: "general_vocabulary", label: "通用词汇" },
  { value: "phrase", label: "短语" },
];

export default function VocabularyPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"vocab" | "review">("vocab");
  const [q, setQ] = useState("");
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({ term: "", definition_zh: "", example_en: "", item_type: "technical_term" });
  const [error, setError] = useState<string | null>(null);

  const vocabQuery = useQuery({
    queryKey: ["vocabulary", q, favoriteOnly],
    queryFn: async () =>
      (await request<VocabularyItem[]>(`/vocabulary?page_size=100&q=${encodeURIComponent(q)}&favorite_only=${favoriteOnly}`)).data,
    enabled: tab === "vocab",
  });
  const dueQuery = useQuery({
    queryKey: ["reviews-due"],
    queryFn: async () => (await request<ReviewSchedule[]>("/reviews/due?limit=20")).data,
    enabled: tab === "review",
  });

  const addMutation = useMutation({
    mutationFn: async () =>
      (await request<VocabularyItem>("/vocabulary", { method: "POST", json: {
        term: form.term, definition_zh: form.definition_zh, example_en: form.example_en, item_type: form.item_type,
      } })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["vocabulary"] });
      qc.invalidateQueries({ queryKey: ["reviews-due"] });
      setShowAdd(false);
      setForm({ term: "", definition_zh: "", example_en: "", item_type: "technical_term" });
      setError(null);
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "添加失败"),
  });

  const favoriteMutation = useMutation({
    mutationFn: async (id: string) => request(`/vocabulary/${id}/favorite`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["vocabulary"] });
    },
  });

  const reviewMutation = useMutation({
    mutationFn: async ({ id, rating }: { id: string; rating: string }) =>
      (await request<ReviewSchedule>(`/reviews/${id}/submit`, { method: "POST", json: { rating } })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["reviews-due"] });
      qc.invalidateQueries({ queryKey: ["vocabulary"] });
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "提交复习失败"),
  });

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">我的词库</h1>
          <p className="mt-1 text-sm text-slate-500">课程词汇自动沉淀，按记忆规律安排复习。</p>
        </div>
        <Button size="sm" onClick={() => setShowAdd(!showAdd)}>{showAdd ? "取消" : "手动添加"}</Button>
      </div>

      {error && <ErrorState message={error} />}

      {showAdd && (
        <Card className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Input placeholder="英文词汇或表达" value={form.term} onChange={(e) => setForm({ ...form, term: e.target.value })} />
            <Select value={form.item_type} onChange={(e) => setForm({ ...form, item_type: e.target.value })}>
              {ITEM_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </Select>
          </div>
          <Input placeholder="中文释义" value={form.definition_zh} onChange={(e) => setForm({ ...form, definition_zh: e.target.value })} />
          <Input placeholder="英文例句（可选）" value={form.example_en} onChange={(e) => setForm({ ...form, example_en: e.target.value })} />
          <Button size="sm" loading={addMutation.isPending} disabled={!form.term.trim()} onClick={() => addMutation.mutate()}>添加</Button>
        </Card>
      )}

      <div className="flex gap-2 border-b border-slate-200">
        <button onClick={() => setTab("vocab")} className={`px-3 py-2 text-sm ${tab === "vocab" ? "border-b-2 border-brand-600 font-medium text-brand-700" : "text-slate-500"}`}>
          词汇列表
        </button>
        <button onClick={() => setTab("review")} className={`px-3 py-2 text-sm ${tab === "review" ? "border-b-2 border-brand-600 font-medium text-brand-700" : "text-slate-500"}`}>
          待复习 {dueQuery.data ? `(${dueQuery.data.length})` : ""}
        </button>
      </div>

      {tab === "vocab" && (
        <div className="space-y-4">
          <div className="flex gap-2">
            <Input placeholder="搜索词汇或释义" value={q} onChange={(e) => setQ(e.target.value)} />
            <Button size="sm" variant="outline" onClick={() => setFavoriteOnly(!favoriteOnly)}>
              {favoriteOnly ? "全部" : "只看收藏"}
            </Button>
          </div>
          {vocabQuery.isLoading && <Spinner />}
          {vocabQuery.data && vocabQuery.data.length === 0 && (
            <EmptyState title="词库还没有内容" hint="在课程中收藏词汇，或点击右上角手动添加。" />
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            {vocabQuery.data?.map((item) => (
              <Card key={item.id} className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{item.term}</p>
                    <p className="text-xs text-slate-400">{ITEM_TYPES.find((t) => t.value === item.item_type)?.label || item.item_type}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <Badge tone={item.mastery_status === "mastered" ? "green" : item.mastery_status === "new" ? "slate" : "amber"}>
                      {MASTERY_ZH[item.mastery_status] || item.mastery_status}
                    </Badge>
                    <button
                      onClick={() => favoriteMutation.mutate(item.id)}
                      title={item.is_favorite ? "取消收藏" : "收藏"}
                      className={`text-lg ${item.is_favorite ? "text-amber-500" : "text-slate-300 hover:text-amber-400"}`}
                    >★</button>
                  </div>
                </div>
                <p className="text-sm text-slate-700">{item.definition_zh}</p>
                {item.example_en && <p className="rounded bg-slate-50 px-2 py-1.5 text-xs text-slate-600">{item.example_en}</p>}
                {item.collocations_json.length > 0 && (
                  <p className="text-xs text-slate-400">搭配：{item.collocations_json.join(" · ")}</p>
                )}
              </Card>
            ))}
          </div>
        </div>
      )}

      {tab === "review" && (
        <div className="space-y-4">
          <p className="text-sm text-slate-500">按 SM-2 间隔算法安排；选择熟悉程度后自动计算下次复习时间。</p>
          {dueQuery.isLoading && <Spinner />}
          {dueQuery.data && dueQuery.data.length === 0 && (
            <EmptyState title="今天没有待复习词汇" hint="新添加的词条当天到期；复习后按间隔重新排期。" />
          )}
          {dueQuery.data?.map((schedule) => (
            <Card key={schedule.id} className="space-y-2">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-slate-900">{schedule.item?.term || "词汇"}</p>
                  <p className="text-xs text-slate-500">{schedule.item?.definition_zh}</p>
                </div>
                <Badge>第 {schedule.repetition_count + 1} 次复习</Badge>
              </div>
              {schedule.item?.example_en && <p className="rounded bg-slate-50 px-2 py-1.5 text-xs text-slate-600">{schedule.item.example_en}</p>}
              <div className="flex flex-wrap gap-2">
                {["again", "hard", "good", "easy"].map((rating) => (
                  <Button
                    key={rating}
                    size="sm"
                    variant={rating === "good" ? "primary" : "outline"}
                    loading={reviewMutation.isPending}
                    onClick={() => reviewMutation.mutate({ id: schedule.vocabulary_item_id, rating })}
                  >
                    {RATING_ZH[rating]}
                  </Button>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
