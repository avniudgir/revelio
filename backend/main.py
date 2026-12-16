from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.database import initialize_database
from backend.routes.admin import router as admin_router
from backend.routes.confessions import router as confessions_router
from backend.security import validate_admin_configuration

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_admin_configuration()
    initialize_database()
    yield


app = FastAPI(
    title="REVELIO API",
    description=(
        "Anonymous confession sharing with human moderation. "
        "Submissions stay private until a moderator approves them."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; font-src 'self'; script-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/admin", include_in_schema=False)
def moderator_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "admin.html")


@app.get("/api", tags=["service"])
def api_welcome() -> dict[str, str]:
    return {"message": "Welcome to REVELIO. Visit / for the confession wall and /docs for API documentation."}


app.include_router(confessions_router)
app.include_router(admin_router)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
