import { useParams } from "react-router-dom";
import { useState } from "react";
import { api, dateAr, errorMessage, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { ErrorBox, PageHeader, Spinner, StatusBadge } from "@/components/ui";

const FLOW = ["pending", "processing", "shipped", "delivered"];

export default function OrderDetailPage() {
  const { id = "" } = useParams();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const { data, loading, error, reload } = useAsync(() => api.order(id), [id]);
  const [msg, setMsg] = useState<string | null>(null);

  if (loading) return <Spinner />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  const order: any = (data as any)?.order ?? data;
  const items = (data as any)?.items ?? order?.items ?? [];
  const history = (data as any)?.timeline ?? order?.timeline ?? [];

  const move = async (status: string) => {
    try {
      await api.updateOrderStatus(order.id, { status });
      reload();
      setMsg("تم تحديث الحالة");
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  return (
    <div>
      <PageHeader title={order.order_number} subtitle={dateAr(order.created_at)} action={<StatusBadge status={order.status} />} />
      <div className="card mb-3">
        {items.map((item: any, index: number) => (
          <div className="row" key={item.id ?? index}>
            <span className="text-sm">{item.product_name ?? item.name ?? "منتج"}</span>
            <span className="text-xs text-muted">{item.quantity} × {money(item.unit_price, currency)}</span>
          </div>
        ))}
        <div className="row"><span className="text-muted">الإجمالي</span><span className="font-bold">{money(order.total, currency)}</span></div>
      </div>
      <div className="card mb-3">
        <p className="mb-2 text-xs text-muted">تحديث الحالة</p>
        <div className="flex flex-wrap gap-2">
          {FLOW.map((s) => (
            <button key={s} className="btn-ghost px-3 py-1.5 text-xs" onClick={() => move(s)} disabled={order.status === s}>
              <StatusBadge status={s} />
            </button>
          ))}
          <button className="btn-danger px-3 py-1.5 text-xs" onClick={() => move("cancelled")}>إلغاء</button>
        </div>
      </div>
      <h2 className="mb-2 text-sm font-bold">سجل الحالات</h2>
      <div className="card">
        {history.length === 0 && <p className="py-3 text-center text-xs text-muted">مفيش تحديثات</p>}
        {history.map((h: any, i: number) => (
          <div className="row" key={i}>
            <span className="text-xs">{h.note ?? "تحديث"}</span>
            <span className="text-[11px] text-muted">{dateAr(h.created_at)}</span>
          </div>
        ))}
      </div>
      {msg && <p className="mt-3 text-center text-xs text-muted">{msg}</p>}
    </div>
  );
}
