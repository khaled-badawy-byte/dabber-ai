import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import { useTheme } from "@/hooks/useAsync";

const tabs = [
  { to: "/", label: "الرئيسية", icon: "🏠" },
  { to: "/products", label: "المنتجات", icon: "📦" },
  { to: "/sales/new", label: "بيع", icon: "➕", primary: true },
  { to: "/sales", label: "المبيعات", icon: "🧾" },
  { to: "/more", label: "المزيد", icon: "☰" },
];

export default function AppLayout() {
  const { workspace, logout } = useAuth();
  const { theme, toggle } = useTheme();
  const [unread, setUnread] = useState(0);
  const location = useLocation();

  useEffect(() => {
    api
      .notifications({ unread_only: true })
      .then((res) => setUnread(res.unread_count ?? res.items?.length ?? 0))
      .catch(() => setUnread(0));
  }, [location.pathname]);

  return (
    <div className="mx-auto flex min-h-screen max-w-lg flex-col">
      <header className="sticky top-0 z-30 flex items-center justify-between gap-2 border-b border-white/5 bg-[color:var(--bg)]/95 px-4 py-3 backdrop-blur">
        <div>
          <p className="text-[11px] text-muted">{workspace?.name ?? "دَبِّر"}</p>
          <p className="text-sm font-bold">دَبِّر <span className="text-brand">AI</span></p>
        </div>
        <div className="flex items-center gap-2">
          <button className="btn-ghost px-2 py-1.5 text-xs" onClick={toggle}>
            {theme === "dark" ? "☀️" : "🌙"}
          </button>
          <Link to="/notifications" className="btn-ghost relative px-2 py-1.5 text-xs">
            🔔
            {unread > 0 && (
              <span className="absolute -top-1 -left-1 rounded-full bg-red-500 px-1.5 text-[10px] text-white">
                {unread}
              </span>
            )}
          </Link>
          <button className="btn-ghost px-2 py-1.5 text-xs" onClick={logout}>
            خروج
          </button>
        </div>
      </header>

      <main className="flex-1 px-4 pb-24 pt-4">
        <Outlet />
      </main>

      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-white/5 bg-[color:var(--surface)]/95 backdrop-blur">
        <div className="mx-auto flex max-w-lg items-center justify-around px-2 py-2">
          {tabs.map((tab) => (
            <NavLink
              key={tab.to}
              to={tab.to}
              end={tab.to === "/"}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 rounded-xl px-3 py-1 text-[11px] ${
                  tab.primary
                    ? "-mt-6 h-12 w-12 justify-center rounded-full bg-gradient-to-bl from-brand to-brand-violet text-lg text-white shadow-card"
                    : isActive
                      ? "text-brand"
                      : "text-muted"
                }`
              }
            >
              <span className={tab.primary ? "" : "text-base"}>{tab.icon}</span>
              {!tab.primary && <span>{tab.label}</span>}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
