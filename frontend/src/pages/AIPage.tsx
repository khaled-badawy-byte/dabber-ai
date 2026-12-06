import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "@/services/api";
import { PageHeader } from "@/components/ui";

interface Msg { role: "user" | "ai"; text: string; pending?: { id: string; description?: string } }

export default function AIPage() {
  const [status, setStatus] = useState<any>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.aiStatus().then(setStatus).catch(() => setStatus({ enabled: false }));
  }, []);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = async () => {
    const value = text.trim();
    if (!value || busy) return;
    setText("");
    setMessages((m) => [...m, { role: "user", text: value }]);
    setBusy(true);
    try {
      const res: any = await api.aiChat(value);
      setMessages((m) => [...m, { role: "ai", text: res.reply, pending: res.pending_action }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "ai", text: errorMessage(err) }]);
    } finally {
      setBusy(false);
    }
  };

  const act = async (id: string, confirm: boolean) => {
    try {
      const res: any = confirm ? await api.aiConfirm(id) : await api.aiCancel(id);
      setMessages((m) => [...m, { role: "ai", text: res.reply ?? (confirm ? "تم التنفيذ" : "تم الإلغاء") }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "ai", text: errorMessage(err) }]);
    }
  };

  if (status && !status.enabled) {
    return (
      <div>
        <PageHeader title="المساعد الذكي" />
        <div className="card text-sm">
          <p className="font-semibold">ميزات الذكاء الاصطناعي غير مفعّلة</p>
          <p className="mt-2 text-xs text-muted">
            كل الأنظمة التانية شغالة بشكل طبيعي: المخزون، المبيعات، المصروفات، العملاء، الطلبات والتقارير.
            لتفعيل المساعد، ضيف مفتاح مزود AI من إعدادات الإدارة.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-[70vh] flex-col">
      <PageHeader title="المساعد الذكي" subtitle="اطلب بالعامية: «بعت 3 تيشيرتات بـ 250»" />
      <div className="flex-1 space-y-2">
        {messages.length === 0 && (
          <div className="card text-xs text-muted">
            جرّب: «إيه أكتر منتج بيحقق ربح؟» · «مصاريف الشهر كام؟» · «ضيف منتج شاحن بـ 150 وتكلفة 90»
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm ${m.role === "user" ? "ml-auto bg-brand text-white" : "bg-[color:var(--surface)]"}`}>
            <p className="whitespace-pre-wrap">{m.text}</p>
            {m.pending && (
              <div className="mt-2 flex gap-2">
                <button className="btn-primary px-3 py-1 text-xs" onClick={() => act(m.pending!.id, true)}>تأكيد</button>
                <button className="btn-ghost px-3 py-1 text-xs" onClick={() => act(m.pending!.id, false)}>إلغاء</button>
              </div>
            )}
          </div>
        ))}
        {busy && <p className="text-xs text-muted">المساعد بيكتب...</p>}
        <div ref={bottom} />
      </div>
      <div className="sticky bottom-20 mt-3 flex gap-2">
        <input className="input" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()} placeholder="اكتب طلبك..." />
        <button className="btn-primary px-4" onClick={send} disabled={busy}>إرسال</button>
      </div>
    </div>
  );
}
