import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage, money } from "@/services/api";
import { useAuth } from "@/context/AuthContext";
import { Field, PageHeader, Spinner, Toast } from "@/components/ui";
import type { Customer, Product } from "@/types";

export default function SaleFormPage() {
  const navigate = useNavigate();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const [products, setProducts] = useState<Product[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [lines, setLines] = useState<{ product_id: string; quantity: string }[]>([]);
  const [customerId, setCustomerId] = useState("");
  const [discount, setDiscount] = useState("0");
  const [shipping, setShipping] = useState("0");
  const [paid, setPaid] = useState("");
  const [method, setMethod] = useState("cash");
  const [status, setStatus] = useState("completed");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.products({ limit: 100 }), api.customers({ limit: 100 })])
      .then(([p, c]) => {
        setProducts((p as any).items ?? p);
        setCustomers((c as any).items ?? c);
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const subtotal = useMemo(
    () =>
      lines.reduce((sum, line) => {
        const product = products.find((p) => p.id === line.product_id);
        return sum + Number(product?.sale_price ?? 0) * Number(line.quantity || 0);
      }, 0),
    [lines, products]
  );
  const total = Math.max(0, subtotal - Number(discount || 0) + Number(shipping || 0));

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      const sale: any = await api.createSale({
        items: lines.filter((l) => l.product_id && Number(l.quantity) > 0).map((l) => ({ product_id: l.product_id, quantity: Number(l.quantity) })),
        discount_amount: Number(discount || 0),
        shipping_amount: Number(shipping || 0),
        payment_method: method,
        status,
        customer_id: customerId || null,
        paid_amount: paid === "" ? undefined : Number(paid),
        idempotency_key: `ui-${Date.now()}`,
      });
      setToast("تم تسجيل البيعة");
      setTimeout(() => navigate(`/sales/${sale.id ?? sale.sale?.id}`), 700);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <Spinner />;

  return (
    <div>
      <PageHeader title="بيعة جديدة" subtitle="الكمية بتتخصم من المخزون فورًا" />
      <div className="card mb-3">
        <p className="label">المنتجات</p>
        {lines.length === 0 && <p className="py-2 text-xs text-muted">اختار منتج من تحت</p>}
        {lines.map((line, index) => {
          const product = products.find((p) => p.id === line.product_id);
          return (
            <div key={index} className="mb-2 flex items-center gap-2">
              <span className="flex-1 text-xs">{product?.name}</span>
              <input
                className="input w-16 text-center"
                inputMode="decimal"
                value={line.quantity}
                onChange={(e) => setLines((ls) => ls.map((l, i) => (i === index ? { ...l, quantity: e.target.value } : l)))}
              />
              <span className="w-20 text-left text-[11px] text-muted">{money(Number(product?.sale_price ?? 0) * Number(line.quantity || 0), currency)}</span>
              <button className="text-red-400" onClick={() => setLines((ls) => ls.filter((_, i) => i !== index))}>✕</button>
            </div>
          );
        })}
        <select className="input mt-1" value="" onChange={(e) => e.target.value && setLines((ls) => [...ls, { product_id: e.target.value, quantity: "1" }])}>
          <option value="">+ ضيف منتج</option>
          {products.map((p) => (
            <option key={p.id} value={p.id}>{p.name} — {p.sale_price} (متاح {p.quantity})</option>
          ))}
        </select>
      </div>

      <div className="card mb-3">
        <Field label="العميل">
          <select className="input" value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
            <option value="">عميل نقدي</option>
            {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="خصم">
            <input className="input" inputMode="decimal" value={discount} onChange={(e) => setDiscount(e.target.value)} />
          </Field>
          <Field label="شحن">
            <input className="input" inputMode="decimal" value={shipping} onChange={(e) => setShipping(e.target.value)} />
          </Field>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Field label="طريقة الدفع">
            <select className="input" value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="cash">كاش</option>
              <option value="bank_transfer">تحويل بنكي</option>
              <option value="e_wallet">محفظة إلكترونية</option>
              <option value="mixed">دفع مختلط</option>
              <option value="other">أخرى</option>
            </select>
          </Field>
          <Field label="المدفوع">
            <input className="input" inputMode="decimal" value={paid} onChange={(e) => setPaid(e.target.value)} placeholder={String(total)} />
          </Field>
        </div>
        <Field label="حالة البيعة">
          <select className="input" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="completed">مكتملة</option>
            <option value="pending">معلقة (لم تُحصّل)</option>
          </select>
        </Field>
      </div>

      <div className="card mb-3 text-sm">
        <div className="row"><span>الإجمالي قبل الخصم</span><span>{money(subtotal, currency)}</span></div>
        <div className="row"><span>المطلوب</span><span className="font-bold">{money(total, currency)}</span></div>
      </div>

      {error && <p className="mb-2 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400">{error}</p>}
      <button className="btn-primary w-full" onClick={submit} disabled={busy || !lines.length}>
        {busy ? "جاري التسجيل..." : "تسجيل البيعة"}
      </button>
      {toast && <Toast message={toast} />}
    </div>
  );
}
