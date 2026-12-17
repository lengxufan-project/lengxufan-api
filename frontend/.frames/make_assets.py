"""下载 image_gen 素材并处理为前端贴图资源。

- 4 张星球图：纯黑背景 -> 亮度阈值抠出透明底（alpha 渐变羽化）
- 1 张星河图：直接转 JPEG 压缩保存
输出到 frontend/public/assets/，供 React 组件以 /assets/xxx.png 引用。
"""
import os
import sys
import urllib.request

try:
    from PIL import Image, ImageFilter
except ImportError:
    print("PIL_MISSING")
    sys.exit(2)

OUT_DIR = r"C:\Users\25497\Desktop\创世记\PositiveCharacter\lengxufan-flask-mvp\frontend\public\assets"
os.makedirs(OUT_DIR, exist_ok=True)

SOURCES = {
    "planet_earth": ("https://aka.doubaocdn.com/s/SxJzjFWYPR", True),
    "planet_ice": ("https://aka.doubaocdn.com/s/ZGlzNGiV1O", True),
    "planet_mars": ("https://aka.doubaocdn.com/s/YGx7Aw5UyT", True),
    "planet_ruin": ("https://aka.doubaocdn.com/s/cMY8G8HTMW", True),
    "galaxy": ("https://aka.doubaocdn.com/s/8tJ6pAqCMW", False),
}

# 亮度阈值：低于 lo 全透明，高于 hi 全不透明，中间线性渐变（保留边缘光晕）
LO, HI = 14, 52


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def key_out(data, path):
    img = Image.open(__import__("io").BytesIO(data)).convert("RGBA")
    w, h = img.size
    # 缩小到目标尺寸以控制体积
    target = 1024
    if max(w, h) > target:
        img = img.resize((target, target), Image.LANCZOS)
    px = img.load()
    for y in range(img.size[1]):
        for x in range(img.size[0]):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            brightness = max(r, g, b)
            if brightness <= LO:
                na = 0
            elif brightness >= HI:
                na = a
            else:
                na = int(a * (brightness - LO) / (HI - LO))
            px[x, y] = (r, g, b, na)
    # 羽化 alpha 边缘，去掉锯齿
    alpha = img.getchannel("A").filter(ImageFilter.GaussianBlur(1.2))
    img.putalpha(alpha)
    img.save(path, "PNG", optimize=True)
    print("SAVED_PNG", path, img.size)


def save_jpg(data, path):
    img = Image.open(__import__("io").BytesIO(data)).convert("RGB")
    img.thumbnail((1600, 1600), Image.LANCZOS)
    img.save(path, "JPEG", quality=82, optimize=True)
    print("SAVED_JPG", path, img.size)


for name, (url, need_key) in SOURCES.items():
    try:
        data = fetch(url)
        print("FETCHED", name, len(data))
        if need_key:
            key_out(data, os.path.join(OUT_DIR, name + ".png"))
        else:
            save_jpg(data, os.path.join(OUT_DIR, name + ".jpg"))
    except Exception as exc:  # noqa: BLE001
        print("FAILED", name, repr(exc))

print("DONE")
