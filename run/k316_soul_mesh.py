# -*- coding: utf-8 -*-
"""k316 —— 命中 renderer 的网格与包围盒（判「人形轮廓板」还是立体人形）（只读）。

用法：py-run workspace:azupro/raw/azupro/run/k316_soul_mesh.py [关键词]
输出：name | mesh | boundsSize(x/y/z) | vertexCount | pos | root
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
    "    local me=r.sharedMesh; local men=me and me.name or '-';",
    "    local vc='-'; if me then local ok,v=pcall(function() return me.vertexCount end); if ok then vc=tostring(v) end end;",
    "    local b=r.bounds; local p=r.transform.position;",
    "    rows[#rows+1]=r.name .. R .. men .. R .. string.format('%.2f/%.2f/%.2f',b.size.x,b.size.y,b.size.z)",
    "      .. R .. vc .. R .. string.format('%.2f/%.2f/%.2f',p.x,p.y,p.z) .. R .. r.transform.root.name;",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K316::N=' .. tostring(#rows) .. '##R##' .. table.concat(rows,'@@'))",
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
    if payload and 'K316::' in payload:
        body = payload.split('K316::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        print('name | mesh | bounds | verts | pos | root')
        for ln in rows(rr):
            print('R| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
