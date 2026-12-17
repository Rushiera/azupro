# -*- coding: utf-8 -*-
"""k346_cn_start.py — 国服壳路线的 CN-env LurukaPS node 起法（k232 的 env 包装）。

为什么单独一个包装：k232 的版本/hot 有 JP 默认（setdefault 1.0.0.16 / 3075915×5），
CN 客户端当前值是 app 1.0.0.30 + HOT 2868078×5（K/R4-30 口径）。预先把这两个 env
放进 os.environ，再原样调 k232.main（横幅 + 端口判据全部复用，不复制代码）。

默认不设 CDN env → getcdn 回 discovery-obt.json 的官方 CN CDN
（prod-patch-all-p3-cn.manjuu.com）。2026-12-17 实证：客户端「需要更新 27.50M」确认后
自己从官方 CDN 下 uubfivgw3atgqgtyk60g.r（28,837,679 B），下完 → 5001 ok → SceneReady。
（本地迷你 CDN 桥 20011 的路子已废：那份 27.5MB 文件本地没有。）

用法:
  py-run workspace:azupro/raw/azupro/run/k346_cn_start.py [--cdn <url>] [--wait 40]
  --cdn 可选：显式覆盖 LURUKAPS_CDN_URL（实验用）；缺省 = 不设（用 discovery 默认）
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import k232_luru_start as K  # noqa: E402

TABLES = r"D:\Mau\WorkSpace\azupro\Tables\Tables"
LOG = r"D:\Mau\WorkSpace\azupro\data\luru-start-cn.log"


def main(argv):
    cdn = None
    wait = "40"
    i = 1
    while i < len(argv):
        if argv[i] == "--cdn" and i + 1 < len(argv):
            cdn = argv[i + 1]
            i += 2
        elif argv[i] == "--wait" and i + 1 < len(argv):
            wait = argv[i + 1]
            i += 2
        else:
            i += 1
    os.environ.setdefault("LURUKAPS_VERSION", "1.0.0.30")
    os.environ.setdefault("LURUKAPS_CLIENT_HOT_REVISION",
                          "2868078.2868078.2868078.2868078.2868078")
    if cdn:
        os.environ["LURUKAPS_CDN_URL"] = cdn
    return K.main(["k232", "--game-port", "32001", "--http-port", "20001",
                   "--tables", TABLES, "--log", LOG, "--wait", wait])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
