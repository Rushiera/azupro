# -*- coding: utf-8 -*-
"""k273 —— 全量隐藏水印根（含未激活枚举）· 机制修复的验证版。

实测事实（k272）：场景里有 **6 个** 名字带 watermark 的对象 = 3 份 `[WaterMark]`
（self 分别 false / true / true）+ 2 份 `[VisiableWaterMark]` + 2 份 `testingWaterMark`。
→ `ui_hide.py` 用 `GameObject.Find`（只回**第一个激活的**）只能隐一份，其余份保持 self=true，
  父级一激活就重新显示 = 主理人看到的「水印又回来了」。

本脚本用 `Object.FindObjectsOfType(type, includeInactive=true)` 取全集，把**所有**同名根设为 inactive。
判据：回执 `all=<n>@hid=<本次隐藏数>@after=<每个根的 self 值>`；after 全 false 即全隐。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

CODE = (
    "(function() local ok,res=pcall(function() "
    "local out={} "
    "local t=typeof(CS.UnityEngine.GameObject) "
    "local okA,a=pcall(function() return CS.UnityEngine.Object.FindObjectsOfType(t,true) end) "
    "if not okA then return 'API_INCLUDE_INACTIVE_FAIL' end "
    "local n=a.Length "
    "out[#out+1]='all='..tostring(n) "
    "local seen={} local hid=0 "
    "for i=0,n-1 do "
    "local g=a[i] local nm=g.name "
    "if nm=='[WaterMark]' or nm=='[VisiableWaterMark]' then "
    "if g.activeSelf then g:SetActive(false) hid=hid+1 end "
    "seen[#seen+1]=nm..'='..tostring(g.activeSelf) "
    "end end "
    "out[#out+1]='hid='..tostring(hid) "
    "out[#out+1]='after='..table.concat(seen,';') "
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
