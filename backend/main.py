"""JobMate AI FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from pathlib import Path
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.api import admin, applications, auth, demo, interviews, jobs, profile
from backend.core.config import BASE_DIR, get_settings
from backend.core.logging_config import configure_logging, request_id_ctx
from backend.database.db import close_db_pool, init_db

FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    init_db()
    try:
        yield
    finally:
        close_db_pool()


app = FastAPI(
    title="JobMate AI",
    description="AI-powered career assistant and mock-interview platform (MVP)",
    version="1.1.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    token = request_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        request_id_ctx.reset(token)


# Register API routers
app.include_router(admin.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(jobs.router)
app.include_router(applications.router)
app.include_router(interviews.router)
app.include_router(demo.router)

# Serve frontend static files
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


def _serve_page(relative_path: str):
    target = FRONTEND_DIR / relative_path
    if not target.exists():
        return HTMLResponse("<h1>Page not found</h1>", status_code=404)
    return FileResponse(str(target), media_type="text/html")


@app.get("/", include_in_schema=False)
def page_landing():
    return _serve_page("pages/landing.html")


@app.get("/demo", include_in_schema=False)
def page_demo():
    return _serve_page("pages/demo.html")


@app.get("/login", include_in_schema=False)
def page_login():
    return _serve_page("pages/auth.html")


@app.get("/signup", include_in_schema=False)
def page_signup():
    return _serve_page("pages/auth.html")


@app.get("/forgot-password", include_in_schema=False)
def page_forgot_password():
    return _serve_page("pages/auth.html")


@app.get("/reset-password", include_in_schema=False)
def page_reset_password():
    return _serve_page("pages/auth.html")


@app.get("/dashboard", include_in_schema=False)
def page_dashboard():
    return _serve_page("pages/dashboard.html")
