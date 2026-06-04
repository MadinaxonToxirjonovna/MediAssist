# MediAssist — AI Health Portal · AI sog'liq portali

A multi-module health platform built on top of the original Pima Diabetes
research. Implements AI symptom triage (text + image), diabetes screening,
medication and doctor-appointment reminders, doctor chat, and health news —
all in one FastAPI service.

> ⚠️ **Medical disclaimer:** Decision-support only. **Not a replacement for
> a professional medical diagnosis.** In emergencies in Uzbekistan, call
> **103**.

---

## Features

| Module | Description |
|---|---|
| 🔐 **Accounts** | Email registration / login / logout. Roles: user, doctor, admin. |
| 🛡️ **Admin** | Prototype admin seeded on first run; can promote anyone to doctor or admin. |
| 🏠 **Home** | Health / medicine / healthcare news (RSS), quick links. |
| 🤖 **Diagnose** | Free-text symptoms + optional image → likely conditions across many diseases (diabetes, hypertension, infections, skin, GI, anemia, asthma, mental health…), urgency, advice (UZ + EN). Mock by default; Claude vision when `ANTHROPIC_API_KEY` is set. |
| 🩺 **Diabetes** | scikit-learn model — 8-input clinical form, saved to history. |
| 📜 **History** | All previous predictions per account, with delete. |
| 💊 **Medications** | CRUD with dose, times of day, days of week. Browser notifications when due. |
| 📅 **Appointments** | CRUD for doctor visits (when, where, which doctor). Reminds you in advance. |
| 💬 **AI Assistant (Q&A)** | Ask a question → instant auto-answer (FAQ/AI). If it can't answer, the question is **escalated to a doctor/admin** who replies from the Questions queue. Recent questions + answers are shown. |
| 🌐 **Bilingual** | Uzbek (primary) + English toggle on every page. |
| 📱 **Responsive + PWA** | Phone, tablet, desktop. Installable to home screen. |

## Accounts & roles

- **Register/Login** with email + password (passwords hashed with PBKDF2; stateless
  HMAC-signed tokens kept in `localStorage`).
- **Prototype admin** is created on first startup:
  - email: `admin@mediassist.uz` · password: `admin123`
  - **Change these** via `ADMIN_EMAIL` / `ADMIN_PASSWORD` env vars in production.
- The admin opens **Admin → Users** and sets anyone's role to `user`, `doctor`, or `admin`.
- **Doctors & admins** see a **Questions** page listing escalated questions to answer.

### Q&A escalation flow
```
User asks ──▶ AI tries to auto-answer (FAQ / Claude)
                │ confident          │ not confident
                ▼                    ▼
          status = "ai"        status = "pending" ──▶ shows in doctor/admin
        (instant answer)                               "Questions" queue
                                                            │ doctor replies
                                                            ▼
                                                  status = "doctor"
                                          (answer appears in user's list)
```

---

## Architecture

```
                    ┌────────────── Browser (any device) ──────────────┐
                    │  Static SPA pages (Tailwind, vanilla JS, i18n)   │
                    │  Notifications API · Service worker · WebSocket  │
                    └──────────────────────────┬───────────────────────┘
                                               │  same-origin :8000
                                               ▼
                    ┌──────────────────── FastAPI ────────────────────┐
                    │ /api/diagnose   /api/predict   /api/history     │
                    │ /api/medications /api/appointments  /api/news   │
                    │ /api/chat/ws (WebSocket) · /docs (Swagger)      │
                    │ Static mount at / serves the frontend           │
                    └──────────────┬───────────────────┬──────────────┘
                                   │                   │
                              SQLite (app.db)   ML model (joblib)
                                                AI client (mock / Claude)
```

One process. One port. One launcher.

---

## Project structure

