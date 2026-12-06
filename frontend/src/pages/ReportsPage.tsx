import { useState } from "react";
import { api, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { ErrorBox, PageHeader, Spinner } from "@/components/ui";

const TABS = [
  { key: "sales", label: "المبيعات" },
  { key: "profit", label: "الأرباح" },
  { key: "expenses", label: "المصروفات" },
  { key: "inventory", label: "المخزون" },
];

const LABELS: Record<string, string> = {
  net_revenue: "صافي الإيراد",
  gross_revenue: "إجمالي المبيعات",
  refunds: "مرتجعات",
  cogs: "تكلفة البضاعة المباعة",
  gross_profit: "ربح إجمالي",
  expenses: "مصروفات",
  net_profit: "ربح صافي",
  cash_in: "المقبوضات",
  cash_out: "المدفوعات",
  cash_balance: "السيولة",
  receivables: "مستحقات",
  sales_count: "عدد المبيعات",
  pending_count: "مبيعات معلقة",
  pending_revenue: "قيمة المعلقة",
  total_products: "عدد المنتجات",
  low_stock_count: "منتجات قربت تخلص",
  out_of_stock_count: "منتجات نافدة",
  stock_value_cost: "قيمة المخزون (تكلفة)",
  stock_value_sale: "قيمة المخزون (بيع)",
  total: "الإجمالي",
};

const MONEY_KEYS = /revenue|refunds|cogs|profit|expenses|pending_revenue|cash_|receivables|value/;

export default function ReportsPage() {
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const [tab, setTab] = useState("sales");
  const { data, loading, error, reload } = useAsync<any>(
    () =>
      tab === "sales"
        ? api.reportSales()
        : tab === "profit"
          ? api.reportProfit()
          : tab === "expenses"
            ? api.reportExpenses()
            : api.reportInventory(),
    [tab]
  );

  const rows: [string, any][] = [];
  if (data) {
    const source = data.totals ?? data;
    Object.entries(source).forEach(([k, v]) => {
      if (typeof v === "string" || typeof v === "number") rows.push([k, v]);
    });
  }

  return (
    <div>
      <PageHeader title="التقارير" subtitle="إيراد ≠ محصّل ≠ ربح ≠ سيولة ≠ مستحقات" />
      <div className="mb-3 flex gap-2 overflow-x-auto text-xs">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`whitespace-nowrap rounded-full px-3 py-1 ${tab === t.key ? "bg-brand text-white" : "bg-white/5 text-muted"}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {data && rows.length > 0 && (
        <div className="card mb-3">
          {rows.map(([key, value]) => (
            <div className="row" key={key}>
              <span className="text-xs text-muted">{LABELS[key] ?? key}</span>
              <span className="text-sm font-semibold">
                {MONEY_KEYS.test(key) ? money(value, currency) : String(value)}
              </span>
            </div>
          ))}
        </div>
      )}

      {tab === "expenses" && Array.isArray(data?.items) && (
        <div className="card">
          <p className="mb-2 text-xs font-bold text-muted">حسب التصنيف</p>
          {data.items.map((row: any) => (
            <div className="row" key={row.category}>
              <span className="text-sm">{row.category}</span>
              <span className="text-sm font-semibold">{money(row.amount, currency)}</span>
            </div>
          ))}
        </div>
      )}

      {tab === "inventory" && (
        <>
          <div className="card mb-3">
            <p className="mb-2 text-xs font-bold text-muted">الأكثر حركة</p>
            {(data?.top_moving ?? []).length === 0 && (
              <p className="py-3 text-center text-xs text-muted">مفيش حركة مخزون بعد</p>
            )}
            {(data?.top_moving ?? []).map((row: any) => (
              <div className="row" key={row.product_id}>
                <span className="text-sm">{row.name}</span>
                <span className="text-xs text-muted">{row.quantity_moved}</span>
              </div>
            ))}
          </div>
          <div className="card">
            <p className="mb-2 text-xs font-bold text-muted">قربت تخلص</p>
            {(data?.low_stock ?? []).length === 0 && (
              <p className="py-3 text-center text-xs text-muted">كل المنتجات فوق الحد الأدنى</p>
            )}
            {(data?.low_stock ?? []).map((row: any) => (
              <div className="row" key={row.id}>
                <span className="text-sm">{row.name}</span>
                <span className="text-xs text-amber-400">
                  {Number(row.quantity)} / حد {Number(row.min_quantity)}
                </span>
              </div>
            ))}
          </div>
        </>
      )}

      {tab === "profit" && Array.isArray(data?.expenses_by_category) && (
        <div className="card">
          <p className="mb-2 text-xs font-bold text-muted">المصروفات حسب التصنيف</p>
          {data.expenses_by_category.map((row: any) => (
            <div className="row" key={row.category}>
              <span className="text-sm">{row.category}</span>
              <span className="text-sm font-semibold">{money(row.amount, currency)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
