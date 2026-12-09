# -*- coding: utf-8 -*-
"""replies.py —— 契约应答层：按 proto 契约给每个请求回「合法应答」。

为什么存在（2026-12-10 实测）：`k222` 全量对照显示客户端一次场景会话里 22 个 msgId 中
只有 2 个拿到语义应答，其余要么只清遮罩（空体）、要么从未回。她的现场观察是「很多地方
进不去 / 点了没反应」——先补的必须是**契约本身**，而不是逐条猜。

判据来源（不猜）：
  ① `msgcat`（= `raw/external/LurukaPS-coverage.json`）：每个 msgId 的 rsp 类型；
     rsp == `cs.ProtoNullRsp` ⇒ 合法应答就是「同 msgId 空体」。
  ② `proto/lua/proto/*.proto`：需要真体的那些，字段号/类型从定义取。
  ③ `tables/Tables/world_borthpos.json`：9105（已解锁世界点）= 全部点 id（社区种子同口径）。

用法（gate 内部）：
    import replies
    handled, body, kind = replies.build(mid, req_body)

约定：`handled=False` 表示「本层没有判断依据」——调用方不回应答（不静默编造）。
"""
import json
import os

import msgcat as mc

RUN = os.path.dirname(os.path.abspath(__file__))
TABLES = os.path.abspath(os.path.join(RUN, "..", "tables", "Tables"))

# 这些 id 由 gate 的专门分支负责（握手/心跳/登录链/9853），本层不重复发
SKIP = {5001, 5014, 5011, 5015, 503, 9853}

_borntab = None


def _varint(n):
    n = int(n) & 0xFFFFFFFFFFFFFFFF
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | 0x80 if n else b)
        if not n:
            return bytes(out)


def _u32(field, value):
    return _varint((field << 3) | 0) + _varint(int(value) & 0xFFFFFFFF)


def _u64(field, value):
    return _varint((field << 3) | 0) + _varint(int(value))


def _bool(field, value):
    return _u32(field, 1 if value else 0)


def _bytes(field, payload):
    return _varint((field << 3) | 2) + _varint(len(payload)) + payload


def _svarint(field, value):
    """int32（负数按 10 字节补码走 varint64）。"""
    v = int(value)
    if v < 0:
        v += 1 << 64
    return _varint((field << 3) | 0) + _varint(v)


def read_varint(buf, pos):
    shift = 0
    val = 0
    while pos < len(buf):
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not b & 0x80:
            return val, pos
        shift += 7
    return None, pos


def first_field(buf, want=1):
    """取请求体里字段 `want` 的第一个 varint 值（够用：我们只需要 point_id / obj_id 这类单值）。"""
    pos = 0
    while pos < len(buf):
        key, pos = read_varint(buf, pos)
        if key is None:
            return None
        field, wire = key >> 3, key & 7
        if wire == 0:
            val, pos = read_varint(buf, pos)
            if field == want:
                return val
        elif wire == 2:
            ln, pos = read_varint(buf, pos)
            if ln is None:
                return None
            pos += ln
        else:
            return None
    return None


def borntab():
    """world_borthpos 全表（id → 行）；读不到返回 {} 并把原因写在 `borntab.error`。"""
    global _borntab
    if _borntab is None:
        p = os.path.join(TABLES, "world_borthpos.json")
        try:
            with open(p, encoding="utf-8") as f:
                rows = json.load(f)
            _borntab = {int(r["id"]): r for r in rows if "id" in r}
        except Exception as e:  # noqa: BLE001
            _borntab = {}
            borntab.error = "%s: %s" % (type(e).__name__, e)
    return _borntab


borntab.error = None


def all_point_ids():
    """9105 的 u32s：全部世界点（社区种子 `state.world.points = world_borthpos.ids` 同口径）。"""
    return sorted(borntab().keys())


def point_pos(point_id):
    """world_borthpos.borthPoint = `x|y|z|a|b|c`（单位 cm）→ ([x,y,z], cityId)。"""
    r = borntab().get(int(point_id))
    if not r:
        return None, None
    parts = (r.get("borthPoint") or "").split("|")
    if len(parts) < 3:
        return None, None
    try:
        # borthPoint 单位 = m，账号 spawn 单位 = cm（70102: 0.34|99.608|80.03 → [34,9961,8003]）
        pos = [int(round(float(parts[0]) * 100.0)), int(round(float(parts[1]) * 100.0)),
               int(round(float(parts[2]) * 100.0))]
    except ValueError:
        return None, None
    return pos, r.get("cityId")


# ---------------- 各 id 的真体 ----------------

def b_9105(req):
    """CSRepeatedUint32{u32s}——已解锁世界点（repeated 非 packed，逐条 varint）。"""
    body = b""
    for pid in all_point_ids():
        body += _u32(1, pid)
    return body, "real:9105.points=%d" % len(all_point_ids())


