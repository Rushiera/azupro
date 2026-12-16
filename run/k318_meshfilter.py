# -*- coding: utf-8 -*-
"""k318 —— 直接枚举 MeshFilter 读网格资源名（避开 GetComponent）（只读）。

用法：py-run workspace:azupro/raw/azupro/run/k318_meshfilter.py [关键词]
输出：mesh | verts | subMeshes | pos | 父链名
判据：命中数 > 0 且 verts > 0 ⇒ 网格资源名可直接用于后续 spawn / 解包。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

LUA = " ".join([
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.MeshFilter);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local rows={}; local tot=0;",
    "for i=0,a.Length-1 do",
    "  tot=tot+1;",
    "  local mf=a[i]; local me=nil;",
    "  local okm,m2=pcall(function() return mf.sharedMesh end); if okm then me=m2 end;",
    "  local mn=me and me.name or '-';",
    "  local lm=string.lower(mn);",
    "  if string.find(lm,'innerworld') or string.find(lm,'soul') then",
    "    local vc='-'; local sc='-';",
    "    if me then",
    "      local okv,v=pcall(function() return me.vertexCount end); if okv then vc=tostring(v) end;",
    "      local oks,s=pcall(function() return me.subMeshCount end); if oks then sc=tostring(s) end;",
    "    end;",
    "    local p=mf.transform.position;",
    "    rows[#rows+1]=mn .. R .. vc .. R .. sc .. R .. string.format('%.2f/%.2f/%.2f',p.x,p.y,p.z) .. R .. mf.name;",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K318::MF_TOTAL=' .. tostring(tot) .. ' N=' .. tostring(#rows)",
    "  .. '##R##' .. table.concat(rows,'@@'))",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    payload = IL.run(LUA, wait=1.6)
    print('RAW|%s' % (payload[:160] if payload else None))
    if payload and 'K318::' in payload:
        body = payload.split('K318::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        print('mesh | verts | subMeshes | pos | object')
        for ln in rows(rr):
            print('M| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
