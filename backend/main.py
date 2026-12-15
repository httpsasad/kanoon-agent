from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, SessionLocal, engine
from .routers import auth, cases, kanoon, reminders
from .seed import seed_db


def _ensure_reminder_column():
    """Add tracked_cases.remind_days_before to pre-existing DBs.

    create_all only creates missing tables, not missing columns.
    The demo DB reseeds on restart, but a persistent local DB should
    keep working after this upgrade."""
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    if "tracked_cases" not in inspector.get_table_names():
        return
    columns = {c["name"] for c in inspector.get_columns("tracked_cases")}
    if "remind_days_before" not in columns:
        with engine.begin() as conn:
            conn.execute(text(
                "ALTER TABLE tracked_cases ADD COLUMN "
                "remind_days_before INTEGER NOT NULL DEFAULT 1"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_reminder_column()
    db = SessionLocal()
    try:
        seed_db(db)
    finally:
        db.close()
    yield


app = FastAPI(title="KanoonAgent API",
              description="Pakistani legal-document AI agent — MVP: rent agreements. "
                          "Demo only, not legal advice.",
              version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(cases.router, prefix="/api/cases", tags=["cases"])
app.include_router(kanoon.router, prefix="/api/kanoon", tags=["kanoon"])
app.include_router(reminders.router, prefix="/api/reminders", tags=["reminders"])


@app.get("/health")
def health():
    return {"status": "ok", "service": "kanoon-agent"}


# Single-service deploy: when the built React frontend is present
# (frontend/dist, produced by `npm run build` / the root Dockerfile), the
# backend serves it from the same origin. API routes above are registered
# first and keep priority; the SPA fallback below is registered last.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
FRONTEND_INDEX = FRONTEND_DIST / "index.html"


@app.get("/")
def root():
    if FRONTEND_INDEX.is_file():
        return FileResponse(FRONTEND_INDEX)
    return {"message": "KanoonAgent API — rent-agreement MVP",
            "docs": "/docs", "health": "/health",
            "disclaimer": "This is a demo, not legal advice. Consult a licensed lawyer."}


if FRONTEND_INDEX.is_file():
    _assets = FRONTEND_DIST / "assets"
    if _assets.is_dir():
        app.mount("/assets", StaticFiles(directory=_assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        # Unknown API paths stay JSON 404s; everything else is a
        # client-side route (or a static file in dist) -> index.html.
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_INDEX)
