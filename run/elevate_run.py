# -*- coding: utf-8 -*-
"""用 ShellExecuteW(runas) 拉起一次提权动作（会弹 UAC）。用法: py elevate_run.py <exe> <args>"""
import ctypes
import sys

exe = sys.argv[1]
args = " ".join(sys.argv[2:])
r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args, None, 1)
print("ShellExecuteW rc=%s" % r)
