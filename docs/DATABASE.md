# قاعدة البيانات — DABBER AI

35 جدول. كل جدول أعمال فيه `workspace_id`، وكل استعلام بيمر عليه.

| الجدول | الأعمدة | أهم الحقول |
|---|---|---|
| `ai_usage` | 12 | workspace_id, provider, model, tokens_in, tokens_out, requests … |
| `audit_logs` | 12 | workspace_id, user_id, action, entity_type, entity_id, before … |
| `error_logs` | 9 | source, message, path, user_id, workspace_id, detail … |
| `permissions` | 6 | code, label_ar, category, id, created_at, updated_at |
| `platform_settings` | 5 | key, value, id, created_at, updated_at |
| `subscription_plans` | 11 | code, name_ar, price_egp, duration_days, limits, features … |
| `users` | 14 | phone, email, password_hash, telegram_id, username, full_name … |
| `workspaces` | 11 | name, business_type, currency, timezone, logo_url, owner_id … |
| `ai_conversations` | 7 | user_id, channel, title, id, workspace_id, created_at … |
| `ai_pending_actions` | 13 | conversation_id, user_id, tool_name, payload, preview, status … |
| `categories` | 7 | name, description, id, workspace_id, created_at, updated_at … |
| `customers` | 13 | name, phone, email, address, notes, tags … |
| `expense_categories` | 6 | name, is_system, id, workspace_id, created_at, updated_at |
| `idempotency_keys` | 9 | key, endpoint, request_hash, response, status_code, id … |
| `import_jobs` | 13 | kind, filename, status, rows_total, rows_ok, rows_failed … |
| `notification_preferences` | 6 | workspace_id, user_id, disabled_types, id, created_at, updated_at |
| `notifications` | 11 | user_id, type, title, body, data, is_read … |
| `payments` | 12 | reference_type, reference_id, direction, method, amount, note … |
| `roles` | 8 | workspace_id, key, label_ar, permissions, is_system, id … |
| `subscriptions` | 11 | workspace_id, plan_id, status, started_at, expires_at, cancelled_at … |
| `suppliers` | 11 | name, phone, email, address, notes, opening_balance … |
| `usage_records` | 8 | workspace_id, metric, period_start, period_end, count, id … |
| `workspace_members` | 9 | workspace_id, user_id, role, status, invited_by, joined_at … |
| `ai_messages` | 10 | conversation_id, role, content, tool_calls, tool_results, tokens_in … |
| `expenses` | 14 | category_id, supplier_id, amount, description, expense_date, payment_method … |
| `orders` | 18 | order_number, customer_id, status, subtotal, discount_amount, shipping_fee … |
| `products` | 19 | name, description, sku, barcode, category_id, supplier_id … |
| `sales` | 19 | sale_number, customer_id, status, subtotal, discount_amount, shipping_amount … |
| `invoices` | 10 | sale_id, invoice_number, total, status, issued_at, snapshot … |
| `order_items` | 9 | order_id, product_id, product_name, quantity, unit_price, line_total … |
| `order_status_history` | 8 | order_id, from_status, to_status, changed_by, note, id … |
| `sale_items` | 11 | sale_id, product_id, product_name, quantity, unit_price, unit_cost … |
| `sale_refunds` | 9 | sale_id, amount, reason, restock, created_by, id … |
| `stock_movements` | 13 | product_id, type, quantity_delta, quantity_after, unit_cost, reference_type … |
| `sale_refund_items` | 9 | refund_id, sale_item_id, product_id, quantity, unit_price, amount … |

## علاقات أساسية
- `workspaces 1─N workspace_members N─1 users`
- `products 1─N stock_movements` (كل تغيير كمية = صف)
- `sales 1─N sale_items N─1 products`، و`sales 1─1 invoices`
- `orders 1─N order_items` + `order_status_history`
- `expenses N─1 expense_categories`، `customers 1─N sales`
- `subscriptions N─1 plans`، و`ai_usage` لكل استدعاء AI

## قيود وسلامة
- مفاتيح أساسية ULID نصية، `created_at`/`updated_at` في كل جدول.
- حذف ناعم (`deleted_at`) للمنتجات والمصروفات والعملاء.
- فهارس مركبة على `(workspace_id, created_at)` و`(workspace_id, status)`.
- `stock_movements` سجل غير قابل للتعديل: التصحيح بحركة عكسية، مش بتعديل القديم.

## الترحيلات
`backend/migrations/versions/0001_initial.py` ينشئ الـ35 جدول + `alembic_version`.
`alembic upgrade head` مجرّب على قاعدة فاضية ونجح.
