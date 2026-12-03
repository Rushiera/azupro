# -*- coding: utf-8 -*-
"""Gate 加密层：X25519 + HKDF-SHA256 + GateGcmCipher 帧封装（D §七 / §八）。

判据来源：
- 握手：GateEcdhHandshake.DeriveKey 伪代码 + 运行时实读（F-推理现场/2026-12-03_gate-keychain-full）
  94 B 缓冲：buf[1]=24, buf[2:26]="manjuu/gate-handshake/v3", buf[29]=3,
             buf[30:62]=clientPub, buf[62:94]=serverPub
  shared  = X25519(priv, peerPub)（BC GenerateSecret = RFC 7748）
  salt    = SHA256(buf)
  material= HKDF(shared, salt, "manjuu/gate/v3/c2s", 20) || HKDF(shared, salt, "manjuu/gate/v3/s2c", 20)
- 帧：GateGcmCipher.Seal/Open + Direction.Seal/ctor 伪代码（reports/auto_pseudo/pseudo/）
  material[0..15] send key(c2s) · [16..19] send prefix · [20..35] recv key(s2c) · [36..39] recv prefix
  （客户端视角；服务端方向相反：send 用 s2c、recv 用 c2s）
  加密帧：[0..3] BE 整帧长(明文+24) · [4] flag&1|4 · [5..24] 头尾 20 B · [25..32] BE u64 counter
          · [33..] 密文+tag(16) · AAD = 加密帧 [0..33) · nonce = prefix(4)+BE64(counter)
"""
import hashlib
import hmac
import struct
import sys

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

S_DOMAIN = b"manjuu/gate-handshake/v3"
S_C2S = b"manjuu/gate/v3/c2s"
S_S2C = b"manjuu/gate/v3/s2c"
VERSION = 3
HEADER_LEN = 25
MIN_FRAME = 49
MAX_SEND = 0x40000  # MaxSendLength（输出帧上限，含 24B 开销）


def hkdf_sha256(ikm, salt, info, length):
    """RFC 5869 HKDF-SHA256（与 BC HkdfBytesGenerator(SHA256) 同构）。"""
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    okm = b""
    t = b""
    i = 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        okm += t
        i += 1
    return okm[:length]


def handshake_buffer(client_pub, server_pub, version=VERSION):
    """DeriveKey 的 94 B 握手缓冲（D §七 表，逐偏移）。"""
    if len(client_pub) != 32 or len(server_pub) != 32:
        raise ValueError("pubkey must be 32 B")
    buf = bytearray(94)
    buf[0] = 0
    buf[1] = len(S_DOMAIN)          # 24
    buf[2:2 + len(S_DOMAIN)] = S_DOMAIN
    # 26..28 = 0
    buf[29] = version
    buf[30:62] = client_pub
    buf[62:94] = server_pub
    return bytes(buf)


def derive_material(priv_bytes, peer_pub, client_pub, server_pub):
    """40 B material = HKDF(c2s,20) || HKDF(s2c,20)。

    priv_bytes 为本端 X25519 私钥；peer_pub 为对端公钥；client_pub/server_pub 供 94 B 缓冲。
    """
    priv = X25519PrivateKey.from_private_bytes(priv_bytes)
    shared = priv.exchange(X25519PublicKey.from_public_bytes(peer_pub))
    salt = hashlib.sha256(handshake_buffer(client_pub, server_pub)).digest()
    return hkdf_sha256(shared, salt, S_C2S, 20) + hkdf_sha256(shared, salt, S_S2C, 20)


class Handshake:
    """一端（服务端或客户端模拟）的 X25519 密钥对 + material 派生。"""

    def __init__(self, priv_bytes=None):
        if priv_bytes is None:
            self._priv = X25519PrivateKey.generate()
            self.priv = self._priv.private_bytes_raw()
        else:
            self._priv = X25519PrivateKey.from_private_bytes(priv_bytes)
            self.priv = priv_bytes
        self.pub = self._priv.public_key().public_bytes_raw()
        self.material = None
        self.client_pub = None

    def derive(self, client_pub, server_pub=None):
        """material。服务端视角：client_pub = 5001 字段 43；server_pub = self.pub。

        客户端视角（自测用）：显式传 server_pub，此时对端 = server_pub。
        """
        sp = self.pub if server_pub is None else server_pub
        peer = client_pub if server_pub is None else server_pub
        self.client_pub = client_pub
        self.material = derive_material(self.priv, peer, client_pub, sp)
        return self.material


