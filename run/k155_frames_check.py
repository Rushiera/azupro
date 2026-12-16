# -*- coding: utf-8 -*-
"""k155_frames_check：#103 自检——从 gate 日志的 `tcp_ack_sent.hex` 逐帧解出顺序/seq/pushSeq，
与同 peer 的 `enter_game_req` + `sent`（gate 落盘的逐帧明文头与体）交叉校验。

判据（每条都能从 hex 独立复算，不靠 gate 自己的说法）：
  ① 帧序 = 5014 → 5011 → [5015 仅 reconnect] → 5001（参考实现 game.js::loginPackets L2684–2716）
  ② seq/pushSeq：token seq=0 push=req.push+1；5011 push=+2；5015 push=+3；5001 seq=req.seq、push=当前 ntfSeq
  ③ 5011 体字段 1 = reconnect，且无 7/8；5015 体 = `0803`；5001 体 2/9/10/14 = reconnect/ntf_seq/req_seq/908

用法：py-run workspace:azupro/raw/azupro/run/k155_frames_check.py <gate.jsonl> [sinceHH:MM:SS] [--verbose]
退出码：0 = 全部 PASS；1 = 有 FAIL 或无记录
"""
import json
import os
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))


def obf_key():
    try:
        with open(os.path.join(RUN_DIR, "obf_key.hex"), encoding="utf-8") as f:
            return bytes.fromhex(f.read().strip())
    except Exception:
        return b""


KEY = obf_key()


def deob(buf):
    """Translator 解混淆：buf[7:] ^= key[(i + len/3 - 7) % len]（复制，不原地）。"""
    b = bytearray(buf)
    n = len(b)
    if not KEY or n <= 7:
        return bytes(b)
    v35 = n // 3 - 7
    k = len(KEY)
    for i in range(7, n):
        b[i] ^= KEY[(i + v35) % k]
    return bytes(b)


def walk_frames(hexstr):
    """逐帧走 hex：GCM 帧头 5..24 为明文拷贝（D §八），弱加密帧需先 deob 再读 seq/push。"""
    raw = bytes.fromhex(hexstr)
    out, i = [], 0
    while i + 5 <= len(raw):
        ln = int.from_bytes(raw[i:i + 4], "big")
        if ln < 25 or i + ln > len(raw):
            out.append({"err": "bad_len", "at": i, "declared": ln})
            break
        fr = raw[i:i + ln]
        flag = fr[4]
        mid = int.from_bytes(fr[5:7], "big")
        hdr = fr if flag & 4 else deob(fr)
        out.append({"len": ln, "flag": flag, "msgId": mid,
                    "seq": int.from_bytes(hdr[9:13], "big"),
                    "push": int.from_bytes(hdr[13:17], "big")})
        i += ln
    if i != len(raw):
        out.append({"err": "tail", "at": i, "total": len(raw)})
    return out


def pb_fields(h):
    """极简 protobuf 扫描：返回 {fn: [(wt, value)]}。"""
    b = bytes.fromhex(h) if isinstance(h, str) else bytes(h)
    out, i = {}, 0
    while i < len(b):
        tag = 0
        sh = 0
        while i < len(b):
            c = b[i]
            i += 1
            tag |= (c & 0x7F) << sh
            sh += 7
            if not c & 0x80:
                break
        fn, wt = tag >> 3, tag & 7
        if wt == 0:
            v = 0
            sh = 0
            while i < len(b):
                c = b[i]
                i += 1
                v |= (c & 0x7F) << sh
                sh += 7
                if not c & 0x80:
                    break
        elif wt == 2:
            ln = 0
            sh = 0
            while i < len(b):
                c = b[i]
                i += 1
                ln |= (c & 0x7F) << sh
                sh += 7
                if not c & 0x80:
                    break
            v = b[i:i + ln]
            i += ln
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
        else:
            break
        out.setdefault(fn, []).append((wt, v))
    return out


