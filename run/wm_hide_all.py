# -*- coding: utf-8 -*-
"""wm_hide_all —— 水印全量隐藏（含未激活 / 多份实例 / prefab 资产）。

为什么需要它（2026-12-11 机制取证）：
  `ui_hide.py` 用 `GameObject.Find(name)` —— 只返回**第一个激活的**同名对象。
  `Resources.FindObjectsOfTypeAll` 实测场景里有 **6 个** 名字带 watermark 的对象：
  3 份 `[WaterMark]`（self=false/true/true）+ 2 份 `[VisiableWaterMark]` + 2 份 `testingWaterMark`
  ⇒ 单点 Find 只能隐一份，另两份保持 self=true，父级一激活就重新显示 = 「水印又回来了」。
  另一个假 0：`Object.FindObjectsOfType(type)` 默认**排除 inactive** —— 隐藏后枚举为 0，会被误读成「对象没了」。

本脚本两路合并去重后全隐：
  A `Object.FindObjectsOfType(t, includeInactive=true)` —— 当前场景内的全部实例
  B `Resources.FindObjectsOfTypeAll(t)` —— 含 prefab 资产 / 其它已加载场景
prefab 资产的 `SetActive` 会抛异常 → 逐个 `pcall` 兜住并计数。

用法：
  py-run workspace:azupro/raw/azupro/run/wm_hide_all.py             # 全隐，回执 hid/tot
  py-run workspace:azupro/raw/azupro/run/wm_hide_all.py --list      # 只读：逐对象 name/self/hier

判据：`--list` 的 `hier=` 全 false 即「水印当前不可见」；`hid=<n>` 是本次真正改动的个数。
零持久副作用：退出游戏全部还原（与 ui_hide 同）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from k260_wm_probe import run_wm, TAG   # noqa: E402

LIST_CODE = (
    "(function() local ok,res=pcall(function() "
    "local t=typeof(CS.UnityEngine.GameObject) "
    "local okB,b=pcall(function() return CS.UnityEngine.Resources.FindObjectsOfTypeAll(t) end) "
    "if not okB then return 'RES_FAIL' end "
    "local out={} local c=0 "
    "for i=0,b.Length-1 do "
    "local g=b[i] local nm=g.name "
    "if nm and string.find(string.lower(nm),'watermark',1,true) then "
    "c=c+1 "
    "local oks,sc=pcall(function() return g.scene.name end) "
    "out[#out+1]=nm..'#self='..tostring(g.activeSelf)..'#hier='..tostring(g.activeInHierarchy)"
    "..'#scene='..tostring(oks and sc or '?') "
    "end end "
    "out[#out+1]='wm='..tostring(c) "
    "return table.concat(out,'@') "
    "end) if not ok then return 'ERR::'..tostring(res) end return res end)()"
)

HIDE_CODE = (
    "(function() local ok,res=pcall(function() "
    "local t=typeof(CS.UnityEngine.GameObject) "
    "local set={} "
    "local okA,a=pcall(function() return CS.UnityEngine.Object.FindObjectsOfType(t,true) end) "
    "if okA then for i=0,a.Length-1 do set[a[i]]=true end end "
    "local okB,b=pcall(function() return CS.UnityEngine.Resources.FindObjectsOfTypeAll(t) end) "
    "if okB then for i=0,b.Length-1 do set[b[i]]=true end end "
    "local tot=0 local hid=0 local errs={} "
    "for g,_ in pairs(set) do "
    "local nm=g.name "
    "if nm=='[WaterMark]' or nm=='[VisiableWaterMark]' then "
    "tot=tot+1 "
    "local oks,e=pcall(function() if g.activeSelf then g:SetActive(false) return 1 end return 0 end) "
    "if oks then hid=hid+e else errs[#errs+1]=nm..':'..tostring(e) end "
    "end end "
    "return 'tot='..tostring(tot)..'@hid='..tostring(hid)..'@err='..table.concat(errs,';') "
    "end) if not ok then return 'ERR::'..tostring(res) end return res end)()"
)


def _send(expr, wait=3.0):
    code = "CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(" + expr + "))"
    if '|' in code or '"' in code:
        return 'ERR|forbidden_char_in_chunk'
    return run_wm(code, wait=wait)


def hide_all(wait=3.0):
    """全隐并返回 `tot=/hid=/err=` 回执（供 live_up / 其它脚本直接调用）。"""
    return _send(HIDE_CODE, wait)


def list_all(wait=3.0):
    """只读：逐对象 `name#self=#hier=#scene=` + `wm=<命中数>`。"""
    return _send(LIST_CODE, wait)


def main():
    out = list_all() if '--list' in sys.argv else hide_all()
    print('PAYLOAD|%s' % out)
    return 0 if out else 1


if __name__ == '__main__':
    sys.exit(main())
