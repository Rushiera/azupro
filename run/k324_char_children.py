# -*- coding: utf-8 -*-
"""k324 —— 剧情角色节点结构（只列子节点名/位置/childCount；不用 GetComponent）（只读）。

用法：py-run workspace:azupro/raw/azupro/run/k324_char_children.py [父节点名子串=108004]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

LUA = " ".join([
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.SkinnedMeshRenderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local seen={}; local rows={};",
    "for i=0,a.Length-1 do",
    "  local tr=a[i].transform; local par=tr.parent;",
    "  if par then",
    "    local pn=par.name;",
    "    if string.find(string.lower(pn),NEEDLE) then",
    "      local gp=par.parent; local gn=gp and gp.name or '-';",
    "      local key=pn..'/'..gn;",
    "      if not seen[key] then",
    "        seen[key]=1;",
    "        local p=par.position;",
    "        rows[#rows+1]='PARENT' .. R .. pn .. R .. string.format('%.2f/%.2f/%.2f',p.x,p.y,p.z) .. R .. tostring(par.childCount) .. R .. 'gp=' .. gn;",
    "        local n=par.childCount; if n>24 then n=24 end;",
    "        for j=0,n-1 do",
    "          local c=par:GetChild(j); local cp=c.position;",
    "          rows[#rows+1]='CHILD' .. R .. tostring(j) .. R .. c.name .. R .. string.format('%.2f/%.2f/%.2f',cp.x,cp.y,cp.z) .. R .. tostring(c.childCount);",
    "        end;",
    "        local pn2=gp and gp.name or '';",
    "        if gp then",
    "          rows[#rows+1]='GP' .. R .. pn2 .. R .. tostring(gp.childCount);",
    "          local m2=gp.childCount; if m2>24 then m2=24 end;",
    "          for j=0,m2-1 do",
    "            local c=gp:GetChild(j); local cp=c.position;",
    "            rows[#rows+1]='GPC' .. R .. tostring(j) .. R .. c.name .. R .. string.format('%.2f/%.2f/%.2f',cp.x,cp.y,cp.z) .. R .. tostring(c.childCount);",
    "          end;",
    "        end;",
    "      end;",
    "    end;",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K324::N=' .. tostring(#rows) .. '##R##' .. table.concat(rows,'@@'))",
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
    print('RAW|%s' % (payload[:160] if payload else None))
    if payload and 'K324::' in payload:
        body = payload.split('K324::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        for ln in rows(rr):
            print('| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
