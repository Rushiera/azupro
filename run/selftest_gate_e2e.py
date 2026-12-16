# -*- coding: utf-8 -*-
"""gate_server v1 端到端自测：起真服务端子进程，模拟客户端完成
5001 → 5014 → X25519/HKDF → GCM 帧发送 → 服务端解密（判据：gcm_open_ok）。

用法：py-run selftest_gate_e2e.py
"""
import json
import os
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import gate_crypto as gc
import gate_server as gs

RUN = r"D:\Mau\WorkSpace\azupro\raw\azupro\run"
PY = sys.executable
TMP_LOG = os.path.join(RUN, "gate_e2e_test.jsonl")


def wait_port(port, timeout=8.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=0.5)
            s.close()
            return True
        except OSError:
            time.sleep(0.1)
    return False


def read_new_log():
    try:
        return [json.loads(l) for l in open(TMP_LOG, encoding="utf-8") if l.strip()]
    except FileNotFoundError:
        return []


def pick(records, ev):
    return [r for r in records if r.get("ev") == ev]


def main():
    if os.path.exists(TMP_LOG):
        os.remove(TMP_LOG)
    proc = subprocess.Popen([PY, os.path.join(RUN, "gate_server.py"), "--reply-token", "--gcm-echo",
                             "--log", TMP_LOG], cwd=RUN,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert wait_port(32001), "gate 未监听 32001"
        cli = gc.Handshake()
        tail = b"\x00\x00" + (1).to_bytes(4, "big") + bytes(4) + bytes(8)
        assert len(tail) == 18

        # ---- 测试 1：自造 5001 → 5014 → GCM ----
        body = gc.pb_varint((27 << 3) | 0) + gc.pb_varint(3)          # cryptoVersion=3
        body += gc.pb_varint((43 << 3) | 2) + gc.pb_varint(32) + cli.pub  # clientPublicKey
        s = socket.create_connection(("127.0.0.1", 32001), timeout=5)
        s.sendall(gs.build_tcp_frame(5001, body, tail))
        reply = s.recv(65535)
        plain = gs.deobfuscate(reply)
        ln = int.from_bytes(plain[0:4], "big")
        mid = int.from_bytes(plain[5:7], "big")
        assert ln == len(plain) and mid == 5014, "5014 reply bad: ln=%d len=%d mid=%d" % (ln, len(plain), mid)
        fields = {}
        for fn, wt, v in gc.pb_walk(plain[25:]):
            fields[fn] = v
        assert fields[5] == 3, "crypto_version=%r" % (fields[5],)
        server_pub = fields[7]
        assert len(server_pub) == 32 and server_pub == gs.SERVER_HS.pub, "server_pub mismatch"
        m_cli = cli.derive(cli.pub, server_pub=server_pub)

        # 客户端发 GCM 帧（msgId 5001，body 08 01 10 02）
        tx = gc.GcmDirection.client_send(m_cli)
        enc = tx.seal(gs.build_plain_frame(5001, bytes.fromhex("08011002"), tail))
        s.sendall(enc)

        # 服务端 --gcm-echo 回加密帧 → 客户端 open 验证（可构造判据）
        s.settimeout(3)
        echo = s.recv(65535)
        rx = gc.GcmDirection.client_recv(m_cli)
        dec = rx.open(echo)
        assert int.from_bytes(dec[5:7], "big") == 5001, "echo msgId"
    finally:
        proc.terminate()
        try:
            out, err = proc.communicate(timeout=3)
        except Exception:
            proc.kill()
            out, err = b"", b""

    recs = read_new_log()
    kd = pick(recs, "key_derived")
    ok = pick(recs, "gcm_open_ok")
    sent = pick(recs, "gcm_sent")
    assert kd, "no key_derived"
    assert ok, "no gcm_open_ok"
    assert ok[0]["msgId"] == 5001 and ok[0]["body"] == "08011002", "gcm_open_ok mismatch: %r" % ok[0]
    assert sent, "no gcm_sent"

    # material 一致性：服务端落盘 vs 客户端自己算
    mat = json.load(open(os.path.join(RUN, "gate_material.json"), encoding="utf-8"))
    assert mat["material"] == m_cli.hex(), "material mismatch"
    assert mat["client_pub"] == cli.pub.hex()

    print("E2E_OK key_derived=%d gcm_open_ok=%d gcm_sent=%d material_sha256=%s server_pub=%s" % (
        len(kd), len(ok), len(sent), mat["material_sha256"][:16], server_pub.hex()[:16]))
    if err:
        print("stderr(head): %r" % err[:300])


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    main()
