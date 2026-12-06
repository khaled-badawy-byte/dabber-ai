import { Link } from "react-router-dom";
import { api, dateAr, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { ErrorBox, PageHeader, Spinner, StatCard, StatusBadge } from "@/components/ui";

export default function DashboardPage() {
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const { data, loading, error, reload } = useAsync(async () => {
    const [dash, sales] = await Promise.all([api.dashboard(), api.reportSales()]);
    return { dash, totals: (sales as any)?.totals ?? {} };
  }, []);

  if (loading) return <Spinner />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;

  const { dash, totals } = data as any;
  const period = dash.period ?? {};
  const today = dash.today ?? {};
  const recent = dash.recent_sales ?? [];

  return (
    <div>
      <PageHeader title="نظرة عامة" subtitle={`آخر تحديث ${dateAr(new Date().toISOString())}`} />

      <div className="grid grid-cols-2 gap-3">
        <StatCard
          label="إجمالي المبيعات"
          value={money(period.net_revenue ?? totals.net_revenue ?? 0, currency)}
          hint={`${today.sales_count ?? 0} عملية اليوم`}
        />
        <StatCard
          label="المحصّل فعليًا"
          value={money(totals.cash_in ?? 0, currency)}
          hint="الكاش اللي دخل"
          tone="green"
        />
        <StatCard
          label="ربح إجمالي"
          value={money(period.gross_profit ?? totals.gross_profit ?? 0, currency)}
          hint="بعد تكلفة البضاعة"
          tone="cyan"
        />
        <StatCard
          label="ربح صافي"
          value={money(period.net_profit ?? totals.net_profit ?? 0, currency)}
          hint="بعد المصروفات"
          tone="violet"
        />
      </div>

      <div className="mt-3 grid grid-cols-2 gap-3">
        <StatCard label="السيولة" value={money(totals.cash_balance ?? 0, currency)} tone="green" />
        <StatCard
          label="مستحقات لك"
          value={money(totals.receivables ?? 0, currency)}
          hint="مبيعات آجلة"
          tone="red"
        />
      </div>

      <div className="mt-3 card flex items-center justify-between">
        <div>
          <p className="text-xs text-muted">مصروفات الفترة</p>
          <p className="font-bold">{money(period.expenses ?? totals.expenses ?? 0, currency)}</p>
        </div>
        <div className="text-left">
          <p className="text-xs text-muted">منتجات قربت تخلص</p>
          <p className="font-bold text-amber-400">{dash.low_stock_count ?? 0}</p>
        </div>
        <div className="text-left">
          <p className="text-xs text-muted">طلبات مفتوحة</p>
          <p className="font-bold">{dash.orders_open ?? 0}</p>
        </div>
      </div>

      {!!totals.pending_count && (
        <div className="mt-3 card border-amber-500/30 bg-amber-500/10 text-xs text-amber-300">
          عندك {totals.pending_count} بيعة معلقة بقيمة {money(totals.pending_revenue ?? "0", currency)} — محتاجة تحصيل.
        </div>
      )}

      <h2 className="mb-2 mt-6 text-sm font-bold">آخر المبيعات</h2>
      <div className="card">
        {recent.length ? (
          recent.slice(0, 5).map((s: any) => (
            <Link to={`/sales/${s.id}`} className="row" key={s.id}>
              <div>
                <p className="text-sm">{s.sale_number}</p>
                <p className="text-[11px] text-muted">{dateAr(s.sale_date)}</p>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold">{money(s.total, currency)}</span>
                <StatusBadge status={s.status} />
              </div>
            </Link>
          ))
        ) : (
          <p className="py-4 text-center text-xs text-muted">لسه مفيش مبيعات مسجلة</p>
        )}
      </div>

      <div className="mt-4 grid grid-cols-3 gap-2 text-center text-[11px]">
        {[
          { to: "/sales/new", label: "بيعة جديدة", icon: "🧾" },
          { to: "/expenses", label: "مصروف", icon: "💸" },
          { to: "/ai", label: "المساعد", icon: "🤖" },
        ].map((a) => (
          <Link key={a.to} to={a.to} className="card py-3">
            <div className="text-xl">{a.icon}</div>
            <div className="mt-1">{a.label}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}
