# -*- coding: utf-8 -*-
"""ui_hide —— 运行时按 GameObject 名隐藏/恢复（B 方案的一部分，热生效、不重启、不改包）。

为什么需要：
  水印、免责声明这类「图/自带文字」不是 TMP 文本（池里搜不到串），改资源只能下次启动生效。
  直接在进程内 `SetActive(false)` 立刻消失，退出游戏自动还原（零持久副作用）。

前置（硬要求，写死在代码里）：
  **必须在主线程通道上跑** —— `mainstate.ready=1`（已 `mainhook` 一个每帧 `void ()` 点）。
  从 HTTP 线程调 `SetActive` 属 Unity 写操作，历史实测会把 agent 与游戏一起弄崩。

用法：
  py-run workspace:azupro/raw/azupro/run/ui_hide.py --list <逗号分隔的名字>        # 查：找到了吗 / 当前激活态
  py-run workspace:azupro/raw/azupro/run/ui_hide.py --hide <逗号分隔的名字>        # 隐
  py-run workspace:azupro/raw/azupro/run/ui_hide.py --show <逗号分隔的名字>        # 恢复
  py-run workspace:azupro/raw/azupro/run/ui_hide.py --json run/ui_hide.json --hide # 按清单批量（重载接口）

判据：回执逐名给 `found ptr` / `active before` → `active after`；`SetActive` 的 exc=0x0。
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"

class _NullIO(object):
    """hidden 窗口起进程时 `sys.stdout is None`，`print` 会抛 `AttributeError`（同 `i18n_live`）。"""

    def write(self, *a):
        return 0

    def flush(self):
        pass

    def reconfigure(self, **k):
        pass


if sys.stdout is None:
    sys.stdout = _NullIO()
if sys.stderr is None:
    sys.stderr = _NullIO()

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def cmd(obj, timeout=20):
    req = urllib.request.Request(
        AGENT, data=json.dumps(obj).encode('utf-8'),
        headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode('utf-8', 'replace')
    try:
        return json.loads(body)
    except Exception:
        return body


def kv(out):
    d = {}
    for tok in (out or '').split():
        if '=' in tok:
            k, v = tok.split('=', 1)
            d.setdefault(k, v)
    return d


def num(v):
    try:
        return int(v, 16) if isinstance(v, str) and v.startswith('0x') else int(v)
    except Exception:
        return 0


def invoke(ns, name, method, args='', obj=None, wait=2.0):
    body = {'cmd': 'invoke', 'ns': ns, 'name': name, 'method': method, 'args': args}
    if obj:
        body['obj'] = hex(obj)
    cmd(body)
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(0.02)
        out = cmd({'cmd': 'invout'})
        if isinstance(out, str) and out not in ('running', 'idle', 'started'):
            if kv(out).get('method') == method or out.startswith('ERR'):
                return out
    return 'timeout'


def ready():
    st = cmd({'cmd': 'mainstate'})
    if not isinstance(st, dict):
        return False, st
    return st.get('ready') == 1 and st.get('on') == 1, st


def find_go(name, wait=2.0):
    r = kv(invoke('UnityEngine', 'GameObject', 'Find', 'str:' + name, wait=wait))
    return num(r.get('ret', '0')), r


def active(go, wait=2.0):
    r = kv(invoke('UnityEngine', 'GameObject', 'get_activeSelf', '', go, wait=wait))
    return r.get('ret', '?')


def set_active(go, on):
    r = kv(invoke('UnityEngine', 'GameObject', 'SetActive', 'true' if on else 'false', go))
    return r


def names_from(args):
    out = []
    for i, a in enumerate(args):
        if a in ('--list', '--hide', '--show', '--json') and i + 1 < len(args):
            out.append(args[i + 1])
    return out


def main():
    argv = sys.argv[1:]
    ok, st = ready()
    if not ok:
        print('REFUSED|main_thread_not_ready|%s' % json.dumps(st, ensure_ascii=False)[:200])
        print('  先装消费点：{"cmd":"mainhook","ns":"Lens.Framework.Managers","name":"LuaManager","method":"Update"}')
        return 2
    mode = 'list'
    if '--hide' in argv:
        mode = 'hide'
    elif '--show' in argv:
        mode = 'show'
    names = []
    for tok in names_from(argv):
        if os.path.exists(tok):
            d = json.load(open(tok, encoding='utf-8'))
            if isinstance(d, dict):
                d = d.get('hide') or d.get('names') or []
            names.extend([x for x in d if x])
        else:
            names.extend([x for x in tok.split(',') if x])
    names = list(dict.fromkeys(names))
    if not names:
        print('ERR|no_names')
        return 1
    bad = 0
    for name in names:
        go, r = find_go(name)
        if not go:
            print('MISS|%s|not_found' % name)
            bad += 1
            continue
        before = active(go)
        if mode == 'list':
            print('FOUND|%s|go=%x|active=%s' % (name, go, before))
            continue
        want = mode == 'hide'
        r2 = set_active(go, not want)
        after = active(go)
        # agent 的 bool 回执有两种口径：`True/False`（字符串）与 `1/0`（数值）——两都认
        truthy = ('True', '1', 'true')
        falsy = ('False', '0', 'false')
        good = (r2.get('exc') == '0x0') and (
            (after in falsy) if want else (after in truthy))
        print('%s|%s|go=%x|%s -> %s|exc=%s'
              % ('OK' if good else 'FAIL', name, go, before, after, r2.get('exc', '-')))
        if not good:
            bad += 1
    print('DONE|mode=%s|names=%d|bad=%d' % (mode, len(names), bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
