import { useEffect, useState } from "react";
import { api, errorMessage } from "@/services/api";
import { useAuth } from "@/context/AuthContext";
import { Field, PageHeader, Spinner, Toast } from "@/components/ui";

export default function SettingsPage() {
  const { workspace, refresh, user } = useAuth();
  const [form, setForm] = useState({ name: "", currency: "EGP", phone: "" });
  const [prefs, setPrefs] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    setForm({ name: workspace?.name ?? "", currency: workspace?.currency ?? "EGP", phone: (user as any)?.phone ?? "" });
    api.notificationPrefs().then((p: any) => setPrefs(p.disabled_types ?? [])).catch(() => {});
    setLoading(false);
  }, [workspace, user]);

  const save = async () => {
    setMsg(null);
    try {
      await api.updateWorkspace({ name: form.name.trim(), currency: form.currency });
      await api.saveNotificationPrefs({ disabled_types: prefs });
      await refresh();
      setToast("تم الحفظ");
      setTimeout(() => setToast(null), 1600);
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  const types = [
    ["low_stock", "تنبيه المخزون المنخفض"],
    ["out_of_stock", "نفاد منتج"],
    ["new_order", "طلب جديد"],
    ["order_delayed", "طلب متأخر"],
    ["periodic_report", "تقرير دوري"],
    ["subscription_expiring", "قرب انتهاء الاشتراك"],
  ];

  if (loading) return <Spinner />;

  return (
    <div>
      <PageHeader title="الإعدادات" />
      <div className="card mb-3">
        <Field label="اسم النشاط"><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
        <Field label="العملة">
          <select className="input" value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })}>
            {["EGP", "SAR", "AED", "USD", "EUR"].map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </Field>
      </div>
      <div className="card mb-3">
        <p className="mb-2 text-sm font-bold">الإشعارات</p>
        {types.map(([key, label]) => (
          <label key={key} className="row cursor-pointer text-sm">
            <span>{label}</span>
            <input
              type="checkbox"
              checked={!prefs.includes(key)}
              onChange={(e) => setPrefs((p) => (e.target.checked ? p.filter((x) => x !== key) : [...p, key]))}
            />
          </label>
        ))}
      </div>
      {msg && <p className="mb-2 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400">{msg}</p>}
      <button className="btn-primary w-full" onClick={save}>حفظ التغييرات</button>
      {toast && <Toast message={toast} />}
    </div>
  );
}
