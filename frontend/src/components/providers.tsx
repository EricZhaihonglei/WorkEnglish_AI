"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";

import { logout, setAccessToken, tryRestoreSession } from "@/lib/api";
import type { Profile, User } from "@/lib/types";

interface AuthContextValue {
  user: User | null;
  profile: Profile | null;
  loading: boolean;
  setAuth: (user: User, profile: Profile) => void;
  clearAuth: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  profile: null,
  loading: true,
  setAuth: () => {},
  clearAuth: () => {},
});

export function useAuth() {
  return useContext(AuthContext);
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<{ user: User | null; profile: Profile | null }>({ user: null, profile: null });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const session = await tryRestoreSession();
        if (session) setState({ user: session.user, profile: session.profile });
      } catch {
        // 未登录
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const value: AuthContextValue = {
    user: state.user,
    profile: state.profile,
    loading,
    setAuth: (user, profile) => setState({ user, profile }),
    clearAuth: () => setState({ user: null, profile: null }),
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function signOutAndRedirect(router: ReturnType<typeof useRouter>, clearAuth: () => void) {
  logout().finally(() => {
    clearAuth();
    router.replace("/login");
  });
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
      })
  );
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>{children}</AuthProvider>
    </QueryClientProvider>
  );
}
