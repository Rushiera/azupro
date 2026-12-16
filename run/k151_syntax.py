# -*- coding: utf-8 -*-
"""语法自检：py-run workspace:azupro/raw/azupro/run/k151_syntax.py <脚本路径>（不执行被检脚本）。"""
import sys
import py_compile

p = sys.argv[1] if len(sys.argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\k151_tables.py"
py_compile.compile(p, doraise=True)
print("OK compile", p)
