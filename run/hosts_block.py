"""hosts 屏蔽块管理（azupro ACE 遥测实验）。

用法：
  py-run hosts_block.py list              # 只读：列当前有效条目数 + 末几条
  py-run hosts_block.py status            # 只读：看屏蔽块在不在
  py-run hosts_block.py apply             # 需管理员：写屏蔽块（幂等，先备份）
  py-run hosts_block.py revert            # 需管理员：移除屏蔽块
  py-run hosts_block.py add <domain>      # 需管理员：往块内追加域名（幂等）

设计要点：
- 标记块 BEGIN/END，revert = 整块摘除（逐字节还原其余内容）
- apply 前把原文件备份到 workspace:azupro/raw/azupro/run/hosts.bak.<ts>
- 写 CRLF（hosts 惯例）
"""

import os
import re
import sys
import time

HOSTS = r"C:\Windows\System32\drivers\etc\hosts"
BEGIN = "# >>> azupro-ace-telemetry-block >>>"
END = "# <<< azupro-ace-telemetry-block <<<"
BAK_DIR = r"D:\Mau\WorkSpace\azupro\raw\azupro\run"

DOMAINS = [
    "pc.crashsight.wetest.net",
    "tpstelemetry.tencent.com",
    "udata-api-jp.open.yo-star.com",
    "asia.cschannel.anticheatexpert.com",
    "dumpintl.anticheatexpert.com",
    "down.anticheatexpert.com",
]


def read_text() -> str:
    with open(HOSTS, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def write_text(t: str) -> None:
    with open(HOSTS, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(t)


def strip_block(t: str) -> str:
    return re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\r?\n?", "", t, flags=re.S)


def block_of(t: str):
    m = re.search(re.escape(BEGIN) + r".*?" + re.escape(END), t, flags=re.S)
    return m.group(0) if m else None


def block_domains(t: str):
    b = block_of(t)
    if not b:
        return []
    out = []
    for line in b.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[0] in ("0.0.0.0", "127.0.0.1"):
            out.append(parts[1])
    return out


def backup() -> str:
    os.makedirs(BAK_DIR, exist_ok=True)
    dst = os.path.join(BAK_DIR, "hosts.bak." + time.strftime("%Y%m%d-%H%M%S"))
    with open(HOSTS, "rb") as f:
        data = f.read()
    with open(dst, "wb") as f:
        f.write(data)
    return dst


def cmd_list():
    t = read_text()
    lines = t.splitlines()
    active = [x for x in lines if x.strip() and not x.strip().startswith("#")]
    print(f"total_lines={len(lines)} active_entries={len(active)}")
    for x in active[-10:]:
        print("  " + x)


def cmd_status():
    t = read_text()
    b = block_of(t)
    print(f"block_present={b is not None}")
    doms = block_domains(t)
    print(f"blocked_domains={doms}")
    if b:
        print(b)


def cmd_apply():
    t = read_text()
    bak = backup()
    print(f"backup={bak}")
    t2 = strip_block(t)
    if not t2.endswith("\n"):
        t2 += "\n"
    block = BEGIN + "\n" + "".join(f"0.0.0.0 {d}\n" for d in DOMAINS) + END + "\n"
    write_text(t2 + block)
    print("applied")
    print(block)


def cmd_revert():
    t = read_text()
    bak = backup()
    print(f"backup={bak}")
    write_text(strip_block(t))
    print("reverted")


def cmd_add(domain: str):
    t = read_text()
    if not block_of(t):
        print("no_block")
        return
    doms = block_domains(t)
    if domain in doms:
        print("already")
        return
    bak = backup()
    print(f"backup={bak}")
    t2 = strip_block(t)
    if not t2.endswith("\n"):
        t2 += "\n"
    block = BEGIN + "\n" + "".join(f"0.0.0.0 {d}\n" for d in doms + [domain]) + END + "\n"
    write_text(t2 + block)
    print(f"added {domain}")
    print(block)


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "list":
        cmd_list()
    elif cmd == "status":
        cmd_status()
    elif cmd == "apply":
        cmd_apply()
    elif cmd == "revert":
        cmd_revert()
    elif cmd == "add" and len(sys.argv) > 2:
        cmd_add(sys.argv[2])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
