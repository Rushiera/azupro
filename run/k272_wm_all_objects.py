# -*- coding: utf-8 -*-
"""k272 —— 用 `Resources.FindObjectsOfTypeAll` 枚举**含未激活**的 WaterMark 对象（只读）。

为什么换接口：`Object.FindObjectsOfType(Type)` 默认**只返回激活对象**（本轮实测 wm=0 就是假 0——
ui_hide 已把两个节点设成 inactive）。要判「对象还在不在、是隐藏还是销毁」，必须走 FindObjectsOfTypeAll。

判据：回执 `all=<总数>@wm=<命中>@<name>#self=<0/1>#hier=<0/1>@scene=<场景名或空>`。
若 wm 命中 2 且 self=0 → 隐藏成立、对象未被销毁；若 0 → 对象确被销毁。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

CODE = (
    "(function() local ok,res=pcall(function() "
    "local out={} "
    "local a=CS.UnityEngine.Resources.FindObjectsOfTypeAll(typeof(CS.UnityEngine.GameObject)) "
    "local n=a.Length "
    "out[#out+1]='all='..tostring(n) "
    "local c=0 "
    "for i=0,n-1 do "
    "local g=a[i] "
    "local nm=g.name "
    "if nm and string.find(string.lower(nm),'watermark',1,true) then "
    "c=c+1 "
    "if c<=40 then "
    "out[#out+1]=nm..'#self='..tostring(g.activeSelf)..'#hier='..tostring(g.activeInHierarchy) "
    "end end end "
    "out[#out+1]='wm='..tostring(c) "
    "return table.concat(out,'@') "
    "end) if not ok then return 'ERR::'..tostring(res) end return res end)()"
)


def main():
    code = "CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(" + CODE + "))"
    print('code_len=%d' % len(code))
    if '|' in code or '"' in code:
        print('ERR|forbidden_char_in_chunk')
        return 2
    out = run_wm(code, wait=3.0)
    print('PAYLOAD|%s' % out)
    return 0 if out else 1


if __name__ == '__main__':
    sys.exit(main())
