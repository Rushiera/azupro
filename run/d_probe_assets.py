import sys
import UnityPy

P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"
NEEDLE = "supportedLanguage"

env = UnityPy.load(P)
hits = []
for obj in env.objects:
    tn = obj.type.name
    if tn not in ("TextAsset", "MonoBehaviour"):
        continue
    try:
        d = obj.read()
    except Exception as e:
        continue
    name = getattr(d, "m_Name", "") or ""
    if tn == "TextAsset":
        raw = getattr(d, "m_Script", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "surrogateescape")
        if isinstance(raw, bytes) and NEEDLE.encode() in raw:
            hits.append((obj.path_id, tn, name, len(raw), raw))
    else:
        # MonoBehaviour：扫脚本名与字段
        try:
            fields = d.__dict__
        except Exception:
            fields = {}
        for k, v in fields.items():
            if isinstance(v, str) and NEEDLE in v:
                hits.append((obj.path_id, tn, f"{name}.{k}", len(v), v.encode()))
            elif isinstance(v, bytes) and NEEDLE.encode() in v:
                hits.append((obj.path_id, tn, f"{name}.{k}", len(v), v))

print(f"objects scanned, hits={len(hits)}")
for pid, tn, name, n, raw in hits:
    print("=" * 60)
    print(f"path_id={pid} type={tn} name={name!r} len={n}")
    s = raw.decode("utf-8", "replace")
    i = s.find(NEEDLE)
    print("context:", repr(s[max(0, i - 120): i + 200]))
