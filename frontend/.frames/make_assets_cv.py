"""下载 image_gen 素材并处理为前端贴图资源（OpenCV 实现）。

- 4 张星球图：纯黑背景 -> 亮度阈值抠出透明底（alpha 高斯羽化）
- 1 张星河图：转 JPEG 压缩保存
输出到 frontend/public/assets/，供 React 组件以 /assets/xxx.png 引用。
"""
import os
import sys
import io
import urllib.request

import cv2
import numpy as np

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
TARGET = 1024


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return resp.read()


def decode(data):
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise RuntimeError("imdecode failed")
    if img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGBA)
    elif img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
    return img


def key_out(data, path):
    img = decode(data)
    h, w = img.shape[:2]
    if max(w, h) > TARGET:
        scale = TARGET / max(w, h)
        img = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)

    bgr = img[:, :, :3].astype(np.float32)
    brightness = bgr.max(axis=2)
    alpha = np.clip((brightness - LO) / (HI - LO), 0.0, 1.0)
    alpha = (alpha * 255).astype(np.uint8)
    # 羽化 alpha 边缘，去掉锯齿
    alpha = cv2.GaussianBlur(alpha, (0, 0), 1.2)
    # 原图自带 alpha 参与合成
    if img.shape[2] == 4:
        src_alpha = img[:, :, 3].astype(np.float32) / 255.0
        alpha = (alpha.astype(np.float32) * src_alpha).astype(np.uint8)

    rgba = np.dstack([img[:, :, :3], alpha])
    ok, encoded = cv2.imencode(".png", cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
    if not ok:
        raise RuntimeError("imencode failed")
    with open(path, "wb") as f:
        f.write(encoded.tobytes())
    print("SAVED_PNG", path, rgba.shape[:2], os.path.getsize(path))


def save_jpg(data, path):
    img = decode(data)
    h, w = img.shape[:2]
    if max(w, h) > 1600:
        scale = 1600 / max(w, h)
        img = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".jpg", cv2.cvtColor(img[:, :, :3], cv2.COLOR_RGBA2BGR),
                               [cv2.IMWRITE_JPEG_QUALITY, 82])
    if not ok:
        raise RuntimeError("imencode failed")
    with open(path, "wb") as f:
        f.write(encoded.tobytes())
    print("SAVED_JPG", path, img.shape[:2], os.path.getsize(path))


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
