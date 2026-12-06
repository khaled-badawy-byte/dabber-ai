import { Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";

const links = [
  { to: "/inventory", label: "المخزون والحركات", icon: "🏷️" },
  { to: "/categories", label: "التصنيفات", icon: "🗂️" },
  { to: "/customers", label: "العملاء", icon: "👥" },
  { to: "/suppliers", label: "الموردين", icon: "🚚" },
  { to: "/orders", label: "الطلبات", icon: "📋" },
  { to: "/expenses", label: "المصروفات", icon: "💸" },
  { to: "/reports", label: "التقارير", icon: "📈" },
  { to: "/ai", label: "المساعد الذكي", icon: "🤖" },
  { to: "/team", label: "الفريق والصلاحيات", icon: "🧑‍💼" },
  { to: "/subscription", label: "الاشتراك", icon: "💳" },
  { to: "/settings", label: "الإعدادات", icon: "⚙️" },
];

export default function MorePage() {
  const { workspace, user } = useAuth();
  return (
    <div>
      <div className="card mb-4 flex items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-bl from-brand to-brand-violet text-lg">
          {user?.full_name?.slice(0, 1) ?? "؟"}
        </div>
        <div>
          <p className="text-sm font-bold">{user?.full_name}</p>
          <p className="text-[11px] text-muted">{workspace?.name} · {workspace?.role ?? ""}</p>
        </div>
      </div>
      <div className="card divide-y divide-white/5 p-0">
        {links.map((l) => (
          <Link key={l.to} to={l.to} className="flex items-center justify-between px-4 py-3 text-sm">
            <span className="flex items-center gap-3"><span>{l.icon}</span>{l.label}</span>
            <span className="text-muted">‹</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
