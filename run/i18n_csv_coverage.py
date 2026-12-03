# -*- coding: utf-8 -*-
"""只读：引号感知解析 builtInLangString CSV，统计 chs/cht/en/jp/kr 覆盖；对照国服。"""
import csv
import io
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

JP = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
CN = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\resources.assets")
LANGS = ("chs", "cht", "en", "jp", "kr")


def load_text(path, name):
    env = UnityPy.load(io.BytesIO(path.read_bytes()))
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        if d.m_Name == name:
            return d.m_Script
    return None


for label, path in (("JP", JP), ("CN", CN)):
    s = load_text(path, "builtInLangString")
    if s is None:
        print("%s: builtInLangString missing" % label)
        continue
    body = s.lstrip("\ufeff")
    rows = list(csv.reader(io.StringIO(body)))
    header = rows[0]
    print("== %s: rows=%d header=%r ==" % (label, len(rows) - 1, header))
    idx = {h: i for i, h in enumerate(header)}
    cov = {lg: 0 for lg in LANGS}
    total = 0
    for row in rows[1:]:
        if len(row) < len(header):
            continue
        total += 1
        for lg in LANGS:
            if lg in idx and idx[lg] < len(row) and row[idx[lg]].strip():
                cov[lg] += 1
    print("  data_rows=%d coverage=%s" % (total, {k: "%d/%d" % (v, total) for k, v in cov.items()}))
    # 抽 3 行展示
    for row in rows[1:4]:
        print("  sample:", row[:6])
