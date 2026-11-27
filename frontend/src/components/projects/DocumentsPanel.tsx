"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { Badge, Button, Card, EmptyState, ErrorState, Spinner, StatusBadge } from "@/components/ui";
import { ApiError, request } from "@/lib/api";
import { STATUS_ZH, type DocumentItem, type Project } from "@/lib/types";

export function DocumentsPanel({ project }: { project: Project }) {
  const qc = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  const { data: docs, isLoading, error: listError, refetch } = useQuery({
    queryKey: ["documents", project.id],
    queryFn: async () => (await request<DocumentItem[]>(`/projects/${project.id}/documents?page_size=100`)).data,
    refetchInterval: (query) =>
      (query.state.data as DocumentItem[])?.some((d) => ["uploaded", "queued", "processing", "analyzing"].includes(d.status))
        ? 2000
        : false,
  });

  const upload = useMutation({
    mutationFn: async (files: File[]) => {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      const { data } = await request<{ duplicates: string[] }>(`/projects/${project.id}/documents`, { method: "POST", form });
      return data;
    },
    onSuccess: (data) => {
      setNote(data.duplicates.length ? `跳过重复文件：${data.duplicates.join("、")}` : null);
      setError(null);
      qc.invalidateQueries({ queryKey: ["documents", project.id] });
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "上传失败"),
  });

  const deleteDoc = useMutation({
    mutationFn: async (id: string) => request(`/documents/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents", project.id] }),
  });

  const fmtSize = (n: number) => (n > 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(n / 1024)} KB`);
  const downloadBase = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

  return (
    <div className="space-y-4">
      <div
        className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
          dragging ? "border-brand-500 bg-brand-50" : "border-slate-300 bg-white"
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const files = Array.from(e.dataTransfer.files);
          if (files.length) upload.mutate(files);
        }}
      >
        <p className="text-sm text-slate-600">拖拽文件到此处，或</p>
        <Button className="mt-2" variant="outline" loading={upload.isPending} onClick={() => inputRef.current?.click()}>
          选择文件上传
        </Button>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.pptx,.txt,.md"
          className="hidden"
          onChange={(e) => {
            const files = Array.from(e.target.files ?? []);
            e.target.value = "";
            if (files.length) upload.mutate(files);
          }}
        />
        <p className="mt-3 text-xs text-slate-400">支持 PDF / DOCX / PPTX / TXT / MD，单文件 ≤ 20MB，单次 ≤ 5 个</p>
      </div>

      {error && <ErrorState message={error} />}
      {note && <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-700">{note}</p>}

      {isLoading ? (
        <Spinner />
      ) : listError ? (
        <ErrorState message={(listError as Error).message} onRetry={() => refetch()} />
      ) : !docs || docs.length === 0 ? (
        <EmptyState title="还没有上传资料" hint="上传后系统会自动解析并保留页码/章节来源，供 AI 项目理解与课程生成使用。" />
      ) : (
        <DocumentsTable docs={docs} onDelete={(id) => deleteDoc.mutate(id)} downloadBase={downloadBase} />
      )}
    </div>
  );
}

function DocumentsTable({
  docs,
  onDelete,
  downloadBase,
}: {
  docs: DocumentItem[];
  onDelete: (id: string) => void;
  downloadBase: string;
}) {
  const fmtSize = (n: number) => (n > 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(n / 1024)} KB`);
  return (
    <Card className="p-0">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs text-slate-400">
            <th className="px-4 py-3">文件</th>
            <th className="px-4 py-3">状态</th>
            <th className="px-4 py-3">解析信息</th>
            <th className="px-4 py-3 text-right">操作</th>
          </tr>
        </thead>
        <tbody>
          {docs.map((d) => (
            <tr key={d.id} className="border-b border-slate-100 last:border-0">
              <td className="max-w-[220px] px-4 py-3">
                <p className="truncate font-medium text-slate-700">{d.original_filename}</p>
                <p className="text-xs text-slate-400">
                  {fmtSize(d.file_size_bytes)} · {new Date(d.created_at).toLocaleString("zh-CN")}
                </p>
              </td>
              <td className="px-4 py-3">
                <StatusBadge status={d.status} zh={STATUS_ZH[d.status] || d.status} />
                {d.status === "failed" && d.error_message && <p className="mt-1 text-xs text-red-500">{d.error_message}</p>}
              </td>
              <td className="px-4 py-3 text-xs text-slate-500">
                {d.status === "completed" ? (
                  <div className="space-y-1">
                    <span>
                      {d.page_count ? `${d.page_count} 页 · ` : ""}
                      {d.extracted_char_count ?? 0} 字符
                    </span>
                    {d.page_count && d.extracted_char_count != null && d.extracted_char_count < Math.max(100, d.page_count * 20) && (
                      <div>
                        <Badge tone="amber">文本过少，可能为扫描件</Badge>
                      </div>
                    )}
                  </div>
                ) : (
                  "-"
                )}
              </td>
              <td className="px-4 py-3 text-right">
                <div className="flex justify-end gap-2 text-xs">
                  <a className="text-brand-600 hover:underline" href={`${downloadBase}/documents/${d.id}/download`} target="_blank" rel="noreferrer">
                    下载
                  </a>
                  <button className="text-red-500 hover:underline" onClick={() => onDelete(d.id)}>
                    删除
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
