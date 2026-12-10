# -*- coding: utf-8 -*-
"""k258 —— 观测面扩展：场景里「未激活但真是文本」的对象有多少（独立标记）。

`FindObjectsOfType` 只回 active 对象；页面预载的文本常在 inactive 状态就存在，
等被激活时才显示日文 —— 这正是「按了没反应、过一会又冒出来」的另一种可能来源。

判据：inactive 且含假名的 TMP/LText 实例数 > 0 ⇒ 把它们纳入 `scan/set`，
页面激活前就已是中文。
"""
import glob
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
LOG_DIR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log'
TAG = 'AZU_K258::'

LUA = (
    "(function() local ok,res=pcall(function() "
    "local B=typeof(CS.TMPro.TextMeshProUGUI); "
    "local all=CS.UnityEngine.Resources.FindObjectsOfTypeAll(B); "
    "local inactive=0; local kana=0; local samples={}; "
    "for i=0,all.Length-1 do local o=all[i]; "
    "if o~=nil then local go=o.gameObject; "
    "if go~=nil then local t=o.text; "
    "if t~=nil and t~='' and not go.activeInHierarchy then "
    "inactive=inactive+1; "
    "if string.find(t,'\\227\\129') or string.find(t,'\\227\\130') then "
    "kana=kana+1; if #samples<5 then samples[#samples+1]=t end end "
    "end end end end; "
    "return 'inactive_nonempty='..inactive..' kana='..kana..' samples='..table.concat(samples,' ;; ') "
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


def tail(max_bytes=262144):
    files = glob.glob(os.path.join(LOG_DIR, 'MJLog_*.log'))
    if not files:
        return None
    path = max(files, key=os.path.getmtime)
    with open(path, 'rb') as f:
        f.seek(max(0, os.path.getsize(path) - max_bytes))
        blob = f.read().decode('utf-8', 'replace')
    hit = None
    for line in blob.splitlines():
        if TAG in line:
            hit = line
    return hit


def run(code, wait=20.0):
    before = tail()
    cmd({'cmd': 'invoke', 'ns': 'Lens.Framework.Managers', 'name': 'LuaManager',
         'method': 'DoString', 'args': 'str:' + code})
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(0.08)
        line = tail()
        if line and line != before:
            i = line.find(TAG)
            return line[i + len(TAG):].strip()
    return 'NO_MARKER|invout=%s' % (str(cmd({'cmd': 'invout'}))[:400],)


def main():
    print('K258 %s' % (run("CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(%s))" % LUA),))
    return 0


if __name__ == '__main__':
    sys.exit(main())
