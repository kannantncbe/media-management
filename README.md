# Media Management API

A production-oriented asynchronous **Media Management API** built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.x (async)**, **Alembic**, **Mailpit** (for local email testing), **Google Gemini** (`google-genai`), and **Pydantic Logfire** for observability.

---

## Features

- **Authentication & RBAC**
  - User registration (`POST /auth/register`) and OAuth2 Password Bearer login (`POST /auth/login`)
  - Argon2 password hashing (`pwdlib[argon2]`) and JWT access tokens (`PyJWT`)
  - Role-based access control (`user` and `admin`) and strict resource-ownership enforcement
- **Email Notifications**
  - Async SMTP email delivery (`aiosmtplib`) with graceful error handling
  - Registration confirmation & email verification (`/auth/verify-email`, `/auth/resend-verification`)
  - Forgot-password & single-use password reset (`/auth/forgot-password`, `/auth/reset-password`)
  - Local email testing via **Mailpit**
- **Image Upload & Processing**
  - Image validation via Pillow (`JPEG`, `PNG`, `WebP`), size limits, and unique filenames
  - Async file storage (`aiofiles`) and background WebP thumbnail generation (`BackgroundTasks`)
  - Static file serving (`/static/...`) and safe file deletion with path-traversal protection
- **Advanced Image Management**
  - Paginated listing with filename search, category/owner/status/active filters, and sorting (`created_at`, `filename`, `file_size`)
  - Dedicated metadata endpoint (`GET /images/{image_id}/metadata`)
  - Activation/deactivation and bulk operations (`status`, `categories`, `delete`)
- **AI-Powered Image Features (Google Gemini)**
  - Swappable `ImageAIProvider` abstraction backed by the official `google-genai` SDK
  - Automatic image resizing/compression (`<= 384px` WebP) and concise prompts to minimize token usage
  - Image description + summary, tag generation, and category classification stored in PostgreSQL with caching (`force=true` to re-run)
- **Observability & Monitoring (Pydantic Logfire)**
  - FastAPI request tracing and system metrics instrumentation (`logfire.instrument_fastapi`, `logfire.instrument_system_metrics`)

### Gemini Token Optimization

| Metric | Before Optimization | After Optimization | Reduction |
| :--- | :---: | :---: | :---: |
| **Input Tokens** | 1,116 | 280 | ~74.9% |
| **Output Tokens** | 137 | 110 | ~19.7% |

---

## Tech Stack

- **Framework:** FastAPI (Python 3.13)
- **Database:** PostgreSQL 16 + SQLAlchemy 2.x (`asyncpg`) + Alembic
- **Auth & Security:** `pwdlib[argon2]`, `PyJWT`, `OAuth2PasswordBearer`
- **Image Processing:** Pillow, `aiofiles`
- **Email:** `aiosmtplib`, Mailpit (Docker)
- **AI:** `google-genai`
- **Observability:** `logfire` (Pydantic Logfire)

---

## Project Structure

```text
media-management/
├── alembic/                  # Database migrations
├── app/
│   ├── api/
│   │   ├── dependencies/     # Auth & RBAC dependencies
│   │   └── routes/           # auth, users, images, ai routes
│   ├── core/                 # Settings (config.py) & security helpers
│   ├── database/             # Async engine, session factory, Base
│   ├── models/               # SQLAlchemy ORM models (User, Image, Category)
│   ├── schemas/              # Pydantic request/response schemas
│   ├── services/             # Business logic, email, image & Gemini services
│   ├── static/               # Uploaded originals & generated thumbnails
│   ├── tasks/                # Background thumbnail processing tasks
│   └── main.py               # FastAPI app entrypoint
├── .env.example              # Environment variable template
├── alembic.ini
└── requirements.txt
```

---

## Getting Started (Windows PowerShell)

### 1. Clone & Activate Virtual Environment

```powershell
git clone <your-repo-url>
cd media-management
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your local values:

```powershell
Copy-Item .env.example .env
```

Generate a strong `JWT_SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Update `.env` with your PostgreSQL credentials, `JWT_SECRET_KEY`, and `GEMINI_API_KEY`.

### 3. Run Database Migrations

Ensure PostgreSQL is running and database `mm_db` exists, then run:

```powershell
alembic upgrade head
```

### 4. Start Mailpit (Local Email Testing)

```powershell
docker run -d --name mailpit -p 1025:1025 -p 8025:8025 axllent/mailpit
```

Mailpit Web UI: `http://localhost:8025`

### 5. Run the Application

```powershell
uvicorn app.main:app --reload
```

- **API Base URL:** `http://127.0.0.1:8000`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **Health Check:** `GET http://127.0.0.1:8000/health/db`

---

## API Overview

| Group | Endpoints |
| :--- | :--- |
| **Auth** | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/verify-email`, `POST /auth/resend-verification`, `POST /auth/forgot-password`, `POST /auth/reset-password` |
| **Users** | `GET /users/`, `POST /users/`, `GET /users/{id}`, `PATCH /users/{id}`, `DELETE /users/{id}`, `GET /users/{id}/images` |
| **Images** | `POST /images/upload`, `GET /images/`, `GET /images/{id}`, `GET /images/{id}/metadata`, `PATCH /images/{id}`, `PATCH /images/{id}/activate`, `PATCH /images/{id}/deactivate`, `DELETE /images/{id}` |
| **Bulk Images** | `POST /images/bulk/status`, `POST /images/bulk/categories`, `POST /images/bulk/delete` |
| **AI (Gemini)** | `POST /ai/images/{id}/describe`, `POST /ai/images/{id}/generate-tags`, `POST /ai/images/{id}/classify`, `GET /ai/images/{id}/results` |

---

## Security Notes

- `.env` and uploaded media files (`app/static/images/originals/*`, `app/static/images/thumbnails/*`) are excluded via `.gitignore`.
- Never commit API keys, JWT secrets, or database passwords.
