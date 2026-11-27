"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect } from "react";

import { ExerciseRunner } from "@/components/lessons/ExerciseRunner";
import { Badge, Button, Card, ErrorState, Spinner } from "@/components/ui";
import { request } from "@/lib/api";
import type { Evidence, Lesson } from "@/lib/types";

export default function LessonPage() {
  const params = useParams<{ lessonId: string }>();
  const router = useRouter();
  const lessonId = params.lessonId;

  const { data: lesson, isLoading, error, refetch } = useQuery({
    queryKey: ["lesson", lessonId],
    queryFn: async () => (await request<Lesson>(`/lessons/${lessonId}`)).data,
  });

  useEffect(() => {
    if (lesson && lesson.status === "not_started") {
      request(`/lessons/${lessonId}/start`, { method: "POST" }).catch(() => {});
    }
  }, [lesson, lessonId]);

  const complete = useMutation({
    mutationFn: async () => request(`/lessons/${lessonId}/complete`, { method: "POST" }),
    onSuccess: () => refetch(),
  });

  if (isLoading) return <Spinner />;
  if (error || !lesson) return <ErrorState message={(error as Error)?.message || "课程不存在"} onRetry={() => refetch()} />;

  const content = lesson.content_json;

  return (
    <div className="mx-auto max-w-3xl space-y-5 pb-8">
      <div>
        <Link href={`/courses/${lesson.learning_plan_id}`} className="text-xs text-slate-400 hover:underline">
          ← 返回课程目录
        </Link>
        <h1 className="mt-1 text-xl font-bold text-slate-900">
          第 {lesson.order_index} 课 · {lesson.title}
        </h1>
        <p className="mt-1 text-sm text-slate-500">{lesson.objective}</p>
        <div className="mt-2 flex items-center gap-2 text-xs text-slate-400">
          <span>约 {lesson.estimated_minutes} 分钟</span>
          {lesson.source_references.length > 0 && <span>· 来源引用 {lesson.source_references.length} 处</span>}
        </div>
      </div>

      {content?.vocabulary && content.vocabulary.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-700">专业词汇</h2>
          {content.vocabulary.map((v, i) => (
            <Card key={i} className="space-y-2">
              <div className="flex items-center gap-2">
                <span className="text-base font-bold text-slate-900">{v.term}</span>
                <Badge tone={v.is_general_supplement ? "slate" : "brand"}>{v.is_general_supplement ? "通用补充" : "项目术语"}</Badge>
              </div>
              <p className="text-sm text-slate-600">{v.definition_zh}</p>
              {v.definition_en && <p className="text-xs italic text-slate-400">{v.definition_en}</p>}
              {v.example_en && (
                <div className="rounded-lg bg-slate-50 px-3 py-2">
                  <p className="text-sm text-slate-700">{v.example_en}</p>
                  <p className="text-xs text-slate-400">{v.example_zh}</p>
                </div>
              )}
              {v.collocations.length > 0 && <p className="text-xs text-slate-400">常用搭配：{v.collocations.join(" · ")}</p>}
            </Card>
          ))}
        </section>
      )}

      {content?.expressions && content.expressions.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-700">常用表达</h2>
          {content.expressions.map((e, i) => (
            <Card key={i}>
              <p className="text-sm font-medium text-slate-800">{e.expression}</p>
              <p className="mt-1 text-xs text-slate-500">{e.meaning_zh}</p>
              <p className="mt-2 text-sm text-slate-700">{e.example_en}</p>
              <p className="text-xs text-slate-400">{e.example_zh}</p>
            </Card>
          ))}
        </section>
      )}

      {content?.grammar_notes && content.grammar_notes.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-700">语法说明</h2>
          {content.grammar_notes.map((g, i) => (
            <Card key={i}>
              <p className="text-sm font-medium text-slate-800">{g.title}</p>
              <p className="mt-1 text-xs text-slate-500">{g.explanation_zh}</p>
              {g.examples_en.map((ex, j) => (
                <p key={j} className="mt-1 text-sm text-slate-700">
                  · {ex}
                </p>
              ))}
            </Card>
          ))}
        </section>
      )}

      {content?.examples && content.examples.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-700">工作语境例句</h2>
          {content.examples.map((e, i) => (
            <Card key={i}>
              <p className="text-sm text-slate-800">{e.sentence_en}</p>
              <p className="mt-1 text-xs text-slate-400">
                {e.sentence_zh}
                {e.note_zh && ` · ${e.note_zh}`}
              </p>
            </Card>
          ))}
        </section>
      )}

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-700">练习</h2>
        {lesson.exercises.map((ex) => (
          <ExerciseRunner key={ex.id} exercise={ex} />
        ))}
      </section>

      {lesson.source_references.length > 0 && (
        <section>
          <h2 className="mb-2 text-sm font-semibold text-slate-700">来源引用</h2>
          <Card>
            <ul className="space-y-2 text-xs text-slate-500">
              {lesson.source_references.map((r, i) => (
                <li key={i} className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-slate-600">
                      {r.source_type}
                      {r.locator && typeof r.locator === "object" ? ` #${Object.values(r.locator).join("/")}` : ""}：
                    </span>
                    <span className="italic">“{String(r.quote).slice(0, 120)}”</span>
                  </div>
                  {r.verified === false && <Badge tone="amber">未验证</Badge>}
                </li>
              ))}
            </ul>
          </Card>
        </section>
      )}

      <div className="flex justify-between">
        <Button variant="outline" onClick={() => router.back()}>
          返回
        </Button>
        <Button loading={complete.isPending} onClick={() => complete.mutate()} disabled={lesson.status === "completed"}>
          {lesson.status === "completed" ? "已完成 ✓" : "完成本课"}
        </Button>
      </div>
    </div>
  );
}
