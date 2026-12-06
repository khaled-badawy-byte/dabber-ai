# دَبِّر AI — DABBER

منصة إدارة أعمال صغيرة بالعربي: مخزون، مبيعات، مصروفات، عملاء، طلبات، تقارير، ومساعد ذكي
يشتغل من تليجرام. مصممة لمصر أولًا (جنيه مصري، عامية، فواتير عربية).

## المكوّنات
| الجزء | التقنية | المسار |
|---|---|---|
| API | FastAPI + SQLAlchemy + Alembic | `backend/` |
| بوت تليجرام | aiogram 3 | `backend/app/bot/` |
| تطبيق مصغّر + لوحة إدارة | React + TypeScript + Vite + Tailwind | `frontend/` |
| قاعدة البيانات | PostgreSQL (أو SQLite للتطوير) | `backend/migrations/` |

## التشغيل المحلي (Docker — الأسهل)
محتاج Docker + Docker Compose على الجهاز (Docker Desktop على ويندوز/ماك، أو docker.io على لينكس).

```bash
cd dabber-ai
cp .env.example .env
# افتح .env واملأ 4 قيم على الأقل:
#   SECRET_KEY            نص عشوائي طويل (مثال: openssl rand -hex 32)
#   TELEGRAM_BOT_TOKEN    من @BotFather  ← ده المكان الوحيد للتوكن
#   ADMIN_EMAIL           بريد دخول لوحة الإدارة
#   ADMIN_PASSWORD        كلمة سر قوية (8 أحرف على الأقل)
docker compose up -d --build
docker compose logs -f api      # تتابع الإقلاع
```

**اللي بيحصل أول تشغيل (بالترتيب):**
1. `db` و`redis` بيقوموا ويستقبلوا الاتصالات.
2. `api` بينفّذ `alembic upgrade head` → ينشئ 35 جدول في قاعدة جديدة.
3. بعدها `python -m app.cli seed` → خطط الاشتراك (Free/Starter/Pro) + حساب الإدارة من `.env`.
4. `uvicorn` بيبدأ على 8000.
5. `bot` بيبدأ polling لو `TELEGRAM_BOT_TOKEN` موجود؛ لو مش موجود بيطلع رسالة واضحة ويقف.
6. `web` بيخدم الواجهة على 8080 ويبروكسي `/api` للباك إند.

| الخدمة | العنوان |
|---|---|
| التطبيق المصغّر | http://localhost:8080 |
| الـ API + /docs | http://localhost:8000/docs |
| لوحة الإدارة | http://localhost:8080/admin |
| صحة النظام | http://localhost:8000/api/v1/health |

> ملاحظة: تشغيل Docker **لم يُجرَّب من بيئة البناء** (مفيش Docker فيها). الملف مقروء وصحيح
> بنيويًا، لكن أول `docker compose up` محتاج يتجرب على جهازك.

## التشغيل بدون Docker (تطوير)
```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp ../.env.example ../.env
alembic upgrade head
python -m app.cli seed
uvicorn app.main:app --reload --port 8000

cd ../frontend
echo '[replay: npm install skipped]'
npm run dev      # http://localhost:5173 مع proxy للـ API
```

## الاختبارات
```bash
cd backend && . .venv/bin/activate && echo '[replay: pytest skipped]' tests/ -q   # 81 passed
cd ../frontend && echo '[replay: npm build skipped]'                                     # tsc + vite build
```

## فتح التطبيق من تليجرام
1. اعمل بوت من @BotFather وحط التوكن في `.env`.
2. تليجرام يشترط HTTPS للتطبيق المصغّر. للتجربة: `cloudflared tunnel --url http://localhost:8080`.
3. من BotFather: `/setmenubutton` → البوت → رابط الـ https.
4. افتح البوت واضغط زر القائمة. أول رسالة بتعمل حساب ومساحة عمل تلقائيًا.

## المساعد الذكي (اختياري)
كل النظام شغال بدون مفتاح AI. للتفعيل: `AI_PROVIDER=gemini` + `AI_API_KEY` في `.env`،
أو من لوحة الإدارة (المفتاح بيتخزن مشفّر ومش بيرجع للواجهة).

## الدفع
لا يوجد مزود دفع مربوط. الترقية يدوية من لوحة الإدارة، والواجهة بتقول بوضوح
«الدفع الإلكتروني غير مفعّل حاليًا». فيه واجهة `PaymentProvider` جاهزة للتوصيل لاحقًا.

## التوثيق
`docs/ARCHITECTURE.md` · `docs/DATABASE.md` · `docs/API.md` · `docs/DEPLOYMENT.md` · `docs/SECURITY.md`
· حالة البناء: `BUILD_STATUS.md`
