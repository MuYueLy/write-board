"""
PaddleOCR 引擎封装（适配 PaddleOCR 3.x / PaddleX API）
- 启动时预加载模型，避免首次请求冷启动
- CPU 模式，文字识别优化
"""
import logging
import cv2
import numpy as np

# 抑制 PaddlePaddle 冗余日志
logging.getLogger("ppocr").setLevel(logging.WARNING)

from paddleocr import PaddleOCR

_ocr_instance = None


def get_ocr() -> PaddleOCR:
    """获取单例 OCR 实例（懒加载）"""
    global _ocr_instance
    if _ocr_instance is None:
        print("[OCR] 正在加载 PaddleOCR 模型（首次较慢）...")
        _ocr_instance = PaddleOCR(
            lang="ch",
            use_textline_orientation=False,  # 关闭方向分类，CPU 更快
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            device="cpu",
        )
        print("[OCR] 模型加载完成")
    return _ocr_instance


def preload():
    """启动时预加载，在 FastAPI startup 中调用"""
    get_ocr()


def _extract_text(result) -> str:
    """从 PaddleOCR 的单条结果中提取文字，兼容多种返回值格式。"""
    # PaddleX / PaddleOCR 3.x 对象格式: result.text 或 result.txt
    if hasattr(result, "text"):
        return result.text or ""
    if hasattr(result, "txt"):
        return result.txt or ""

    # dict 格式
    if isinstance(result, dict):
        for key in ("text", "txt", "rec_text"):
            val = result.get(key)
            if val:
                return val
        # rec_texts 是列表
        texts = result.get("rec_texts") or result.get("texts") or []
        if texts:
            return "".join(texts)

    # 旧版 PaddleOCR 返回 tuple: ([[x1,y1],...], ('text', score))
    if isinstance(result, (tuple, list)) and len(result) == 2:
        second = result[1]
        if isinstance(second, (tuple, list)) and len(second) >= 1:
            return str(second[0]) if second[0] else ""

    return ""


def recognize_image(img_array: np.ndarray) -> str:
    """
    对 numpy 图像数组执行 OCR 识别，返回拼接后的文字。
    兼容 PaddleOCR 2.x / 3.x / PaddleX 等多种返回值格式。
    img_array: 灰度或 RGB numpy array
    """
    ocr = get_ocr()

    # 如果是灰度图（2D），转为 3 通道 RGB
    if img_array.ndim == 2:
        img_array = np.stack([img_array] * 3, axis=-1)

    # 保存图像用于调试
    cv2.imwrite("debug_ocr_input.png", img_array)

    # 新版 PaddleOCR 使用 predict 方法
    results = ocr.predict(img_array, use_textline_orientation=False)

    if not results:
        return ""

    lines = []
    for result in results:
        text = _extract_text(result)
        if text:
            lines.append(text)

    return "".join(lines)
