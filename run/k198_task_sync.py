# -*- coding: utf-8 -*-
"""k198_task_sync.py — 9853（CSProtoTaskSync）最小应答体的生成与自解码校验（离线，不起游戏）。

用途：
  ① 生成 SCTaskSync 最小体（纯 stdlib protobuf wire 编码），供 gate `--task-sync` 使用；
  ② 自解码回读，逐字段断言（不依赖任何 protobuf 库）。

形状依据：D-静态反编译面/14 §四十三（dump L2272603 SCTaskSync / L2272269 Task / L2272170 TaskNode）。
最小体：SCTaskSync{ tasks=[Task{task_id, nodes=[TaskNode{node_id}]}], trace_list=[task_id], next_main_id=task_id }

用法：
  py-run workspace:azupro/raw/azupro/run/k198_task_sync.py                 # 生成 + 校验（默认 106002 / node 63）
  py-run workspace:azupro/raw/azupro/run/k198_task_sync.py --task 106002 --node 63 --start 1764000000 --out run/task_sync_9853.hex
判据（自检）：decode(gen(...)) == 期望结构；exit 0 = 全过，exit 1 = 任一断言失败。
"""
import struct
import sys


def _pb_varint(n):
    n = int(n)
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def pb_u32(field, value):
    """字段 wire-type 0（varint）。"""
    return _pb_varint((field << 3) | 0) + _pb_varint(int(value) & 0xFFFFFFFF)


def pb_bytes(field, payload):
    """字段 wire-type 2（length-delimited）。"""
    return _pb_varint((field << 3) | 2) + _pb_varint(len(payload)) + payload


def build_task_node(node_id):
    # TaskNode: 2 = node_id
    return pb_u32(2, node_id)


def build_task(task_id, node_id, start_time=None, client_trace=False):
    # Task: 1 task_id · 2 nodes(repeated) · 5 client_trace · 8 start_time
    body = pb_u32(1, task_id) + pb_bytes(2, build_task_node(node_id))
    if client_trace:
        body += pb_u32(5, 1)
    if start_time:
        body += pb_u32(8, start_time)
    return body


def build_sctask_sync(task_id, node_id, start_time=None):
    # SCTaskSync: 1 tasks(repeated Task) · 8 trace_list(repeated uint) · 10 next_main_id
    body = pb_bytes(1, build_task(task_id, node_id, start_time))
    body += pb_u32(8, task_id)
    body += pb_u32(10, task_id)
    return body


def pb_decode(buf):
    """极简 wire 解码：返回 [(field, wire, value)]；wire=0 → int，wire=2 → bytes。"""
    out = []
    i = 0
    n = len(buf)
    while i < n:
        tag, i = _read_varint(buf, i)
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            v, i = _read_varint(buf, i)
            out.append((field, 0, v))
        elif wire == 2:
            ln, i = _read_varint(buf, i)
            out.append((field, 2, bytes(buf[i:i + ln])))
            i += ln
        else:
            raise ValueError("unsupported wire type %d at %d" % (wire, i))
    return out


def _read_varint(buf, i):
    shift = 0
    val = 0
    while True:
        b = buf[i]
        i += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, i
        shift += 7


def _as_dict(fields):
    d = {}
    for f, w, v in fields:
        d.setdefault(f, []).append(v)
    return d


def main(argv):
    task_id = 106002
    node_id = 63
    start_time = None
    out_path = None
    for i, a in enumerate(argv):
        if a == "--task" and i + 1 < len(argv):
            task_id = int(argv[i + 1])
        elif a == "--node" and i + 1 < len(argv):
            node_id = int(argv[i + 1])
        elif a == "--start" and i + 1 < len(argv):
            start_time = int(argv[i + 1])
        elif a == "--out" and i + 1 < len(argv):
            out_path = argv[i + 1]

    body = build_sctask_sync(task_id, node_id, start_time)
    print("body_len=%d" % len(body))
    print("body_hex=%s" % body.hex())
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(body.hex() + "\n")
        print("wrote=%s" % out_path)

    # 自解码三层断言
    top = _as_dict(pb_decode(body))
    errs = []
    if 1 not in top:
        errs.append("SCTaskSync.1(tasks) missing")
    else:
        task = _as_dict(pb_decode(top[1][0]))
        if task.get(1, [None])[0] != task_id:
            errs.append("Task.1(task_id) != %d" % task_id)
        nodes = task.get(2, [])
        if not nodes:
            errs.append("Task.2(nodes) empty")
        else:
            tn = _as_dict(pb_decode(nodes[0]))
            if tn.get(2, [None])[0] != node_id:
                errs.append("TaskNode.2(node_id) != %d" % node_id)
            if start_time is not None and task.get(8, [None])[0] != start_time:
                errs.append("Task.8(start_time) mismatch")
    if top.get(8, [None])[0] != task_id:
        errs.append("SCTaskSync.8(trace_list) != %d" % task_id)
    if top.get(10, [None])[0] != task_id:
        errs.append("SCTaskSync.10(next_main_id) != %d" % task_id)

    if errs:
        print("SELFTEST=FAIL")
        for e in errs:
            print("  - " + e)
        return 1
    print("SELFTEST=PASS (tasks[0].task_id=%d · nodes[0].node_id=%d · trace_list/next_main_id=%d)"
          % (task_id, node_id, task_id))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
