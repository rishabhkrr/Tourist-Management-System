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



## AI / ML and our own SLM

The travel assistant and admin AI workspace are deployed. The package recommender uses TF-IDF content similarity; demand projections are simple statistical trends from stored booking records. The generative chat model is being built in-house from random initialization, with a custom BPE tokenizer and PyTorch decoder-only Transformer—no pretrained LLM weights or third-party LLM API. See the SLM training guide in slm/README.md and AI / ML setup in AI_SETUP.md. A trained checkpoint is not bundled yet: train on a GPU with an appropriately sized, licensed corpus, then install checkpoint.pt and tokenizer.json into the private inference environment.
