"""FastAPI 应用入口。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.errors import AppError, error_body
from app.core.logging import RequestIdMiddleware, setup_logging


def create_app(lifespan_enabled: bool = True) -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.is_sqlite:
            from app.db.session import create_all_if_sqlite

            await create_all_if_sqlite()
        yield
        from app.db.session import dispose_engine

        await dispose_engine()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan if lifespan_enabled else None,
        docs_url="/docs",
        openapi_url="/openapi.json",
    )
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(x) for x in err.get("loc", [])), "message": err.get("msg", "")}
            for err in exc.errors()
        ]
        return JSONResponse(status_code=422, content=error_body("VALIDATION_ERROR", "输入参数不合法。", {"errors": details}))

    @app.exception_handler(Exception)
    async def unhandled_handler(_request, exc: Exception):
        logging.getLogger("app.error").exception("未处理异常: %s", exc)
        return JSONResponse(status_code=500, content=error_body("INTERNAL_ERROR", "服务器内部错误，请稍后重试。"))

    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
