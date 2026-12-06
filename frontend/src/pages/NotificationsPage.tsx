import { api, dateAr } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { EmptyState, ErrorBox, PageHeader, Spinner } from "@/components/ui";

export default function NotificationsPage() {
  const { data, loading, error, reload } = useAsync(() => api.notifications({ limit: 50 }));
  const items = (data as any)?.items ?? data ?? [];

  const markAll = async () => {
    await api.readAll().catch(() => {});
    reload();
  };

  return (
    <div>
      <PageHeader title="الإشعارات" action={<button className="btn-ghost px-3 py-2 text-xs" onClick={markAll}>تحديد الكل كمقروء</button>} />
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && items.length === 0 && <EmptyState title="مفيش إشعارات" hint="هتلاقي هنا تنبيهات المخزون والطلبات والاشتراك" />}
      <div className="space-y-2">
        {items.map((n: any) => (
          <button
            key={n.id}
            className={`card w-full text-right ${n.is_read ? "opacity-60" : "border-brand/30"}`}
            onClick={async () => {
              if (!n.is_read) await api.readNotification(n.id).catch(() => {});
              reload();
            }}
          >
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold">{n.title}</p>
              {!n.is_read && <span className="h-2 w-2 rounded-full bg-brand" />}
            </div>
            <p className="mt-1 text-xs text-muted">{n.body}</p>
            <p className="mt-1 text-[11px] text-muted">{dateAr(n.created_at)}</p>
          </button>
        ))}
      </div>
    </div>
  );
}