def b_10784(req):
    """SCDayWeatherSync{weather}——社区实现要求 weather > 0（`ensure(r.weather > 0)`）。"""
    return _u32(1, 1), "real:10784.weather=1"


def b_10786(req):
    """CSGamePauseRsp{game_time, operate}——回显请求的 game_time，operate=1。"""
    gt = first_field(req, 1) or 0
    return _u64(1, gt) + _bool(2, True), "real:10786.pause(game_time=%d)" % gt


def b_10807(req):
    """SCHatredReset{is_player, obj_id, reason}——回显请求的 obj_id，reason=0。"""
    is_player = bool(first_field(req, 1) or 0)
    obj = first_field(req, 2) or 0
    return _bool(1, is_player) + _u64(2, obj) + _svarint(3, 0), "real:10807.hatred(obj=%d)" % obj


def b_5900(req):
    """SCGetMailboxSummary{summary{MailboxSummary}, code}——一份空信箱摘要（无未读、版本 1）。"""
    summ = (_u32(1, 0) + _u32(2, 0) + _u32(3, 0) + _u64(4, 1) + _u32(5, 0))
    return _bytes(1, summ) + _u32(2, 0), "real:5900.mailbox-empty"


def b_6073(req):
    """SCListShopItemsArray{infos}——按 shop 表给空货架（infos 为空 = 合法，店铺打开不报错）。"""
    return b"", "real:6073.shops-empty"


def b_18030(req):
    """SCPlayerMallGetDiamondGoodsList{diamond_shop_id, diamond_goods_list}——回显 shop_id、货架空。"""
    sid = first_field(req, 1) or 0
    return _u32(1, sid), "real:18030.mall-diamond(shop=%d)" % sid


def b_18032(req):
    """SCPlayerMallGetPayGoodsList{pay_shop_id, pay_goods_id, pay_goods_list}——回显两 id、货架空。"""
    sid = first_field(req, 1) or 0
    gid = first_field(req, 2) or 0
    return _u32(1, sid) + _u32(2, gid), "real:18032.mall-pay(shop=%d goods=%d)" % (sid, gid)


def b_18048(req):
    """RechargePopupData{popup_id, pay_source, purchase_sdk_id}——无弹窗（全 0）。"""
    return _u32(1, 0) + _u32(7, 0) + _u32(8, 0), "real:18048.recharge-popup-none"


def b_9953(req):
    """SCChatGetIsolateList{isolates, lists}——空隔离名单。"""
    return b"", "real:9953.chat-isolate-empty"


def b_9134(req):
    """CSRepeatedUint32{u32s}——回本次开启的 checkpoint id（客户端据此点亮传送锚点）。"""
    cid = first_field(req, 1) or 0
    body = _u32(1, cid) if cid else b""
    return body, "real:9134.checkpoint-open(%d)" % cid


def b_9133(req):
    """SCWorldMapObjInteract{objs}——空结果（= 交互成功但无掉落；客户端不卡在交互态）。"""
    return b"", "real:9133.obj-interact-empty"


def b_9137(req):
    """CSRepeatedUint32{u32s}——回显请求的发现点 id（客户端标记「已发现」）。"""
    body = b""
    for v in _iter_u32(req):
        body += _u32(1, v)
    return body, "real:9137.discovery-echo"


def _iter_u32(buf):
    pos = 0
    while pos < len(buf):
        key, pos = read_varint(buf, pos)
        if key is None:
            return
        field, wire = key >> 3, key & 7
        if wire == 0:
            val, pos = read_varint(buf, pos)
            if field == 1 and val is not None:
                yield val
        elif wire == 2:
            ln, pos = read_varint(buf, pos)
            if ln is None:
                return
            pos += ln
        else:
            return


REAL = {
    9105: b_9105, 10784: b_10784, 10786: b_10786, 10807: b_10807,
    5900: b_5900, 6073: b_6073, 18030: b_18030, 18032: b_18032, 18048: b_18048,
    9953: b_9953, 9134: b_9134, 9133: b_9133, 9137: b_9137,
}


def build(mid, req=b""):
    """返回 (handled, body, kind)。

    handled=True 的三种来源：
      real   —— REAL 里有专门构造（kind 带值和出处）
      null   —— 契约 rsp == ProtoNullRsp（空体即正确）
      unknown—— 台账没登记 rsp：客户端用 isMask 发出（要清遮罩），回空体
    """
    if mid in SKIP:
        return False, b"", "skip"
    fn = REAL.get(mid)
    if fn is not None:
        try:
            body, kind = fn(req)
            return True, body, kind
        except Exception as e:  # noqa: BLE001
            return True, b"", "real-fail:%s:%s" % (type(e).__name__, e)
    if mc.is_null_rsp(mid):
        return True, b"", "null(PProtoNullRsp)"
    rsp = mc.rsp(mid)
    if not rsp:
        return True, b"", "unknown-rsp(empty)"
    return False, b"", "not-handled(rsp=%s)" % rsp
