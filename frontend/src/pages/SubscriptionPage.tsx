import { api, dateAr, money } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { useAuth } from "@/context/AuthContext";
import { ErrorBox, PageHeader, Spinner, StatusBadge } from "@/components/ui";

export default function SubscriptionPage() {
  const { workspace } = useAuth();
  const currency = workspace?.currency ?? "EGP";
  const sub = useAsync(() => api.subscription());
  const plans = useAsync(() => api.plans());
  const usage = useAsync(() => api.usage());

  if (sub.loading) return <Spinner />;
  if (sub.error) return <ErrorBox message={sub.error} onRetry={sub.reload} />;
  const current: any = (sub.data as any)?.subscription ?? sub.data;
  const planList = (plans.data as any)?.items ?? plans.data ?? [];
  const u: any = usage.data ?? {};

  return (
    <div>
      <PageHeader title="الاشتراك" subtitle={current?.plan_name ?? current?.plan ?? ""} />
      <div className="card mb-3">
        <div className="row"><span className="text-muted">الحالة</span><StatusBadge status={current?.status ?? "pending"} /></div>
        <div className="row"><span className="text-muted">ينتهي في</span><span className="text-sm">{dateAr(current?.expires_at)}</span></div>
        <div className="row"><span className="text-muted">المنتجات</span><span className="text-sm">{u.products ?? "—"} / {u.max_products ?? "—"}</span></div>
        <div className="row"><span className="text-muted">الأعضاء</span><span className="text-sm">{u.members ?? "—"} / {u.max_members ?? "—"}</span></div>
        <div className="row"><span className="text-muted">مبيعات الشهر</span><span className="text-sm">{u.sales_this_month ?? "—"} / {u.max_sales_per_month ?? "—"}</span></div>
      </div>

      <div className="card mb-3 border-amber-500/30 bg-amber-500/10 text-xs text-amber-200">
        الدفع الإلكتروني غير مفعّل حاليًا. للترقية، تواصل مع فريق دَبِّر ويتم التفعيل يدويًا من لوحة الإدارة.
      </div>

      <div className="space-y-2">
        {planList.map((plan: any) => (
          <div className="card" key={plan.id}>
            <div className="flex items-center justify-between">
              <p className="font-bold">{plan.name}</p>
              <p className="text-sm">{money(plan.price_monthly, currency)}<span className="text-[11px] text-muted"> /شهر</span></p>
            </div>
            <p className="mt-1 text-[11px] text-muted">
              {plan.max_products} منتج · {plan.max_members} مستخدم · {plan.max_sales_per_month} بيعة شهريًا
              {plan.ai_enabled ? " · مساعد AI" : ""}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
