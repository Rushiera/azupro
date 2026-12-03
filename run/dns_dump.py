"""dump DNS resolver cache 里与 ACE/遥测相关的完整域名（ipconfig /displaydns 解析）。"""

import subprocess
import sys

KEYS = ("anticheat", "crashsight", "tpstelemetry", "yo-star", "cschannel", "wetest")

r = subprocess.run(
    [r"C:\Windows\System32\ipconfig.exe", "/displaydns"],
    capture_output=True,
    text=True,
    encoding="mbcs",
    errors="replace",
)

cur = None
seen = []
for line in (r.stdout or "").splitlines():
    s = line.strip()
    low = s.lower()
    if any(k in low for k in KEYS):
        # 记录名称行形如「记录名称 . . . : xxx」/「Record Name . . . : xxx」
        if ":" in s:
            name = s.split(":", 1)[1].strip()
            if name and name not in seen:
                seen.append(name)
                print(name)

print(f"total={len(seen)}")
