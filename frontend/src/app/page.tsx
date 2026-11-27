import Link from "next/link";

const FEATURES = [
  ["项目上下文理解", "上传你的真实工作资料，AI 提取项目背景、技术栈与挑战，学习内容与你的项目强相关。"],
  ["来源可追溯", "术语、表达与项目事实均标注文档页码/章节来源，技术事实错误会被单独指出，不为流畅而篡改事实。"],
  ["主动表达训练", "从词汇到完整项目介绍，围绕真实场景做中译英、写作与 AI 五维反馈，练的是开口输出。"],
];

export default function LandingPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col px-6">
      <header className="flex items-center justify-between py-6">
        <span className="text-lg font-bold text-brand-700">WorkEnglish AI</span>
        <nav className="flex gap-3 text-sm">
          <Link href="/login" className="rounded-lg border border-slate-300 px-4 py-1.5 hover:bg-slate-100">
            登录
          </Link>
          <Link href="/register" className="rounded-lg bg-brand-600 px-4 py-1.5 text-white hover:bg-brand-700">
            注册
          </Link>
        </nav>
      </header>

      <section className="py-16 text-center">
        <h1 className="text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">
          Your Work. Your English. Your Growth.
        </h1>
        <p className="mx-auto mt-4 max-w-2xl text-base text-slate-500">
          面向 AI / IT 技术人员的项目英语训练平台：从你自己的项目资料出发，练习能直接用于项目介绍、技术沟通、工作汇报和英文面试的英语。
        </p>
        <div className="mt-8 flex justify-center gap-3">
          <Link href="/register" className="rounded-xl bg-brand-600 px-6 py-3 text-sm font-medium text-white hover:bg-brand-700">
            开始使用
          </Link>
          <Link href="/login" className="rounded-xl border border-slate-300 px-6 py-3 text-sm font-medium hover:bg-slate-100">
            我已有账号
          </Link>
        </div>
      </section>

      <section className="grid gap-4 pb-16 sm:grid-cols-3">
        {FEATURES.map(([title, desc]) => (
          <div key={title} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
            <p className="mt-2 text-xs leading-relaxed text-slate-500">{desc}</p>
          </div>
        ))}
      </section>

      <footer className="mt-auto border-t border-slate-200 py-6 text-center text-xs text-slate-400">
        上传的资料默认视为私有数据，仅用于为你生成学习内容；正式使用前请阅读隐私说明并确认你有权上传相关工作资料。
      </footer>
    </main>
  );
}
