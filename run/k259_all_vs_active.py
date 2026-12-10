# -*- coding: utf-8 -*-
"""k259 —— 规模评估：`FindObjectsOfTypeAll` 到底多大（决定「含未激活对象」这条路可不可走）。

为什么：`k258` 想在 `FindObjectsOfTypeAll` 上逐元素判「未激活但有文本」，结果 20 s 都没回来
（`exc=0` 说明没报错，只是慢）——先量清基数，再决定要不要做逐元素。
判据：`all` 远大于 `active` 说明预载对象多；`all` 只有几百则逐元素可行。
"""
import glob
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
LOG_DIR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log'
TAG = 'AZU_K259::'

LUA = (
    "(function() local ok,res=pcall(function() "
    "local B=typeof(CS.TMPro.TextMeshProUGUI); "
    "local all=CS.UnityEngine.Resources.FindObjectsOfTypeAll(B); "
    "local act=CS.UnityEngine.Object.FindObjectsOfType(B); "
    "return 'all='..all.Length..' active='..act.Length end); "
    "if not ok then return 'ERR::'..tostring(res) end; return res end)()"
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


def run(code, wait=10.0):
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
    return 'NO_MARKER|invout=%s' % (str(cmd({'cmd': 'invout'}))[:300],)


def main():
    print('K259 %s' % (run("CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(%s))" % LUA),))
    return 0


if __name__ == '__main__':
    sys.exit(main())
