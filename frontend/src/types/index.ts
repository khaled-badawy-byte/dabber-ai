export type Role = "owner" | "admin" | "manager" | "employee" | "viewer";

export interface User {
  id: string;
  full_name: string;
  email?: string | null;
  phone?: string | null;
  telegram_id?: number | null;
  is_active: boolean;
  locale: string;
}

export interface Workspace {
  id: string;
  name: string;
  currency: string;
  role?: Role;
  subscription_status?: string;
  plan?: string | null;
}

export interface Product {
  id: string;
  name: string;
  sku: string;
  barcode?: string | null;
  sale_price: string;
  cost_price: string;
  quantity: string;
  min_quantity: string;
  category_id?: string | null;
  image_url?: string | null;
  status: string;
}

export interface Customer {
  id: string;
  name: string;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  balance: string;
  notes?: string | null;
}

export interface SaleItem {
  id?: string;
  product_id?: string;
  name?: string;
  quantity: string;
  unit_price: string;
  total?: string;
}

export interface Sale {
  id: string;
  sale_number: string;
  customer_id?: string | null;
  customer_name?: string | null;
  subtotal: string;
  discount: string;
  shipping: string;
  total: string;
  paid: string;
  status: string;
  payment_method: string;
  created_at: string;
  items?: SaleItem[];
}

export interface Expense {
  id: string;
  amount: string;
  description: string;
  category_id?: string | null;
  spent_at: string;
  payment_method?: string | null;
}

export interface Order {
  id: string;
  order_number: string;
  customer_id?: string | null;
  status: string;
  total: string;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  type: string;
  title: string;
  body: string;
  is_read: boolean;
  created_at: string;
}

export interface DashboardReport {
  revenue: string;
  receipts: string;
  gross_profit: string;
  net_profit: string;
  cash: string;
  receivables: string;
  sales_count: number;
  expenses_total: string;
  low_stock_count: number;
  pending_count?: number;
  pending_revenue?: string;
  top_products?: { name: string; quantity: string; revenue: string }[];
  series?: { date: string; revenue: string; expenses: string }[];
}

export interface Plan {
  id: string;
  name: string;
  code: string;
  price_monthly: string;
  max_products: number;
  max_members: number;
  max_sales_per_month: number;
  ai_enabled: boolean;
}
