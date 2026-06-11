"""
轨迹 JSON → 标准化图像
- 根据笔迹 bounding box 动态计算画布尺寸，保留原始比例
- PIL 统一重绘（黑色笔迹，白色背景）
- OpenCV 二值化 + 膨胀增强，弥补断笔
"""
import numpy as np
from PIL import Image, ImageDraw
import cv2


def strokes_to_image(strokes: list, padding: int = 40, target_height: int = 128) -> np.ndarray:
    """
    将 SignaturePad 的笔画轨迹数据转换为预处理后的 numpy 图像。

    参数:
        strokes: 前端传来的笔画列表，每个 stroke 包含 points 数组
        padding: 笔迹周围的留白像素
        target_height: 输出图像的目标高度（宽度按比例缩放）

    返回:
        增强后的灰度 numpy 数组（白底黑字）
    """
    # ---- 1. 计算所有笔迹的 bounding box ----
    all_x = []
    all_y = []
    for stroke in strokes:
        for pt in stroke.get("points", []):
            all_x.append(pt["x"])
            all_y.append(pt["y"])

    if not all_x or not all_y:
        # 空笔迹，返回空白图
        return np.full((target_height, target_height * 3), 255, dtype=np.uint8)

    x_min, x_max = min(all_x), max(all_x)
    y_min, y_max = min(all_y), max(all_y)

    # 原始笔迹区域宽高
    stroke_w = x_max - x_min
    stroke_h = y_max - y_min

    # 防止宽高为 0
    if stroke_w < 1:
        stroke_w = 1
    if stroke_h < 1:
        stroke_h = 1

    # ---- 2. 计算目标画布尺寸（按比例缩放到 target_height）----
    scale = target_height / (stroke_h + 2 * padding)
    canvas_w = int((stroke_w + 2 * padding) * scale)
    canvas_h = target_height

    # 如果宽度超限，以宽度为基准重新计算缩放比，保证全部笔画可见
    max_width = 2048
    if canvas_w > max_width:
        # 重新以宽度约束计算 scale，保持比例
        scale = max_width / (stroke_w + 2 * padding)
        canvas_w = max_width
        canvas_h = int((stroke_h + 2 * padding) * scale)

    # ---- 3. PIL 重绘 ----
    img = Image.new("L", (canvas_w, canvas_h), 255)  # 灰度白底
    draw = ImageDraw.Draw(img)

    # 计算偏移量：将笔迹居中
    offset_x = padding - x_min * scale
    offset_y = (canvas_h - (stroke_h + 2 * padding) * scale) / 2 + padding - y_min * scale

    # 笔画线宽：根据缩放比例调整，保证清晰
    line_width = max(3, int(6 * scale))

    for stroke in strokes:
        points = stroke.get("points", [])
        if len(points) < 2:
            # 单点：画一个圆点
            if points:
                px = int(points[0]["x"] * scale + offset_x)
                py = int(points[0]["y"] * scale + offset_y)
                r = line_width // 2
                draw.ellipse([px - r, py - r, px + r, py + r], fill=0)
            continue

        # 多点：连线
        xy = [(int(p["x"] * scale + offset_x), int(p["y"] * scale + offset_y))
              for p in points]
        draw.line(xy, fill=0, width=line_width, joint="curve")

        # 画圆弧连接（模拟圆角线帽）
        for i in range(len(xy) - 1):
            x1, y1 = xy[i]
            x2, y2 = xy[i + 1]
            r = line_width // 2
            draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=0)
        # 最后一个点
        lx, ly = xy[-1]
        r = line_width // 2
        draw.ellipse([lx - r, ly - r, lx + r, ly + r], fill=0)

    # ---- 4. OpenCV 增强 ----
    img_array = np.array(img)

    # 膨胀（实际用 erode）：黑字白底图上取最小值会扩展暗色笔画区域
    # 从而连接断笔、加粗笔画（如果用 dilate 则会做反效果——侵蚀笔画）
    kernel = np.ones((3, 3), np.uint8)
    img_array = cv2.erode(img_array, kernel, iterations=1)

    return img_array
