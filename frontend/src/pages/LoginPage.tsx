import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { errorMessage } from "@/services/api";
import { Field } from "@/components/ui";

export default function LoginPage() {
  const { login, loginWithTelegram } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"telegram" | "password">("password");

  useEffect(() => {
    const tg = (window as any).Telegram?.WebApp;
    if (tg?.initData) {
      tg.ready();
      tg.expand();
      setMode("telegram");
      setBusy(true);
      loginWithTelegram(tg.initData)
        .catch((err) => setError(errorMessage(err)))
        .finally(() => setBusy(false));
    }
  }, [loginWithTelegram]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <div className="mb-8 text-center">
        <div className="mx-auto mb-3 flex h-16 w-16 items-center justify-center rounded-3xl bg-gradient-to-bl from-brand to-brand-violet text-3xl">
          📊
        </div>
        <h1 className="text-2xl font-bold">دَبِّر <span className="text-brand">AI</span></h1>
        <p className="mt-1 text-sm text-muted">إدارة مخزونك ومبيعاتك وأرباحك من مكان واحد</p>
      </div>

      {busy && mode === "telegram" ? (
        <p className="text-center text-sm text-muted">جاري الدخول عبر تليجرام...</p>
      ) : (
        <form className="card" onSubmit={submit}>
          <Field label="البريد الإلكتروني">
            <input className="input" type="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" required />
          </Field>
          <Field label="كلمة السر">
            <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" required />
          </Field>
          {error && <p className="mb-3 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400">{error}</p>}
          <button className="btn-primary w-full" disabled={busy}>
            {busy ? "جاري الدخول..." : "دخول"}
          </button>
          <p className="mt-4 text-center text-[11px] text-muted">
            لو مش عندك حساب، ابدأ من بوت تليجرام — الحساب بيتعمل تلقائيًا.
          </p>
        </form>
      )}
    </div>
  );
}
