# -*- coding: utf-8 -*-
"""accounts.py —— azupro 账号库（多账号 / 手动切换 / 测试号 + 存档）。

为什么存在（Rushiera 2026-12-05 拍板）：
  本地服要主动维护多个账号、可手动切换；新号从新手教程起；默认固定 10001；
  需要时能创建新账号，并能安排「测试场景的测试号」。

设计（薄，一个事实一个写入面）：
  索引  run/accounts/index.json   {version, active, accounts:[{id,label,kind,stage,updated}]}
  存档  run/accounts/<id>.json    账号全部事实（player / scenario / events / revision）
  下发  gate 读 active 账号 → SCEnterGame 的 PlayerData 由账号派生；
        9103 的 map_id / 11055 的 mode 由账号 scenario 派生（命令行仍可覆盖）。

判据（离线可验，见 k170_accounts_selftest.py）：
  ① player_id / conf_id / guid / basic 四处改动必须改变下发字节（build_data 直接比对）
  ② 下发体可 wire 回解（复用 k167.walk），字段树含 heros[0] / group_mgrs / basic_info
  ③ 账号缺失或损坏 → stderr 出声并返回 None，不静默回落
  ④ list 自证全集：索引条目 == 磁盘账号档数

环境变量 AZUPRO_ACCOUNTS_DIR 可改根目录（自检用临时目录，不污染真实账号库）。

CLI 用法（cwd 任意，路径都按本文件目录解析）：
  py-run workspace:azupro/raw/azupro/run/accounts.py list
  py-run workspace:azupro/raw/azupro/run/accounts.py create 10002 --label "小号A" --stage newbie
  py-run workspace:azupro/raw/azupro/run/accounts.py create t-home --kind test --map 700 --mode 1
  py-run workspace:azupro/raw/azupro/run/accounts.py use 10002
  py-run workspace:azupro/raw/azupro/run/accounts.py show 10002
  py-run workspace:azupro/raw/azupro/run/accounts.py set 10002 stage=tutorial map=701 mode=3
  py-run workspace:azupro/raw/azupro/run/accounts.py export-data 10002 --out run/sc_enter_data_10002.hex
"""
import json
import os
import re
import sys
import time

RUN = os.path.dirname(os.path.abspath(__file__))
if RUN not in sys.path:
    sys.path.insert(0, RUN)

import k167_sc_enter_data as K167  # noqa: E402  单点真相源：同一套 protobuf 编码
import wm_notify as WMN            # noqa: E402  单点真相源：9103 体构造

ACCOUNTS_DIR = os.environ.get("AZUPRO_ACCOUNTS_DIR") or os.path.join(RUN, "accounts")
INDEX_PATH = os.path.join(ACCOUNTS_DIR, "index.json")

# stage → PlayerBasicInfo 默认。**未上机验证的组合**在 F 记录里标 conditional，
# 单列依据：is_created / skip_guide 字段号 dump.cs 实读（PlayerBasicInfo 31 / 33）。
STAGE_DEFAULTS = {
    "tutorial": {"is_created": 0, "skip_guide": 0, "lv": 1, "formation": False},
    "newbie":   {"is_created": 1, "skip_guide": 0, "lv": 1, "formation": True},
    "home":     {"is_created": 1, "skip_guide": 1, "lv": 1, "formation": True},
    "test":     {"is_created": 1, "skip_guide": 1, "lv": 1, "formation": True},
}
DEFAULT_STAGE = "home"
ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")
# 默认账号参数 = 2026-12-05 r3 PASS 轮同构（conf 101010 在 hero 表内 / 大 guid / v2 结构）
DEFAULT_GUID = 72491428684506897
DEFAULT_CONF = 101010


def _ts():
    """当前时刻（秒级字符串；存档只用于对账，不参与判据）。"""
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _warn(msg):
    """出声（失败必须可见）：账号层的每一条异常都要打到 stderr。"""
    print("WARN|" + msg, file=sys.stderr)


def ensure_dir():
    """确保账号根目录存在。"""
    os.makedirs(ACCOUNTS_DIR, exist_ok=True)


