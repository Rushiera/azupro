"""k287_script_name.py — 用 Il2CppDumper script.json（全 1.09M 方法）把 RVA 映射成方法名。

用法：py-run workspace:azupro/raw/azupro/run/k287_script_name.py <rva_hex> [rva_hex ...]
判据：每个 RVA 打印「Name (Signature)」；未命中打印 no match。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RUN = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(os.path.join(RUN, "..", "raw", "external", "il2cppdumper", "script.json"))


def main(argv):
    if len(argv) < 2:
        print("usage: k287_script_name.py <rva_hex> [...]")
        return 2
    want = {int(a, 16): a for a in argv[1:]}
    data = json.load(open(SCRIPT, encoding="utf-8"))
    sm = data["ScriptMethod"]
    found = {}
    for m in sm:
        a = m.get("Address")
        if a in want and a not in found:
            found[a] = m
    for a, raw in want.items():
        m = found.get(a)
        if not m:
            print("%s -> no match" % raw)
        else:
            print("%s -> %s | %s" % (raw, m.get("Name"), str(m.get("Signature"))[:160]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
