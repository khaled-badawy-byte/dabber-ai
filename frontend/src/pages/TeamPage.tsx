import { useState } from "react";
import { api, errorMessage } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { EmptyState, ErrorBox, Field, Modal, PageHeader, Spinner } from "@/components/ui";

const ROLES = ["admin", "manager", "employee", "viewer"];

export default function TeamPage() {
  const { data, loading, error, reload } = useAsync(() => api.team());
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "employee" });
  const [msg, setMsg] = useState<string | null>(null);
  const items = (data as any)?.items ?? data ?? [];

  const invite = async () => {
    setMsg(null);
    try {
      await api.inviteMember(form);
      setOpen(false);
      setForm({ full_name: "", email: "", password: "", role: "employee" });
      reload();
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  const changeRole = async (id: string, role: string) => {
    await api.updateMember(id, { role }).catch((err) => setMsg(errorMessage(err)));
    reload();
  };

  return (
    <div>
      <PageHeader title="الفريق" subtitle="الصلاحيات بتتحقق على السيرفر لكل طلب" action={<button className="btn-primary px-3 py-2 text-xs" onClick={() => setOpen(true)}>+ عضو</button>} />
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      {!loading && items.length === 0 && <EmptyState title="مفيش أعضاء" hint="ضيف موظفينك وحدد صلاحياتهم" />}
      <div className="card">
        {items.map((m: any) => (
          <div className="row" key={m.id}>
            <div>
              <p className="text-sm">{m.full_name ?? m.name}</p>
              <p className="text-[11px] text-muted">{m.email ?? m.user_email ?? ""}</p>
            </div>
            <select className="rounded-lg bg-white/5 px-2 py-1 text-xs" value={m.role} onChange={(e) => changeRole(m.id, e.target.value)} disabled={m.role === "owner"}>
              {m.role === "owner" && <option value="owner">المالك</option>}
              {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>
        ))}
      </div>
      <Modal open={open} title="عضو جديد" onClose={() => setOpen(false)}>
        <Field label="الاسم"><input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
        <Field label="البريد"><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
        <Field label="كلمة سر مبدئية"><input className="input" type="text" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></Field>
        <Field label="الدور">
          <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </Field>
        {msg && <p className="mb-2 text-xs text-red-400">{msg}</p>}
        <button className="btn-primary w-full" onClick={invite} disabled={form.full_name.length < 2 || !form.email || form.password.length < 8}>إضافة</button>
      </Modal>
    </div>
  );
}
