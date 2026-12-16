# -*- coding: utf-8 -*-
"""k322 —— 最小探测：每个 SMR 的父节点名/位置/根名（只读，不做递归）。

k320/k321 用 GetChild / GameObject.Find 都抛 exc，退回最小读取面：只读 transform.parent。
用法：py-run workspace:azupro/raw/azupro/run/k322_smr_parents.py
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
    "local rows={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local tr=r.transform; local par=tr.parent;",
    "  local pn='-'; local pp='-'; local gpn='-';",
    "  if par then",
    "    pn=par.name;",
    "    local okq,q=pcall(function() return par.position end);",
    "    if okq then pp=string.format('%.2f/%.2f/%.2f',q.x,q.y,q.z) end;",
    "    local gp=par.parent;",
    "    if gp then gpn=gp.name end;",
    "  end;",
    "  local p=tr.position;",
    "  rows[#rows+1]=r.name .. R .. string.format('%.2f/%.2f/%.2f',p.x,p.y,p.z) .. R .. pn .. R .. pp .. R .. gpn;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K322::N=' .. tostring(a.Length) .. '##R##' .. table.concat(rows,'@@'))",
])


def rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    payload = IL.run(LUA, wait=1.6)
    print('RAW|%s' % (payload[:160] if payload else None))
    if payload and 'K322::' in payload:
        body = payload.split('K322::', 1)[1]
        head, _, rr = body.partition('##R##')
        print('HEAD|%s' % head)
        print('renderer | pos | parent | parentPos | grandparent')
        for ln in rows(rr):
            print('| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
