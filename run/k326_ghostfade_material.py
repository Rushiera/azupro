# -*- coding: utf-8 -*-
"""k326 —— 读 `pre_common_ghostfade` 节点上的 EffectMaterialHelper.material（幻影材质的权威来源）（只读）。

来源（dump.cs）：`SetEntityGhostfade : WorldFlowNode`「设置Entity灵体效果」→ 字段
`m_EffectMaterialHelper`；`EffectMaterialHelper : SubEffectBase` 有 `public Material material`。
默认特效路径 `Effect/Common/pre_common_ghostfade_01.prefab`。

XLua 纪律：实例方法用冒号；类型不存在要用 pcall 包住（否则整条 Lua 崩）。
用法：py-run workspace:azupro/raw/azupro/run/k326_ghostfade_material.py [父节点子串=108004]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

SLOTS = ["_Color", "_MainColor", "_FresnelColor", "_EmissionColor", "_TintColor", "_RimColor", "_Alpha"]

LUA = " ".join([
    "local R=string.char(9);",
    "local S={" + ",".join("'%s'" % s for s in SLOTS) + "};",
    "local okT,TT=pcall(function() return typeof(CS.EffectMaterialHelper) end);",
    "local rows={};",
    "if not okT then",
    "  CS.UnityEngine.Debug.Log('AZU_I18N::K326::TYPE_MISSING') ;",
    "else",
    "  local T=typeof(CS.UnityEngine.SkinnedMeshRenderer);",
    "  local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "  local done={};",
    "  for i=0,a.Length-1 do",
    "    local tr=a[i].transform; local par=tr.parent;",
    "    if par and string.find(string.lower(par.name),NEEDLE) then",
    "      local gp=par.parent;",
    "      if gp and not done[gp.name] then",
    "        done[gp.name]=1;",
    "        for j=0,gp.childCount-1 do",
    "          local c=gp:GetChild(j); local lc=string.lower(c.name);",
    "          if string.find(lc,'ghost') then",
    "            local okh,h=pcall(function() return c.gameObject:GetComponent(TT) end);",
    "            if okh and h then",
    "              local mate='-'; local matn='-'; local matsh='-'; local parts={};",
    "              local okm,m=pcall(function() return h.material end);",
    "              if okm and m then",
    "                matn=m.name; matsh=(m.shader and m.shader.name) or '-';",
    "                for k=1,#S do",
    "                  local sn=S[k];",
    "                  local okp,hp=pcall(function() return m:HasProperty(sn) end);",
    "                  if okp and hp then",
    "                    local okv,v=pcall(function() return m:GetColor(sn) end);",
    "                    if okv then parts[#parts+1]=sn..'=C'..string.format('%.4f,%.4f,%.4f,%.4f',v.r,v.g,v.b,v.a) end;",
    "                  end;",
    "                end;",
    "              end;",
    "              local okv2,vis=pcall(function() return h.visibility end);",
    "              local okv3,ush=pcall(function() return h.useSharedMaterial end);",
    "              rows[#rows+1]='HELPER' .. R .. gp.name..'/'..c.name .. R .. matn .. R .. matsh .. R .. table.concat(parts,';') .. R .. 'vis='..tostring(okv2 and vis or '-') .. R .. 'shared='..tostring(okv3 and ush or '-');",
    "            else",
    "              rows[#rows+1]='NOH' .. R .. gp.name..'/'..c.name;",
    "            end;",
    "          end;",
    "        end;",
    "      end;",
    "    end;",
    "  end;",
    "  CS.UnityEngine.Debug.Log('AZU_I18N::K326::N=' .. tostring(#rows) .. '##R##' .. table.concat(rows,'@@'));",
    "end",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    needle = '108004'
    rest = [a for a in sys.argv[1:] if not a.startswith('--')]
    if rest and rest[0]:
        needle = rest[0]
    lua = LUA.replace('NEEDLE', "'" + needle + "'")
    payload = IL.run(lua, wait=2.0)
    print('NEEDLE=%s' % needle)
    print('RAW|%s' % (payload[:200] if payload else None))
    if payload and 'K326::' in payload:
        body = payload.split('K326::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        for ln in rows(rr):
            print('| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
