import { useState } from "react";
import { api, errorMessage } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { EmptyState, ErrorBox, Field, Modal, PageHeader, Spinner } from "@/components/ui";

export default function SuppliersPage() {
  const { data, loading, error, reload } = useAsync(() => api.suppliers());
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", phone: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const items = (data as any)?.items ?? data ?? [];

  const create = async () => {
    try {
      await api.createSupplier({ name: form.name.trim(), phone: form.phone || null });
      setOpen(false);
      setForm({ name: "", phone: "" });
      reload();
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  return (
    <div>
      <PageHeader title="الموردين" action={<button className="btn-primary px-3 py-2 text-xs" onClick={() => setOpen(true)}>+ مورد</button>} />
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && items.length === 0 && <EmptyState title="مفيش موردين" hint="ضيف الموردين اللي بتشتري منهم" />}
      <div className="card">
        {items.map((s: any) => (
          <div className="row" key={s.id}>
            <div>
              <p className="text-sm">{s.name}</p>
              <p className="text-[11px] text-muted">{s.phone ?? ""}</p>
            </div>
            <span className="text-xs text-muted">{s.balance ?? ""}</span>
          </div>
        ))}
      </div>
      <Modal open={open} title="مورد جديد" onClose={() => setOpen(false)}>
        <Field label="الاسم"><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
        <Field label="الموبايل"><input className="input" inputMode="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
        {msg && <p className="mb-2 text-xs text-red-400">{msg}</p>}
        <button className="btn-primary w-full" onClick={create} disabled={form.name.trim().length < 2}>إضافة</button>
      </Modal>
    </div>
  );
}