def load_index():
    """读索引；缺失 = 空库（不是错误），损坏 = 出声后空库（失败可见）。"""
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            idx = json.load(f)
        if not isinstance(idx, dict):
            raise ValueError("index 不是 JSON 对象")
        idx.setdefault("version", 1)
        idx.setdefault("active", None)
        idx.setdefault("accounts", [])
        if not isinstance(idx["accounts"], list):
            raise ValueError("accounts 不是数组")
        return idx
    except FileNotFoundError:
        return {"version": 1, "active": None, "accounts": []}
    except Exception as e:  # noqa: BLE001
        _warn("accounts_index_unreadable|%s|%s:%s" % (INDEX_PATH, type(e).__name__, e))
        return {"version": 1, "active": None, "accounts": []}


def save_index(idx):
    """写索引（原子：tmp + os.replace）。"""
    ensure_dir()
    tmp = INDEX_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(idx, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, INDEX_PATH)


def account_path(account_id):
    """账号档路径。"""
    return os.path.join(ACCOUNTS_DIR, "%s.json" % account_id)


def load(account_id=None, quiet=False):
    """读账号档；account_id 为空时取索引 active。缺失/损坏返回 None 并出声。"""
    aid = account_id or load_index().get("active")
    if not aid:
        return None
    aid = str(aid)
    try:
        with open(account_path(aid), encoding="utf-8") as f:
            acc = json.load(f)
        if not isinstance(acc, dict):
            raise ValueError("账号档不是 JSON 对象")
        acc.setdefault("id", aid)
        acc.setdefault("revision", 1)
        acc.setdefault("events", [])
        acc.setdefault("stage", DEFAULT_STAGE)
        acc.setdefault("scenario", {})
        acc.setdefault("player", {})
        return acc
    except FileNotFoundError:
        if not quiet:
            _warn("account_not_found|%s|%s" % (aid, account_path(aid)))
        return None
    except Exception as e:  # noqa: BLE001
        if not quiet:
            _warn("account_load_fail|%s|%s:%s" % (aid, type(e).__name__, e))
        return None


def save(acc, note=None):
    """写账号档（原子）+ 同步索引一行 + 追加事件流水。返回写入后的档。"""
    ensure_dir()
    aid = str(acc["id"])
    acc["updated"] = _ts()
    acc["revision"] = int(acc.get("revision", 1)) + (1 if note else 0)
    if note:
        acc.setdefault("events", []).append({"t": _ts(), "ev": note})
    tmp = account_path(aid) + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(acc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, account_path(aid))
    idx = load_index()
    row = {"id": aid, "label": acc.get("label", aid), "kind": acc.get("kind", "player"),
           "stage": acc.get("stage", DEFAULT_STAGE), "updated": acc["updated"]}
    idx["accounts"] = [r for r in idx["accounts"] if str(r.get("id")) != aid] + [row]
    idx["accounts"].sort(key=lambda r: str(r.get("id")))
    if not idx.get("active"):
        idx["active"] = aid
    save_index(idx)
    return acc


def create(account_id, label=None, kind="player", stage=None, player_id=None,
           conf_id=None, guid=None, map_id=None, area_id=None, scene_mode=None, force=False):
    """新建账号档。已存在且 force=False → 出声返回 None。"""
    aid = str(account_id)
    if not ID_RE.match(aid):
        _warn("account_id_invalid|%s|须 2–32 位字母数字/短横/下划线" % aid)
        return None
    if os.path.exists(account_path(aid)) and not force:
        _warn("account_exists|%s" % aid)
        return None
    pid = player_id if player_id is not None else (int(aid) if aid.isdigit() else 10001)
    st = stage or DEFAULT_STAGE
    acc = {
        "version": 1, "id": aid, "open_id": aid, "player_id": int(pid),
        "label": label or aid, "kind": kind, "stage": st,
        "revision": 0, "created": _ts(), "updated": _ts(),
        "player": {
            "guid": int(guid) if guid is not None else DEFAULT_GUID,
            "conf_id": int(conf_id) if conf_id is not None else DEFAULT_CONF,
            "name": label or aid, "lv": 1,
            "hero_lv": 1, "hero_rank": 1, "hero_star": 0, "hero_type": 1,
            "zone_id": 1,
        },
        "scenario": {
            "map_id": int(map_id) if map_id is not None else 701,
            "area_id": int(area_id) if area_id is not None else 701001,
            "scene_mode": int(scene_mode) if scene_mode is not None else 3,
        },
        "events": [],
    }
    return save(acc, note="created kind=%s stage=%s" % (kind, st))