class GcmDirection:
    """单向 Direction（key16 + nonce prefix4 + counter）。"""

    def __init__(self, material, key_off, prefix_off):
        if len(material) != 40:
            raise ValueError("material must be 40 B")
        self.key = material[key_off:key_off + 16]
        self.prefix = material[prefix_off:prefix_off + 4]
        self.counter = 0

    @classmethod
    def client_send(cls, material):
        return cls(material, 0, 16)

    @classmethod
    def client_recv(cls, material):
        return cls(material, 20, 36)

    @classmethod
    def server_send(cls, material):
        # 服务端 send = s2c 段 = material[20..39]
        return cls(material, 20, 36)

    @classmethod
    def server_recv(cls, material):
        # 服务端 recv = c2s 段 = material[0..19]
        return cls(material, 0, 16)

    def seal(self, plain):
        """明文帧（25+body）→ 加密帧（+24）。"""
        n = len(plain)
        if n < HEADER_LEN:
            raise ValueError("frame too short: %d" % n)
        if n - HEADER_LEN > MAX_SEND - 24 - HEADER_LEN:
            raise ValueError("frame too long: %d" % n)
        counter = self.counter
        out = bytearray(n + 24)
        out[0:4] = struct.pack(">I", n + 24)
        out[4] = (plain[4] & 1) | 4
        out[5:25] = plain[5:25]
        out[25:33] = struct.pack(">Q", counter)
        aad = bytes(out[0:33])
        nonce = self.prefix + struct.pack(">Q", counter)
        ct = AESGCM(self.key).encrypt(nonce, bytes(plain[25:]), aad)
        out[33:] = ct
        self.counter += 1
        return bytes(out)

    def open(self, enc):
        """加密帧 → 明文帧（长度字段改回 a3-24，flag 清 bit2）。"""
        n = len(enc)
        if n < MIN_FRAME:
            raise ValueError("enc frame too short: %d" % n)
        counter = struct.unpack(">Q", enc[25:33])[0]
        aad = bytes(enc[0:33])
        nonce = self.prefix + struct.pack(">Q", counter)
        body = AESGCM(self.key).decrypt(nonce, bytes(enc[33:]), aad)
        plain = bytearray(n - 24)
        plain[0:4] = struct.pack(">I", n - 24)
        plain[4] = enc[4] & ~4
        plain[5:25] = enc[5:25]
        plain[25:] = body
        return bytes(plain)


# ---------------- protobuf 小工具（5001 取 clientPub / 5014 组体） ----------------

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


def pb_read_varint(b, i):
    shift = 0
    val = 0
    while True:
        if i >= len(b):
            raise EOFError("varint eof")
        c = b[i]
        i += 1
        val |= (c & 0x7F) << shift
        if not c & 0x80:
            return val, i
        shift += 7
        if shift > 63:
            raise ValueError("varint too long")


def pb_walk(b):
    """返回 [(field_no, wire_type, value)]；value: wt0=int, wt1/5=bytes, wt2=bytes。"""
    i = 0
    out = []
    while i < len(b):
        tag, i = pb_read_varint(b, i)
        fn, wt = tag >> 3, tag & 7
        if fn == 0 or wt in (6, 7):
            raise ValueError("bad tag fn=%d wt=%d@%d" % (fn, wt, i - 1))
        if wt == 0:
            v, i = pb_read_varint(b, i)
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
        elif wt == 2:
            ln, i = pb_read_varint(b, i)
            v = b[i:i + ln]
            if len(v) != ln:
                raise ValueError("trunc fn=%d" % fn)
            i += ln
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
        else:
            raise ValueError("wt %d" % wt)
        out.append((fn, wt, v))
    return out


def parse_enter_game(body):
    """CSEnterGame（5001）→ {crypto_version, client_pub}。

    字段号实读（2026-12-03 实抓两包差异字段）：#27 cryptoVersion=3 · #43 clientPublicKey(32B)。
    """
    fields = pb_walk(body)
    cv = None
    pub = None
    for fn, wt, v in fields:
        if fn == 27 and wt == 0:
            cv = v
        elif fn == 43 and wt == 2 and len(v) == 32:
            pub = v
    return {"crypto_version": cv, "client_public_key": pub}


