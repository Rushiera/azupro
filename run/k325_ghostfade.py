# -*- coding: utf-8 -*-
"""k325 —— 剧情角色的「ghostfade 特效」节点全读：组件类型 + 渲染材质 + 颜色槽（只读）。

起点（k324）：`chara_2` 的子对象里有 **`pre_common_ghostfade`** —— 这就是「通用幻影消隐」prefab，
与 `dump.cs` 的 `SetEntityGhostfade : WorldFlowNode` 对上。本脚本把它摊开：
active / 组件类型名 / Renderer 的材质与 shader / 颜色槽（HasProperty 探针）。

⚠ XLua 纪律：实例方法必须用**冒号**（`c:GetComponent(...)`），点号会抛 exc（本轮踩过 3 次）。

用法：py-run workspace:azupro/raw/azupro/run/k325_ghostfade.py [角色父节点子串=108004]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

SLOTS = ["_Color", "_MainColor", "_FresnelColor", "_EmissionColor", "_TintColor", "_RimColor", "_Alpha"]

LUA = " ".join([
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.SkinnedMeshRenderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local rows={}; local done={};",
    "for i=0,a.Length-1 do",
    "  local tr=a[i].transform; local par=tr.parent;",
    "  if par and string.find(string.lower(par.name),NEEDLE) then",
    "    local gp=par.parent;",
    "    if gp and not done[gp.name] then",
    "      done[gp.name]=1;",
    "      rows[#rows+1]='CHARAROOT' .. R .. gp.name .. R .. tostring(gp.childCount);",
    "      for j=0,gp.childCount-1 do",
    "        local c=gp:GetChild(j); local cp=c.position;",
    "        local act=tostring(c.gameObject.activeSelf);",
    "        local comps={};",
    "        local okc,arr=pcall(function() return c.gameObject:GetComponents(typeof(CS.UnityEngine.Component)) end);",
    "        if okc and arr then",
    "          for k=0,math.min(arr.Length-1,9) do",
    "            local okn,tn=pcall(function() return arr[k].GetType().Name end);",
    "            if okn then comps[#comps+1]=tn end;",
    "          end;",
    "        end;",
    "        local rend='-'; local mn='-'; local sn='-';",
    "        local okr,rd=pcall(function() return c.gameObject:GetComponent(typeof(CS.UnityEngine.Renderer)) end);",
    "        if okr and rd then",
    "          rend='R';",
    "          local m=rd.sharedMaterial;",
    "          if m then mn=m.name; sn=(m.shader and m.shader.name) or '-'; end;",
    "        end;",
    "        rows[#rows+1]='NODE' .. R .. gp.name .. '/' .. c.name .. R .. string.format('%.2f/%.2f/%.2f',cp.x,cp.y,cp.z) .. R .. act .. R .. tostring(c.childCount) .. R .. table.concat(comps,',') .. R .. mn .. R .. sn;",
    "      end;",
    "    end;",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K325::N=' .. tostring(#rows) .. '##R##' .. table.concat(rows,'@@'))",
])

LUA_SLOTS = " ".join([
    "local R=string.char(9);",
    "local S={" + ",".join("'%s'" % s for s in SLOTS) + "};",
    "local T=typeof(CS.UnityEngine.Renderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local rows={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local par=r.transform.parent; local pp=par and par.name or '-';",
    "  local gp=par and par.parent; local gpn=gp and gp.name or '-';",
    "  local lm=string.lower(r.name);",
    "  if string.find(lm,'ghost') then",
    "    local m=r.sharedMaterial; local parts={};",
    "    if m then",
    "      for k=1,#S do",
    "        local sn=S[k]; local okh,h=pcall(function() return m:HasProperty(sn) end);",
    "        if okh and h then local okv,v=pcall(function() return m:GetColor(sn) end);",
    "          if okv then parts[#parts+1]=sn..'=C'..string.format('%.4f,%.4f,%.4f,%.4f',v.r,v.g,v.b,v.a) end end;",
    "      end;",
    "    end;",
    "    rows[#rows+1]=r.name .. R .. pp .. R .. gpn .. R .. (m and m.name or '-') .. R .. ((m and m.shader and m.shader.name) or '-') .. R .. table.concat(parts,';');",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K325B::N=' .. tostring(#rows) .. '##R##' .. table.concat(rows,'@@'))",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    needle = '108004'
    rest = [a for a in sys.argv[1:] if not a.startswith('--')]
    if rest and rest[0]:
        needle = rest[0]
    p1 = IL.run(LUA.replace('NEEDLE', "'" + needle + "'"), wait=2.0)
    print('NEEDLE=%s' % needle)
    print('RAW|%s' % (p1[:160] if p1 else None))
    if p1 and 'K325::' in p1:
        body = p1.split('K325::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        for ln in rows(rr):
            print('| ' + ln.replace('\t', ' | '))
    p2 = IL.run(LUA_SLOTS, wait=2.0)
    print('RAW_B|%s' % (p2[:160] if p2 else None))
    if p2 and 'K325B::' in p2:
        body = p2.split('K325B::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('B_HEAD|%s' % head)
        for ln in rows(rr):
            print('B| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