def use(account_id):
    """切换 active 账号。账号不存在 → 出声返回 None。"""
    aid = str(account_id)
    if load(aid, quiet=True) is None:
        _warn("account_not_found|%s" % aid)
        return None
    idx = load_index()
    idx["active"] = aid
    save_index(idx)
    return aid


def update(account_id, **kw):
    """改账号字段（白名单键），保存并记事件。"""
    acc = load(account_id)
    if acc is None:
        return None
    player = acc.setdefault("player", {})
    scenario = acc.setdefault("scenario", {})
    changed = []
    for k, v in kw.items():
        if v is None:
            continue
        if k in ("stage", "label", "kind"):
            acc[k] = v
        elif k in ("player_id",):
            acc[k] = int(v)
        elif k in ("map_id", "area_id", "scene_mode", "zone", "player_status", "angle"):
            scenario[k] = int(v)
        elif k == "spawn":
            scenario[k] = [int(x) for x in str(v).split(",") if x.strip() != ""]
        elif k in ("conf_id", "guid", "name", "lv", "is_created", "skip_guide"):
            player[k] = v if k == "name" else int(v)
        else:
            _warn("account_key_ignored|%s" % k)
            continue
        changed.append("%s=%s" % (k, v))
    if not changed:
        return acc
    return save(acc, note="set " + " ".join(changed))


def build_data(acc):
    """由账号档生成 SCEnterGame 字段 1 的字节（含 `0a <len>` 包装）。

    stage 决定结构：
      tutorial → v3n（只有 basic_info，is_created=0，无编队）
      其余     → v3（basic_info + heros + battle_infos + group_mgrs）
    字段级覆盖：player.is_created / player.skip_guide / player.lv / scenario.map_id
    """
    st = STAGE_DEFAULTS.get(acc.get("stage") or DEFAULT_STAGE, STAGE_DEFAULTS[DEFAULT_STAGE])
    p = acc.get("player") or {}
    sc = acc.get("scenario") or {}
    basic = {
        "id": int(acc.get("player_id") or p.get("id") or 10001),
        "zone_id": int(p.get("zone_id", 1)),
        "name": p.get("name") or acc.get("label") or acc["id"],
        "lv": int(p.get("lv", st["lv"])),
        "is_created": int(p.get("is_created", st["is_created"])),
        "skip_guide": int(p.get("skip_guide", st["skip_guide"])),
        "map_id": int(sc.get("map_id") or p.get("map_id") or 701),
    }
    # 结构选择（每次上机都按判据说话，不按「字段更全更好」）：
    #   home / test  → v2（= 2026-12-05 r3 PASS 轮同构：heros + battle_infos + group_mgrs，无 basic_info）
    #                   依据：basic_info 对编队判据「非必需」（§⑫ 结论 2），保守不动已验形状。
    #   newbie        → v3（要 basic_info 的 is_created=1 / skip_guide=0，才可能进引导而不进创建角色）
    #   tutorial      → v3n（只 basic_info，is_created=0，无编队）
    # 三条 non-home 形状均未上机（F 记录标 conditional，重开条件 = 一轮真机）。
    if not st["formation"]:
        variant = "v3n"
    elif acc.get("stage") == "home":
        variant = "v2"
    else:
        variant = "v3"
    return K167.build(variant, int(p.get("conf_id") or DEFAULT_CONF),
                      guid=p.get("guid"), player_id=basic["id"], basic=basic)


def build_wm_body(acc):
    """由账号 scenario 生成 9103 体。

    players 是「玩家状态条目」（WorldMapPlayer）：id / status / zone / move{pos,area_id,angle,move_status}。
    `scenario.spawn=[x,y,z]` 配了才发 move；未配 = 与旧行为等价（只有 id，42 B）。
    坐标来源：账号手填（测试号）或客户端 11073 上报值回填（todo #126）。
    """
    sc = acc.get("scenario") or {}
    p = {"id": int(acc.get("player_id") or 10001)}
    if sc.get("player_status") is not None:
        p["status"] = int(sc["player_status"])
    if sc.get("zone") is not None:
        p["zone"] = int(sc["zone"])
    sp = sc.get("spawn")
    if sp:
        p["move"] = {"pos": [int(x) for x in sp],
                     "area_id": int(sc.get("area_id") or 701001),
                     "angle": int(sc.get("angle") or 0),
                     "move_status": 1}
    return WMN.build(int(sc.get("map_id") or 701), int(sc.get("area_id") or 701001), players=[p])


