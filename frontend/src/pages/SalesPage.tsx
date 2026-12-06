import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, dateAr, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { EmptyState, ErrorBox, PageHeader, Spinner, StatusBadge } from "@/components/ui";
import type { Sale } from "@/types";

const FILTERS = [
  { key: "", label: "الكل" },
  { key: "completed", label: "مكتملة" },
  { key: "pending", label: "معلقة" },
  { key: "cancelled", label: "ملغاة" },
];

export default function SalesPage() {
  const navigate = useNavigate();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const [status, setStatus] = useState("");
  const { data, loading, error, reload } = useAsync(() => api.sales({ status: status || undefined, limit: 50 }), [status]);
  const items: Sale[] = (data as any)?.items ?? data ?? [];

  return (
    <div>
      <PageHeader title="المبيعات" subtitle={`${(data as any)?.total ?? items.length} عملية`} action={<Link to="/sales/new" className="btn-primary px-3 py-2 text-xs">+ بيع</Link>} />
      <div className="mb-3 flex gap-2 text-xs">
        {FILTERS.map((f) => (
          <button key={f.key} onClick={() => setStatus(f.key)} className={`rounded-full px-3 py-1 ${status === f.key ? "bg-brand text-white" : "bg-white/5 text-muted"}`}>
            {f.label}
          </button>
        ))}
      </div>
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && items.length === 0 && <EmptyState title="مفيش مبيعات" hint="سجل أول بيعة من زرار ➕" />}
      <div className="space-y-2">
        {items.map((s) => (
          <button key={s.id} onClick={() => navigate(`/sales/${s.id}`)} className="card flex w-full items-center justify-between text-right">
            <div>
              <p className="text-sm font-semibold">{s.sale_number}</p>
              <p className="text-[11px] text-muted">{s.customer_name ?? "عميل نقدي"} · {dateAr(s.created_at)}</p>
            </div>
            <div className="text-left">
              <p className="text-sm font-bold">{money(s.total, currency)}</p>
              <StatusBadge status={s.status} />
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}
