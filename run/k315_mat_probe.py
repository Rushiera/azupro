# -*- coding: utf-8 -*-
"""k315 —— 探针式读材质属性（Shader.GetPropertyCount 在本 RP 下回 0，改 HasProperty 逐个探）（只读）。

用法：py-run workspace:azupro/raw/azupro/run/k315_mat_probe.py [材质名关键词] [--shader SpiritFX]
默认：筛 innerworld/soul/ghost 的材质，探针列表见 CAND。
判据：每个材质输出 `属性=值`；`C` = Color(RGBA) · `F` = float · `V` = Vector4 · `T` = texture 名 · `-` = 不存在/读不出。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

CAND = [
    "_Color", "_SecondColor", "_FresnelColor", "_FresnelSecondColor",
    "_MainColor", "_BaseColor", "_TintColor", "_EmissionColor", "_RimColor", "_OutlineColor",
    "_FadeControl", "_FadeClip", "_Alpha", "_Opacity", "_Intensity", "_Emission",
    "_FresnelPower", "_FresnelScale", "_FresnelMode",
    "_GradientThreshold", "_GradientPower", "_FresnelGradientThreshold", "_FresnelGradientPower", "_GradientDir",
    "_MaskScale", "_StencilRef", "_StencilComp",
    "_GPUSkinAnim", "_GPUSkinIgnoreScale", "_GPUSkinAnimSmooth", "_GPUSkinAnimMode",
    "_Speed", "_FlowSpeed", "_TimeScale", "_UseCustomColor",
    "_MainTex", "_MaskMap", "_NoiseTex", "_FlowMap", "_GPUSkinAnimTexture",
]

LUA = " ".join([
    "local R=string.char(9);",
    "local NAMES={" + ",".join("'%s'" % n for n in CAND) + "};",
    "local T=typeof(CS.UnityEngine.Renderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local mats={}; local order={};",
    "for i=0,a.Length-1 do",
    "  local m=a[i].sharedMaterial;",
    "  local mn=m and m.name or '-'; local sn=(m and m.shader and m.shader.name) or '-';",
    "  local lm=string.lower(mn); local ls=string.lower(sn);",
    "  if COND then if not mats[mn] then mats[mn]=m; order[#order+1]=mn end end;",
    "end;",
    "local function read(m,pn)",
    "  local ok,v=pcall(function() return m:GetColor(pn) end);",
    "  if ok then return string.format('C%.4f,%.4f,%.4f,%.4f',v.r,v.g,v.b,v.a) end;",
    "  local ok2,v2=pcall(function() return m:GetFloat(pn) end);",
    "  if ok2 then return 'F'..string.format('%.4f',v2) end;",
    "  local ok3,v3=pcall(function() return m:GetVector(pn) end);",
    "  if ok3 then return string.format('V%.3f,%.3f,%.3f,%.3f',v3.x,v3.y,v3.z,v3.w) end;",
    "  local ok4,v4=pcall(function() return m:GetTexture(pn) end);",
    "  if ok4 then return 'T'..(v4 and v4.name or '-') end;",
    "  return '-';",
    "end;",
    "local out={};",
    "for oi=1,#order do",
    "  local mn=order[oi]; local m=mats[mn]; local sh=m.shader;",
    "  local props={};",
    "  for k=1,#NAMES do",
    "    local pn=NAMES[k]; local has=false;",
    "    local okh,h=pcall(function() return m:HasProperty(pn) end);",
    "    if okh then has=h end;",
    "    local v='-';",
    "    if has then v=read(m,pn) else v='NA' end;",
    "    props[#props+1]=pn..'='..v;",
    "  end;",
    "  out[#out+1]='MAT:'..mn..'~'..(sh and sh.name or '-')..'~'..table.concat(props,';');",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K315::MATS=' .. tostring(#order) .. '##M##' .. table.concat(out,'@@'))",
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
    payload = IL.run(LUA.replace('COND', cond), wait=2.0)
    print('KEYS=%s' % keys)
    print('RAW|%s' % (payload[:160] if payload else None))
    if payload and 'K315::' in payload:
        body = payload.split('K315::', 1)[1]
        head, _, mm = body.partition('##M##')
        print('HEAD|%s' % head)
        for ln in rows(mm):
            print('M| ' + ln)


if __name__ == '__main__':
    main()
