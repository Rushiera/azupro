# -*- coding: utf-8 -*-
"""从 globalgamemanagers.assets 的 MonoScript（明文）列出全部脚本类名，找本地化 / 文本表相关类。

判据：
  - 类名 / 命名空间命中 local|lang|text|table|i18|trans|string|word|dialog|msg|tip
  - 输出按 assembly 分组计数，命中清单落 json
"""
import UnityPy, json, collections

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.0f1"
P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\globalgamemanagers.assets"
KEY = ("local", "lang", "text", "table", "i18", "trans", "string", "word", "dialog", "msg", "tip", "font", "language")

env = UnityPy.load(P)
rows = []
asm_hist = collections.Counter()
for obj in env.objects:
    if obj.type.name != "MonoScript":
        continue
    try:
        d = obj.read()
        cls = (getattr(d, "m_ClassName", "") or "")
        ns = (getattr(d, "m_Namespace", "") or "")
        asm = (getattr(d, "m_AssemblyName", "") or "")
    except Exception:
        continue
    asm_hist[asm] += 1
    rows.append((asm, ns, cls))

print("MonoScript total:", len(rows))
print("assemblies:", asm_hist.most_common(20))

hits = []
for asm, ns, cls in rows:
    blob = f"{ns}.{cls}".lower()
    if any(k in blob for k in KEY):
        hits.append({"asm": asm, "ns": ns, "cls": cls})
print("hits:", len(hits))
for h in hits[:200]:
    print(f"  {h['asm']} | {h['ns']} | {h['cls']}")

out = {"total": len(rows), "asmHist": dict(asm_hist), "hits": hits}
with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\monoscripts.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("out ok")
