import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { api, errorMessage } from "@/services/api";
import { Field } from "@/components/ui";

declare global {
  interface Window {
    google?: any;
  }
}

const GSI_SRC = "https://accounts.google.com/gsi/client";

export default function LoginPage() {
  const { login, loginWithTelegram, loginWithGoogle } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"telegram" | "password">("password");
  const [googleClientId, setGoogleClientId] = useState<string | null>(null);
  const googleButton = useRef<HTMLDivElement | null>(null);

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

  // Ask the server whether Google sign-in is configured; only then load Google's script.
  useEffect(() => {
    let cancelled = false;
    api
      .googleConfig()
      .then((config: any) => {
        if (!cancelled && config?.enabled && config?.client_id) {
          setGoogleClientId(config.client_id);
        }
      })
      .catch(() => {
        /* no Google button if the server cannot tell us */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const onCredential = useCallback(
    async (response: any) => {
      const credential = response?.credential;
      if (!credential) {
        setError("جوجل مرجّعش توكن صالح، جرّب تاني.");
        return;
      }
      setBusy(true);
      setError(null);
      try {
        await loginWithGoogle(credential);
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setBusy(false);
      }
    },
    [loginWithGoogle]
  );

  useEffect(() => {
    if (!googleClientId) return;
    let cancelled = false;

    const render = () => {
      if (cancelled || !window.google?.accounts?.id) return;
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: onCredential,
        ux_mode: "popup",
        auto_select: false,
      });
      if (googleButton.current) {
        googleButton.current.innerHTML = "";
        window.google.accounts.id.renderButton(googleButton.current, {
          type: "standard",
          theme: "filled_black",
          size: "large",
          shape: "pill",
          text: "continue_with",
          logo_alignment: "center",
          locale: "ar",
          width: 320,
        });
      }
    };

    if (window.google?.accounts?.id) {
      render();
      return () => {
        cancelled = true;
      };
    }

    const existing = document.querySelector<HTMLScriptElement>(`script[src="${GSI_SRC}"]`);
    const script = existing ?? document.createElement("script");
    script.src = GSI_SRC;
    script.async = true;
    script.defer = true;
    script.addEventListener("load", render);
    if (!existing) document.head.appendChild(script);

    return () => {
      cancelled = true;
      script.removeEventListener("load", render);
    };
  }, [googleClientId, onCredential]);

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
        <div className="card">
          {googleClientId && (
            <>
              <div className="flex justify-center" ref={googleButton} />
              <div className="my-4 flex items-center gap-3 text-[11px] text-muted">
                <span className="h-px flex-1 bg-white/10" />
                <span>أو</span>
                <span className="h-px flex-1 bg-white/10" />
              </div>
            </>
          )}

          <form onSubmit={submit}>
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
          </form>

          <p className="mt-4 text-center text-[11px] text-muted">
            لو مش عندك حساب، ابدأ من بوت تليجرام — الحساب بيتعمل تلقائيًا.
          </p>
        </div>
      )}
    </div>
  );
}
