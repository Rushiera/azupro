# -*- coding: utf-8 -*-
"""把 resources.assets 里 appConfig 的 language 从 jp 改成 cht（等长替换）。

原写法 "language": "jp",   （17 字节，带空格）
新写法 "language":"cht",   （17 字节，去空格补 cht）—— 长度相等，不破坏序列化偏移。

用法：py-run workspace:azupro/raw/azupro/run/i18n_set_assets_lang.py [cht|jp]
判据：打印 hits=1 且 OK；返回原状用 jp（反向同样等长：">"language":"cht"," → ">"language": "jp","）
"""
import pathlib
import shutil
import sys

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
BAK = pathlib.Path(r"D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\resources.assets.before-lang.bak")

want = (sys.argv[1] if len(sys.argv) > 1 else "cht").strip()

PAIRS = {
    "cht": (b'"language": "jp",', b'"language":"cht",'),
    "jp": (b'"language":"cht",', b'"language": "jp",'),
}
old, new = PAIRS.get(want, PAIRS["cht"])
assert len(old) == len(new), "等长校验失败"

data = P.read_bytes()
hits = data.count(old)
print("want=%s hits=%d size=%d" % (want, hits, len(data)))
if hits != 1:
    print("SKIP|hits!=1（不动文件）")
    raise SystemExit(0)

if not BAK.exists():
    shutil.copy2(P, BAK)
    print("backup ->", BAK)

P.write_bytes(data.replace(old, new, 1))
print("OK|replaced|%s" % P)
print("sha_size_check ->", len(P.read_bytes()))