```
diabetes-predictor/
├── frontend/
│   ├── index.html               # Home + news
│   ├── diagnose.html            # AI symptom / image analysis
│   ├── diabetes.html            # Diabetes screening (8 inputs)
│   ├── history.html             # Past predictions
│   ├── medications.html         # Med reminders CRUD
│   ├── appointments.html        # Doctor appointment CRUD
│   ├── chat.html                # WebSocket chat
│   ├── styles.css
│   ├── sw.js                    # Service worker (PWA)
│   ├── manifest.webmanifest
│   ├── diabetes.js              # Diabetes form logic
│   └── assets/
│       ├── common.js            # Shared bootstrap (i18n, nav, fetch, reminders)
│       ├── page.js              # Page-shell helper
│       └── medical-icon.svg
├── backend/
│   ├── main.py                  # FastAPI app
│   ├── database.py              # SQLite schema + helpers
│   ├── ai_client.py             # Mock + Claude diagnosis
│   ├── model_handler.py         # Diabetes model loader
│   ├── validators.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── routers/
│       ├── deps.py              # X-User-Id dependency
│       ├── diagnose.py
│       ├── history.py
│       ├── medications.py
│       ├── appointments.py
│       ├── news.py
│       └── chat.py
├── ml_model/
│   ├── clean_data.py
│   ├── train_model.py
│   ├── predict.py
│   ├── data/                    # raw + cleaned CSVs (generated)
│   └── *.pkl                    # model + scaler (generated)
├── data/                        # SQLite db (generated, gitignored)
├── tests/test_api.py
├── run.py                       # Recommended launcher
├── start.ps1                    # Windows one-shot
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Quick start

### Windows one-shot

```powershell
.\start.ps1
```

Then open <http://localhost:8000/>.

### Manual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
python run.py
```

`run.py` auto-trains the diabetes model on first launch and starts uvicorn.

### Real AI mode (optional)

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
python run.py
```

The `/api/diagnose` endpoint now calls Claude (text + vision). Without the
key, it stays in mock mode — the whole app still works.

---

## API surface

| Method | Path                          | Notes |
|--------|-------------------------------|-------|
| GET    | `/healthz`                    | JSON health |
| GET    | `/api/model-info`             | Diabetes model metrics |
| POST   | `/api/predict`                | Diabetes screening (saved to history if `X-User-Id`) |
| POST   | `/api/diagnose`               | Multipart: `symptoms`, optional `image` |
| GET    | `/api/history?limit=100`      | Per-user history |
| DELETE | `/api/history/{id}`           | |
| GET/POST/PUT/DELETE | `/api/medications[/id]` | CRUD |
| GET    | `/api/medications/due?window_minutes=5` | Used by browser reminder loop |
| GET/POST/PUT/DELETE | `/api/appointments[/id]` | CRUD |
| GET    | `/api/appointments/due?window_minutes=60` | |
| GET    | `/api/news?limit=20`          | RSS aggregator |
| GET    | `/api/chat/history`           | |
| WS     | `/api/chat/ws`                | `{user_id, message}` → assistant reply |

All per-user routes require an `X-User-Id` header. The browser generates one
into `localStorage` automatically — no login needed for the MVP.

---

## Reminders — how they work

1. User clicks **"Eslatmalar"** in the header → grants Notification permission.
2. Every 60 seconds the page polls `/api/medications/due` and
   `/api/appointments/due` and fires `new Notification(...)` for any
   newly-due item.
3. The browser shows the notification natively (system tray on desktop,
   notification shade on Android). De-dupes per session.

> Honest limit: this works while the site is open in a tab. Real
> "alarm-clock when phone is locked" needs Web Push + a backend scheduler —
> the next milestone. The PWA install (`manifest.webmanifest`) reduces the
> chance of the tab being closed on mobile.

---

## Doctor chat — current vs future

- **Now:** WebSocket chat with an AI assistant labelled "AI yordamchi".
  Backed by `ai_client.chat_reply` — mock by default, Claude if API key set.
  Conversation is persisted per device.
- **Next:** swap the responder for a real-doctor portal once accounts +
  doctor onboarding are built. The WebSocket transport stays the same.

---

## News sources

`feedparser` reads:

- Kun.uz, Daryo.uz, Gazeta.uz (Uzbekistan)
- BBC World, Reuters World

Cached in memory for 10 minutes. If `feedparser` can't reach the network, a
small static fallback shows so the home page is never empty.

---

## Docker

```bash
docker compose up --build
```

Single service on port **8000**, serves API + UI together.

---

## Tests

```bash
pytest tests/
```

Tests touching the prediction endpoint require the diabetes model artifacts;
they skip automatically if missing.

---

## Ethics & privacy

- All per-user data lives in SQLite on the server, keyed by an opaque
  device-generated ID. No phone numbers, no e-mail addresses, no login.
- Disclaimer banner is visible on every page.
- AI urgency rules escalate to **"Call 103 NOW"** for chest pain, severe
  bleeding, breathing failure, and loss of consciousness.
