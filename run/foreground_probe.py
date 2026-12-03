# -*- coding: utf-8 -*-
"""只读探针：打印当前前台窗口（标题/类/pid），判断谁挡在游戏前面。"""
import ctypes

u = ctypes.windll.user32
h = u.GetForegroundWindow()
pid = ctypes.c_ulong()
u.GetWindowThreadProcessId(h, ctypes.byref(pid))
title = ctypes.create_unicode_buffer(512)
u.GetWindowTextW(h, title, 512)
cls = ctypes.create_unicode_buffer(256)
u.GetClassNameW(h, cls, 256)

# 顺带列出 AzurPromiliaJP 窗口的 z 序位置
game = u.FindWindowW("UnityWndClass", "AzurPromiliaJP")
print("foreground hwnd=%d pid=%d title=%r class=%r" % (h, pid.value, title.value, cls.value))
print("game hwnd=%d foreground=%s" % (game, game == h))
