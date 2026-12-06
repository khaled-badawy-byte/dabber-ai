import { useEffect, useState } from "react";
import { errorMessage } from "@/services/api";
import { Field, Spinner } from "@/components/ui";

const BASE = (import.meta as any).env?.VITE_API_URL || "/api/v1";

async function adminCall(path: string, options: RequestInit = {}, token?: string) {
  const res = await fetch(`${BASE}/admin${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(options.headers ?? {}) },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail?.message ?? body.detail ?? "فشل الطلب");
  return body;
}

export default function AdminPage() {
  const [token, setToken] = useState(localStorage.getItem("dabber.admin") || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [overview, setOverview] = useState<any>(null);
  const [workspaces, setWorkspaces] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async (tk = token) => {
    if (!tk) return;
    setBusy(true);
    try {
      const [o, w] = await Promise.all([adminCall("/overview", {}, tk), adminCall("/workspaces", {}, tk)]);
      setOverview(o);
      setWorkspaces((w as any).items ?? w);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
      localStorage.removeItem("dabber.admin");
      setToken("");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const data = await adminCall("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      localStorage.setItem("dabber.admin", data.tokens.access_token);
      setToken(data.tokens.access_token);
      await load(data.tokens.access_token);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const activate = async (workspaceId: string) => {
    const planId = prompt("معرّف الخطة (plan id):");
    if (!planId) return;
    try {
      await adminCall(`/subscriptions/${workspaceId}/activate`, { method: "POST", body: JSON.stringify({ plan_id: planId, months: 1 }) }, token);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  if (!token) {
    return (
      <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
        <h1 className="mb-4 text-center text-xl font-bold">لوحة إدارة دَبِّر</h1>
        <form className="card" onSubmit={login}>
          <Field label="بريد الإدارة"><input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label="كلمة السر"><input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          {error && <p className="mb-2 text-xs text-red-400">{error}</p>}
          <button className="btn-primary w-full" disabled={busy}>{busy ? "..." : "دخول"}</button>
        </form>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6">
      <h1 className="mb-4 text-xl font-bold">لوحة الإدارة</h1>
      {busy && <Spinner />}
      {error && <p className="mb-3 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400">{error}</p>}
      {overview && (
        <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ["مساحات العمل", overview.workspaces],
            ["المستخدمون", overview.users],
            ["اشتراكات نشطة", overview.active_subscriptions],
            ["مبيعات المنصة", overview.total_sales],
          ].map(([label, value]) => (
            <div className="card" key={String(label)}>
              <p className="text-[11px] text-muted">{label}</p>
              <p className="text-lg font-bold">{String(value ?? "—")}</p>
            </div>
          ))}
        </div>
      )}
      <div className="card">
        <p className="mb-2 text-sm font-bold">مساحات العمل</p>
        {workspaces.map((w: any) => (
          <div className="row" key={w.id}>
            <div>
              <p className="text-sm">{w.name}</p>
              <p className="text-[11px] text-muted">{w.owner_email ?? ""} · {w.subscription_status ?? ""}</p>
            </div>
            <button className="btn-ghost px-2 py-1 text-[11px]" onClick={() => activate(w.id)}>تفعيل اشتراك</button>
          </div>
        ))}
      </div>
    </div>
  );
}
