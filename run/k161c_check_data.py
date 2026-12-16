# -*- coding: utf-8 -*-
"""k161c：校验 `sc_enter_data_k161.hex` 的 protobuf 结构（字段号 / 线型 / 子消息递归）。

用途：上机前自证「我生成的 data 体字段树正确」，避免把编码错误当实验失败
      （判例 2026-12-05_protobuf-submessage-len-off-by-one：len 差 1 直接断连接）。

用法：
  py-run workspace:azupro/raw/azupro/run/k161c_check_data.py [hexfile]
"""
import os
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN)
import gate_crypto as gc  # noqa: E402

# 类型名 → {字段号: (字段名, 子类型 or None)}
SCHEMA = {
    "SCEnterGame": {1: ("data", "PlayerData")},
    "PlayerData": {1: ("basic_info", "PlayerBasicInfo"), 3: ("heros_info", "PlayerHerosInfo"),
                   20: ("group_mgrs", "GroupManager")},
    "PlayerBasicInfo": {1: ("id", None), 2: ("name", None), 4: ("sex", None), 5: ("lv", None)},
    "PlayerHerosInfo": {1: ("heros", "HeroItemInfo"), 2: ("battle_infos", "GroupHero")},
    "HeroItemInfo": {1: ("guid", None), 2: ("hero_lv", None), 4: ("hero_rank", None),
                     7: ("hero_star", None), 16: ("conf_id", None), 19: ("type", None)},
    "GroupHero": {1: ("hero_id", None), 2: ("hp", None), 3: ("sp", None), 7: ("alive_state", None)},
    "GroupManager": {1: ("groups", "Group"), 3: ("cur_group", None), 4: ("type", None),
                     5: ("last_group", None), 6: ("src", None)},
    "Group": {1: ("id", None), 2: ("heros", "GroupHeroPos"), 3: ("group_name", None),
              4: ("control", None)},
    "GroupHeroPos": {1: ("hero_id", None), 2: ("pet_id", None)},
}


def walk(buf, typ="SCEnterGame", depth=0, out=None):
    if out is None:
        out = []
    spec = SCHEMA.get(typ, {})
    for fn, wt, v in gc.pb_walk(bytes(buf)):
        name, sub = spec.get(fn, ("?<%d>" % fn, None))
        pad = "  " * depth
        if wt == 2:
            b = bytes(v)
            out.append("%s%s.%d %s wt=2 len=%d" % (pad, typ, fn, name, len(b)))
            if sub:
                walk(b, sub, depth + 1, out)
            elif len(b):
                out.append("%s    bytes=%s" % (pad, b[:24].hex()))
        else:
            out.append("%s%s.%d %s wt=%d = %d" % (pad, typ, fn, name, wt, v))
    return out


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RUN, "sc_enter_data_k161.hex")
    raw = bytes.fromhex(open(path, encoding="utf-8").read().strip())
    # 体是「SCEnterGame 字段 1」的完整编码；包一层虚拟 SCEnterGame 直接走
    print("file=%s bytes=%d" % (path, len(raw)))
    for line in walk(raw):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
