"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { useState } from "react";
import { z } from "zod";

import { useAuth } from "@/components/providers";
import { Button, Card, FieldError, Input, Label } from "@/components/ui";
import { ApiError, login } from "@/lib/api";

const schema = z.object({
  email: z.string({ required_error: "请填写邮箱" }).email("请输入合法邮箱"),
  password: z.string({ required_error: "请填写密码" }).min(1, "请输入密码"),
});
type FormData = z.infer<typeof schema>;

export default function LoginPage() {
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
      const data = await login(values.email, values.password);
      setAuth(data.user, data.profile);
      router.replace(data.profile.onboarding_completed ? "/dashboard" : "/onboarding");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "登录失败，请稍后重试");
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center px-6">
      <Card className="w-full max-w-sm">
        <h1 className="text-lg font-bold text-slate-900">登录 WorkEnglish AI</h1>
        <form className="mt-5 space-y-4" onSubmit={handleSubmit(onSubmit)}>
          <div>
            <Label htmlFor="email">邮箱</Label>
            <Input id="email" type="email" placeholder="you@example.com" {...register("email")} />
            <FieldError message={errors.email?.message} />
          </div>
          <div>
            <Label htmlFor="password">密码</Label>
            <Input id="password" type="password" placeholder="••••••••" {...register("password")} />
            <FieldError message={errors.password?.message} />
          </div>
          {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">{error}</p>}
          <Button type="submit" className="w-full" loading={isSubmitting}>
            登录
          </Button>
          <p className="text-center text-xs text-slate-400">
            还没有账号？<a href="/register">立即注册</a>
          </p>
        </form>
      </Card>
    </main>
  );
}
