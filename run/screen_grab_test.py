# -*- coding: utf-8 -*-
"""临时探针：用 PIL ImageGrab 抓全屏，判断 GDI 抓不到游戏窗口时是否是系统合成问题。"""
from PIL import ImageGrab
import sys

out = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\pil-grab.png"
im = ImageGrab.grab()
im.save(out)
# 粗算近黑占比
px = im.convert("RGB").load()
w, h = im.size
black = 0
step = 8
total = 0
for y in range(0, h, step):
    for x in range(0, w, step):
        r, g, b = px[x, y]
        total += 1
        if r + g + b < 6:
            black += 1
print("size=%dx%d black_ratio=%.4f out=%s" % (w, h, black / max(total, 1), out))
