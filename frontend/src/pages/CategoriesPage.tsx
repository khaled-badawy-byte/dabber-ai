import { useState } from "react";
import { api, errorMessage } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { ErrorBox, Field, Modal, PageHeader, Spinner } from "@/components/ui";

export default function CategoriesPage() {
  const { data, loading, error, reload } = useAsync(() => api.categories());
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const items = (data as any)?.items ?? data ?? [];

  const create = async () => {
    try {
      await api.createCategory({ name: name.trim() });
      setName("");
      setOpen(false);
      reload();
    } catch (err) {
      setMsg(errorMessage(err));
    }
  };

  return (
    <div>
      <PageHeader title="التصنيفات" action={<button className="btn-primary px-3 py-2 text-xs" onClick={() => setOpen(true)}>+ تصنيف</button>} />
      {loading && <Spinner />}
      {error && <ErrorBox message={error} onRetry={reload} />}
      <div className="card">
        {items.length === 0 && <p className="py-4 text-center text-xs text-muted">مفيش تصنيفات بعد</p>}
        {items.map((c: any) => (
          <div className="row" key={c.id}>
            <span className="text-sm">{c.name}</span>
            <span className="text-xs text-muted">{c.products_count ?? ""}</span>
          </div>
        ))}
      </div>
      <Modal open={open} title="تصنيف جديد" onClose={() => setOpen(false)}>
        <Field label="الاسم">
          <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        {msg && <p className="mb-2 text-xs text-red-400">{msg}</p>}
        <button className="btn-primary w-full" onClick={create} disabled={name.trim().length < 2}>إضافة</button>
      </Modal>
    </div>
  );
}