def check_ack(ack, req):
    """返回 (ok, msgs, summary)。ack = tcp_ack_sent 记录；req = 同 peer 的 enter_game_req。"""
    msgs = []
    frames = walk_frames(ack.get("hex", ""))
    bad = [f for f in frames if "err" in f]
    if bad:
        return False, ["FRAME_WALK_ERR %s" % bad], {}
    rq_seq = int(req.get("seq", 0))
    rq_push = int(req.get("push_seq", 0))
    reconnect = bool(req.get("reconnect"))
    want = [5014, 5011] + ([5015] if reconnect else []) + [5001]
    got = [f["msgId"] for f in frames]
    if got != want:
        msgs.append("ORDER want=%s got=%s" % (want, got))
    exp_push = {5014: rq_push + 1, 5011: rq_push + 2}
    if reconnect:
        exp_push[5015] = rq_push + 3
        exp_push[5001] = rq_push + 3
    else:
        exp_push[5001] = rq_push + 2
    for f in frames:
        mid = f["msgId"]
        if mid == 5014 and f["flag"] != 0:
            msgs.append("FLAG 5014=%d want 0" % f["flag"])
        if mid != 5014 and not (f["flag"] & 4):
            msgs.append("FLAG %d=%d want GCM(4)" % (mid, f["flag"]))
        if mid in exp_push and f["push"] != exp_push[mid]:
            msgs.append("PUSH %d=%d want %d" % (mid, f["push"], exp_push[mid]))
        if mid == 5001 and f["seq"] != rq_seq:
            msgs.append("SEQ 5001=%d want req.seq=%d" % (f["seq"], rq_seq))
        if mid != 5001 and f["seq"] != 0:
            msgs.append("SEQ %d=%d want 0" % (mid, f["seq"]))
    sent = {s.get("msgId"): s for s in (ack.get("sent") or [])}
    if sent:
        if 5011 in sent:
            f1 = pb_fields(sent[5011].get("body", ""))
            if f1.get(1, [(None, None)])[0][1] != (1 if reconnect else 0):
                msgs.append("5011.field1=%r want %d" % (f1.get(1), 1 if reconnect else 0))
            for fn in (7, 8):
                if fn in f1:
                    msgs.append("5011 still has field %d" % fn)
        if reconnect:
            if 5015 not in sent or sent[5015].get("body") != "0803":
                msgs.append("5015 body=%r want 0803" % (sent.get(5015, {}).get("body")))
        elif 5015 in sent:
            msgs.append("5015 present but reconnect=false")
        if 5001 in sent:
            f5 = pb_fields(sent[5001].get("body", ""))
            val = lambda fn: f5.get(fn, [(None, None)])[0][1]
            if val(2) != (1 if reconnect else 0):
                msgs.append("5001.field2=%r want %d" % (val(2), 1 if reconnect else 0))
            if val(9) != int(req.get("ntf_seq", 0)):
                msgs.append("5001.field9=%r want ntf_seq=%r" % (val(9), req.get("ntf_seq")))
            if val(10) != rq_seq:
                msgs.append("5001.field10=%r want req_seq=%d" % (val(10), rq_seq))
            if val(14) != 908:
                msgs.append("5001.field14=%r want 908" % (val(14),))
    summary = {"peer": ack.get("peer"), "order": got, "req_seq": rq_seq,
               "reconnect": reconnect, "frames": len(frames)}
    return (not msgs), msgs, summary


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(argv) < 2:
        print("usage: k155_frames_check.py <gate.jsonl> [sinceHH:MM:SS] [--verbose]")
        return 2
    path = argv[1]
    since = ""
    verbose = "--verbose" in argv
    for a in argv[2:]:
        if a and not a.startswith("--"):
            since = a
    reqs, acks = {}, []
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            j = json.loads(line)
        except Exception:
            continue
        t = str(j.get("t", ""))
        if since and t.split("T")[-1] < since:
            continue
        ev = j.get("ev")
        if ev == "enter_game_req":
            reqs[j.get("peer")] = j
        elif ev == "tcp_ack_sent":
            acks.append(j)
    if not acks:
        print("NO_ACK|%s since=%s" % (os.path.basename(path), since or "-"))
        return 1
    bad = 0
    for ack in acks:
        req = reqs.get(ack.get("peer"))
        if req is None:
            print("FAIL|peer=%s|no enter_game_req（旧版 gate 日志？）" % ack.get("peer"))
            bad += 1
            continue
        ok, msgs, sm = check_ack(ack, req)
        print("%s|peer=%s|order=%s|req_seq=%s|reconnect=%s|frames=%s"
              % ("PASS" if ok else "FAIL", sm["peer"], sm["order"], sm["req_seq"],
                 sm["reconnect"], sm["frames"]))
        if not ok:
            bad += 1
            for m in msgs:
                print("   - %s" % m)
        elif verbose:
            for f in walk_frames(ack.get("hex", "")):
                print("   %s len=%d flag=%d seq=%d push=%d"
                      % (f.get("msgId"), f.get("len", 0), f.get("flag", 0),
                         f.get("seq", 0), f.get("push", 0)))
    print("== acks=%d pass=%d fail=%d" % (len(acks), len(acks) - bad, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
