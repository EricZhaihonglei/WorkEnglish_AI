"use client";

import { Card } from "@/components/ui";

export default function PlannedPage({ title, description }: { title: string; description: string }) {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-xl font-bold text-slate-900">{title}</h1>
      <Card className="mt-5 text-center">
        <p className="text-sm font-medium text-slate-500">该功能规划中（Release 2，阶段 7~9）</p>
        <p className="mx-auto mt-2 max-w-md text-xs leading-relaxed text-slate-400">{description}</p>
        <p className="mt-4 text-xs text-slate-300">当前版本不提供此功能的预览或假数据，以避免误导。</p>
      </Card>
    </div>
  );
}
