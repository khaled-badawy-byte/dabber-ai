import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "@/services/api";
import { Field, PageHeader, Spinner, Toast } from "@/components/ui";

export default function ProductFormPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", sku: "", sale_price: "", cost_price: "", quantity: "0", min_quantity: "5", category_id: "" });
  const [categories, setCategories] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    api.categories().then((res) => setCategories((res as any).items ?? res)).catch(() => {});
    if (id) {
      api.product(id).then((p: any) => setForm({
        name: p.name, sku: p.sku ?? "", sale_price: String(p.sale_price), cost_price: String(p.cost_price),
        quantity: String(p.quantity), min_quantity: String(p.min_quantity), category_id: p.category_id ?? "",
      })).catch((err) => setError(errorMessage(err)));
    }
  }, [id]);

  const set = (key: string, value: string) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const body: any = {
      name: form.name.trim(),
      sale_price: Number(form.sale_price || 0),
      cost_price: Number(form.cost_price || 0),
      min_quantity: Number(form.min_quantity || 0),
      category_id: form.category_id || null,
    };
    if (form.sku.trim()) body.sku = form.sku.trim();
    if (!id) body.quantity = Number(form.quantity || 0);
    try {
      if (id) await api.updateProduct(id, body);
      else await api.createProduct(body);
      setToast(id ? "تم تحديث المنتج" : "تمت إضافة المنتج");
      setTimeout(() => navigate("/products"), 700);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (id && !form.name && !error) return <Spinner />;

  return (
    <div>
      <PageHeader title={id ? "تعديل منتج" : "منتج جديد"} />
      <form className="card" onSubmit={submit}>
        <Field label="اسم المنتج">
          <input className="input" value={form.name} onChange={(e) => set("name", e.target.value)} required minLength={2} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="سعر البيع">
            <input className="input" inputMode="decimal" value={form.sale_price} onChange={(e) => set("sale_price", e.target.value)} required />
          </Field>
          <Field label="سعر التكلفة">
            <input className="input" inputMode="decimal" value={form.cost_price} onChange={(e) => set("cost_price", e.target.value)} />
          </Field>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Field label={id ? "الكمية (من المخزون)" : "الكمية الافتتاحية"}>
            <input className="input" inputMode="decimal" value={form.quantity} onChange={(e) => set("quantity", e.target.value)} disabled={!!id} />
          </Field>
          <Field label="حد التنبيه">
            <input className="input" inputMode="decimal" value={form.min_quantity} onChange={(e) => set("min_quantity", e.target.value)} />
          </Field>
        </div>
        <Field label="الكود (SKU)">
          <input className="input" value={form.sku} onChange={(e) => set("sku", e.target.value)} placeholder="يتولد تلقائيًا لو سيبته فاضي" />
        </Field>
        <Field label="التصنيف">
          <select className="input" value={form.category_id} onChange={(e) => set("category_id", e.target.value)}>
            <option value="">بدون تصنيف</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </Field>
        {error && <p className="mb-3 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400">{error}</p>}
        <div className="flex gap-2">
          <button className="btn-primary flex-1" disabled={busy}>{busy ? "جاري الحفظ..." : "حفظ"}</button>
          <button type="button" className="btn-ghost" onClick={() => navigate(-1)}>إلغاء</button>
        </div>
        {id && (
          <p className="mt-3 text-[11px] text-muted">
            تعديل الكمية بيتم من صفحة المخزون كحركة مسجلة، عشان يفضل سجل كامل.
          </p>
        )}
      </form>
      {toast && <Toast message={toast} />}
    </div>
  );
}
