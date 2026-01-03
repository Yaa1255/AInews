# app/main.py
from __future__ import annotations

from fastapi import FastAPI
from app.core.settings import settings
from app.core.logging import setup_logging
from app.db.sqlite import get_conn, init_db

from app.api.v1.health import router as health_router
from app.api.v1.pipeline import router as pipeline_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.articles import router as articles_router
from fastapi.middleware.cors import CORSMiddleware


def create_app() -> FastAPI:
    setup_logging()

    app = FastAPI(title=settings.app_name)

    # 启动时初始化 DB
    conn = get_conn(settings.sqlite_path)
    try:
        init_db(conn)
    finally:
        conn.close()

    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(pipeline_router, prefix=settings.api_prefix)
    app.include_router(dashboard_router, prefix=settings.api_prefix)
    app.include_router(articles_router, prefix=settings.api_prefix)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],  # Vite 默认端口
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    return app


app = create_app()
