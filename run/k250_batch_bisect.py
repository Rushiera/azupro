# -*- coding: utf-8 -*-
"""k250 —— 二分：批块失败到底是「长度」还是「表结构」。

变体（都走同一条 invoke 通道，`exc=0x0` = 过）：
  A 真实两对（表结构）连发 3 次 —— 看是否稳定复现
  B 表结构 + ASCII 假串（排非 ASCII）
  C 无表结构：`o=…; n=…; for … end` 每对一段
  D 单条真实 pair（表结构一条）
判据：`A/B/C/D OK|EXC` 逐条；C 全过 ⇒ 换「无表」写法。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL  # noqa: E402

TABLE = os.path.join(HERE, 'i18n_live.json')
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


def flat(pairs):
    seg = []
    for o, n in pairs:
        seg.append("o=%s; n=%s; "
                   "for i=0,a.Length-1 do if a[i].text==o then a[i].text=n; c=c+1 end end; "
                   % (IL.lua_lit(o), IL.lua_lit(n)))
    expr = ("(function() local ok,res=pcall(function() " + HEAD +
            "local o; local n; " + ''.join(seg) +
            "return c end); if not ok then return 'ERR::'..tostring(res) end; return res end)()")
    return LOG % expr


def send(tag, code):
    out = IL.invoke_do(code)
    s = str(out)
    flag = 'OK ' if 'exc=0x0' in s else 'EXC'
    print('%-6s len=%-5d %s %s' % (tag, len(code), flag, s[:120]))
    time.sleep(0.2)


def main():
    table = json.load(open(TABLE, encoding='utf-8'))
    items = IL.scan() or []
    pairs = [(s, table[s]) for s in items if s in table][:2]
    print('items=%d pairs=%d' % (len(items), len(pairs)))
    if len(pairs) < 2:
        print('pairs<2 —— 换屏再跑')
        return 0
    for i in range(3):
        send('A%d' % i, tbl(pairs))
    send('B', tbl([('aa1', 'bb1'), ('aa2', 'bb2')]))
    send('C', flat(pairs))
    send('D', tbl(pairs[:1]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
