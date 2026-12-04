"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { signOutAndRedirect, useAuth } from "@/components/providers";

const NAV = [
  { href: "/dashboard", label: "学习首页", planned: false },
  { href: "/projects", label: "我的项目", planned: false },
  { href: "/courses", label: "英语课程", planned: false },
  { href: "/practice", label: "练习记录", planned: false },
  { href: "/conversations", label: "AI 场景练习", planned: false },
  { href: "/vocabulary", label: "我的词库", planned: false },
  { href: "/reports", label: "学习报告", planned: false },
  { href: "/settings", label: "个人设置", planned: false },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, profile, clearAuth } = useAuth();

  return (
    <div className="flex min-h-screen">
      <aside className="flex w-56 shrink-0 flex-col border-r border-slate-200 bg-white">
        <div className="px-5 py-5 text-lg font-bold text-brand-700">
          <Link href="/dashboard">WorkEnglish AI</Link>
        </div>
        <nav className="flex-1 space-y-1 px-3">
          {NAV.map((item) => {
            const active = pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm ${
                  active ? "bg-brand-50 font-medium text-brand-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <span>{item.label}</span>
                {item.planned && <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-400">规划中</span>}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-slate-200 px-4 py-4 text-xs text-slate-400">Release 2 · 阶段 0~9</div>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
          <div className="text-sm text-slate-500">
            {profile?.primary_goal ? "当前目标：项目介绍训练" : "完成 onboarding 以获得更精准的课程"}
          </div>
          <div className="flex items-center gap-3 text-sm">
            <span className="text-slate-600">{profile?.display_name || user?.email}</span>
            <button
              className="rounded-lg border border-slate-300 px-3 py-1 hover:bg-slate-100"
              onClick={() => signOutAndRedirect(router, clearAuth)}
            >
              退出
            </button>
          </div>
        </header>
        <main className="flex-1 px-6 py-6">{children}</main>
      </div>
    </div>
  );
}
