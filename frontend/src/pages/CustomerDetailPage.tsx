import { useParams } from "react-router-dom";
import { api, dateAr, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { ErrorBox, PageHeader, Spinner } from "@/components/ui";

export default function CustomerDetailPage() {
  const { id = "" } = useParams();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const customer = useAsync(() => api.customer(id), [id]);
  const stats = useAsync(() => api.customerStats(id), [id]);
  const sales = useAsync(() => api.sales({ customer_id: id, limit: 20 }), [id]);

  if (customer.loading) return <Spinner />;
  if (customer.error) return <ErrorBox message={customer.error} onRetry={customer.reload} />;
  const c: any = (customer.data as any)?.customer ?? customer.data;
  const s: any = stats.data ?? {};
  const list = (sales.data as any)?.items ?? [];

  return (
    <div>
      <PageHeader title={c.name} subtitle={c.phone ?? "بدون رقم"} />
      <div className="mb-3 grid grid-cols-2 gap-2">
        <div className="card"><p className="text-[11px] text-muted">إجمالي الشراء</p><p className="font-bold">{money(s.total_purchases ?? 0, currency)}</p></div>
        <div className="card"><p className="text-[11px] text-muted">المستحق عليه</p><p className="font-bold text-amber-400">{money(s.balance ?? c.balance ?? 0, currency)}</p></div>
        <div className="card"><p className="text-[11px] text-muted">عدد العمليات</p><p className="font-bold">{s.sales_count ?? "—"}</p></div>
        <div className="card"><p className="text-[11px] text-muted">آخر شراء</p><p className="font-bold text-xs">{dateAr(s.last_purchase_at)}</p></div>
      </div>
      <h2 className="mb-2 text-sm font-bold">سجل المبيعات</h2>
      <div className="card">
        {list.length === 0 && <p className="py-4 text-center text-xs text-muted">مفيش مبيعات لسه</p>}
        {list.map((sale: any) => (
          <div className="row" key={sale.id}>
            <div>
              <p className="text-sm">{sale.sale_number}</p>
              <p className="text-[11px] text-muted">{dateAr(sale.created_at)}</p>
            </div>
            <span className="text-sm font-bold">{money(sale.total, currency)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
