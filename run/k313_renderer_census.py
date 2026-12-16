# -*- coding: utf-8 -*-
"""k313 —— 运行时扫当前场景全部 Renderer（基类）的 shader/材质分布 + ghost 明细（只读）。

用途：k312 只扫 SkinnedMeshRenderer（13 个，全为她自己），说明目标模型不是 SMR。
本脚本用基类 `UnityEngine.Renderer`（含 MeshRenderer / ParticleSystemRenderer / Trail 等），
输出：总数、shader 名分布（前 40）、材质名分布（前 60）、名称含 ghost 的明细。

用法：py-run workspace:azupro/raw/azupro/run/k313_renderer_census.py [--top N]
判据：TOTAL = Renderer 实例数；SHD 分布里出现 `Lens Render Pipeline/Effect/Ghost*` 即场景里有幻影材质。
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
    "local sh={}; local mt={}; local gs={}; local gh=0;",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local m=r.sharedMaterial;",
    "  local mn=m and m.name or '-';",
    "  local sn=(m and m.shader and m.shader.name) or '-';",
    "  sh[sn]=(sh[sn] or 0)+1; mt[mn]=(mt[mn] or 0)+1;",
    "  local ls=string.lower(sn); local lm=string.lower(mn);",
    "  if string.find(ls,'ghost') or string.find(lm,'ghost') then",
    "    gh=gh+1; local p=r.transform.position;",
    "    gs[#gs+1]=r.name .. R .. mn .. R .. sn .. R .. string.format('%.1f/%.1f/%.1f',p.x,p.y,p.z) .. R .. r.transform.root.name;",
    "  end;",
    "end;",
    "local function top(t,n)",
    "  local ks={}; for k in pairs(t) do ks[#ks+1]=k; end;",
    "  table.sort(ks,function(x,y) return t[x]>t[y]; end);",
    "  local o={}; for i=1,math.min(n,#ks) do o[#o+1]=t[ks[i]] .. '*' .. tostring(ks[i]); end;",
    "  return table.concat(o,'@@'), #ks;",
    "end;",
    "local s1,n1=top(sh,40); local s2,n2=top(mt,60);",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K313::TOTAL=' .. tostring(a.Length) .. ' GHOST=' .. tostring(gh)",
    "  .. ' NSHD=' .. tostring(n1) .. ' NMAT=' .. tostring(n2)",
    "  .. '##SHD##' .. s1 .. '##MAT##' .. s2 .. '##G##' .. table.concat(gs,'@@'))",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    payload = IL.run(LUA, wait=2.0)
    print('RAW|%s' % (payload[:160] if payload else None))
    if not payload or 'K313::' not in payload:
        return
    body = payload.split('K313::', 1)[1]
    head, _, rest = body.partition('##SHD##')
    print('HEAD|%s' % head)
    shd, _, rest2 = rest.partition('##MAT##')
    mat, _, g = rest2.partition('##G##')
    print('--- shader 分布（count*name） ---')
    for ln in rows(shd):
        print('SHD| ' + ln)
    print('--- 材质分布 ---')
    for ln in rows(mat):
        print('MAT| ' + ln)
    print('--- ghost 明细 ---')
    for ln in rows(g):
        print('G| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
