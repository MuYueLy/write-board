from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from cores import register_cores
from routejs import router
from ocr_engine import preload


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时预加载 OCR 模型"""
    preload()
    yield


app = FastAPI(lifespan=lifespan)

# 注册 CORS 中间件（必须在路由之前）
register_cores(app)

# 注册 API 路由
app.include_router(router)

# ---- 静态文件 ----
BASE_DIR = Path(__file__).parent

@app.get("/")
async def serve_index():
    """根路径返回 index.html"""
    return FileResponse(BASE_DIR / "index.html")

# 只挂载前端需要的目录，避免暴露 .py 文件
app.mount("/css", StaticFiles(directory=BASE_DIR / "css"), name="css")
app.mount("/js", StaticFiles(directory=BASE_DIR / "js"), name="js")
app.mount("/lib", StaticFiles(directory=BASE_DIR / "lib"), name="lib")
