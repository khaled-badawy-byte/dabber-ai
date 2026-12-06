import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, dateAr, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { EmptyState, ErrorBox, PageHeader, Spinner, StatusBadge } from "@/components/ui";

const STATUSES = ["", "pending", "processing", "shipped", "delivered", "cancelled"];

export default function OrdersPage() {
  const navigate = useNavigate();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const [status, setStatus] = useState("");
  const { data, loading, error, reload } = useAsync(() => api.orders({ status: status || undefined, limit: 50 }), [status]);
  const items = (data as any)?.items ?? data ?? [];

  return (
    <div>
      <PageHeader title="الطلبات" subtitle="طلبات العملاء قبل ما تتحول لبيع" />
      <div className="mb-3 flex gap-2 overflow-x-auto text-xs">
        {STATUSES.map((s) => (
          <button key={s || "all"} onClick={() => setStatus(s)} className={`whitespace-nowrap rounded-full px-3 py-1 ${status === s ? "bg-brand text-white" : "bg-white/5 text-muted"}`}>
            {s ? <StatusBadge status={s} /> : "الكل"}
          </button>
        ))}
      </div>
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && items.length === 0 && <EmptyState title="مفيش طلبات" hint="الطلبات بتتسجل من التطبيق أو من المساعد" />}
      <div className="space-y-2">
        {items.map((o: any) => (
          <button key={o.id} onClick={() => navigate(`/orders/${o.id}`)} className="card flex w-full items-center justify-between text-right">
            <div>
              <p className="text-sm font-semibold">{o.order_number}</p>
              <p className="text-[11px] text-muted">{dateAr(o.created_at)}</p>
            </div>
            <div className="text-left">
              <p className="text-sm font-bold">{money(o.total, currency)}</p>
              <StatusBadge status={o.status} />
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}
