import { useNavigate, useParams } from "react-router-dom";
import { api, dateAr, errorMessage, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { ErrorBox, PageHeader, Spinner, StatusBadge } from "@/components/ui";
import { useState } from "react";

export default function SaleDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const { data, loading, error, reload } = useAsync(() => api.sale(id), [id]);
  const [msg, setMsg] = useState<string | null>(null);

  if (loading) return <Spinner />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  const sale = (data as any)?.sale ?? data;
  const items = (data as any)?.items ?? sale?.items ?? [];

  const cancel = async () => {
    if (!confirm("متأكد من إلغاء البيعة؟ المخزون هيرجع تلقائيًا.")) return;
    try {
      await api.cancelSale(sale.id);
      reload();
      setMsg("تم إلغاء البيعة");
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  return (
    <div>
      <PageHeader title={sale.sale_number} subtitle={dateAr(sale.created_at)} action={<StatusBadge status={sale.status} />} />
      <div className="card mb-3">
        <p className="text-xs text-muted">العميل</p>
        <p className="text-sm font-semibold">{sale.customer_name ?? "عميل نقدي"}</p>
        <div className="mt-3 space-y-1">
          {items.map((item: any, index: number) => (
            <div className="row" key={item.id ?? index}>
              <span className="text-sm">{item.name ?? item.product_name ?? "منتج"}</span>
              <span className="text-xs text-muted">{item.quantity} × {money(item.unit_price, currency)}</span>
            </div>
          ))}
        </div>
        <div className="mt-2 space-y-1 text-sm">
          <div className="row"><span className="text-muted">الإجمالي</span><span className="font-bold">{money(sale.total, currency)}</span></div>
          <div className="row"><span className="text-muted">المدفوع</span><span>{money(sale.paid, currency)}</span></div>
          <div className="row"><span className="text-muted">المتبقي</span><span className="text-amber-400">{money(Number(sale.total) - Number(sale.paid), currency)}</span></div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <a className="btn-ghost" href={`/api/v1/sales/${sale.id}/invoice.pdf`} target="_blank" rel="noreferrer">تحميل الفاتورة</a>
        <button className="btn-ghost" onClick={() => navigate(`/sales/new`)}>بيعة جديدة</button>
        {sale.status !== "cancelled" && <button className="btn-danger col-span-2" onClick={cancel}>إلغاء البيعة وإرجاع المخزون</button>}
      </div>
      {msg && <p className="mt-3 text-center text-xs text-muted">{msg}</p>}
    </div>
  );
}
