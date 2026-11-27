"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { useState } from "react";
import { z } from "zod";

import { useAuth } from "@/components/providers";
import { Button, Card, FieldError, Input, Label } from "@/components/ui";
import { ApiError, register as registerAccount } from "@/lib/api";

const schema = z.object({
  email: z.string({ required_error: "请填写邮箱" }).email("请输入合法邮箱"),
  password: z.string({ required_error: "请填写密码" }).min(8, "密码至少 8 位"),
  display_name: z.string().max(80, "昵称过长").optional(),
});
type FormData = z.infer<typeof schema>;

export default function RegisterPage() {
  const router = useRouter();
  const { setAuth } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  const onSubmit = async (values: FormData) => {
    setError(null);
    try {
      const data = await registerAccount(values.email, values.password, values.display_name);
      setAuth(data.user, data.profile);
      router.replace("/onboarding");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "注册失败，请稍后重试");
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center px-6">
      <Card className="w-full max-w-sm">
        <h1 className="text-lg font-bold text-slate-900">创建账号</h1>
        <p className="mt-1 text-xs text-slate-400">MVP 阶段注册无需邮箱验证；请确保密码安全。</p>
        <form className="mt-5 space-y-4" onSubmit={handleSubmit(onSubmit)}>
          <div>
            <Label htmlFor="email">邮箱</Label>
            <Input id="email" type="email" placeholder="you@example.com" {...register("email")} />
            <FieldError message={errors.email?.message} />
          </div>
          <div>
            <Label htmlFor="display_name">昵称（可选）</Label>
            <Input id="display_name" placeholder="怎么称呼你" {...register("display_name")} />
            <FieldError message={errors.display_name?.message} />
          </div>
          <div>
            <Label htmlFor="password">密码（至少 8 位）</Label>
            <Input id="password" type="password" {...register("password")} />
            <FieldError message={errors.password?.message} />
          </div>
          {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">{error}</p>}
          <Button type="submit" className="w-full" loading={isSubmitting}>
            注册并开始
          </Button>
          <p className="text-center text-xs text-slate-400">
            已有账号？<a href="/login">直接登录</a>
          </p>
        </form>
      </Card>
    </main>
  );
}
