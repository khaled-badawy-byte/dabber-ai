# واجهة الـ API — DABBER AI

- الأساس: `/api/v1`
- المصادقة: `Authorization: Bearer <access_token>`
- سياق المساحة: `X-Workspace-Id: <workspace_id>` (إلزامي لكل مسار أعمال)
- الأخطاء: `{"detail": {"code": "...", "message": "رسالة عربية"}}`
- التوثيق التفاعلي: `http://localhost:8000/docs`

## المسارات (102)
| الطريقة | المسار |
|---|---|
| `GET` | `/api/v1/health` |
| `POST` | `/api/v1/auth/register` |
| `POST` | `/api/v1/auth/login` |
| `POST` | `/api/v1/auth/telegram` |
| `POST` | `/api/v1/auth/refresh` |
| `GET` | `/api/v1/auth/me` |
| `POST` | `/api/v1/auth/logout` |
| `GET` | `/api/v1/workspaces` |
| `POST` | `/api/v1/workspaces` |
| `GET` | `/api/v1/workspaces/current` |
| `PATCH` | `/api/v1/workspaces/current` |
| `GET` | `/api/v1/workspaces/current/usage` |
| `GET` | `/api/v1/products` |
| `POST` | `/api/v1/products` |
| `GET` | `/api/v1/products/{product_id}` |
| `PATCH` | `/api/v1/products/{product_id}` |
| `DELETE` | `/api/v1/products/{product_id}` |
| `POST` | `/api/v1/products/{product_id}/image` |
| `GET` | `/api/v1/products/{product_id}/movements` |
| `GET` | `/api/v1/categories` |
| `POST` | `/api/v1/categories` |
| `GET` | `/api/v1/inventory/summary` |
| `GET` | `/api/v1/inventory/movements` |
| `POST` | `/api/v1/inventory/adjust` |
| `POST` | `/api/v1/inventory/purchase` |
| `GET` | `/api/v1/sales` |
| `POST` | `/api/v1/sales` |
| `GET` | `/api/v1/sales/{sale_id}` |
| `POST` | `/api/v1/sales/{sale_id}/refund` |
| `POST` | `/api/v1/sales/{sale_id}/cancel` |
| `GET` | `/api/v1/sales/{sale_id}/invoice` |
| `GET` | `/api/v1/sales/{sale_id}/invoice.pdf` |
| `GET` | `/api/v1/expenses` |
| `POST` | `/api/v1/expenses` |
| `PATCH` | `/api/v1/expenses/{expense_id}` |
| `DELETE` | `/api/v1/expenses/{expense_id}` |
| `GET` | `/api/v1/expense-categories` |
| `POST` | `/api/v1/expense-categories` |
| `GET` | `/api/v1/customers` |
| `GET` | `/api/v1/customers/top` |
| `POST` | `/api/v1/customers` |
| `GET` | `/api/v1/customers/{customer_id}` |
| `GET` | `/api/v1/customers/{customer_id}/stats` |
| `PATCH` | `/api/v1/customers/{customer_id}` |
| `DELETE` | `/api/v1/customers/{customer_id}` |
| `GET` | `/api/v1/suppliers` |
| `POST` | `/api/v1/suppliers` |
| `GET` | `/api/v1/suppliers/{supplier_id}/stats` |
| `GET` | `/api/v1/orders` |
| `POST` | `/api/v1/orders` |
| `GET` | `/api/v1/orders/{order_id}` |
| `PATCH` | `/api/v1/orders/{order_id}` |
| `POST` | `/api/v1/orders/{order_id}/status` |
| `GET` | `/api/v1/reports/dashboard` |
| `GET` | `/api/v1/reports/sales` |
| `GET` | `/api/v1/reports/profit` |
| `GET` | `/api/v1/reports/inventory` |
| `GET` | `/api/v1/reports/monthly` |
| `GET` | `/api/v1/reports/expenses` |
| `GET` | `/api/v1/notifications` |
| `POST` | `/api/v1/notifications/{notification_id}/read` |
| `POST` | `/api/v1/notifications/read-all` |
| `GET` | `/api/v1/notifications/preferences` |
| `PUT` | `/api/v1/notifications/preferences` |
| `GET` | `/api/v1/plans` |
| `GET` | `/api/v1/subscription` |
| `POST` | `/api/v1/subscription/upgrade` |
| `GET` | `/api/v1/team` |
| `POST` | `/api/v1/team` |
| `PATCH` | `/api/v1/team/{member_id}` |
| `DELETE` | `/api/v1/team/{member_id}` |
| `GET` | `/api/v1/team/roles` |
| `PATCH` | `/api/v1/team/roles/{role_key}` |
| `GET` | `/api/v1/team/permissions` |
| `GET` | `/api/v1/ai/status` |
| `POST` | `/api/v1/ai/chat` |
| `GET` | `/api/v1/ai/pending` |
| `POST` | `/api/v1/ai/confirm/{action_id}` |
| `POST` | `/api/v1/ai/cancel/{action_id}` |
| `POST` | `/api/v1/ai/marketing` |
| `GET` | `/api/v1/ai/conversations` |
| `GET` | `/api/v1/ai/conversations/{conversation_id}` |
| `POST` | `/api/v1/imports/preview` |
| `POST` | `/api/v1/imports/{job_id}/confirm` |
| `GET` | `/api/v1/imports` |
| `POST` | `/api/v1/admin/auth/login` |
| `GET` | `/api/v1/admin/overview` |
| `GET` | `/api/v1/admin/users` |
| `PATCH` | `/api/v1/admin/users/{user_id}` |
| `GET` | `/api/v1/admin/workspaces` |
| `PATCH` | `/api/v1/admin/workspaces/{workspace_id}` |
| `GET` | `/api/v1/admin/plans` |
| `POST` | `/api/v1/admin/plans` |
| `PATCH` | `/api/v1/admin/plans/{plan_id}` |
| `GET` | `/api/v1/admin/subscriptions` |
| `POST` | `/api/v1/admin/subscriptions/{workspace_id}/activate` |
| `GET` | `/api/v1/admin/errors` |
| `GET` | `/api/v1/admin/ai-config` |
| `PUT` | `/api/v1/admin/ai-config` |
| `GET` | `/api/v1/admin/ai-usage` |
| `POST` | `/api/v1/admin/notifications` |
| `GET` | `/api/v1/admin/audit` |

## ملاحظات
- `POST /auth/telegram` بياخد `init_data` ويتحقق من التوقيع وعمر `auth_date` على السيرفر.
- مسارات `/admin/*` ليها مصادقة منفصلة (audience مختلف) ومش بتشتغل بتوكن المستخدم العادي.
- `POST /ai/chat` بيرجع `reply` و`pending_action` لو الأداة حساسة؛ التأكيد على `/ai/confirm/{id}`.
- `GET /sales/{id}/invoice.pdf` بيرجع PDF عربي (RTL) بخط مضمّن.
- `POST /imports/preview` ثم `POST /imports/{job_id}/confirm` — معاينة قبل أي كتابة.
