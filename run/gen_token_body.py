# -*- coding: utf-8 -*-
"""生成 5014 SCEnterGameToken 体，写入 run/token_body.hex（gate --reply-token 热读）。

字段号来源：运行时 protobuf-net 模型实读（agent pbmeta，2026-12-03）
    1 server_param1 (string) · 2 rc4_key (bytes) · 3 server_param2 (string)
    4 crytype (uint32) · 5 crypto_version (uint32) · 7 server_public_key (bytes)
注意：6 号在模型里不存在（真实编号从 1,2,3,4,5,7）。
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "token_body.hex")


def pb_varint(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def lp(field_no, payload):
    """length-delimited 字段（string / bytes）。"""
    return bytes([(field_no << 3) | 2]) + pb_varint(len(payload)) + payload


def vi(field_no, value):
    """varint 字段（uint32）。"""
    return bytes([(field_no << 3) | 0]) + pb_varint(value)


def main():
    rc4 = bytes(range(1, 17))          # 16 字节占位密钥
    pub = bytes(range(32))             # 32 字节占位公钥（X25519 尺寸）
    body = b""
    body += lp(1, b"1")               # server_param1
    body += lp(2, rc4)                # rc4_key
    body += lp(3, b"2")               # server_param2
    body += vi(4, 1)                  # crytype（占位：1）
    body += vi(5, 3)                  # crypto_version = GateEcdhHandshake.Version
    body += lp(7, pub)                # server_public_key
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(body.hex())
    print("len=%d hex=%s out=%s" % (len(body), body.hex(), OUT))


if __name__ == "__main__":
    main()
