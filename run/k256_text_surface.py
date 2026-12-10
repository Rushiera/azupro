# -*- coding: utf-8 -*-
"""k256 —— 扩观测面：全场景「文本类组件」盘点（只读）。

为什么要有它：`i18n_live.scan()` 只认 `TMPro.TextMeshProUGUI`。若某页的文本由
**别的组件**渲染（`UnityEngine.UI.Text` / 自定义 `LText` / `TextMesh` …），我们的扫描根本看不见它，
表现就是「明明是文字，按了没反应」。

三问：
  P1 场景里名字含 `text` 的组件类型 + 实例数（发现自定义文本类）
  P2 三个已知文本类型各多少实例 / 非空文本 / 含假名
  P3 `i18n_live.scan()` 的 `texts=n` 作对照

坑（本轮已踩）：`FindObjectsOfType` 会返回**已销毁**的对象，直接 `.GetType()` 抛
`NullReferenceException` ⇒ 逐元素 `pcall` 包一层。
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n_live as IL  # noqa: E402

LUA_COMP_TALLY = (
    "(function() local ok,res=pcall(function() "
    "local a=CS.UnityEngine.Object.FindObjectsOfType(typeof(CS.UnityEngine.Component)); "
    "local t={}; "
    "for i=0,a.Length-1 do local o=a[i]; "
    "local ok2,n=pcall(function() return o:GetType().FullName end); "
    "if ok2 and n then local ln=string.lower(n); "
    "if string.find(ln,'text') then t[n]=(t[n] or 0)+1 end end end; "
    "local out={}; for k,v in pairs(t) do out[#out+1]=k..'='..v end; "
    "table.sort(out); return table.concat(out,' ; ') end); "
    "if not ok then return 'ERR::'..tostring(res) end; return res end)()"
)

LUA_TYPE_COUNT = (
    "(function() local ok,res=pcall(function() "
    "local out={}; "
    "local function one(tn, path) "
    "local T=typeof(path); local a=CS.UnityEngine.Object.FindObjectsOfType(T); "
    "local n=0; local kana=0; "
    "for i=0,a.Length-1 do local o=a[i]; "
    "local ok2,v=pcall(function() return o.text end); "
    "if ok2 and v and v~='' then n=n+1; "
    "if string.find(v,'\\227\\129') or string.find(v,'\\227\\130') or string.find(v,'\\227\\131') then kana=kana+1 end end end; "
    "out[#out+1]=tn..':'..a.Length..'/'..n..'/'..kana end; "
    "local okA=pcall(function() one('TMP', CS.TMPro.TextMeshProUGUI) end); "
    "local okB=pcall(function() one('UIText', CS.UnityEngine.UI.Text) end); "
    "local okC=pcall(function() one('TextMesh', CS.UnityEngine.TextMesh) end); "
    "out[#out+1]='ok='..tostring(okA)..'/'..tostring(okB)..'/'..tostring(okC); "
    "return table.concat(out,' ; ') end); "
    "if not ok then return 'ERR::'..tostring(res) end; return res end)()"
)


def main():
    p1 = IL.run("CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))" % LUA_COMP_TALLY)
    print('P1 %s' % (p1,))
    time.sleep(0.3)
    p2 = IL.run("CS.UnityEngine.Debug.Log('AZU_I18N::' .. tostring(%s))" % LUA_TYPE_COUNT)
    print('P2 %s' % (p2,))
    time.sleep(0.3)
    items = IL.scan()
    print('P3 scan_texts=%s' % (len(items) if items is not None else 'ERR'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