def build_token_body(server_pub, crypto_version=VERSION, crytype=1, rc4_key=None, param1=b"1", param2=b"2"):
    """SCEnterGameToken（5014）体；字段号运行时实读 1/2/3/4/5/7。"""
    if len(server_pub) != 32:
        raise ValueError("server_pub must be 32 B")
    if rc4_key is None:
        rc4_key = bytes(range(1, 17))
    body = b""
    body += bytes([(1 << 3) | 2]) + pb_varint(len(param1)) + param1
    body += bytes([(2 << 3) | 2]) + pb_varint(len(rc4_key)) + rc4_key
    body += bytes([(3 << 3) | 2]) + pb_varint(len(param2)) + param2
    body += bytes([(4 << 3) | 0]) + pb_varint(crytype)
    body += bytes([(5 << 3) | 0]) + pb_varint(crypto_version)
    body += bytes([(7 << 3) | 2]) + pb_varint(len(server_pub)) + server_pub
    return body


# ---------------- 自测 ----------------

def _selftest():
    ok = []
    # 1) RFC 7748 §6.1 X25519 向量
    alice_priv = bytes.fromhex("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")
    alice_pub = bytes.fromhex("8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98eaa9b4e6a")
    bob_priv = bytes.fromhex("5dab087e624a8a4b79e17f8b83800ee66f3bb1292618b6fd1c2f8b27ff88e0eb")
    bob_pub = bytes.fromhex("de9edb7d7b7dc1b4d35b61c2ece435373f8343c85b78674dadfc7e146f882b4f")
    shared = bytes.fromhex("4a5d9d5ba4ce2de1728e3bf480350f25e07e21c947d19e3376f09b3c1e161742")
    a = X25519PrivateKey.from_private_bytes(alice_priv)
    got_pub = a.public_key().public_bytes_raw()
    assert got_pub == alice_pub, "alice pub %s" % got_pub.hex()
    got = a.exchange(X25519PublicKey.from_public_bytes(bob_pub))
    assert got == shared, "shared %s" % got.hex()
    ok.append("x25519_rfc7748")

    # 2) RFC 5869 A.1 HKDF-SHA256
    ikm = b"\x0b" * 22
    salt = bytes.fromhex("000102030405060708090a0b0c")
    info = bytes.fromhex("f0f1f2f3f4f5f6f7f8f9")
    okm = hkdf_sha256(ikm, salt, info, 42)
    assert okm.hex() == ("3cb25f25faacd57a90434f64d0362f2a"
                         "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                         "34007208d5b887185865"), okm.hex()
    ok.append("hkdf_rfc5869")

    # 3) 端到端：双方 material 一致 + 双向加解密（判据本机等价）
    srv = Handshake()
    cli = Handshake()
    m_srv = srv.derive(cli.pub)
    m_cli = cli.derive(cli.pub, server_pub=srv.pub)
    assert m_srv == m_cli, "material mismatch"
    ok.append("material_agree")

    # 客户端造明文帧（25 头 + body）：len/flag/msgId/tail18
    body = bytes.fromhex("0881a605")  # 任意 protobuf
    tail = bytes(range(18))
    plain = bytearray(struct.pack(">IBH", 25 + len(body), 0, 0x1396) + tail + body)
    enc = GcmDirection.client_send(m_cli).seal(bytes(plain))
    dec = GcmDirection.server_recv(m_srv).open(enc)
    assert dec == bytes(plain), "client->server frame mismatch"
    assert int.from_bytes(dec[0:4], "big") == len(dec)
    ok.append("client_frame_open")

    # 服务端回一帧
    body2 = bytes.fromhex("080110a6bbcc01")
    plain2 = bytearray(struct.pack(">IBH", 25 + len(body2), 0, 0x1393) + tail + body2)
    enc2 = GcmDirection.server_send(m_srv).seal(bytes(plain2))
    dec2 = GcmDirection.client_recv(m_cli).open(enc2)
    assert dec2 == bytes(plain2), "server->client frame mismatch"
    ok.append("server_frame_open")

    # 4) 5014 体可被解析回来（自洽）
    tb = build_token_body(srv.pub)
    f = {fn: v for fn, wt, v in pb_walk(tb)}
    assert f[7] == srv.pub and f[5] == VERSION
    ok.append("token_body")

    print("SELFTEST_OK %s" % " ".join(ok))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if "--selftest" in sys.argv:
        _selftest()
    else:
        print("usage: gate_crypto.py --selftest")
