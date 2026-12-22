# Wanderly — Tourism Management System

A modern full-stack rewrite of the original PHP/MySQL Tourism Management System.

## Stack
- **Frontend:** React 18, Vite, React Router, Axios, Lucide icons
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic, JWT
- **Database:** SQLite for local development; configure PostgreSQL with DATABASE_URL for deployment

## Features
- Responsive travel discovery homepage and searchable package catalogue
- Package details, date-based booking requests and booking history
- Customer registration/login and profile
- Enquiries and support issue tickets
- Admin dashboard, package CRUD, booking management, user directory, enquiry and issue queues
- Role-protected admin APIs, password hashing, CORS and environment-based configuration

## Quick start

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. The Vite dev server proxies `/api` to FastAPI.

### Seed demo data
On first backend startup, the database is created and sample travel packages are seeded.
Demo admin: `admin@wanderly.local` / `Admin123!`
Demo user: `traveler@example.com` / `Traveler123!`

Change demo credentials and SECRET_KEY before deployment.

## Environment
See `backend/.env.example`. Set `DATABASE_URL`, `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`, and `CORS_ORIGINS` as appropriate.

## Legacy migration note
The original PHP application and its assets are retained at the repository root during this migration. The replacement application lives in `frontend/` and `backend/`. The legacy database should be exported and mapped to the new schema before production cutover; no existing customer records are overwritten by this starter migration.


## Deploy a phone-accessible preview on Railway

The root `Dockerfile` builds the React frontend and packages it with FastAPI, so the app can run as one web service and use a single public URL.

1. Connect Railway to your GitHub account and create a new project from this repository.
2. Choose branch `modernization/react-python` and deploy from the repository root (Railway detects the root `Dockerfile`).
3. Set `APP_ENV=production`, a long random `SECRET_KEY`, a private `ADMIN_EMAIL`, and a strong `ADMIN_PASSWORD`. The fixed demo admin and traveler accounts are disabled in production.
4. Attach Railway PostgreSQL and set `DATABASE_URL` to its connection URL (the backend normalizes Railway's PostgreSQL URL prefixes). For a temporary demo instead, attach a persistent volume at `/data` and set `DATABASE_URL=sqlite:////data/wanderly.db`.
5. Generate a public domain for the service. Railway checks `/api/health` before marking the deployment healthy.

The same-origin deployment serves the React app and its `/api` endpoints from one domain. The local development workflow in the previous section remains unchanged.


## AI / SLM assistant and ML recommendations

Wanderly includes a customer-facing travel assistant, booking-aware answers for signed-in users, persistent chat sessions, feedback, catalogue-grounded package suggestions, and an admin AI & ML workspace.

The package matcher uses TF-IDF content similarity with budget/category preferences. Admin insights show booking trends, a low-data-aware demand projection, cancellation rate, popular packages, model health and assistant usage.

See [AI_SETUP.md](AI_SETUP.md) for provider configuration. The default SLM target is Qwen/Qwen3.5-4B through an OpenAI-compatible hosted inference endpoint. Set `AI_API_KEY` (or `HF_TOKEN`) in the hosting environment; do not expose provider keys in React. Until a model key is configured, the assistant remains in catalogue-matching fallback mode.
