import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { EmptyState, ErrorBox, Field, Modal, PageHeader, Spinner } from "@/components/ui";

export default function CustomersPage() {
  const navigate = useNavigate();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const [q, setQ] = useState("");
  const { data, loading, error, reload } = useAsync(() => api.customers({ q: q || undefined, limit: 100 }), [q]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", phone: "", address: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const items = (data as any)?.items ?? data ?? [];

  const create = async () => {
    try {
      await api.createCustomer({ name: form.name.trim(), phone: form.phone || null, address: form.address || null });
      setOpen(false);
      setForm({ name: "", phone: "", address: "" });
      reload();
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  return (
    <div>
      <PageHeader title="العملاء" subtitle={`${(data as any)?.total ?? items.length} عميل`} action={<button className="btn-primary px-3 py-2 text-xs" onClick={() => setOpen(true)}>+ عميل</button>} />
      <input className="input mb-3" placeholder="ابحث بالاسم أو الموبايل" value={q} onChange={(e) => setQ(e.target.value)} />
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && items.length === 0 && <EmptyState title="مفيش عملاء" hint="ضيف عميلك الأول" />}
      <div className="space-y-2">
        {items.map((c: any) => (
          <button key={c.id} onClick={() => navigate(`/customers/${c.id}`)} className="card flex w-full items-center justify-between text-right">
            <div>
              <p className="text-sm font-semibold">{c.name}</p>
              <p className="text-[11px] text-muted">{c.phone ?? "بدون رقم"}</p>
            </div>
            <div className="text-left">
              <p className="text-[11px] text-muted">رصيد</p>
              <p className={`text-sm font-bold ${Number(c.balance) > 0 ? "text-amber-400" : ""}`}>{money(c.balance, currency)}</p>
            </div>
          </button>
        ))}
      </div>
      <Modal open={open} title="عميل جديد" onClose={() => setOpen(false)}>
        <Field label="الاسم"><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
        <Field label="الموبايل"><input className="input" inputMode="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
        <Field label="العنوان"><input className="input" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
        {msg && <p className="mb-2 text-xs text-red-400">{msg}</p>}
        <button className="btn-primary w-full" onClick={create} disabled={form.name.trim().length < 2}>إضافة</button>
      </Modal>
    </div>
  );
}
