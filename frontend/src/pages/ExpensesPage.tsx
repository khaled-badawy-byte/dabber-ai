import { useState } from "react";
import { api, dateAr, errorMessage, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { EmptyState, ErrorBox, Field, Modal, PageHeader, Spinner } from "@/components/ui";

export default function ExpensesPage() {
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const { data, loading, error, reload } = useAsync(() => api.expenses({ limit: 100 }));
  const categories = useAsync(() => api.expenseCategories());
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ amount: "", description: "", category_id: "", payment_method: "cash" });
  const [msg, setMsg] = useState<string | null>(null);
  const items = (data as any)?.items ?? data ?? [];
  const cats = (categories.data as any)?.items ?? categories.data ?? [];

  const create = async () => {
    setMsg(null);
    try {
      await api.createExpense({
        amount: Number(form.amount),
        description: form.description.trim(),
        category_id: form.category_id || null,
        payment_method: form.payment_method,
      });
      setOpen(false);
      setForm({ amount: "", description: "", category_id: "", payment_method: "cash" });
      reload();
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  const remove = async (id: string) => {
    if (!confirm("تحذف المصروف؟")) return;
    await api.deleteExpense(id).catch((err) => setMsg(errorMessage(err)));
    reload();
  };

  return (
    <div>
      <PageHeader title="المصروفات" subtitle={`${(data as any)?.total ?? items.length} مصروف`} action={<button className="btn-primary px-3 py-2 text-xs" onClick={() => setOpen(true)}>+ مصروف</button>} />
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && items.length === 0 && <EmptyState title="مفيش مصروفات" hint="سجل مصاريفك عشان الربح الصافي يطلع صح" />}
      <div className="card">
        {items.map((e: any) => (
          <div className="row" key={e.id}>
            <div>
              <p className="text-sm">{e.description}</p>
              <p className="text-[11px] text-muted">{dateAr(e.spent_at)} · {e.category_name ?? "بدون تصنيف"}</p>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold text-red-400">{money(e.amount, currency)}</span>
              <button className="text-xs text-muted" onClick={() => remove(e.id)}>✕</button>
            </div>
          </div>
        ))}
      </div>
      <Modal open={open} title="مصروف جديد" onClose={() => setOpen(false)}>
        <Field label="المبلغ"><input className="input" inputMode="decimal" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
        <Field label="الوصف"><input className="input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="فاتورة كهرباء" /></Field>
        <Field label="التصنيف">
          <select className="input" value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })}>
            <option value="">بدون تصنيف</option>
            {cats.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </Field>
        {msg && <p className="mb-2 text-xs text-red-400">{msg}</p>}
        <button className="btn-primary w-full" onClick={create} disabled={!form.amount || form.description.trim().length < 2}>تسجيل</button>
      </Modal>
    </div>
  );
}
