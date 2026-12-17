# -*- coding: utf-8 -*-
"""live_up —— 一条命令把「热层」全部就位（游戏起来后跑一次，不重启）。

三件事，按顺序：
  ① 主线程消费点：`mainstate.ready` 不为 1 时，装 `EventSystem.Update`（`void ()`，指针替换式，hits 会涨）
  ② 隐藏清单：`run/ui_hide.json` 里的 GameObject 全部 `SetActive(false)`（水印等非文本元素）
  ③ 翻译热表：`run/i18n_live.json` 里的 JP→译 应用到当前屏上所有 TMP 文本（中文（日文）形态）

为什么必须三件一起：
  - 没有 ①，②③ 从 HTTP 线程写 Unity 只会把 agent 与游戏一起崩（历史实测）；
  - ②③ 都是「当前实例化且激活」的对象 → 换页/重登后要重跑一次（这就是重载接口的意义）。

用法：
  py-run workspace:azupro/raw/azupro/run/live_up.py                 # 全量：tick + hide + i18n
  py-run workspace:azupro/raw/azupro/run/live_up.py --tick-only     # 只装/查主线程点
  py-run workspace:azupro/raw/azupro/run/live_up.py --no-tick       # 只应用两份清单
  py-run workspace:azupro/raw/azupro/run/live_up.py --json-hide <p> --json-i18n <p>

判据：`TICK|ready=1` + `HIDE|ok=n/bad=0` + `I18N|hit=n|changed=n`；任一步失败逐条打印，不静默。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))

import ui_hide as UH    # noqa: E402
import i18n_live as IL  # noqa: E402
import wm_hide_all as WM  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HIDE_JSON = os.path.join(HERE, 'ui_hide.json')
I18N_JSON = os.path.join(HERE, 'i18n_live.json')


def tick(wait_ms=600):
    ok, st = UH.ready()
    if ok:
        print('TICK|ready=1|already=1|%s' % json.dumps(st.get('slots', []), ensure_ascii=False))
        return True
    for ns, name, method in (
        ('UnityEngine.EventSystems', 'EventSystem', 'Update'),
        ('Lens.Framework.Managers', 'LuaManager', 'Update'),
    ):
        out = UH.cmd({'cmd': 'mainhook', 'ns': ns, 'name': name,
                      'method': method, 'wait_ms': wait_ms})
        print('TICK|try=%s.%s::%s|%s'
              % (ns, name, method, json.dumps(out, ensure_ascii=False)[:220]))
        if isinstance(out, dict) and out.get('ok'):
            ok2, st2 = UH.ready()
            if ok2:
                print('TICK|ready=1|hits=%s' % out.get('hits'))
                return True
    print('TICK|ready=0|全部候选点都没跑起来（hits 不涨）—— 换点或看 mainstate')
    return False


def apply_hide(path):
    items = []
    try:
        d = json.load(open(path, encoding='utf-8'))
        items = d.get('hide') if isinstance(d, dict) else d
    except Exception as exc:
        print('HIDE|json_error|%s' % exc)
        return False
    ok = 0
    bad = 0
    for name in items or []:
        go, _ = UH.find_go(name)
        if not go:
            # 已经隐藏过 = Find 找不到（Find 只看激活对象）→ 视为已达成，不算失败
            print('HIDE|skip_inactive_or_missing|%s' % name)
            continue
        r = UH.set_active(go, False)
        after = UH.active(go)
        if r.get('exc') == '0x0' and after in ('0', 'False', 'false'):
            ok += 1
            print('HIDE|OK|%s|go=%x' % (name, go))
        else:
            bad += 1
            print('HIDE|FAIL|%s|after=%s|exc=%s' % (name, after, r.get('exc', '-')))
    print('HIDE|ok=%d|bad=%d|total=%d' % (ok, bad, len(items or [])))
    # 补一刀全量：同名对象有多份实例（3 份 `[WaterMark]`），而 `GameObject.Find` 只回第一个激活的
    # → 逐名循环漏隐，这里用「场景内 includeInactive + Resources 资产面」两路合并补全。
    # 判据：`HIDE_ALL|tot=…hid=…err=`；hid=0 表示本来已全隐（幂等）。
    print('HIDE_ALL|%s' % WM.hide_all())
    return bad == 0


def apply_i18n(path):
    table = IL.load_json(path) if os.path.exists(path) else {}
    if not table:
        print('I18N|empty_table|%s' % path)
        return True
    items = IL.scan()
    if items is None:
        print('I18N|scan_failed')
        return False
    pairs, miss = IL.build_pairs(items, table)
    changed = IL.set_many(pairs) if pairs else 0
    print('I18N|texts=%d|table=%d|hit=%d|changed=%d|miss=%d'
          % (len(items), len(table), len(pairs), changed, len(miss)))
    return True


def main():
    argv = sys.argv[1:]
    hide_path = HIDE_JSON
    i18n_path = I18N_JSON
    for i, a in enumerate(argv):
        if a == '--json-hide' and i + 1 < len(argv):
            hide_path = argv[i + 1]
        if a == '--json-i18n' and i + 1 < len(argv):
            i18n_path = argv[i + 1]
    if '--tick-only' in argv:
        return 0 if tick() else 2
    if '--no-tick' not in argv:
        if not tick():
            print('ABORT|no_main_thread')
            return 2
    okh = apply_hide(hide_path)
    if IL.game_form() == 'cn':
        print('I18N|skip|form=cn|国服自带中文，不做翻译')
        oki = True
    else:
        oki = apply_i18n(i18n_path)
    return 0 if (okh and oki) else 1


if __name__ == '__main__':
    sys.exit(main())
