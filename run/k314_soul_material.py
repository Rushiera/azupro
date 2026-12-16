# -*- coding: utf-8 -*-
"""k314 —— 锁定「幻影 / 灵魂」材质：按材质名筛 renderer（+ 可选读材质全属性）（只读）。

起点：k313 全场景 156 个 Renderer 里 ghost 命中 0，但有 **23 个用 `mat_innerworld_character_soul_01`**
（innerworld = 内心世界，character_soul = 角色灵魂）—— 幻影很可能就是它，只是名字不含 ghost。

用法：
  py-run workspace:azupro/raw/azupro/run/k314_soul_material.py                 # 只列 renderer 明细
  py-run workspace:azupro/raw/azupro/run/k314_soul_material.py --props         # 另读材质全属性（走 Shader.GetProperty*）
  py-run workspace:azupro/raw/azupro/run/k314_soul_material.py --props "innerworld,soul"

判据：`N=<renderer 数> MATS=<distinct 材质数>`；属性段每个材质给出 `命名=值`（C/F/V/T 前缀）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

LUA_ROWS = " ".join([
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.Renderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local rows={}; local mats={}; local order={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local m=r.sharedMaterial;",
    "  local mn=m and m.name or '-'; local sn=(m and m.shader and m.shader.name) or '-';",
    "  local lm=string.lower(mn); local ls=string.lower(sn);",
    "  if COND then",
    "    local p=r.transform.position;",
    "    rows[#rows+1]=r.name .. R .. mn .. R .. sn .. R .. string.format('%.2f/%.2f/%.2f',p.x,p.y,p.z) .. R .. r.transform.root.name;",
    "    if not mats[mn] then mats[mn]=1; order[#order+1]=mn end;",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K314::N=' .. tostring(#rows) .. ' MATS=' .. tostring(#order)",
    "  .. '##R##' .. table.concat(rows,'@@') .. '##L##' .. table.concat(order,'@@'))",
])

LUA_PROPS = " ".join([
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.Renderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local mats={}; local order={};",
    "for i=0,a.Length-1 do",
    "  local m=a[i].sharedMaterial;",
    "  local mn=m and m.name or '-'; local sn=(m and m.shader and m.shader.name) or '-';",
    "  local lm=string.lower(mn); local ls=string.lower(sn);",
    "  if COND then if not mats[mn] then mats[mn]=m; order[#order+1]=mn end end;",
    "end;",
    "local out={};",
    "for oi=1,#order do",
    "  local mn=order[oi]; local m=mats[mn]; local sh=m.shader;",
    "  local pc=0; local props={};",
    "  local okc,res=pcall(function() return sh.GetPropertyCount() end);",
    "  if okc then pc=res end;",
    "  for j=0,pc-1 do",
    "    local pn=sh.GetPropertyName(j); local t=tostring(sh.GetPropertyType(j));",
    "    local val='?';",
    "    if t=='Color' then local v=m:GetColor(pn); val=string.format('C%.4f,%.4f,%.4f,%.4f',v.r,v.g,v.b,v.a)",
    "    elseif t=='Float' or t=='Range' or t=='Int' then val='F'..string.format('%.4f',m:GetFloat(pn))",
    "    elseif t=='Vector' then local v=m:GetVector(pn); val=string.format('V%.3f,%.3f,%.3f,%.3f',v.x,v.y,v.z,v.w)",
    "    elseif t=='Texture' then local v=m:GetTexture(pn); val='T'..(v and v.name or '-')",
    "    else val='?'..t end;",
    "    props[#props+1]=pn..'='..val;",
    "  end;",
    "  out[#out+1]='MAT:'..mn..'~'..(sh and sh.name or '-')..'~PC='..tostring(pc)..'~'..table.concat(props,';');",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K314P::MATS=' .. tostring(#order) .. '##M##' .. table.concat(out,'@@'))",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def cond_for(keys):
    return " or ".join(["string.find(lm,'%s')" % k for k in keys] +
                       ["string.find(ls,'%s')" % k for k in keys])


def main():
    props = '--props' in sys.argv
    keys = ['innerworld', 'soul', 'ghost', '108004']
    rest = [a for a in sys.argv[1:] if not a.startswith('--')]
    if rest and rest[0]:
        keys = [k.strip().lower() for k in rest[0].split(',') if k.strip()]
    cond = cond_for(keys)
    print('KEYS=%s props=%s' % (keys, props))
    payload = IL.run(LUA_ROWS.replace('COND', cond), wait=1.6)
    print('RAW|%s' % (payload[:160] if payload else None))
    if payload and 'K314::' in payload:
        body = payload.split('K314::', 1)[1]
        head, _, rest2 = body.partition('##R##')
        print('HEAD|%s' % head)
        rr, _, ll = rest2.partition('##L##')
        print('--- renderer 明细（name | mat | shader | pos | root）---')
        for ln in rows(rr):
            print('R| ' + ln.replace('\t', ' | '))
        print('--- distinct 材质 ---')
        for ln in rows(ll):
            print('L| ' + ln)
    if props:
        p2 = IL.run(LUA_PROPS.replace('COND', cond), wait=2.0)
        print('RAW_PROPS|%s' % (p2[:160] if p2 else None))
        if p2 and 'K314P::' in p2:
            body = p2.split('K314P::', 1)[1]
            head, _, mm = body.partition('##M##')
            print('PROPS_HEAD|%s' % head)
            for ln in rows(mm):
                print('M| ' + ln)


if __name__ == '__main__':
    main()
