"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Badge, Button, Card, EmptyState, ErrorState, Input, Label, Select, Spinner, StatusBadge } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import { DOMAINS, STATUS_ZH, type Project } from "@/lib/types";

export default function ProjectsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [domain, setDomain] = useState("AI");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading, error: listError, refetch } = useQuery({
    queryKey: ["projects"],
    queryFn: async () => (await request<Project[]>("/projects?page_size=50")).data,
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      await request<Project>("/projects", { method: "POST", json: { name, domain, description } });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["projects"] });
      setShowForm(false);
      setName("");
      setDescription("");
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "创建失败"),
  });

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-slate-900">我的项目</h1>
        <Button onClick={() => setShowForm(!showForm)}>{showForm ? "取消" : "新建项目"}</Button>
      </div>

      {showForm && (
        <Card>
          <div className="space-y-3">
            <div>
              <Label>项目名称（必填，1~100 字）</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="例如：InternVL2.5 NPU 适配" />
            </div>
            <div>
              <Label>技术领域</Label>
              <Select value={domain} onChange={(e) => setDomain(e.target.value)}>
                {DOMAINS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>项目简介（可选，2000 字内）</Label>
              <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="一句话说明这个项目做什么" />
            </div>
            {error && <p className="text-xs text-red-600">{error}</p>}
            <Button
              loading={createMutation.isPending}
              onClick={() => {
                setError(null);
                if (!name.trim()) {
                  setError("请填写项目名称");
                  return;
                }
                createMutation.mutate();
              }}
            >
              创建项目
            </Button>
          </div>
        </Card>
      )}

      {isLoading ? (
        <Spinner />
      ) : listError ? (
        <ErrorState message={(listError as Error).message} onRetry={() => refetch()} />
      ) : !data || data.length === 0 ? (
        <EmptyState
          title="还没有学习项目"
          hint="每个项目对应一段真实工作内容。上传项目资料后，AI 会理解项目上下文并生成英语课程。"
          action={<Button onClick={() => setShowForm(true)}>新建第一个项目</Button>}
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {data.map((p) => (
            <Card key={p.id} className="cursor-pointer hover:border-brand-300" >
              <div onClick={() => router.push(`/projects/${p.id}`)}>
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-800">{p.name}</h2>
                  <StatusBadge status={p.status} zh={STATUS_ZH[p.status] || p.status} />
                </div>
                <p className="mt-1 line-clamp-2 text-xs text-slate-500">{p.description || "暂无简介"}</p>
                <div className="mt-3 flex items-center gap-2 text-xs text-slate-400">
                  <Badge tone="brand">{p.domain}</Badge>
                  {p.has_ai_summary && <Badge tone="green">已生成项目理解</Badge>}
                  <span>{new Date(p.updated_at).toLocaleDateString("zh-CN")}</span>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
