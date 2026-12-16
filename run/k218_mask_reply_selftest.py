# -*- coding: utf-8 -*-
"""k218_mask_reply_selftest：#147 遮罩超时修复的离线自检（零端口、零游戏）。

判据（三条）：
  1) 默认 `MASK_REPLY` 为空（不加 `--mask-reply` 时行为零变化）
  2) `--mask-reply all` 的清单 = 六条 NO_REPLY（9100/10784/10807/11073/5900/9596）
  3) 应答帧形状：`build_plain_frame(mid, b"", <请求的 18 B 头尾>)` 的 msgId/空体/头尾与请求一致
     —— 客户端按 (msgId, seq) 匹配 `m_MsgMaskCache`，头尾必须沿用请求的

用法：py-run workspace:azupro/raw/azupro/run/k218_mask_reply_selftest.py
退出码：0 = 全过；1 = 有失败
"""
import os
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN_DIR)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import gate_server as gs  # noqa: E402

FAIL = 0


def check(name, ok, detail=""):
    global FAIL
    print("%s|%s|%s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL += 1


# 1) 默认关
check("default-off", gs.MASK_REPLY == set(), "MASK_REPLY=%s" % sorted(gs.MASK_REPLY))

# 2) all 清单
want = {9100, 10784, 10807, 11073, 5900, 9596}
check("all-list", set(gs.MASK_REPLY_ALL) == want, "MASK_REPLY_ALL=%s" % sorted(gs.MASK_REPLY_ALL))

# 2b) 服务端连接 TTL 默认 60（验证 dur>60 s 时必须显式放宽，否则 gate 自己先踢）
check("conn-ttl-default", gs.CONN_TTL == 60, "CONN_TTL=%s" % gs.CONN_TTL)

# 3) 帧形状（用 9100 做样本）
tail = bytes(range(18))
mid = 9100
for body, tag in ((b"", "empty"), (b"\x08\x01", "one-field")):
    plain = gs.build_plain_frame(mid, body, tail)
    got_mid = int.from_bytes(plain[5:7], "big")
    got_tail = plain[7:25]
    ok = (got_mid == mid and plain[25:] == body and got_tail == tail and len(plain) == 25 + len(body))
    check("frame-%s" % tag, ok,
          "len=%d mid=%d tail_eq=%s body_len=%d" % (len(plain), got_mid, got_tail == tail, len(plain) - 25))

print("== %s" % ("ALL_PASS" if FAIL == 0 else ("FAILED(%d)" % FAIL)))
raise SystemExit(0 if FAIL == 0 else 1)
