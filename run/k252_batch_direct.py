# -*- coding: utf-8 -*-
"""k252 —— 抓 `set_many` 真正发出的那份源码，再原样直发。

第一步：把 `i18n_live._batch_lua` 换成「记录 frags + 调原函数」的壳，跑一次 `apply_screen`；
第二步：把记录下来的 frags 原样 join 后用 `invoke_do` 直发 3 次。
判据：若「原函数 EXC、直发 OK」⇒ 不是源码问题，是**调用时序**（前一次 DoString 未收尾）；
      若直发也 EXC ⇒ 源码里有不可见字符（打印 `repr` 定位）。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL      # noqa: E402
import i18n_hotkey as HK    # noqa: E402

LOG = "CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))"
HEAD = ("local T=typeof(CS.TMPro.TextMeshProUGUI); "
        "local a=CS.UnityEngine.Object.FindObjectsOfType(T); local c=0; ")


def wrap(body):
    expr = ("(function() local ok,res=pcall(function() " + HEAD +
            "local P={%s}; "
            "for i=0,a.Length-1 do local v=a[i].text; "
            "for k=1,#P do local p=P[k]; "
            "if v==p[1] then a[i].text=p[2]; c=c+1; break end end end; "
            "return c end); if not ok then return 'ERR::'..tostring(res) end; return res end)()"
            % body)
    return LOG % expr


def main():
    orig = IL._batch_lua
    rec = []

    def spy(frags):
        rec.append(list(frags))
        print('BATCH n=%d len=%d' % (len(frags), len(','.join(frags))))
        for f in frags:
            print('  frag len=%d %s' % (len(f), f[:160]))
        out = orig(frags)
        print('  -> ret=%s' % out)
        return out

    IL._batch_lua = spy
    res = HK.apply_screen(HK.load_table())
    IL._batch_lua = orig
    print('RESULT %s' % HK.fmt_result(res, 0))
    if not rec:
        print('no batch captured')
        return 0
    body = ','.join(rec[0])
    for i in range(3):
        out = IL.invoke_do(wrap(body))
        s = str(out)
        print('DIRECT%d len=%d %s %s' % (i, len(wrap(body)), 'OK ' if 'exc=0x0' in s else 'EXC', s[:110]))
        time.sleep(0.3)
    return 0


if __name__ == '__main__':
    sys.exit(main())
