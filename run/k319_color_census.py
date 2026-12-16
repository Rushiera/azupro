# -*- coding: utf-8 -*-
"""k319 —— 全场景「颜色普查」：按材质聚合，读出所有颜色槽（只读）。

为什么：k315 只查了 innerworld/soul 一组（23 个共用 1 个材质）。若场景里存在
「颜色不一样」的对象，需要按材质把所有颜色属性摊开，才能定位是哪一组、差在哪。

输出：`MAT~材质名~shader~色槽=值;…~n=使用数~样例=renderer@位置`
色槽探针：_MainColor / _Color / _BaseColor / _FresnelColor / _EmissionColor / _TintColor / _RimColor

用法：py-run workspace:azupro/raw/azupro/run/k319_color_census.py [--min N] [--keys a,b]
判据：同一 shader 家族出现两个以上不同 `_MainColor`/`_FresnelColor` ⇒ 场景里确有"颜色有区别"的组。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

SLOTS = ["_MainColor", "_Color", "_BaseColor", "_FresnelColor", "_EmissionColor", "_TintColor", "_RimColor"]

LUA = " ".join([
    "local R=string.char(9);",
    "local S={" + ",".join("'%s'" % s for s in SLOTS) + "};",
    "local T=typeof(CS.UnityEngine.Renderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local mats={}; local order={}; local cnt={}; local samp={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local m=r.sharedMaterial;",
    "  local mn=m and m.name or '-';",
    "  local p=r.transform.position;",
    "  if not mats[mn] then mats[mn]=m; order[#order+1]=mn; cnt[mn]=0; samp[mn]=r.name..'@'..string.format('%.1f/%.1f/%.1f',p.x,p.y,p.z) end;",
    "  cnt[mn]=cnt[mn]+1;",
    "end;",
    "local function read(m,pn)",
    "  local okh,h=pcall(function() return m:HasProperty(pn) end);",
    "  if not (okh and h) then return nil end;",
    "  local okc,c=pcall(function() return m:GetColor(pn) end);",
    "  local okf,f=pcall(function() return m:GetFloat(pn) end);",
    "  if okc and okf then",
    "    local cm=c.r+c.g+c.b+c.a; local fm=math.abs(f);",
    "    if fm>0.0001 and cm<=0.0001 then return 'F'..string.format('%.4f',f) end;",
    "    if cm>0.0001 or 1==1 then",
    "      if string.sub(pn,1,1)=='_' then return string.format('C%.4f,%.4f,%.4f,%.4f',c.r,c.g,c.b,c.a) end;",
    "    end;",
    "  end;",
    "  if okc then return string.format('C%.4f,%.4f,%.4f,%.4f',c.r,c.g,c.b,c.a) end;",
    "  return nil;",
    "end;",
    "local out={};",
    "for oi=1,#order do",
    "  local mn=order[oi]; local m=mats[mn];",
    "  local parts={};",
    "  for k=1,#S do",
    "    local v=read(m,S[k]);",
    "    if v then parts[#parts+1]=S[k]..'='..v end;",
    "  end;",
    "  local shn=(m and m.shader and m.shader.name) or '-';",
    "  out[#out+1]='MAT~'..mn..'~'..shn..'~'..table.concat(parts,';')..'~n='..tostring(cnt[mn])..'~'..samp[mn];",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K319::MATS=' .. tostring(#order) .. '##M##' .. table.concat(out,'@@'))",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    payload = IL.run(LUA, wait=2.5)
    print('RAW|%s' % (payload[:160] if payload else None))
    if not payload or 'K319::' not in payload:
        return
    body = payload.split('K319::', 1)[1]
    head, _, mm = body.partition('##M##')
    print('HEAD|%s' % head)
    n = 0
    for ln in rows(mm):
        n += 1
        print('| ' + ln)
    print('rows=%d' % n)


if __name__ == '__main__':
    main()
