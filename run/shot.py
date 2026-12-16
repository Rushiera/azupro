# -*- coding: utf-8 -*-
"""全屏截图（PIL ImageGrab）——用于「看游戏 UI 语言」判据。

用法：py-run workspace:azupro/raw/azupro/run/shot.py <输出png>
判据：输出 "OK <path> <w>x<h>" 且文件存在（file-stat 复核）。
边界：只截屏幕可见内容；游戏窗口需在前台（proc-start window=normal 或人工置前）。
"""
import sys
from PIL import ImageGrab

out = sys.argv[1] if len(sys.argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\shot.png"
img = ImageGrab.grab(all_screens=True)
img.save(out)
print("OK", out, "%dx%d" % img.size)
