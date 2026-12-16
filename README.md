# REVELIO

REVELIO is a small, dark-themed confession wall. People can submit a thought without creating an account; every submission stays **pending** until a moderator reviews it. The public feed only returns approved confessions.

> **Privacy note:** REVELIO does not ask submitters for a name, email, or account. It is not a promise of complete anonymity: website operators, network providers, and hosting infrastructure may process technical metadata such as an IP address. The local rate limiter temporarily uses the connecting address in memory and does not save it in the database.

## Features

- Responsive, accessible frontend with category filters, search, loading/error states, and a reporting form.
- Five confession categories: Love, Friendship, School, Secrets, and Life.
- Confessions are limited to 10–500 characters and checked for email addresses, phone numbers, and links.
- A private moderator dashboard with password-hash-based authentication and an approval checklist.
- Reports are stored for moderators; rejected and pending confessions never appear in the public feed.
- Security headers and a modest in-memory rate limit for submissions, reports, and admin requests.
- FastAPI's interactive API documentation at `/docs`.

Automated checks cannot reliably identify every threat, targeted accusation, or harmful message. The submission guidance and moderator checklist are important: review each confession carefully and reject anything that targets, bullies, threatens, harasses, or identifies a person. REVELIO is a learning project, not a substitute for professional moderation or a production security review.

## Technology

- Frontend: HTML, CSS, and vanilla JavaScript
- Backend: Python, FastAPI, and Uvicorn
- Database: PostgreSQL via SQLAlchemy and Psycopg 3
- Tests: pytest, FastAPI TestClient, and SQLite in-memory test database

Python 3.15.3 was checked against the current PyPI `Requires-Python` metadata for FastAPI, Uvicorn, SQLAlchemy, Psycopg, Pydantic, httpx2, and pytest when this project was prepared. Use a virtual environment so packages do not change your global Python installation.

## Windows setup

Open PowerShell in the project folder.

### 1. Create a local Python environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
```

If PowerShell prevents environment activation, you can run commands directly with `.\.venv\Scripts\python.exe` instead.

### 2. Create the PostgreSQL database

The PostgreSQL service should be running. Open PowerShell and connect as your PostgreSQL administrator:

```powershell
& 'C:\Program Files\PostgreSQL\19\bin\psql.exe' -U postgres -d postgres
```

At the `postgres=#` prompt, create a database for REVELIO, then exit:

```sql
CREATE DATABASE revelio;
\q
```

If the database already exists, you can skip that command.

### 3. Configure local secrets

Copy the example file and edit the copy:

```powershell
Copy-Item .env.example .env
notepad .env
```

Set `DATABASE_URL` to your own PostgreSQL username and password. Replace the example password; do not paste it into chat or commit `.env`. URL-encode special characters in the password (for example, `@` as `%40`).

Create a moderator password hash locally; the helper prompts for the password without showing it:

```powershell
python backend\create_admin_hash.py
```

Copy only the printed hash into `ADMIN_PASSWORD_HASH` in `.env`, and set your chosen `ADMIN_USERNAME`. Use a unique password with at least 12 characters.

### 4. Start REVELIO

```powershell
python -m uvicorn backend.main:app --reload
```

Open:

- Website: <http://127.0.0.1:8000/>
- Moderator dashboard: <http://127.0.0.1:8000/admin>
- API welcome: <http://127.0.0.1:8000/api>
- Interactive API docs: <http://127.0.0.1:8000/docs>

The application creates its tables in the configured database the first time it starts. Keep the terminal open while using the site. Stop the local server with `Ctrl+C`.

## Run tests

With the virtual environment active:

```powershell
python -m pytest
```

The automated API tests use an in-memory SQLite database so they do not need your PostgreSQL password and do not alter your PostgreSQL data. Starting the app normally uses the PostgreSQL database configured in `.env`.

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api` | API welcome message (the site itself is served at `/`) |
| GET | `/confessions` | Approved confessions only; accepts `category`, `search`, and `limit` |
| POST | `/confessions` | Submit a confession for moderation |
| POST | `/confessions/{id}/report` | Report an approved confession |
| GET | `/admin/confessions` | List pending submissions (moderator authentication required) |
| POST | `/admin/confessions/{id}/approve` | Approve after confirming the moderation checklist |
| POST | `/admin/confessions/{id}/reject` | Reject a pending submission |
| GET | `/admin/reports` | List reports that have not yet been reviewed |
| POST | `/admin/reports/{id}/resolve` | Mark a report reviewed and optionally remove its confession |

Use `/docs` for request and response schemas. Admin routes use HTTP Basic authentication with the configured moderator username and a PBKDF2-SHA256 password hash. The dashboard keeps credentials only in page memory; use HTTPS before exposing the service outside your computer.

## Project files

- `frontend/index.html`, `frontend/style.css`, and `frontend/script.js` are the public site and its browser behavior.
- `frontend/admin.html` and `frontend/admin.js` are the moderator dashboard.
- `backend/main.py` starts FastAPI, serves the pages and static files, and adds security headers.
- `backend/database.py` reads the database URL from `.env` and creates SQLAlchemy sessions.
- `backend/models.py` defines confession and report tables.
- `backend/schemas.py` validates API input and output.
- `backend/routes/` contains public confession/report endpoints and protected moderation endpoints.
- `backend/security.py` handles password hashing, admin checks, and in-memory rate limits.
- `backend/create_admin_hash.py` creates a password hash without saving or printing the password.
- `tests/test_api.py` checks moderation visibility, reporting, authentication, filters, and invalid input.

## Important limitations

- The rate limiter is held in one process's memory. It resets when the server restarts and is not suitable for multiple server workers or production-scale traffic.
- `create_all` is convenient for a learning project. Use a migration tool such as Alembic before making production schema changes.
- Keep the service local while learning. Before public deployment, use HTTPS, a managed secret store, persistent/distributed rate limiting, backups, and a security review. Do not deploy or publish without first reviewing those requirements.
