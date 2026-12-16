# -*- coding: utf-8 -*-
"""提权只读：从游戏进程内存里定位解密后的 IL2CPP metadata 并落盘。

用法：python dump_metadata.py <pid> <outdir>
输出：outdir/report.txt · outdir/hits.json · outdir/region_<base>.bin
"""
import ctypes
import json
import os
import sys
from ctypes import wintypes as wt

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01
MAX_ADDR = 0x7FFFFFFEFFFF

PATTERNS = [
    b"JapanPcStrategy",
    b"YoStarSDK",
    b"CheckAccount",
    b"OpenID",
    b"TriggerBeginLogin",
    b"\xaf\x1b\xb1\xfa",  # standard IL2CPP metadata magic
]

k32 = ctypes.windll.kernel32
psapi = ctypes.windll.psapi


class MBI(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wt.DWORD),
        ("__alignment1", wt.DWORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
        ("__alignment2", wt.DWORD),
    ]


def mapped_name(h, addr):
    buf = ctypes.create_unicode_buffer(1024)
    n = psapi.GetMappedFileNameW(h, ctypes.c_void_p(addr), buf, 1024)
    if n:
        return buf.value
    return ""


def main():
    # 控制模式：helper 以 pid=-1 启动游戏、pid=-2 停止游戏（免再次 UAC）。
    if len(sys.argv) >= 2 and sys.argv[1] == "-4":
        import subprocess

        frida_py = r"D:\Mau\WorkSpace\tools\work\REA\ext\pyenv\Scripts\python.exe"
        frida_js = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\frida_recon.py"
        target = sys.argv[2] if len(sys.argv) > 2 else ""
        p = subprocess.run(
            [frida_py, frida_js, target],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        print(p.stdout)
        sys.stderr.write(p.stderr)
        return p.returncode

    if len(sys.argv) >= 2 and sys.argv[1] in ("-1", "-2", "-3"):
        import subprocess

        if sys.argv[1] == "-1":
            exe = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP.exe"
            cwd = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"

            p = subprocess.Popen([exe, "-start=azurpromilia_launcher"], cwd=cwd)
            print("started pid=%d" % p.pid)
        elif sys.argv[1] == "-2":
            r = subprocess.run(
                ["taskkill", "/IM", "AzurPromiliaJP.exe", "/F", "/T"],
                capture_output=True,
                text=True,
                encoding="mbcs",
                errors="replace",
            )
            print("stopped rc=%d %s" % (r.returncode, r.stdout.strip()))
        else:
            import os

            ppid = os.getppid()
            subprocess.run(["taskkill", "/PID", str(ppid), "/F"], capture_output=True)
            print("killed helper pid=%d" % ppid)
        return 0
    if len(sys.argv) < 3:
        print("usage: dump_metadata.py <pid> <outdir>")
        return 2
    pid = int(sys.argv[1])
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)

    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        print("OpenProcess failed err=%d" % ctypes.get_last_error())
        return 1

    report = open(os.path.join(outdir, "report.txt"), "w", encoding="utf-8")
    hits = []

    def log(msg):
        print(msg)
        report.write(msg + "\n")
        report.flush()

    log("pid=%d" % pid)
    regions = []
    addr = 0
    mbi = MBI()
    while addr < MAX_ADDR:
        ok = k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi))
        if not ok:
            break
        size = int(mbi.RegionSize or 0)
        if size <= 0:
            break
        if mbi.State == MEM_COMMIT and not (mbi.Protect & PAGE_GUARD) and mbi.Protect != PAGE_NOACCESS:
            regions.append((int(mbi.BaseAddress or 0), size, int(mbi.Protect), int(mbi.Type)))
        addr = int(mbi.BaseAddress or 0) + size

    log("committed regions=%d" % len(regions))
    big = [r for r in regions if r[1] >= 8 * 1024 * 1024]
    log("big regions (>=8MB)=%d" % len(big))
    for base, size, prot, typ in big:
        log("  region base=0x%X size=%.1fMB prot=0x%X type=0x%X mapped=%r" % (base, size / 1048576.0, prot, typ, mapped_name(h, base)))

    def scan_region(base, size):
        chunk = 4 * 1024 * 1024
        off = 0
        while off < size:
            n = min(chunk, size - off)
            buf = ctypes.create_string_buffer(n)
            read = ctypes.c_size_t(0)
            if not k32.ReadProcessMemory(h, ctypes.c_void_p(base + off), buf, n, ctypes.byref(read)):
                off += n
                continue
            data = buf.raw[: read.value]
            for pat in PATTERNS:
                start = 0
                while True:
                    i = data.find(pat, start)
                    if i < 0:
                        break
                    start = i + 1
                    abs_addr = base + off + i
                    hits.append({"pattern": pat.decode("latin-1"), "addr": abs_addr, "region_base": base, "region_size": size})
                    log("HIT %r at 0x%X (region base=0x%X size=%.1fMB)" % (pat, abs_addr, base, size / 1048576.0))
            off += n

    # 先扫大区（metadata 大概率 >8MB），再扫全部（若还没命中关键类名）
    for base, size, prot, typ in big:
        scan_region(base, size)
    if not any(hit["pattern"] in ("JapanPcStrategy", "YoStarSDK") for hit in hits):
        log("no key class hit in big regions; scanning all regions")
        for base, size, prot, typ in regions:
            if size >= 8 * 1024 * 1024:
                continue
            scan_region(base, size)

    with open(os.path.join(outdir, "hits.json"), "w", encoding="utf-8") as f:
        json.dump(hits, f, ensure_ascii=False, indent=1)

    # 落盘：含关键类名的 region 整块；含 magic 的区域 ±64KB
    dumped = set()
    for hit in hits:
        base = hit["region_base"]
        size = hit["region_size"]
        if hit["pattern"] in ("JapanPcStrategy", "YoStarSDK") and base not in dumped:
            path = os.path.join(outdir, "region_%X.bin" % base)
            buf = ctypes.create_string_buffer(size)
            read = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(read)):
                with open(path, "wb") as f:
                    f.write(buf.raw[: read.value])
                log("DUMP region 0x%X -> %s (%d bytes)" % (base, path, read.value))
                dumped.add(base)
        if hit["pattern"].startswith("\xaf\x1b") and base not in dumped:
            start = max(base, hit["addr"] - 0x10000)
            end = min(base + size, hit["addr"] + 0x10000)
            path = os.path.join(outdir, "magic_%X.bin" % hit["addr"])
            buf = ctypes.create_string_buffer(end - start)
            read = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(start), buf, end - start, ctypes.byref(read)):
                with open(path, "wb") as f:
                    f.write(buf.raw[: read.value])
                log("DUMP magic window 0x%X -> %s (%d bytes)" % (hit["addr"], path, read.value))

    log("done hits=%d" % len(hits))
    report.close()
    k32.CloseHandle(h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
