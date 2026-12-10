# -*- coding: utf-8 -*-
"""k247 —— 批量 Lua 的语法/结构排查（只读 + 一次 no-op 赋值）。

用途：`i18n_live.set_many` 的批块在 agent 上吃 `invoke_exc`（`exc` 非 0，无日志标记），
需要把「哪一段写坏了」逐段二分：逐条最小 chunk 发一次，打印原始回执。
判据：每行 `<名字> OK … ret=… exc=0x0`；出现 `exc=0x…` 的那一行就是坏写法。
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL  # noqa: E402

LOGCALL = "CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))"

TESTS = [
    ('find', "CS.UnityEngine.Object.FindObjectsOfType(typeof(CS.TMPro.TextMeshProUGUI))"),
    ('table', "(function() local P={{1,2},{3,4}}; return #P end)()"),
    ('tbl2', "(function() local P={{'a','b'}}; return P[1][2] end)()"),
    ('char', "(function() local P={{string.char(97),string.char(98)}}; return P[1][1] end)()"),
    ('loop', "(function() local T=typeof(CS.TMPro.TextMeshProUGUI); "
             "local a=CS.UnityEngine.Object.FindObjectsOfType(T); local c=0; "
             "for i=0,a.Length-1 do local v=a[i].text; if v then c=c+1 end end; return c end)()"),
    ('noop', "(function() local T=typeof(CS.TMPro.TextMeshProUGUI); "
             "local a=CS.UnityEngine.Object.FindObjectsOfType(T); "
             "if a.Length>0 then a[0].text=a[0].text end; return a.Length end)()"),
    ('pcall', "(function() local ok,res=pcall(function() "
              "local T=typeof(CS.TMPro.TextMeshProUGUI); "
              "local a=CS.UnityEngine.Object.FindObjectsOfType(T); return a.Length end); "
              "if not ok then return 'ERR::'..tostring(res) end; return res end)()"),
    ('batch1', "(function() local ok,res=pcall(function() "
               "local T=typeof(CS.TMPro.TextMeshProUGUI); "
               "local a=CS.UnityEngine.Object.FindObjectsOfType(T); "
               "local P={{string.char(104),string.char(113)}}; local c=0; "
               "for i=0,a.Length-1 do local v=a[i].text; "
               "for k=1,#P do local p=P[k]; if v==p[1] then a[i].text=p[2]; c=c+1; break end end end; "
               "return c end); if not ok then return 'ERR::'..tostring(res) end; return res end)()"),
]


def main():
    for name, code in TESTS:
        out = IL.invoke_do(LOGCALL % code)
        print('%-7s %s' % (name, str(out)[:400]))
        time.sleep(0.15)
    return 0


if __name__ == '__main__':
    sys.exit(main())
