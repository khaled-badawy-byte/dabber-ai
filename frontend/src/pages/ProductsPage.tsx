import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { EmptyState, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import type { Product } from "@/types";

export default function ProductsPage() {
  const navigate = useNavigate();
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<"" | "low" | "out">("");
  const params = useMemo(() => ({ q: q || undefined, low_stock: filter === "low" || undefined, out_of_stock: filter === "out" || undefined }), [q, filter]);
  const { data, loading, error, reload } = useAsync(() => api.products(params), [params]);

  const items: Product[] = (data as any)?.items ?? data ?? [];
  const total = (data as any)?.total ?? items.length;

  return (
    <div>
      <PageHeader
        title="المنتجات"
        subtitle={`${total} منتج`}
        action={<Link to="/products/new" className="btn-primary px-3 py-2 text-xs">+ منتج</Link>}
      />
      <input className="input mb-2" placeholder="ابحث بالاسم أو الكود" value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="mb-3 flex gap-2 text-xs">
        {[
          { key: "", label: "الكل" },
          { key: "low", label: "قرب يخلص" },
          { key: "out", label: "نافد" },
        ].map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key as any)}
            className={`rounded-full px-3 py-1 ${filter === f.key ? "bg-brand text-white" : "bg-white/5 text-muted"}`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="مفيش منتجات"
          hint="ابدأ بإضافة أول منتج عندك"
          action={<Link to="/products/new" className="btn-primary mt-2 px-4 py-2 text-xs">إضافة منتج</Link>}
        />
      )}

      <div className="space-y-2">
        {items.map((p) => {
          const low = Number(p.quantity) <= Number(p.min_quantity);
          return (
            <button key={p.id} onClick={() => navigate(`/products/${p.id}`)} className="card flex w-full items-center justify-between text-right">
              <div>
                <p className="text-sm font-semibold">{p.name}</p>
                <p className="text-[11px] text-muted">{p.sku}</p>
              </div>
              <div className="text-left">
                <p className="text-sm font-bold">{money(p.sale_price, currency)}</p>
                <p className={`text-[11px] ${low ? "text-amber-400" : "text-muted"}`}>متاح {p.quantity}</p>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
