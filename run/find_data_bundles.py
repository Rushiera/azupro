# -*- coding: utf-8 -*-
"""从 bundle_names.jsonl 里筛「纯数据包」（无美术对象类型 + 体量大）。

为什么：表数据若是 bundle 内的 TextAsset / raw node，它所在的包应当
  ① 没有任何美术对象（Texture2D / Sprite / Mesh / Material / Shader / AnimationClip / AudioClip）
  ② 体量可观（全表 + 语言文本）
用法：py-run find_data_bundles.py [minMB]
判据：命中包的 `ab` 名 + types 能说清它是什么；随后单独解包确认。
"""
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

J = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"
MIN = int(sys.argv[1] if len(sys.argv) > 1 else 1) * 1024 * 1024
ART = {"Texture2D", "Sprite", "Mesh", "Material", "Shader", "AnimationClip", "AudioClip",
       "MeshFilter", "MeshRenderer", "SkinnedMeshRenderer", "ParticleSystem", "ComputeShader",
       "Animator", "AnimatorController", "PlayableDirector", "LODGroup", "Cubemap", "RenderTexture"}

recs = []
with open(J, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            recs.append(json.loads(line))

cand = []
for r in recs:
    if r.get("size", 0) < MIN:
        continue
    t = r.get("types") or {}
    if not t:
        continue
    if any(k in ART for k in t):
        continue
    cand.append(r)

cand.sort(key=lambda r: -r["size"])
print("总包 %d · 纯数据候选（>=%d MB 且无美术类型）%d 个" % (len(recs), MIN // 1048576, len(cand)), flush=True)
for r in cand[:40]:
    print("  %10d  %-58s %s" % (r["size"], (r.get("ab") or "")[:58], r.get("types")), flush=True)

# 另一视角：含 TextAsset 且体积 > 1 MB
print("\n== 含 TextAsset 且 >= 1 MB ==", flush=True)
ta = [r for r in recs if (r.get("types") or {}).get("TextAsset") and r.get("size", 0) >= 1048576]
ta.sort(key=lambda r: -r["size"])
for r in ta[:20]:
    print("  %10d ta=%-3d %s" % (r["size"], r["types"]["TextAsset"], (r.get("ab") or "")[:80]), flush=True)

# 再一视角：有 MonoBehaviour 但无美术 + >=2 MB
print("\n== 有 MonoBehaviour、无美术、>=2 MB ==", flush=True)
mb = [r for r in cand if (r.get("types") or {}).get("MonoBehaviour") and r["size"] >= 2 * 1048576]
for r in mb[:20]:
    print("  %10d mb=%-5d %s" % (r["size"], r["types"]["MonoBehaviour"], (r.get("ab") or "")[:80]), flush=True)
