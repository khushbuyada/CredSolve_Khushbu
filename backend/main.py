"""FastAPI application entrypoint for Resolvr."""

from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.api import auth, cases, engineering, evals, knowledge, observability, prds
from backend.config import ROOT_DIR, settings
from backend.db import Base, SessionLocal, engine
from backend.seed import seed_initial_data
from sandbox_app.db import init_sandbox_db

app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    init_sandbox_db()


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.app_name}


app.include_router(auth.router)
app.include_router(cases.router)
app.include_router(prds.router)
app.include_router(engineering.router)
app.include_router(knowledge.router)
app.include_router(observability.router)
app.include_router(evals.router)

frontend_dist = ROOT_DIR / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
