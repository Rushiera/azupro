# -*- coding: utf-8 -*-
"""Player.log 登录阶段尾部（只读取证）"""
import re

P = r"C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log"
with open(P, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

# 找 TriggerBeginLogin / SDK 登录相关
idx = None
for i, ln in enumerate(lines):
    if "TriggerBeginLogin" in ln or "FsmGameSDKLogin" in ln:
        idx = i
print("total", len(lines), "login_idx", idx)
start = max(0, (idx or 0) - 40)
for i in range(start, len(lines)):
    s = lines[i].rstrip()
    if s:
        print(i + 1, s[:300])
