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
