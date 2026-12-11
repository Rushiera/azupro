# -*- coding: utf-8 -*-
"""k267 —— 枚举所有 GameObject（**含未激活**）里名字带 WaterMark 的节点，读 activeSelf / activeInHierarchy。

为什么不能只靠 `GameObject.Find`：`Find` 只找**激活**对象，隐藏后必然 null（ui_hide 的注释也写了）。
要判「刷新之后有没有被重新激活」，必须走 `FindObjectsOfType(GameObject)`（含 inactive）。

判据：回执 `total=<场景内 GameObject 总数>@wm=<命中数>@<name>#self=<0/1>#hier=<0/1>`。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

CODE = (
    "(function() local ok,res=pcall(function() "
    "local out={} "
    "local a=CS.UnityEngine.Object.FindObjectsOfType(typeof(CS.UnityEngine.GameObject)) "
    "local n=a.Length "
    "out[#out+1]='total='..tostring(n) "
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
    out = run_wm(code, wait=2.5)
    print('PAYLOAD|%s' % out)
    return 0 if out else 1


if __name__ == '__main__':
    sys.exit(main())
