# -*- coding: utf-8 -*-
"""k199_gate_task_sync_check.py — gate 内嵌 9853 编码器 与 run/k198_task_sync.py 的字节级一致性检查。

为什么：同一段 wire 编码存在两处（gate_server.build_task_sync_body / k198.build_sctask_sync），
双写必须可对账，否则「gate 推的体」与「自检过的体」会静默分叉。

用法：py-run workspace:azupro/raw/azupro/run/k199_gate_task_sync_check.py
判据：两份输出逐字节相等 → exit 0；不等 → exit 1 并打印首个差异偏移。
"""
import importlib.util
import os
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(RUN, "gate_server.py")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    # 逐一（不要一次性全跑，import gate_server 会执行模块级账号/密钥初始化）
    gate = _load(GATE, "gate_server")
    k198 = _load(os.path.join(RUN, "k198_task_sync.py"), "k198_task_sync")
    cases = [(106002, 63), (106002, 1), (100001, 9)]
    bad = 0
    for task_id, node_id in cases:
        a = gate.build_task_sync_body(task_id, node_id)
        b = k198.build_sctask_sync(task_id, node_id)
        ok = a == b
        print("case(task=%d,node=%d) len=%d %s" % (task_id, node_id, len(a), "PASS" if ok else "FAIL"))
        if not ok:
            bad += 1
            n = min(len(a), len(b))
            for i in range(n):
                if a[i] != b[i]:
                    print("  first_diff@%d: gate=%02x k198=%02x" % (i, a[i], b[i]))
                    break
            if len(a) != len(b):
                print("  len_diff: gate=%d k198=%d" % (len(a), len(b)))
    print("RESULT=%s" % ("PASS" if bad == 0 else "FAIL(%d)" % bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
