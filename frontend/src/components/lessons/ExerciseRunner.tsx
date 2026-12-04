"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { Badge, Button, Card, Select, Textarea } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import type { Exercise, RecordItem } from "@/lib/types";

export const TYPE_ZH: Record<string, string> = {
  choice: "选择题",
  fill: "填空题",
  translation_zh2en: "中译英",
  translation_en2zh: "英译中",
  rewrite: "句子改写",
  writing: "简短写作",
  project_pitch: "项目介绍",
};

interface Feedback {
  overall_summary_zh?: string;
  critical_errors?: string[];
  optional_improvements?: string[];
  corrected_answer?: string;
  fact_check?: { status: string; unsupported_claims?: string[] };
  recommended_phrases?: string[];
  next_practice_suggestion?: string;
}

export function ExerciseRunner({ exercise, onDone }: { exercise: Exercise; onDone?: () => void }) {
  const [answer, setAnswer] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const [record, setRecord] = useState<RecordItem | null>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = useMutation({
    mutationFn: async () => {
      const isObjective = exercise.exercise_type === "choice" || exercise.exercise_type === "fill";
      const body = isObjective
        ? exercise.exercise_type === "choice"
          ? { answer_json: { selected } }
          : { answer_text: answer }
        : { answer_text: answer };
      const { data } = await request<RecordItem>(`/exercises/${exercise.id}/submit`, { method: "POST", json: body });
      return data;
    },
    onSuccess: (data) => {
      setRecord(data);
      setError(null);
      onDone?.();
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "提交失败"),
  });

  const objective = exercise.exercise_type === "choice" || exercise.exercise_type === "fill";
  const canSubmit = objective ? (exercise.exercise_type === "choice" ? selected !== null : !!answer.trim()) : !!answer.trim();

  return (
    <Card className="space-y-3">
      <div className="flex items-center gap-2">
        <Badge tone="brand">{TYPE_ZH[exercise.exercise_type] || exercise.exercise_type}</Badge>
      </div>
      <p className="text-sm text-slate-700">{exercise.prompt}</p>

      {!record && exercise.exercise_type === "choice" && (
        <Select value={selected ?? ""} onChange={(e) => setSelected(Number(e.target.value))}>
          <option value="" disabled>
            请选择答案
          </option>
          {(exercise.content_json?.options || []).map((opt, i) => (
            <option key={i} value={i}>
              {opt}
            </option>
          ))}
        </Select>
      )}

      {!record && exercise.exercise_type !== "choice" && (
        <Textarea
          rows={3}
          placeholder={objective ? "输入你的答案" : "用英文作答（允许多种正确表达，不必逐字一致）"}
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
        />
      )}

      {error && <p className="text-xs text-red-600">{error}</p>}

      {!record ? (
        <Button size="sm" loading={submit.isPending} disabled={!canSubmit} onClick={() => submit.mutate()}>
          提交答案{!objective ? "（AI 评分约需数秒）" : ""}
        </Button>
      ) : (
        <ResultView record={record} onRetry={() => setRecord(null)} />
      )}
    </Card>
  );
}

const DIM_ZH: Record<string, string> = {
  task_completion: "任务完成度",
  technical_accuracy: "技术准确性",
  grammar_accuracy: "语法准确性",
  naturalness: "自然度",
  technical_vocabulary: "专业词汇",
};

export function ResultView({ record, onRetry }: { record: RecordItem; onRetry?: () => void }) {
  const fb = (record.feedback_json || {}) as Feedback;
  const objective = record.response_correct !== null && record.response_correct !== undefined;
  return (
    <div className="space-y-3 rounded-lg bg-slate-50 p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        {objective ? (
          <Badge tone={record.response_correct ? "green" : "red"}>{record.response_correct ? "回答正确" : "回答不正确"}</Badge>
        ) : (
          record.score_json &&
          Object.entries(record.score_json).map(([k, v]) => (
            <Badge key={k} tone={v.status === "not_assessed" ? "slate" : (v.score ?? 0) >= 4 ? "green" : (v.score ?? 0) >= 3 ? "amber" : "red"}>
              {DIM_ZH[k] || k} {v.status === "not_assessed" ? "未评估" : `${v.score}/5`}
            </Badge>
          ))
        )}
      </div>
      {fb.overall_summary_zh && <p className="text-xs text-slate-600">{fb.overall_summary_zh}</p>}
      {fb.critical_errors && fb.critical_errors.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-red-600">必须修正</p>
          <ul className="list-disc pl-4 text-xs text-red-600">
            {fb.critical_errors.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}
      {fb.optional_improvements && fb.optional_improvements.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-slate-600">可选优化</p>
          <ul className="list-disc pl-4 text-xs text-slate-500">
            {fb.optional_improvements.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}
      {fb.corrected_answer && fb.corrected_answer !== record.answer_text && (
        <div>
          <p className="text-xs font-semibold text-slate-600">参考修改版本</p>
          <p className="mt-1 rounded bg-white px-2 py-1.5 text-xs text-slate-700">{fb.corrected_answer}</p>
        </div>
      )}
      {fb.fact_check && fb.fact_check.status !== "consistent" && (
        <p className="text-xs text-amber-600">
          技术事实核对：{fb.fact_check.status === "inconsistent" ? "与项目资料存在不一致" : "资料未覆盖，无法完全核实"}
          {fb.fact_check.unsupported_claims?.length ? `：${fb.fact_check.unsupported_claims.join("；")}` : ""}
        </p>
      )}
      {fb.recommended_phrases && fb.recommended_phrases.length > 0 && (
        <p className="text-xs text-slate-500">推荐表达：{fb.recommended_phrases.join(" / ")}</p>
      )}
      {fb.next_practice_suggestion && <p className="text-xs text-slate-400">下一步建议：{fb.next_practice_suggestion}</p>}
      {onRetry && (
        <Button size="sm" variant="ghost" onClick={onRetry}>
          重新作答
        </Button>
      )}
    </div>
  );
}
