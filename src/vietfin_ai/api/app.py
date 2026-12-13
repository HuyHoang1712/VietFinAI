import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from vietfin_ai.core.config import Settings
from vietfin_ai.core.logging import request_logger
from vietfin_ai.transactions.assistant import Answer, ask
from vietfin_ai.transactions.ledger import initialize


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(
        min_length=1, max_length=160, examples=["Tôi đã chi bao nhiêu tháng 5/2026?"]
    )


def create_app(path: Path | None = None) -> FastAPI:
    settings = Settings()
    path = path or settings.database_path
    logger = request_logger(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        initialize(path)
        yield

    app = FastAPI(
        title="VietFin AI · Demo",
        lifespan=lifespan,
        description="Chỉ dùng dữ liệu mô phỏng. Không nhập thông tin tài chính thật.",
    )

    @app.middleware("http")
    async def log_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = uuid4().hex
        start = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            logger.log(
                logging.ERROR if status >= 500 else logging.INFO,
                "request",
                extra={
                    "request_id": request_id,
                    "status": status,
                    "duration_ms": round((perf_counter() - start) * 1000, 2),
                },
            )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/ask")
    def answer(request: Question) -> Answer:
        try:
            return ask(path, request.question)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    return app
