from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api import router as api_router
from app.bootstrap import bootstrap_all
from app.config import settings

logger = logging.getLogger("nexus_qa")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.environ.get("QA_SKIP_BOOTSTRAP", "") != "1":
        try:
            result = bootstrap_all()
            logger.info("QA bootstrap ok: %s", result)
        except Exception:  # noqa: BLE001
            logger.exception("QA bootstrap failed")
    yield


app = FastAPI(
    title="NEXUS QA API",
    version=settings.app_version,
    description="NEXUS QA — 独立 Agent 自动化测试与质量管理平台",
    lifespan=lifespan,
)

origins = [item.strip() for item in settings.qa_cors_origins.split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

FRONTEND_DIST = Path(settings.qa_frontend_dist_dir)


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="接口不存在")
    index = FRONTEND_DIST / "index.html"
    if not index.exists():
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "message": "前端尚未构建：请在 frontend/ 运行 npm run build",
        }
    target = (FRONTEND_DIST / full_path).resolve()
    if full_path and target.is_file() and str(target).startswith(str(FRONTEND_DIST.resolve())):
        return FileResponse(target)
    return FileResponse(index)
