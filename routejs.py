import io
import base64
import time

import cv2
import numpy as np
from PIL import Image
from fastapi import APIRouter
from pydantic import BaseModel
from typing import List

from renderer import strokes_to_image
from ocr_engine import recognize_image, get_ocr

router = APIRouter()


# ========== 请求体模型 ==========

class Point(BaseModel):
    time: int
    x: float
    y: float
    pressure: float = 0.5

class Stroke(BaseModel):
    penColor: str = "#2c3e50"
    dotSize: float = 0
    minWidth: float = 2
    maxWidth: float = 4
    velocityFilterWeight: float = 0.7
    compositeOperation: str = "source-over"
    points: List[Point]

class WriteBoardRequest(BaseModel):
    strokes: List[Stroke]

class ImageOCRRequest(BaseModel):
    image: str
    filename: str


# ========== 图像预处理（与 renderer 统一标准） ==========

def preprocess_for_ocr(img: Image.Image, target_height: int = 128) -> np.ndarray:
    """
    将前端传来的 PNG 图片做与 renderer 相同标准的预处理：
    1. 缩放到统一高度（保持比例）
    2. 转灰度
    3. 二值化 + 膨胀
    这样 PaddleOCR 的检测和识别都能在小图上快速完成。
    """
    # 缩放到 target_height，保持比例
    w, h = img.size
    scale = target_height / h
    new_w = int(w * scale)
    img = img.resize((new_w, target_height), Image.LANCZOS)

    # 转灰度
    gray = img.convert("L")

    img_np = np.array(gray)

    # 简单二值化：灰度 < 200 视为笔画
    img_np = np.where(img_np < 200, 0, 255).astype(np.uint8)

    # 膨胀（实际用 erode）：黑字白底图上取最小值会扩展暗色笔画区域
    # 从而连接断笔、加粗笔画（如果用 dilate 则会做反效果——侵蚀笔画）
    kernel = np.ones((3, 3), np.uint8)
    img_np = cv2.erode(img_np, kernel, iterations=1)

    return img_np


# ========== 路由 ==========

@router.post("/write-board")
async def write_board(body: WriteBoardRequest):
    """
    接收 SignaturePad 轨迹 -> 后端重绘 -> OCR 识别 -> 返回文字
    """
    stroke_count = len(body.strokes)
    print(f"[API /write-board] 收到 {stroke_count} 条笔画")

    strokes_data = [stroke.model_dump() for stroke in body.strokes]
    img_array = strokes_to_image(strokes_data)

    t0 = time.time()
    try:
        text = recognize_image(img_array)
    except Exception as e:
        print(f"[API /write-board] OCR 识别异常: {e}")
        text = ""
    elapsed = time.time() - t0
    print(f"[API /write-board] 识别结果: 「{text}」 (耗时 {elapsed:.2f}s)")

    return {
        "message": "ok",
        "stroke_count": stroke_count,
        "text": text,
        "elapsed_ms": round(elapsed * 1000),
    }


@router.post("/image-ocr")
async def image_ocr(image_data: ImageOCRRequest):
    """
    接收 Base64 图片 -> 预处理（缩放+二值化+膨胀） -> OCR 识别
    修复：
    1. 使用单例 OCR 引擎，不再每次请求重新加载模型
    2. 对大图做缩放预处理，与 write-board 走相同标准
    """
    print(f"[API /image-ocr] 收到图片: {image_data.filename}")

    # 解码 Base64
    b64 = image_data.image
    if "," in b64:
        b64 = b64.split(",")[1]
    image_bytes = base64.b64decode(b64)
    image = Image.open(io.BytesIO(image_bytes))

    # RGBA 转 RGB
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[3])
        image = background

    # 预处理：缩放 + 二值化 + 膨胀（与 renderer 统一标准）
    t0 = time.time()
    img_np = preprocess_for_ocr(image)

    # 使用单例 OCR 引擎
    try:
        text = recognize_image(img_np)
    except Exception as e:
        print(f"[API /image-ocr] OCR 识别异常: {e}")
        text = ""
    elapsed = time.time() - t0
    print(f"[API /image-ocr] 图片原始尺寸: {image.size} -> 预处理后: {img_np.shape}")
    print(f"[API /image-ocr] 识别结果: 「{text}」 (耗时 {elapsed:.2f}s)")

    return {
        "success": True,
        "text": text,
        "elapsed_ms": round(elapsed * 1000),
    }
