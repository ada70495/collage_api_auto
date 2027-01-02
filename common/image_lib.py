"""图片工具：生成测试图、解码响应图片、读取尺寸与像素

所有用例里对"产物"的检查都走这里，避免每个用例各写一套 PIL 操作。
"""
import base64
import io

from PIL import Image


def make_image(width=400, height=300, color=(214, 69, 69), mode="RGB", fmt="PNG") -> str:
    """生成纯色图片，返回 base64 字符串"""
    img = Image.new(mode, (width, height), color)
    return to_base64(img, fmt)


def make_shape_image(width=400, height=300, bg=(255, 255, 255), fill=(214, 69, 69), radius=80) -> str:
    """白色底 + 居中实心圆，用于抠图场景"""
    from PIL import ImageDraw

    img = Image.new("RGB", (width, height), bg)
    cx, cy = width // 2, height // 2
    ImageDraw.Draw(img).ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=fill)
    return to_base64(img, "PNG")


def make_band_image(width=300, height=400, top=(220, 60, 60), bottom=(60, 110, 220), fmt="PNG") -> str:
    """上下两段不同颜色的竖图，用来看裁剪后保留的是原图哪一段"""
    from PIL import ImageDraw

    img = Image.new("RGB", (width, height), top)
    ImageDraw.Draw(img).rectangle((0, height // 2, width, height), fill=bottom)
    return to_base64(img, fmt)


def to_base64(img, fmt="PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode()


def make_base64_of_length(target_len: int, width: int = 40, height: int = 30) -> str:
    """生成指定长度的 base64 图片内容：短的部分用 'A' 补齐，解码后是图片尾部的多余空字节"""
    img = Image.new("RGB", (width, height), (214, 69, 69))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw = buf.getvalue()
    while len(raw) % 3:  # 字节数是 3 的倍数时 base64 不带 '=' 补位，尾部才能继续追加
        raw += b"\x00"
    b64 = base64.b64encode(raw).decode()
    if len(b64) > target_len:
        raise ValueError(f"目标长度 {target_len} 小于图片本身的 base64 长度 {len(b64)}")
    padding = target_len - len(b64)
    padding -= padding % 4
    return b64 + "A" * padding


def open_image(b64: str) -> Image.Image:
    """把响应里的 base64 还原成 PIL 图片"""
    return Image.open(io.BytesIO(base64.b64decode(b64)))


def image_size(b64: str):
    img = open_image(b64)
    return img.size


def alpha_ratio(b64: str) -> float:
    """透明像素占比（alpha == 0 的比例）"""
    img = open_image(b64).convert("RGBA")
    alpha = img.getchannel("A")
    histogram = alpha.histogram()
    transparent = histogram[0]
    total = img.width * img.height
    return round(transparent / total, 4) if total else 0.0


def pixel_at(b64: str, x: int, y: int):
    img = open_image(b64).convert("RGBA")
    return img.getpixel((x, y))


def average_brightness(b64: str) -> float:
    """整图平均亮度（0-255）"""
    img = open_image(b64).convert("L")
    histogram = img.histogram()
    total = img.width * img.height
    return round(sum(i * count for i, count in enumerate(histogram)) / total, 2)


def is_grayscale(b64: str, samples: int = 20) -> bool:
    """抽样检查：灰度图每个像素的 R=G=B"""
    img = open_image(b64).convert("RGB")
    step_x = max(1, img.width // samples)
    step_y = max(1, img.height // samples)
    for x in range(0, img.width, step_x):
        for y in range(0, img.height, step_y):
            r, g, b = img.getpixel((x, y))
            if not (r == g == b):
                return False
    return True


def differs_from(source_b64: str, target_b64: str) -> bool:
    """两张图是否存在像素差异"""
    return open_image(source_b64).convert("RGB").tobytes() != open_image(target_b64).convert("RGB").tobytes()


def dark_pixel_count(b64: str, box) -> int:
    """区域内的深色像素数（灰度 < 100），用于判断文字是否落在指定角落"""
    region = open_image(b64).convert("L").crop(box)
    return sum(region.histogram()[:100])


def region_is_color(b64: str, box, color) -> bool:
    """区域内是否全部为指定颜色，用于确认某角落没有多余内容"""
    region = open_image(b64).convert("RGB").crop(box)
    return set(region.getdata()) == {tuple(color)}
