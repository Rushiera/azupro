# -*- coding: utf-8 -*-
"""k323 —— 读两个剧情角色的 MaterialPropertyBlock（MPB 是「紫色」最可能的落点）（只读）。

起点：`[StoryRoot]` 下 chara_1 = `pre_1_03_108002`（璐璐卡本体）· chara_2 = `pre_1_03_108004`
（幻影）。两者共享材质名**没有** `(Instance)` ⇒ 颜色差异若存在，只能来自
① 不同材质套（_003 vs _005）② MaterialPropertyBlock。

MPB 在 Unity 没有「列全部属性」的 API，用 `GetColor/GetFloat` 探针读已知色槽：
`_Color` `_MainColor` `_FresnelColor` `_EmissionColor` `_RimColor` `_TintColor`。
未设置的槽返回 (0,0,0,0)/(0) —— 非零即说明运行时写过。

用法：py-run workspace:azupro/raw/azupro/run/k323_mpb_probe.py [父节点名子串=108004]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

LUA = " ".join([
    "local R=string.char(9);",
    "local SLOTS={'_Color','_MainColor','_FresnelColor','_EmissionColor','_RimColor','_TintColor'};",
    "local T=typeof(CS.UnityEngine.SkinnedMeshRenderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local rows={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local tr=r.transform; local par=tr.parent;",
    "  local pn=par and par.name or '-';",
    "  if string.find(string.lower(pn),NEEDLE) then",
    "    local mb=CS.UnityEngine.MaterialPropertyBlock();",
    "    local okg,g=pcall(function() return r:GetPropertyBlock(mb) end);",
    "    local parts={};",
    "    if okg then",
    "      for k=1,#SLOTS do",
    "        local sn=SLOTS[k]; local okc,c=pcall(function() return mb:GetColor(sn) end);",
    "        if okc then parts[#parts+1]=sn..'=C'..string.format('%.4f,%.4f,%.4f,%.4f',c.r,c.g,c.b,c.a)",
    "        else",
    "          local okf,f=pcall(function() return mb:GetFloat(sn) end);",
    "          if okf then parts[#parts+1]=sn..'=F'..string.format('%.4f',f) end;",
    "        end;",
    "      end;",
    "    else parts[#parts+1]='MPB_ERR' end;",
    "    local m=r.sharedMaterial;",
    "    rows[#rows+1]=r.name .. R .. pn .. R .. (m and m.name or '-') .. R .. table.concat(parts,';');",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K323::N=' .. tostring(#rows) .. '##R##' .. table.concat(rows,'@@'))",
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
    if payload and 'K323::' in payload:
        body = payload.split('K323::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        print('renderer | parent | sharedMat | MPB 色槽')
        for ln in rows(rr):
            print('| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
