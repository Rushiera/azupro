# -*- coding: utf-8 -*-
"""k155_repro：用真机 5001 请求体复现 gate_k155 的 tcp_handler_err（带 traceback）。"""
import os
import sys
import traceback

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RUN_DIR)
import gate_crypto as gc  # noqa: E402
import gate_k155 as g  # noqa: E402

BODY = ("0a053130303031120b6c6f63616c2d746f6b656e1a0b616c7068615f6465627567220334323430005"
        "22837613562633761306233376132303662376336643332326162386436653063646464666138"
        "3538635a16514e4c58532028486173656520436f6d707574657229621e57696e646f7773203131"
        "20202831302e302e3232363331292036346269746a115769466920e68896e4bba5e5a4aae7bd91"
        "720078008001a8038a0108312e302e302e31369a010d57696e646f7773506c61796572a2010234"
        "32c20100ca0100d20100d80103e2011c50332e4461696c792e50432e4a502e4f42312e302e5265"
        "6c65617365e8018c07f00100fa0101318202008a02009a02377b0a20202020226272616e6368223a"
        "20226f62312e305f6a70222c0a2020202022626173654c696e65223a202233303735383939220a7"
        "dc80203da0220506b2b2c0e3a1f86a3cd5494e54a872e4cb838c52e31dba067566acd7ccb3701")
PUB = bytes.fromhex("506b2b2c0e3a1f86a3cd5494e54a872e4cb838c52e31dba067566acd7ccb3701")
TAIL = bytes(18)

try:
    material = g.SERVER_HS.derive(PUB)
    tx = gc.GcmDirection.server_send(material)
    wire, meta = g.build_login_frames(bytes.fromhex(BODY), TAIL, g.load_token_body(), tx)
    print("OK len=%d order=%s" % (len(wire), meta["order"]))
    print("sent=%s" % meta["sent"])
except Exception:
    traceback.print_exc()
    sys.exit(1)
