# -*- coding: utf-8 -*-
"""i18n_watch —— 「重建紧随其后」的自愈循环（不重启、稳态零日志、命中才补）。

为什么这么设计（都是实测逼出来的）：
  ① `DoString` 的**全局不跨调用保留**（`azu_test=1` 下一 chunk 读回 `nil`）⇒ 每轮必须自包含；
  ② 整张热表内联会被 HTTP 体长度限制截断 ⇒ 不能一次发完；
  ③ 于是：检测 chunk 极小（只算 `对象数*1e6 + 文本总长`，与 `PlayerPrefs['azu_det']` 比对，
     **变了才打一行**），补写沿用 `i18n_live.set_one()`（每条一个自包含 chunk，已验可用）。

用法（常驻建议用 proc-start，window=hidden）：
  py-run workspace:azupro/raw/azupro/run/i18n_watch.py --once            # 立即补一次，退出
  py-run workspace:azupro/raw/azupro/run/i18n_watch.py --period 1.0      # 常驻；proc-stop 停
  py-run workspace:azupro/raw/azupro/run/i18n_watch.py --period 1.0 --max 120

输出：`run/i18n_watch.log`（hidden 窗口下没有 stdout，写文件；同时尽量 print）。
判据：`WATCH|round=n|det=变|n=…|wm=…|fixed=k`；稳定态无新行。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ui_hide as UH    # noqa: E402
import i18n_live as IL  # noqa: E402

TABLE = os.path.join(HERE, 'i18n_live.json')
HIDE = os.path.join(HERE, 'ui_hide.json')
LOGF = os.path.join(HERE, 'i18n_watch.log')

DET_LUA = (
    "local ok,err=pcall(function() "
    "local T=typeof(CS.TMPro.TextMeshProUGUI); "
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T); local s=0; "
    "for i=0,a.Length-1 do local v=a[i].text; if v then s=s+#v end end; "
    "local n=math.floor((a.Length%10000)*1000000+(s%1000000)); "
    "local p=CS.UnityEngine.PlayerPrefs.GetInt('azu_det',-1); "
    "CS.UnityEngine.PlayerPrefs.SetInt('azu_det',n); "
    "local w=0; local g=CS.UnityEngine.GameObject.Find('[WaterMark]'); "
    "if g and g.activeSelf then g:SetActive(false); w=1 end; "
    "if n~=p or w>0 then CS.UnityEngine.Debug.Log('AZU_DET::'..tostring(n)..','..w) end "
    "end); "
    "if not ok then CS.UnityEngine.Debug.Log('AZU_ERRDET::'..tostring(err)) end"
)


def say(msg):
    """hidden 窗口下 `sys.stdout` 可能是 None —— 一律先写文件，再尽力 print。"""
    line = '%s %s' % (time.strftime('%H:%M:%S'), msg)
    try:
        with open(LOGF, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass
    try:
        print(msg, flush=True)
    except Exception:
        pass


def det_once():
    log = IL.newest_log()
    before = IL.tail_find(log, 'AZU_DET::') if log else None
    out = IL.invoke_do('str:' + DET_LUA)
    if 'exc=0x0' not in (out or ''):
        say('ERR|det_invoke|%s' % (out or '')[:160])
        return None, None, None
    time.sleep(0.1)
    log = IL.newest_log()
    line = IL.tail_find(log, 'AZU_DET::') if log else None
    if not line or line == before:
        return False, None, None
    payload = line.split('AZU_DET::', 1)[1].strip()
    parts = payload.split(',')
    return True, parts[0], (parts[1] if len(parts) > 1 else '0')


def reapply():
    table = IL.load_json(TABLE)
    items = IL.scan()
    if items is None or not table:
        return 0
    hit = [s for s in items if s in table]
    fixed = 0
    for s in hit:
        n = IL.set_one(s, table[s])
        if n > 0:
            fixed += n
    return fixed


def main():
    argv = sys.argv[1:]
    ok, st = UH.ready()
    if not ok:
        say('REFUSED|main_thread_not_ready|%s' % json.dumps(st, ensure_ascii=False)[:160])
        return 2
    period = 1.0
    if '--period' in argv:
        period = float(argv[argv.index('--period') + 1])
    max_s = None
    if '--max' in argv:
        max_s = float(argv[argv.index('--max') + 1])
    once = '--once' in argv
    t0 = time.time()
    rnd = 0
    total = 0
    fixed = reapply()
    total += fixed
    say('WATCH|round=0|init_fixed=%d' % fixed)
    if once:
        return 0
    while True:
        rnd += 1
        changed, n, wm = det_once()
        if changed is None:
            time.sleep(max(period, 1.0))
            continue
        if changed:
            fixed = reapply()
            total += fixed
            say('WATCH|round=%d|det=变|n=%s|wm=%s|fixed=%d' % (rnd, n, wm, fixed))
        if max_s is not None and time.time() - t0 >= max_s:
            say('WATCH|stop|rounds=%d|total_fixed=%d' % (rnd, total))
            return 0
        time.sleep(max(period - 0.1, 0.2))


if __name__ == '__main__':
    sys.exit(main())
