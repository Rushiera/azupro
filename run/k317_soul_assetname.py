# -*- coding: utf-8 -*-
"""k317 —— 命中 renderer 的网格资源名（MeshFilter / SkinnedMeshRenderer 两条路）（只读）。

用法：py-run workspace:azupro/raw/azupro/run/k317_soul_assetname.py [关键词]
输出：renderer | meshName | verts | subMeshes | pos
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

LUA = " ".join([
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.Renderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local rows={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local m=r.sharedMaterial;",
    "  local mn=m and m.name or '-'; local sn=(m and m.shader and m.shader.name) or '-';",
    "  local lm=string.lower(mn); local ls=string.lower(sn);",
    "  if COND then",
    "    local me=nil;",
    "    local ok1,cm=pcall(function() return r.gameObject.GetComponent(typeof(CS.UnityEngine.MeshFilter)) end);",
    "    if ok1 and cm then me=cm.sharedMesh end;",
    "    if not me then",
    "      local ok2,cs=pcall(function() return r.gameObject.GetComponent(typeof(CS.UnityEngine.SkinnedMeshRenderer)) end);",
    "      if ok2 and cs then local okm,mm2=pcall(function() return cs.sharedMesh end); if okm then me=mm2 end end;",
    "    end;",
    "    local men='-'; local vc='-'; local sc='-';",
    "    if me then",
    "      men=me.name;",
    "      local okv,v=pcall(function() return me.vertexCount end); if okv then vc=tostring(v) end;",
    "      local oks,s=pcall(function() return me.subMeshCount end); if oks then sc=tostring(s) end;",
    "    end;",
    "    local p=r.transform.position;",
    "    rows[#rows+1]=r.name .. R .. men .. R .. vc .. R .. sc .. R .. string.format('%.2f/%.2f/%.2f',p.x,p.y,p.z);",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K317::N=' .. tostring(#rows) .. '##R##' .. table.concat(rows,'@@'))",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    keys = ['innerworld', 'soul', 'ghost']
    rest = [a for a in sys.argv[1:] if not a.startswith('--')]
    if rest and rest[0]:
        keys = [k.strip().lower() for k in rest[0].split(',') if k.strip()]
    cond = " or ".join(["string.find(lm,'%s')" % k for k in keys] +
                       ["string.find(ls,'%s')" % k for k in keys])
    payload = IL.run(LUA.replace('COND', cond), wait=1.6)
    print('RAW|%s' % (payload[:160] if payload else None))
    if payload and 'K317::' in payload:
        body = payload.split('K317::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        print('renderer | mesh | verts | subMeshes | pos')
        for ln in rows(rr):
            print('R| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
