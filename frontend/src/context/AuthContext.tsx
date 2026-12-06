import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, store } from "@/services/api";
import type { User, Workspace } from "@/types";

interface AuthState {
  user: User | null;
  workspace: Workspace | null;
  workspaces: Workspace[];
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  loginWithTelegram: (initData: string) => Promise<void>;
  loginWithGoogle: (credential: string) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
  switchWorkspace: (id: string) => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!store.token) {
      setUser(null);
      setWorkspace(null);
      setLoading(false);
      return;
    }
    try {
      const [me, list] = await Promise.all([api.me(), api.workspaces()]);
      setUser((me as any).user ?? me);
      setWorkspaces(list);
      if (!store.workspace && list.length) store.workspace = list[0].id;
      setWorkspace(await api.currentWorkspace());
    } catch {
      store.token = "";
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const afterLogin = async (data: any) => {
    store.token = data.tokens.access_token;
    if (data.workspace?.id) store.workspace = data.workspace.id;
    await load();
  };

  const value = useMemo<AuthState>(
    () => ({
      user,
      workspace,
      workspaces,
      loading,
      login: async (email, password) => afterLogin(await api.login(email, password)),
      loginWithTelegram: async (initData) => afterLogin(await api.telegram(initData)),
      loginWithGoogle: async (credential) => afterLogin(await api.google(credential)),
      logout: () => {
        store.token = "";
        store.workspace = "";
        setUser(null);
        setWorkspace(null);
      },
      refresh: load,
      switchWorkspace: async (id) => {
        store.workspace = id;
        setWorkspace(await api.currentWorkspace());
      },
    }),
    [user, workspace, workspaces, loading, load]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
