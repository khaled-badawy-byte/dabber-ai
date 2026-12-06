# النشر — DABBER AI

## 1) محلي بالكامل (Docker) — المسار الموصى به دلوقتي
```bash
cd dabber-ai
cp .env.example .env
# افتح .env واملأ: SECRET_KEY (نص عشوائي طويل)، TELEGRAM_BOT_TOKEN، ADMIN_EMAIL، ADMIN_PASSWORD
docker compose up -d --build
```
أول تشغيل بيعمل تلقائيًا:
1. `alembic upgrade head` → ينشئ 35 جدول.
2. `python -m app.cli seed` → خطط الاشتراك + حساب الإدارة (من `ADMIN_EMAIL`/`ADMIN_PASSWORD`).
3. `uvicorn` على 8000، والواجهة على 8080، والبوت يبدأ لو التوكن موجود.

| الخدمة | العنوان |
|---|---|
| التطبيق المصغّر | http://localhost:8080 |
| الـ API + /docs | http://localhost:8000/docs |
| لوحة الإدارة | http://localhost:8080/admin |

## 2) ربط تليجرام (HTTPS إلزامي من تليجرام)
```bash
cloudflared tunnel --url http://localhost:8080     # بيعطيك رابط https مؤقت
# من BotFather: /setmenubutton → اختار البوت → الصق الرابط
```

## 3) نشر إنتاجي (توصية، لم يُنفّذ هنا)
- **أغلق بورت 8000 عن الإنترنت** لما يبقى فيه دومين وHTTPS حقيقي:
  غيّر `ports: ["8000:8000"]` إلى `ports: ["127.0.0.1:8000:8000"]` أو اشيله بالكامل،
  وسيب nginx بتاع الواجهة يبروكسي `/api` داخليًا. ده تغيير سطر واحد.
- دومين + شهادة (certbot أو Cloudflare) قبل أي استخدام حقيقي.
- `DATABASE_URL` على PostgreSQL مُدار + نسخ احتياطي يومي مشفّر.
- `REDIS_URL` لمشاركة حدود الطلبات بين العمليات.
- مراقبة: `/api/v1/health` + `error_logs` من لوحة الإدارة.
- `ENV=production` و`SECRET_KEY` قوي و`DEBUG=false`.

## ما تم التحقق منه فعليًا
- `docker compose` **لم يُشغّل**: مفيش Docker في بيئة البناء.
- تم التحقق: ملف الـ YAML بيُقرأ صح (PyYAML)، الخدمات الخمس معرّفة،
  `backend/Dockerfile` و`frontend/Dockerfile` موجودين، و`depends_on` بيشاور على خدمات موجودة.
- لم يتم التحقق: بناء الصور، سحبها، تشغيل الحاويات، أو الترتيب الفعلي للإقلاع.
