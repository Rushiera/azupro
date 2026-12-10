# -*- coding: utf-8 -*-
"""k251 —— 归因：`set_many` 在 `apply_screen` 里挂，单独发却过 ⇒ 差在 ui_hide 的前置调用。

三步各发一次同一批块：
  E1 `UH.ready()` → 批块
  E2 `UH.find_go('[WaterMark]')` → 批块
  E3 `UH.ready()` + hide 循环 + `IL.scan()` → 批块（= apply_screen 的真实前后序）
判据：哪一步之后的批块 `exc≠0`，那一步就是触发；全过 ⇒ 触发不在前置调用，回到调用时序。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL   # noqa: E402
import ui_hide as UH     # noqa: E402

TABLE = os.path.join(HERE, 'i18n_live.json')
HIDE = os.path.join(HERE, 'ui_hide.json')
LOG = "CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))"
HEAD = ("local T=typeof(CS.TMPro.TextMeshProUGUI); "
        "local a=CS.UnityEngine.Object.FindObjectsOfType(T); local c=0; ")


def tbl(pairs):
    body = ','.join('{%s,%s}' % (IL.lua_lit(o), IL.lua_lit(n)) for o, n in pairs)
    expr = ("(function() local ok,res=pcall(function() " + HEAD +
            "local P={%s}; "
            "for i=0,a.Length-1 do local v=a[i].text; "
            "for k=1,#P do local p=P[k]; "
            "if v==p[1] then a[i].text=p[2]; c=c+1; break end end end; "
            "return c end); if not ok then return 'ERR::'..tostring(res) end; return res end)()"
            % body)
    return LOG % expr


def send(tag, pairs):
    code = tbl(pairs)
    out = IL.invoke_do(code)
    s = str(out)
    print('%-4s len=%-5d %s %s' % (tag, len(code), 'OK ' if 'exc=0x0' in s else 'EXC', s[:110]))
    time.sleep(0.25)


def main():
    table = json.load(open(TABLE, encoding='utf-8'))
    items = IL.scan() or []
    pairs = [(s, table[s]) for s in items if s in table][:2]
    print('items=%d pairs=%d' % (len(items), len(pairs)))
    if not pairs:
        print('no pair on this screen')
        return 0

    ok, st = UH.ready()
    print('ready=%s %s' % (ok, str(st)[:100]))
    send('E1', pairs)

    go, r = UH.find_go('[WaterMark]')
    print('find_go go=0x%x %s' % (go, str(r)[:100]))
    send('E2', pairs)

    names = ['[WaterMark]', '[VisiableWaterMark]']
    hid = 0
    for name in names:
        g, _ = UH.find_go(name)
        if g:
            UH.set_active(g, False)
            hid += 1
    print('hide loop hid=%d' % hid)
    it2 = IL.scan() or []
    p2 = [(s, table[s]) for s in it2 if s in table][:2]
    send('E3', p2 or pairs)
    return 0


if __name__ == '__main__':
    sys.exit(main())
