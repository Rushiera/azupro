# -*- coding: utf-8 -*-
"""k260 —— 水印机制探针（只读，不写 Unity）。

问三件事：
  ① 全局 `waterMarkManager` 存不存在、是什么类型、有哪些成员（方法名 / 字段名）
  ② 不存在时，`_G` 里有哪些含 water / mark 的键（找真名）
  ③ 成员表回执走 MJLog 的 `AZU_I18N::` 标记（复用 `i18n_live.run` 通道）

判据：回执含 `WM_FOUND` 或 `WM_NIL` + `G=…` 列表；`exc=0x0` 且日志出现新标记。

约束（写死在源码里，来自既有判例）：
  - Lua 源码**不得含 `|`**（agent args 以 `|` 分段 → 整条被切两半）
  - Lua 源码**不得含 `"`**（agent `extract_str` 在双引号处截断）
  - 全 ASCII，非 ASCII 一律走 `string.char`（本脚本无中文字面量）
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL   # noqa: E402
import time              # noqa: E402

# 独立标记：`AZU_I18N::` 被 hotkey / watch 常驻共用，读到的是它们的扫描输出（本轮实测）。
TAG = 'AZU_WM::'


def run_wm(code, wait=2.0):
    """发一段 Lua，读回 `TAG` 之后的新行（只认本脚本自己的标记）。"""
    log = IL.newest_log()
    before = IL.tail_find(log, TAG) if log else None
    out = IL.invoke_do(code)
    if isinstance(out, str) and 'exc=' in out and 'exc=0x0' not in out:
        return 'INVOKE_EXC ' + out
    deadline = time.time() + max(wait, 0.5)
    while time.time() < deadline:
        time.sleep(0.08)
        log = IL.newest_log()
        line = IL.tail_find(log, TAG) if log else None
        if line and line != before:
            i = line.find(TAG)
            return line[i + len(TAG):].strip()
    return None


CODE = (
    "(function() local ok,res=pcall(function() "
    "local out={} "
    # ① 直查全局 waterMarkManager
    "local m=rawget(_G,'waterMarkManager') "
    "if m~=nil then "
    "out[#out+1]='WM_FOUND type='..type(m) "
    "local n=0 "
    "local ok2,e2=pcall(function() "
    "for k,v in pairs(m) do n=n+1 if n<=80 then out[#out+1]=tostring(k)..'='..type(v) end end end) "
    "if not ok2 then out[#out+1]='PAIRS_ERR='..tostring(e2) end "
    "out[#out+1]='fields='..tostring(n) "
    "else out[#out+1]='WM_NIL' end "
    # ② 全局键扫描（water / mark 两类）
    "local g={} "
    "pcall(function() "
    "for k,v in pairs(_G) do "
    "if type(k)=='string' then "
    "local lk=string.lower(k) "
    "if string.find(lk,'water',1,true) or string.find(lk,'mark',1,true) then "
    "g[#g+1]=k..':'..type(v) end end end end) "
    "table.sort(g) "
    "out[#out+1]='G='..table.concat(g,',') "
    # ③ package.loaded 里含 water/mark 的模块
    "local L={} "
    "pcall(function() "
    "for k,v in pairs(package.loaded) do "
    "if type(k)=='string' then "
    "local lk=string.lower(k) "
    "if string.find(lk,'water',1,true) or string.find(lk,'mark',1,true) then "
    "L[#L+1]=k..':'..type(v) end end end end) "
    "table.sort(L) "
    "out[#out+1]='L='..table.concat(L,',') "
    "return table.concat(out,'@') "
    "end) "
    "if not ok then return 'ERR::'..tostring(res) end return res end)()"
)


def main():
    code = "CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(" + CODE + "))"
    print('code_len=%d' % len(code))
    if '|' in code or '"' in code:
        print('ERR|forbidden_char_in_chunk')
        return 2
    out = run_wm(code, wait=2.0)
    print('PAYLOAD|%s' % out)
    return 0 if out else 1


if __name__ == '__main__':
    sys.exit(main())
