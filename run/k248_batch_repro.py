# -*- coding: utf-8 -*-
"""k248 —— `set_many` 批块复现与二分（只读上一屏 + 逐条单发）。

用途：`i18n_live.set_many` 在真机上吃 `invoke_exc`（exc 非 0、无日志标记），而结构等价的
合成块（k247）全过 ⇒ 差异只在**真实串的 `lua_lit` 产物**或**块长**。本脚本按当前屏的真实
pair 逐条构造单块发一次，把「第几条开始挂」与「块长」同时打出来。
判据：每条 `single[<i>] len=… OK/EXC`；第一条 EXC 的 `body` 就是反例样本。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL  # noqa: E402

TABLE = os.path.join(HERE, 'i18n_live.json')
WRAP = ("(function() local ok,res=pcall(function() "
        "local T=typeof(CS.TMPro.TextMeshProUGUI); "
        "local a=CS.UnityEngine.Object.FindObjectsOfType(T); "
        "local P={%s}; local c=0; "
        "for i=0,a.Length-1 do local v=a[i].text; "
        "for k=1,#P do local p=P[k]; "
        "if v==p[1] then a[i].text=p[2]; c=c+1; break end end end; "
        "return c end); "
        "if not ok then return 'ERR::'..tostring(res) end; return res end)()")


def main():
    table = json.load(open(TABLE, encoding='utf-8'))
    items = IL.scan() or []
    pairs = [(s, table[s]) for s in items if s in table][:3]
    print('items=%d pairs=%d' % (len(items), len(pairs)))
    for o, n in pairs:
        frag = '{%s,%s}' % (IL.lua_lit(o), IL.lua_lit(n))
        code = WRAP % frag
        out = IL.invoke_do("CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))" % code)
        flag = 'OK' if 'exc=0x0' in str(out) else 'EXC'
        print('single len=%d %s o=%r' % (len(code), flag, o[:24]))
        if flag == 'EXC':
            print('  frag=%s' % frag[:400])
            print('  out=%s' % str(out)[:200])
        time.sleep(0.15)
    if pairs:
        body = ','.join('{%s,%s}' % (IL.lua_lit(o), IL.lua_lit(n)) for o, n in pairs)
        code = WRAP % body
        print('all3 len=%d body=%s' % (len(code), body[:300]))
        out = IL.invoke_do("CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))" % code)
        print('all3 out=%s' % str(out)[:200])
    return 0


if __name__ == '__main__':
    sys.exit(main())
