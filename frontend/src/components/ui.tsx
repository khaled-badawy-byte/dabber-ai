import { ReactNode } from "react";

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-4 flex items-start justify-between gap-3">
      <div>
        <h1 className="text-xl font-bold">{title}</h1>
        {subtitle && <p className="mt-1 text-xs text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function StatCard({ label, value, hint, tone = "brand" }: { label: string; value: string; hint?: string; tone?: "brand" | "violet" | "cyan" | "green" | "red" }) {
  const tones: Record<string, string> = {
    brand: "from-brand/20 to-brand/0 text-brand",
    violet: "from-brand-violet/20 to-brand-violet/0 text-brand-violet",
    cyan: "from-brand-cyan/20 to-brand-cyan/0 text-brand-cyan",
    green: "from-emerald-400/20 to-emerald-400/0 text-emerald-400",
    red: "from-red-400/20 to-red-400/0 text-red-400",
  };
  return (
    <div className={`card bg-gradient-to-bl ${tones[tone]}`}>
      <p className="text-xs text-muted">{label}</p>
      <p className="mt-1 text-lg font-bold text-[color:var(--text)]">{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-muted">{hint}</p>}
    </div>
  );
}

export function Spinner({ label = "جاري التحميل..." }: { label?: string }) {
  return (
    <div className="flex flex-col items-center gap-2 py-10 text-muted">
      <div className="h-6 w-6 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      <span className="text-xs">{label}</span>
    </div>
  );
}

export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center gap-2 py-10 text-center">
      <span className="text-3xl">📦</span>
      <p className="font-semibold">{title}</p>
      {hint && <p className="text-xs text-muted">{hint}</p>}
      {action}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card border-red-500/30 bg-red-500/10 text-sm">
      <p className="font-semibold text-red-400">حصلت مشكلة</p>
      <p className="mt-1 text-xs text-red-300">{message}</p>
      {onRetry && (
        <button className="btn-ghost mt-3" onClick={onRetry}>
          إعادة المحاولة
        </button>
      )}
    </div>
  );
}

export function Modal({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: ReactNode }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-0 sm:items-center sm:p-4" onClick={onClose}>
      <div className="w-full max-w-md rounded-t-3xl bg-[color:var(--surface)] p-4 sm:rounded-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-bold">{title}</h3>
          <button className="text-muted" onClick={onClose} aria-label="إغلاق">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="mb-3 block">
      <span className="label">{label}</span>
      {children}
    </label>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, [string, string]> = {
    paid: ["مدفوعة", "bg-emerald-500/15 text-emerald-400"],
    completed: ["مكتملة", "bg-emerald-500/15 text-emerald-400"],
    delivered: ["تم التسليم", "bg-emerald-500/15 text-emerald-400"],
    pending: ["معلقة", "bg-amber-500/15 text-amber-400"],
    partial: ["مدفوعة جزئيًا", "bg-amber-500/15 text-amber-400"],
    processing: ["قيد التجهيز", "bg-brand/15 text-brand"],
    shipped: ["تم الشحن", "bg-brand-cyan/15 text-brand-cyan"],
    cancelled: ["ملغاة", "bg-red-500/15 text-red-400"],
    refunded: ["مرتجعة", "bg-red-500/15 text-red-400"],
    returned: ["مرتجع", "bg-red-500/15 text-red-400"],
  };
  const [label, cls] = map[status] ?? [status, "bg-white/10 text-muted"];
  return <span className={`badge ${cls}`}>{label}</span>;
}

export function Toast({ message, tone = "ok" }: { message: string; tone?: "ok" | "error" }) {
  return (
    <div className={`fixed inset-x-4 bottom-24 z-50 rounded-xl px-4 py-3 text-sm shadow-card ${tone === "ok" ? "bg-emerald-500 text-white" : "bg-red-500 text-white"}`}>
      {message}
    </div>
  );
}
