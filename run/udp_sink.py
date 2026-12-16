# -*- coding: utf-8 -*-
"""udp_sink —— 在 `<port>/UDP` 上做哑监听：收包即丢，一个字节都不回。

为什么需要它（2026-12-11 取证）：LurukaPS 只占 **TCP** 32001；UDP 32001 无人监听时
Windows 会给客户端回 ICMP port unreachable → `KcpSocket.EventReceiveFailed`
→ `ChannelBase.PluginsDoConnectBreak()` → `GameUtil.ShowNetCommonTip(PageCommonTipParams)`
= 进游戏时那个「网络异常」提示（**假错误**：5 s 后 KCP 超时照走 TCP，正常进游戏）。

有了 sink：UDP 只是静默无应答，KCP 照常 5 s 超时转 TCP，但不再触发 ReceiveFailed ⇒ 不弹提示。

用法：
  py-run workspace:azupro/raw/azupro/run/udp_sink.py --seconds 30     # 前台跑 30 s（量一次）
  proc-start ... python.exe ["D:/Mau/WorkSpace/azupro/raw/azupro/run/udp_sink.py"]   # 常驻
  py-run workspace:azupro/raw/azupro/run/udp_sink.py --probe           # 只判「32001/UDP 有没有人听」
判据：`SINK|bind=0.0.0.0:32001|ok=1`；`STATS|pkts=<n>|bytes=<n>`；`PROBE|listening=<0|1>`。
"""
import socket
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def arg(argv, name, default):
    return argv[argv.index(name) + 1] if name in argv else default


def probe(port):
    """能不能绑 = 有没有人听（同一台机器上先绑失败即有人占）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(("0.0.0.0", port))
        s.close()
        print("PROBE|port=%d|listening=0|free=1" % port)
        return 0
    except OSError as exc:
        print("PROBE|port=%d|listening=1|free=0|err=%s" % (port, exc))
        return 0


def main(argv):
    port = int(arg(argv, "--bind", "32001"))
    if "--probe" in argv:
        return probe(port)
    seconds = float(arg(argv, "--seconds", "0"))
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("0.0.0.0", port))
    except OSError as exc:
        print("ERR|BIND|%s" % exc)
        return 3
    s.settimeout(0.5)
    print("SINK|bind=0.0.0.0:%d|ok=1" % port)
    sys.stdout.flush()
    pkts = 0
    nbytes = 0
    t0 = time.time()
    last = t0
    while True:
        try:
            data, addr = s.recvfrom(65535)
            pkts += 1
            nbytes += len(data)
            # 打点：前 5 个包给大小，够判「客户端确实在发 KCP 握手」
            if pkts <= 5:
                print("PKT|#%d|from=%s:%d|len=%d" % (pkts, addr[0], addr[1], len(data)))
                sys.stdout.flush()
        except socket.timeout:
            pass
        except OSError:
            pass
        now = time.time()
        if seconds and now - t0 >= seconds:
            break
        if now - last >= 30:
            last = now
            print("STATS|pkts=%d|bytes=%d" % (pkts, nbytes))
            sys.stdout.flush()
    print("STATS|pkts=%d|bytes=%d" % (pkts, nbytes))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
