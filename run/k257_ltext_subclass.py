# -*- coding: utf-8 -*-
"""k257 —— 关键一问：`Lens.Framework.UI.LTextMeshProUGUI` 到底是不是 `TMPro.TextMeshProUGUI` 的子类。

为什么问：`k256` 盘出场景里的文本组件是 `Lens.Framework.UI.LTextMeshProUGUI`（144 个）。
  - 若是子类 ⇒ `FindObjectsOfType(typeof(TextMeshProUGUI))` 会把它一起返回，我们的扫描**看得见**它；
  - 若不是 ⇒ 我们的 `scan/set` 一直在改**别的对象**，屏幕上的字一个都没动过
    （她看到的「中文（日文）」全部来自 vstring 池的静态翻译）——那「按了没反应」就有了唯一解释。

用**独立日志标记** `AZU_K257::`：常驻 hotkey 每 2.5 s 也写 `AZU_I18N::`，
共用标记会让本探针读到别的进程的结果（`k256` 已踩）。
"""
import glob
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
LOG_DIR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log'
TAG = 'AZU_K257::'

LUA = (
    "(function() local ok,res=pcall(function() "
    "local A=typeof(CS.Lens.Framework.UI.LTextMeshProUGUI); "
    "local B=typeof(CS.TMPro.TextMeshProUGUI); "
    "local sub=tostring(A:IsSubclassOf(B)); "
    "local a=CS.UnityEngine.Object.FindObjectsOfType(B); "
    "local b=CS.UnityEngine.Object.FindObjectsOfType(A); "
    "local n=0; local kana=0; "
    "for i=0,b.Length-1 do local o=b[i]; "
    "local ok2,v=pcall(function() return o.text end); "
    "if ok2 and v and v~='' then n=n+1; "
    "if string.find(v,'\\227\\129') or string.find(v,'\\227\\130') then kana=kana+1 end end end; "
    "return 'sub='..sub..' tmp='..a.Length..' ltext='..b.Length..' nonempty='..n..' kana='..kana "
    "end); if not ok then return 'ERR::'..tostring(res) end; return res end)()"
)


def cmd(obj, timeout=20):
    req = urllib.request.Request(AGENT, data=json.dumps(obj).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode('utf-8', 'replace')
    try:
        return json.loads(body)
    except Exception:
        return body


def newest_log():
    files = glob.glob(os.path.join(LOG_DIR, 'MJLog_*.log'))
    return max(files, key=os.path.getmtime) if files else None


def tail(tag, max_bytes=262144):
    path = newest_log()
    if not path:
        return None
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        f.seek(max(0, size - max_bytes))
        blob = f.read().decode('utf-8', 'replace')
    hit = None
    for line in blob.splitlines():
        if tag in line:
            hit = line
    return hit


def run(code, wait=2.0):
    before = tail(TAG)
    cmd({'cmd': 'invoke', 'ns': 'Lens.Framework.Managers', 'name': 'LuaManager',
         'method': 'DoString', 'args': 'str:' + code})
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(0.08)
        line = tail(TAG)
        if line and line != before:
            i = line.find(TAG)
            return line[i + len(TAG):].strip()
    return None


def main():
    out = run("CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(%s))" % LUA)
    print('K257 %s' % (out,))
    return 0


if __name__ == '__main__':
    sys.exit(main())
