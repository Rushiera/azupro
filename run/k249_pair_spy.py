# -*- coding: utf-8 -*-
"""k249 —— 抓 `set_many` 真正收到的那批 pair，并逐条单发二分（只读 + 单条应用）。

做法：临时替换 `i18n_live.set_many` 成「先打印每条 pair，再调原函数」的壳，
再走 `i18n_hotkey.apply_screen` 一次 —— 于是拿到「真机上失败的那批」到底长什么样。
判据：`[i] o=… n=…` 每条；`SINGLE i OK/EXC`；第一个 EXC 的 frag 就是反例。
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL      # noqa: E402
import i18n_hotkey as HK    # noqa: E402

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
    orig = IL.set_many
    seen = []

    def spy(pairs, max_bytes=1400):
        seen.extend(pairs)
        print('SETMANY pairs=%d' % len(pairs))
        for i, (o, n) in enumerate(pairs):
            print('  [%d] o=%r' % (i, o[:40]))
            print('       n=%r' % (n[:40],))
        return orig(pairs, max_bytes)

    IL.set_many = spy
    res = HK.apply_screen(HK.load_table())
    IL.set_many = orig
    print('RESULT %s' % HK.fmt_result(res, 0))
    for i, (o, n) in enumerate(seen):
        frag = '{%s,%s}' % (IL.lua_lit(o), IL.lua_lit(n))
        code = WRAP % frag
        out = IL.invoke_do("CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))" % code)
        flag = 'OK' if 'exc=0x0' in str(out) else 'EXC'
        print('SINGLE %d len=%d %s' % (i, len(code), flag))
        if flag == 'EXC':
            print('  frag=%s' % frag[:500])
            print('  out=%s' % str(out)[:200])
        time.sleep(0.15)
    return 0


if __name__ == '__main__':
    sys.exit(main())
