"""DataFusion — 量化数据聚合平台入口"""
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

import config
from database.connection import init_db
from api.routes import router as api_router
from services.binance_client import binance

# ─────── 日志 ───────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)-24s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("datafusion")


# ─────── 生命周期 ───────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("正在初始化数据库…")
    await init_db()
    logger.info("数据库初始化完成 ✓")
    logger.info("DataFusion 已启动  →  http://%s:%s", config.HOST, config.PORT)
    yield
    await binance.close()
    logger.info("DataFusion 已关闭")


# ─────── 应用 ───────
app = FastAPI(
    title="DataFusion",
    description="币安量化数据聚合平台",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态资源
app.mount("/static", StaticFiles(directory="static"), name="static")

# API 路由
app.include_router(api_router)


# 主页
@app.get("/")
async def index():
    return FileResponse("templates/index.html")


# ─────── 启动 ───────
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=config.HOST,
        port=config.PORT,
        reload=True,
    )