def scene_mode(acc):
    """由账号 scenario 取 11055 的 mode；None = 不发。"""
    v = (acc.get("scenario") or {}).get("scene_mode")
    return None if v is None else int(v)


def list_accounts():
    """索引列表（自证全集：返回数与磁盘档数应一致）。"""
    return load_index()["accounts"]


def active_id():
    """当前 active 账号 id。"""
    return load_index().get("active")


def _main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    opts, pos = {}, []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a.startswith("--"):
            k = a[2:]
            if i + 1 < len(rest) and not rest[i + 1].startswith("--"):
                opts[k] = rest[i + 1]
                i += 2
            else:
                opts[k] = "1"
                i += 1
        else:
            pos.append(a)
            i += 1
    if cmd == "list":
        idx = load_index()
        accs = idx["accounts"]
        on_disk = len([n for n in os.listdir(ACCOUNTS_DIR) if n.endswith(".json") and n != "index.json"]) \
            if os.path.isdir(ACCOUNTS_DIR) else 0
        print("active=%s · 索引 %d 条 · 磁盘 %d 档" % (idx.get("active"), len(accs), on_disk))
        for r in accs:
            mark = "*" if str(r.get("id")) == str(idx.get("active")) else " "
            print("%s %-12s kind=%-6s stage=%-9s label=%s updated=%s"
                  % (mark, r.get("id"), r.get("kind"), r.get("stage"), r.get("label"), r.get("updated")))
        if len(accs) != on_disk:
            _warn("accounts_count_mismatch|索引=%d 磁盘=%d" % (len(accs), on_disk))
        return 0
    if cmd == "active":
        print(active_id() or "")
        return 0
    if cmd == "create":
        if not pos:
            _warn("create_need_id")
            return 2
        acc = create(pos[0], label=opts.get("label"), kind=opts.get("kind", "player"),
                     stage=opts.get("stage"), player_id=opts.get("player-id"),
                     conf_id=opts.get("conf"), guid=opts.get("guid"),
                     map_id=opts.get("map"), area_id=opts.get("area"),
                     scene_mode=opts.get("mode"), force="force" in opts)
        if acc is None:
            return 1
        print("OK|created %s|player_id=%s stage=%s" % (acc["id"], acc["player_id"], acc["stage"]))
        return 0
    if cmd == "use":
        if not pos:
            _warn("use_need_id")
            return 2
        if use(pos[0]) is None:
            return 1
        print("OK|active=%s" % pos[0])
        return 0
    if cmd == "show":
        acc = load(pos[0] if pos else None)
        if acc is None:
            return 1
        print(json.dumps(acc, ensure_ascii=False, indent=2))
        return 0
    if cmd == "set":
        if not pos:
            _warn("set_need_id")
            return 2
        kw = {}
        for kv in pos[1:]:
            if "=" not in kv:
                _warn("set_bad_kv|%s" % kv)
                continue
            k, v = kv.split("=", 1)
            kw[k.replace("-", "_")] = v
        if update(pos[0], **kw) is None:
            return 1
        print("OK|updated %s|%s" % (pos[0], args_preview(kw)))
        return 0
    if cmd == "export-data":
        acc = load(pos[0] if pos else None)
        if acc is None:
            return 1
        data = build_data(acc)
        out = opts.get("out")
        if out:
            out = os.path.abspath(out)
            with open(out, "w", encoding="utf-8", newline="\n") as f:
                f.write(data.hex() + "\n")
            print("OK|wrote %s|%d B|sha256=%s" % (out, len(data),
                                                  __import__("hashlib").sha256(data).hexdigest()[:16]))
        else:
            print(data.hex())
        return 0
    _warn("unknown_cmd|%s" % cmd)
    return 2


def args_preview(kw):
    """打印用：k=v 简写（顺序无关）。"""
    return " ".join("%s=%s" % (k, v) for k, v in kw.items())


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
