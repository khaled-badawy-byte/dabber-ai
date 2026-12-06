import { useState } from "react";
import { api, dateAr, errorMessage } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { ErrorBox, Field, Modal, PageHeader, Spinner, Toast } from "@/components/ui";

const TYPES = [
  { key: "purchase", label: "شراء / توريد" },
  { key: "damage", label: "تالف" },
  { key: "adjustment", label: "تسوية جرد" },
  { key: "return", label: "مرتجع" },
];

export default function InventoryPage() {
  const movements = useAsync(() => api.movements({ limit: 50 }));
  const summary = useAsync(() => api.inventorySummary());
  const products = useAsync(() => api.products({ limit: 100 }));
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ product_id: "", delta: "", movement_type: "purchase", reason: "" });
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const submit = async () => {
    setError(null);
    try {
      await api.adjustStock({
        product_id: form.product_id,
        delta: Number(form.delta),
        movement_type: form.movement_type,
        reason: form.reason || null,
      });
      setOpen(false);
      setForm({ product_id: "", delta: "", movement_type: "purchase", reason: "" });
      setToast("تم تسجيل الحركة");
      movements.reload();
      summary.reload();
      products.reload();
      setTimeout(() => setToast(null), 1800);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const list = (movements.data as any)?.items ?? movements.data ?? [];
  const cards = (summary.data as any) ?? {};
  const productList = (products.data as any)?.items ?? products.data ?? [];

  return (
    <div>
      <PageHeader
        title="المخزون"
        subtitle="كل تغيير في الكمية بيتسجل كحركة"
        action={<button className="btn-primary px-3 py-2 text-xs" onClick={() => setOpen(true)}>+ حركة</button>}
      />
      <div className="mb-3 grid grid-cols-3 gap-2 text-center">
        <div className="card py-2"><p className="text-[11px] text-muted">أصناف</p><p className="font-bold">{cards.total_products ?? "—"}</p></div>
        <div className="card py-2"><p className="text-[11px] text-muted">قيمة المخزون</p><p className="font-bold">{cards.stock_value ?? "—"}</p></div>
        <div className="card py-2"><p className="text-[11px] text-muted">نواقص</p><p className="font-bold text-amber-400">{cards.low_stock_count ?? "—"}</p></div>
      </div>

      {movements.loading && <Spinner />}
      {movements.error && <ErrorBox message={movements.error} onRetry={movements.reload} />}
      <div className="card">
        {list.length === 0 && <p className="py-4 text-center text-xs text-muted">مفيش حركات مخزون بعد</p>}
        {list.map((m: any) => (
          <div className="row" key={m.id}>
            <div>
              <p className="text-sm">{m.product_name ?? m.product?.name ?? "منتج"}</p>
              <p className="text-[11px] text-muted">{dateAr(m.created_at)} · {m.reason ?? m.movement_type}</p>
            </div>
            <span className={`text-sm font-bold ${Number(m.delta) >= 0 ? "text-emerald-400" : "text-red-400"}`}>
              {Number(m.delta) >= 0 ? "+" : ""}{m.delta}
            </span>
          </div>
        ))}
      </div>

      <Modal open={open} title="حركة مخزون" onClose={() => setOpen(false)}>
        <Field label="المنتج">
          <select className="input" value={form.product_id} onChange={(e) => setForm({ ...form, product_id: e.target.value })}>
            <option value="">اختار منتج</option>
            {productList.map((p: any) => (
              <option key={p.id} value={p.id}>{p.name} — متاح {p.quantity}</option>
            ))}
          </select>
        </Field>
        <Field label="الكمية (+ إضافة / - خصم)">
          <input className="input" inputMode="decimal" value={form.delta} onChange={(e) => setForm({ ...form, delta: e.target.value })} placeholder="مثال: 10 أو -3" />
        </Field>
        <Field label="نوع الحركة">
          <select className="input" value={form.movement_type} onChange={(e) => setForm({ ...form, movement_type: e.target.value })}>
            {TYPES.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
          </select>
        </Field>
        <Field label="ملاحظة">
          <input className="input" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
        </Field>
        {error && <p className="mb-2 text-xs text-red-400">{error}</p>}
        <button className="btn-primary w-full" onClick={submit} disabled={!form.product_id || !form.delta}>تسجيل</button>
      </Modal>
      {toast && <Toast message={toast} />}
    </div>
  );
}
