# -*- coding: utf-8 -*-
"""生成 SCLogin(1001) 帧的 plain / obf 两种 hex（直喂 DeserializeKcpMessage 用）。"""
import importlib.util

spec = importlib.util.spec_from_file_location(
    "gs", r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_server.py")
gs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gs)

body = gs.sc_login_body()
p = gs.build_plain_frame(1001, body)
o = gs.build_tcp_frame(1001, body)
print("body_len", len(body))
print("plain_len", len(p))
print("plain_hex", p.hex())
print("obf_len", len(o))
print("obf_hex", o.hex())
