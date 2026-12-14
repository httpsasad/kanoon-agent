from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, SessionLocal, engine
from .routers import auth, cases, kanoon
from .seed import seed_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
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


@app.get("/health")
def health():
    return {"status": "ok", "service": "kanoon-agent"}


@app.get("/")
def root():
    return {"message": "KanoonAgent API — rent-agreement MVP",
            "docs": "/docs", "health": "/health",
            "disclaimer": "This is a demo, not legal advice. Consult a licensed lawyer."}
