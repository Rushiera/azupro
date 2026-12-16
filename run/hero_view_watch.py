"""幻影替身跟随守护：每 0.8 s 把 K265_ghost 对齐到主控，丢了就重建。

用法（常驻，proc-stop 停）：
  proc-start workspace:tools/bench/python/python.exe ["D:/Mau/WorkSpace/azupro/raw/azupro/run/hero_view_watch.py"]

判据：MJLog 出现 `AZU_KH::sync` / `AZU_KH::rebuild`；她移动时替身跟手。
回滚：proc-stop + py-run workspace:tools/CatTemp/k269_ghost_restore.py
"""
import sys
import time

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\run')
from i18n_live import invoke_do  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

MESH = 'mesh_108002_ghosteffect'
MAT = 'K276_ghost_plain'
SHADER = 'Lens Render Pipeline/Effect/Ghost'

SYNC = (
    "local cam = CS.UnityEngine.Camera.main ; "
    "if not cam then CS.UnityEngine.Debug.Log('AZU_KH::no_cam') return end ; "
    "local smrs = CS.UnityEngine.Object.FindObjectsOfType(typeof(CS.UnityEngine.SkinnedMeshRenderer)) ; "
    "local best = nil ; local bestd = 1e9 ; "
    "for i = 0, smrs.Length - 1 do local r = smrs[i] ; local n = string.lower(r.gameObject.name) ; "
    "local mn = (r.sharedMaterial and r.sharedMaterial.name) or '' ; "
    "if string.find(n, 'clothtrans') and string.find(mn, 'mat_03_') then "
    "local d = CS.UnityEngine.Vector3.Distance(r.transform.position, cam.transform.position) ; "
    "if d < bestd then bestd = d ; best = r end end end ; "
    "if not best then CS.UnityEngine.Debug.Log('AZU_KH::no_anchor') return end ; "
    "local go = CS.UnityEngine.GameObject.Find('K265_ghost') ; "
    "if not go then "
    "local meshes = CS.UnityEngine.Resources.FindObjectsOfTypeAll(typeof(CS.UnityEngine.Mesh)) ; "
    "local mesh = nil ; "
    "for i = 0, meshes.Length - 1 do if meshes[i].name == '" + MESH + "' then mesh = meshes[i] ; break end end ; "
    "if not mesh then CS.UnityEngine.Debug.Log('AZU_KH::no_mesh') return end ; "
    "local shs = CS.UnityEngine.Resources.FindObjectsOfTypeAll(typeof(CS.UnityEngine.Shader)) ; "
    "local sh = nil ; "
    "for i = 0, shs.Length - 1 do if shs[i].name == '" + SHADER + "' then sh = shs[i] ; break end end ; "
    "if not sh then CS.UnityEngine.Debug.Log('AZU_KH::no_shader') return end ; "
    "go = CS.UnityEngine.GameObject('K265_ghost') ; "
    "local world = CS.UnityEngine.GameObject.Find('AzurWorld') ; "
    "if world then go.transform:SetParent(world.transform, true) end ; "
    "local mf = go:AddComponent(typeof(CS.UnityEngine.MeshFilter)) ; mf.sharedMesh = mesh ; "
    "local mr = go:AddComponent(typeof(CS.UnityEngine.MeshRenderer)) ; "
    "local nm = CS.UnityEngine.Material(sh) ; nm.name = '" + MAT + "' ; "
    "local okc = pcall(function() nm:SetColor('_Color', CS.UnityEngine.Color(0.62, 0.30, 1.0, 1.0)) end) ; "
    "local okc2 = pcall(function() nm:SetColor('_FresnelColor', CS.UnityEngine.Color(0.85, 0.60, 1.0, 1.0)) end) ; "
    "local okf = pcall(function() nm:SetFloat('_FadeClip', 0.0) end) ; "
    "local texs = CS.UnityEngine.Resources.FindObjectsOfTypeAll(typeof(CS.UnityEngine.Texture2D)) ; "
    "local gt = nil ; "
    "for i = 0, texs.Length - 1 do if texs[i].name == 'tex_108002_ghosteffect__ig' then gt = texs[i] ; break end end ; "
    "if gt then pcall(function() nm:SetTexture('_MaskMap', gt) end) end ; "
    "mr.sharedMaterial = nm ; mr.shadowCastingMode = 0 ; "
    "go.layer = best.gameObject.layer ; "
    "CS.UnityEngine.Debug.Log('AZU_KH::rebuild ok') end ; "
    "go.transform.position = best.transform.position + best.transform.forward * 1.2 + best.transform.right * 0.5 ; "
    "go.transform.rotation = best.transform.rotation ; "
    "go.transform.localScale = CS.UnityEngine.Vector3(1, 1, 1) ; "
    "go.layer = best.gameObject.layer"
)


def main():
    period = 0.8
    n = 0
    while True:
        t0 = time.time()
        try:
            out = invoke_do(SYNC)
            n += 1
            if n % 20 == 0:
                print('tick=%d out=%s' % (n, str(out)[:120]), flush=True)
        except Exception as e:
            print('ERR|%s: %s' % (type(e).__name__, e), flush=True)
        dt = time.time() - t0
        time.sleep(max(0.05, period - dt))


if __name__ == '__main__':
    main()
