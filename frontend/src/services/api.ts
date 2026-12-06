import axios from "axios";

const BASE = (import.meta as any).env?.VITE_API_URL || "/api/v1";
const TOKEN_KEY = "dabber.token";
const WS_KEY = "dabber.workspace";

export const store = {
  get token() {
    return localStorage.getItem(TOKEN_KEY) || "";
  },
  set token(value: string) {
    if (value) localStorage.setItem(TOKEN_KEY, value);
    else localStorage.removeItem(TOKEN_KEY);
  },
  get workspace() {
    return localStorage.getItem(WS_KEY) || "";
  },
  set workspace(value: string) {
    if (value) localStorage.setItem(WS_KEY, value);
    else localStorage.removeItem(WS_KEY);
  },
};

export const http = axios.create({ baseURL: BASE, timeout: 30000 });

http.interceptors.request.use((config) => {
  const token = store.token;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  const workspace = store.workspace;
  if (workspace) config.headers["X-Workspace-Id"] = workspace;
  return config;
});

export function errorMessage(error: unknown): string {
  const detail = (error as any)?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d: any) => d.msg).join(" · ");
  if (detail?.message) return detail.message;
  if ((error as any)?.message === "Network Error") return "تعذر الاتصال بالسيرفر. تأكد إنه شغال.";
  return "حصل خطأ غير متوقع. جرّب تاني.";
}

export const api = {
  login: (identifier: string, password: string) =>
    http.post("/auth/login", { identifier, password }).then((r) => r.data),
  telegram: (init_data: string) =>
    http.post("/auth/telegram", { init_data }).then((r) => r.data),
  googleConfig: () =>
    http.get("/auth/google/config").then((r) => r.data),
  google: (credential: string) =>
    http.post("/auth/google", { credential }).then((r) => r.data),
  me: () => http.get("/auth/me").then((r) => r.data),
  workspaces: () => http.get("/workspaces").then((r) => r.data),
  currentWorkspace: () => http.get("/workspaces/current").then((r) => r.data),
  usage: () => http.get("/workspaces/current/usage").then((r) => r.data),
  updateWorkspace: (body: any) => http.patch("/workspaces/current", body).then((r) => r.data),

  dashboard: (params?: any) => http.get("/reports/dashboard", { params }).then((r) => r.data),
  reportSales: (params?: any) => http.get("/reports/sales", { params }).then((r) => r.data),
  reportProfit: (params?: any) => http.get("/reports/profit", { params }).then((r) => r.data),
  reportInventory: () => http.get("/reports/inventory").then((r) => r.data),
  reportMonthly: (params?: any) => http.get("/reports/monthly", { params }).then((r) => r.data),
  reportExpenses: (params?: any) => http.get("/reports/expenses", { params }).then((r) => r.data),

  products: (params?: any) => http.get("/products", { params }).then((r) => r.data),
  product: (id: string) => http.get(`/products/${id}`).then((r) => r.data),
  createProduct: (body: any) => http.post("/products", body).then((r) => r.data),
  updateProduct: (id: string, body: any) => http.patch(`/products/${id}`, body).then((r) => r.data),
  deleteProduct: (id: string) => http.delete(`/products/${id}`).then((r) => r.data),
  movements: (params?: any) => http.get("/inventory/movements", { params }).then((r) => r.data),
  adjustStock: (body: any) => http.post("/inventory/adjust", body).then((r) => r.data),
  inventorySummary: () => http.get("/inventory/summary").then((r) => r.data),
  categories: () => http.get("/categories").then((r) => r.data),
  createCategory: (body: any) => http.post("/categories", body).then((r) => r.data),

  sales: (params?: any) => http.get("/sales", { params }).then((r) => r.data),
  sale: (id: string) => http.get(`/sales/${id}`).then((r) => r.data),
  createSale: (body: any) => http.post("/sales", body).then((r) => r.data),
  refundSale: (id: string, body: any) => http.post(`/sales/${id}/refund`, body).then((r) => r.data),
  cancelSale: (id: string) => http.post(`/sales/${id}/cancel`).then((r) => r.data),

  expenses: (params?: any) => http.get("/expenses", { params }).then((r) => r.data),
  createExpense: (body: any) => http.post("/expenses", body).then((r) => r.data),
  deleteExpense: (id: string) => http.delete(`/expenses/${id}`).then((r) => r.data),
  expenseCategories: () => http.get("/expense-categories").then((r) => r.data),

  customers: (params?: any) => http.get("/customers", { params }).then((r) => r.data),
  customer: (id: string) => http.get(`/customers/${id}`).then((r) => r.data),
  customerStats: (id: string) => http.get(`/customers/${id}/stats`).then((r) => r.data),
  createCustomer: (body: any) => http.post("/customers", body).then((r) => r.data),
  updateCustomer: (id: string, body: any) => http.patch(`/customers/${id}`, body).then((r) => r.data),
  suppliers: () => http.get("/suppliers").then((r) => r.data),
  createSupplier: (body: any) => http.post("/suppliers", body).then((r) => r.data),

  orders: (params?: any) => http.get("/orders", { params }).then((r) => r.data),
  order: (id: string) => http.get(`/orders/${id}`).then((r) => r.data),
  createOrder: (body: any) => http.post("/orders", body).then((r) => r.data),
  updateOrderStatus: (id: string, body: any) =>
    http.post(`/orders/${id}/status`, body).then((r) => r.data),

  notifications: (params?: any) => http.get("/notifications", { params }).then((r) => r.data),
  readNotification: (id: string) => http.post(`/notifications/${id}/read`).then((r) => r.data),
  readAll: () => http.post("/notifications/read-all").then((r) => r.data),
  notificationPrefs: () => http.get("/notifications/preferences").then((r) => r.data),
  saveNotificationPrefs: (body: any) =>
    http.put("/notifications/preferences", body).then((r) => r.data),

  plans: () => http.get("/subscription/plans").then((r) => r.data),
  subscription: () => http.get("/subscription").then((r) => r.data),
  upgrade: (body: any) => http.post("/subscription/upgrade", body).then((r) => r.data),

  team: () => http.get("/team").then((r) => r.data),
  inviteMember: (body: any) => http.post("/team", body).then((r) => r.data),
  updateMember: (id: string, body: any) => http.patch(`/team/${id}`, body).then((r) => r.data),
  removeMember: (id: string) => http.delete(`/team/${id}`).then((r) => r.data),
  roles: () => http.get("/team/roles").then((r) => r.data),
  permissions: () => http.get("/team/permissions").then((r) => r.data),

  aiStatus: () => http.get("/ai/status").then((r) => r.data),
  aiChat: (message: string) => http.post("/ai/chat", { message }).then((r) => r.data),
  aiConfirm: (id: string) => http.post(`/ai/confirm/${id}`).then((r) => r.data),
  aiCancel: (id: string) => http.post(`/ai/cancel/${id}`).then((r) => r.data),
  aiPending: () => http.get("/ai/pending").then((r) => r.data),
  aiConversations: () => http.get("/ai/conversations").then((r) => r.data),
};

export const money = (value: string | number | null | undefined, currency = "EGP") => {
  const n = Number(value ?? 0);
  const formatted = new Intl.NumberFormat("ar-EG", { maximumFractionDigits: 2 }).format(
    Number.isFinite(n) ? n : 0
  );
  return `${formatted} ${currency}`;
};

export const dateAr = (value?: string | null) =>
  value ? new Intl.DateTimeFormat("ar-EG", { dateStyle: "medium" }).format(new Date(value)) : "—";
