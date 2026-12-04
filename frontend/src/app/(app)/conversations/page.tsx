"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ResultView } from "@/components/lessons/ExerciseRunner";
import { Badge, Button, Card, EmptyState, ErrorState, Select, Spinner, Textarea } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import { AI_ROLES, ENGLISH_LEVELS, LEARNING_GOALS, SCENARIOS, type Conversation, type Project, type RecordItem } from "@/lib/types";

export default function ConversationsPage() {
  const qc = useQueryClient();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [scenario, setScenario] = useState("project_presentation");
  const [aiRole, setAiRole] = useState("overseas_pm");
  const [goal, setGoal] = useState("project_presentation");
  const [level, setLevel] = useState("intermediate");
  const [projectId, setProjectId] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const listQuery = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => (await request<Conversation[]>("/conversations")).data,
  });
  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: async () => (await request<Project[]>("/projects")).data,
  });
  const detailQuery = useQuery({
    queryKey: ["conversation", activeId],
    queryFn: async () => (await request<Conversation>(`/conversations/${activeId}`)).data,
    enabled: !!activeId,
  });

  const createMutation = useMutation({
    mutationFn: async () =>
      (await request<Conversation>("/conversations", {
        method: "POST",
        json: { scenario, ai_role: aiRole, learning_goal: goal, english_level: level, project_id: projectId || null },
      })).data,
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["conversations"] });
      setActiveId(data.id);
      setShowCreate(false);
      setError(null);
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "创建会话失败"),
  });

  const sendMutation = useMutation({
    mutationFn: async (content: string) =>
      (await request<Conversation>(`/conversations/${activeId}/messages`, { method: "POST", json: { content } })).data,
    onSuccess: (data) => {
      qc.setQueryData(["conversation", activeId], data);
      qc.invalidateQueries({ queryKey: ["conversations"] });
      setMessage("");
      setError(null);
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "发送失败"),
  });

  const completeMutation = useMutation({
    mutationFn: async () =>
      (await request<Conversation>(`/conversations/${activeId}/complete`, { method: "POST" })).data,
    onSuccess: (data) => {
      qc.setQueryData(["conversation", activeId], data);
      qc.invalidateQueries({ queryKey: ["conversations"] });
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "生成总结失败"),
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => request(`/conversations/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["conversations"] });
      setActiveId(null);
    },
  });

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [detailQuery.data?.messages?.length]);

  const conversation = detailQuery.data;
  const msgCount = conversation?.messages?.filter((m) => m.role === "user").length || 0;

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">AI 场景练习</h1>
          <p className="mt-1 text-sm text-slate-500">围绕你的真实项目进行英文对话训练，结束后获得五维评价。</p>
        </div>
        <Button size="sm" onClick={() => setShowCreate(!showCreate)}>{showCreate ? "取消" : "新建对话"}</Button>
      </div>

      {error && <ErrorState message={error} />}

      {showCreate && (
        <Card className="space-y-3">
          <p className="text-sm font-semibold text-slate-700">选择场景与角色</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-slate-500">训练场景</label>
              <Select value={scenario} onChange={(e) => setScenario(e.target.value)}>
                {SCENARIOS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-500">AI 角色</label>
              <Select value={aiRole} onChange={(e) => setAiRole(e.target.value)}>
                {AI_ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-500">训练目标</label>
              <Select value={goal} onChange={(e) => setGoal(e.target.value)}>
                {LEARNING_GOALS.map((g) => <option key={g.value} value={g.value}>{g.label}</option>)}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-500">英语等级</label>
              <Select value={level} onChange={(e) => setLevel(e.target.value)}>
                {ENGLISH_LEVELS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
              </Select>
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-500">关联项目（可选，仅使用你有权限的资料）</label>
            <Select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">不使用项目上下文</option>
              {(projectsQuery.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </div>
          <Button size="sm" loading={createMutation.isPending} onClick={() => createMutation.mutate()}>开始对话</Button>
        </Card>
      )}

      <div className="grid gap-5 sm:grid-cols-[220px_1fr]">
        <Card className="space-y-2 p-3">
          <p className="text-xs font-semibold text-slate-600">会话列表</p>
          {listQuery.isLoading && <Spinner />}
          {listQuery.data && listQuery.data.length === 0 && (
            <p className="text-xs text-slate-400">还没有会话，点击「新建对话」开始。</p>
          )}
          {listQuery.data?.map((c) => (
            <button
              key={c.id}
              onClick={() => setActiveId(c.id)}
              className={`w-full rounded-lg px-2 py-2 text-left text-xs ${activeId === c.id ? "bg-brand-50 text-brand-700" : "hover:bg-slate-50"}`}
            >
              <p className="truncate font-medium">{SCENARIOS.find((s) => s.value === c.scenario)?.label || c.scenario}</p>
              <p className="mt-0.5 text-slate-400">{c.message_count} 条 · {new Date(c.started_at).toLocaleDateString("zh-CN")}</p>
            </button>
          ))}
        </Card>

        <Card className="flex min-h-[420px] flex-col space-y-3">
          {!activeId && (
            <EmptyState title="选择一个会话" hint="新建对话，或从左侧选择已有会话继续练习。" />
          )}
          {activeId && detailQuery.isLoading && <Spinner />}
          {conversation && (
            <>
              <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-slate-800">
                    {SCENARIOS.find((s) => s.value === conversation.scenario)?.label || conversation.scenario}
                  </span>
                  <Badge tone={conversation.status === "completed" ? "green" : "brand"}>
                    {conversation.status === "completed" ? "已完成" : "进行中"}
                  </Badge>
                </div>
                <div className="flex gap-2">
                  {conversation.status === "active" && (
                    <Button size="sm" variant="outline" loading={completeMutation.isPending} onClick={() => completeMutation.mutate()}>
                      结束并总结
                    </Button>
                  )}
                  <Button size="sm" variant="ghost" onClick={() => deleteMutation.mutate(conversation.id)}>删除</Button>
                </div>
              </div>

              <div className="flex-1 space-y-3 overflow-y-auto">
                {(conversation.messages || []).map((m) => (
                  <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                    <div className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${m.role === "user" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-700"}`}>
                      <p className="whitespace-pre-wrap">{m.content}</p>
                      {m.role === "assistant" && m.feedback_json?.correction_zh && (
                        <p className="mt-1 border-t border-slate-200 pt-1 text-xs text-slate-500">
                          提示：{m.feedback_json.correction_zh}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
                {conversation.summary_json && (
                  <Card className="bg-slate-50">
                    <p className="text-sm font-semibold text-slate-700">本场总结与评价</p>
                    <div className="mt-2">
                      <ResultView
                        record={{
                          id: conversation.id,
                          exercise_id: null,
                          answer_text: "",
                          score_json: Object.fromEntries(
                            Object.entries((conversation.summary_json.dimensions || {}) as Record<string, { score: number | null; status: string }>).map(([k, v]) => [k, { score: v.score, status: v.status }])
                          ),
                          feedback_json: conversation.summary_json,
                          response_correct: null,
                          model_name: null,
                          prompt_version: null,
                          submitted_at: conversation.ended_at || conversation.created_at,
                        } as RecordItem}
                      />
                    </div>
                    <p className="mt-2 text-xs text-slate-400">
                      <Link href="/practice" className="text-brand-600 hover:underline">在练习记录中查看 →</Link>
                    </p>
                  </Card>
                )}
                <div ref={bottomRef} />
              </div>

              {conversation.status === "active" && (
                <div className="space-y-2 border-t border-slate-100 pt-3">
                  <Textarea
                    rows={2}
                    placeholder="用英文回复 AI（Enter 发送需自行扩展，当前点击按钮发送）"
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                  />
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-slate-400">已发言 {msgCount} / 12 轮 · AI 仅使用你有权限的项目资料</p>
                    <Button size="sm" loading={sendMutation.isPending} disabled={!message.trim()} onClick={() => sendMutation.mutate(message)}>
                      发送
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
