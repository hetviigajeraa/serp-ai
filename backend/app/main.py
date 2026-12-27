"""SERP AI — FastAPI application entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import audits, issues, knowledge, overview, system
from app.core.config import get_settings

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("serp_ai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.database.session import SessionLocal, check_connection, create_all
    from app.models.entities import Audit

    status = check_connection()
    if not status["ok"]:
        log.error("Database connection failed: %s", status.get("error"))
    elif settings.auto_create_tables:
        create_all()
    if status["ok"]:
        # audits interrupted by a restart can never finish — mark them clearly
        with SessionLocal() as db:
            for a in db.query(Audit).filter(Audit.status.in_(["queued", "running"])).all():
                a.status, a.error = "failed", "Interrupted by a server restart"
            db.commit()
    log.info("SERP AI backend ready (database: %s)", status.get("dialect"))
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="SERP AI API", version=settings.version, lifespan=lifespan,
                  description="SERP AI — autonomous, explainable multi-agent SEO auditing and optimization platform. "
                              "Discover. Diagnose. Optimize.")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code,
                            content={"success": False, "data": None, "error": {"message": exc.detail, "code": exc.status_code}, "meta": {}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"success": False, "data": None,
                                                      "error": {"message": details[0]["message"] if details else "Invalid request",
                                                                "code": 422, "details": details}, "meta": {}})

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        log.exception("Unhandled error")
        return JSONResponse(status_code=500, content={"success": False, "data": None,
                                                      "error": {"message": "Internal server error", "code": 500}, "meta": {}})

    app.include_router(system.router)
    app.include_router(knowledge.router)
    app.include_router(overview.router)
    app.include_router(audits.router)
    app.include_router(issues.router)

    @app.get("/", include_in_schema=False)
    def root():
        return {"app": "SERP AI", "docs": "/docs", "health": "/api/health"}

    return app


app = create_app()
