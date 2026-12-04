"""机器判据：改后 jp 列是否已变中文（进程内 invoke BuiltInLangStringUtility.Get）。

判据：Get("alert_title","jp") 返回 提醒 = 补丁生效；返回 警告/shiikake = 未生效。
只读注入面（POST 127.0.0.1:18781/cmd）。
"""
import json
import sys
import time
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

CMD = 'http://127.0.0.1:18781/cmd'
NS = 'Lens.Framework.Managers'
CLS = 'BuiltInLangStringUtility'


def post(o, timeout=8.0):
    req = urllib.request.Request(CMD, data=json.dumps(o).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def call(method, args, obj=''):
    try:
        post({'cmd': 'invoke', 'ns': NS, 'name': CLS, 'method': method, 'obj': obj, 'args': args})
    except Exception as exc:  # noqa: BLE001
        return 'invoke_err:%s' % exc
    for _ in range(300):
        try:
            t = post({'cmd': 'invout'})
        except Exception as exc:  # noqa: BLE001
            return 'invout_err:%s' % exc
        if t.startswith('OK ') and ('method=%s' % method) in t:
            return t
        if t.startswith('ERR'):
            return t
        time.sleep(0.02)
    return 'TIMEOUT'


def main():
    print('ping:', post({'cmd': 'ping'})[:120])
    for ns, cls in (('Lens.Gameplay.Utility', CLS),):
        for args in ('a', 'a|b', 'a|b|c'):
            try:
                post({'cmd': 'invoke', 'ns': ns, 'name': cls, 'method': 'NoSuchMethod', 'obj': '', 'args': args})
            except Exception as exc:  # noqa: BLE001
                print('invoke_err:%s' % exc)
                continue
            r = 'TIMEOUT'
            for _ in range(300):
                t = post({'cmd': 'invout'})
                if t.startswith('OK ') and 'method=NoSuchMethod' in t:
                    r = t
                    break
                if t.startswith('ERR'):
                    r = t
                    break
                time.sleep(0.02)
            print('argc-probe args=%-10s -> %s' % (args, r[:200]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
