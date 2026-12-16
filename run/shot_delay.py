# -*- coding: utf-8 -*-
"""延迟后全屏截图——用于等游戏 UI 渲染完再取证。

用法：py-run workspace:azupro/raw/azupro/run/shot_delay.py <延迟秒> <输出png>
判据：输出 "OK <path> <w>x<h>"。
"""
import sys
import time
from PIL import ImageGrab

delay = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
out = sys.argv[2] if len(sys.argv) > 2 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\shot.png"
time.sleep(delay)
img = ImageGrab.grab(all_screens=True)
img.save(out)
print("OK", out, "%dx%d" % img.size)
