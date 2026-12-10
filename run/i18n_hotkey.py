# -*- coding: utf-8 -*-
"""i18n_hotkey —— 日志式自动抓取 + 手动快捷键应用（她按 ` 键就用当前这一屏）。

两件事：
  ① **自动抓取（日志式）**：每 `--period` 秒（默认 15）把屏上文本扫一遍，把「含假名且还没翻」的串
     追加进 `run/i18n_seen.jsonl`（去重、带首末次时间与次数）——她回头找我时我据此补齐。
  ② **快捷键应用**：她按 **反引号键 `**（VK_OEM_3 = 0xC0，中文输入法下显示成 `·`）时，
     立刻做「装 tick → 隐水印 → 热表应用」这一套（= live_up），再把这一屏的未翻串记一次。
     边按边生效，不重启。

为什么要有 ②：live 层改的是内存实例，UI 重建就会掉；与其自动轮询（实测撞了三个墙），
不如由她「看到哪一屏，按一下」，一次性把那一屏贴好并留档。

判据：
  `HOT|apply|texts=n|hit=h|changed=c|wm=w`  —— 每次按键一行
  `GRAB|texts=n|untranslated=u|new=k`       —— 每轮自动抓取一行
  未翻清单：`py-run workspace:azupro/run/i18n_hotkey.py --report`

用法：
  py-run workspace:azupro/run/i18n_hotkey.py                 # 常驻（proc-start 推荐）
  py-run workspace:azupro/run/i18n_hotkey.py --period 30     # 抓取间隔
  py-run workspace:azupro/run/i18n_hotkey.py --vk 0x77       # 换键（0x77 = F8）
  py-run workspace:azupro/run/i18n_hotkey.py --report        # 打印未翻清单（按次数）
"""
import ctypes
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ui_hide as UH    # noqa: E402
import i18n_live as IL  # noqa: E402

TABLE = os.path.join(HERE, 'i18n_live.json')
HIDE = os.path.join(HERE, 'ui_hide.json')
SEEN = os.path.join(HERE, 'i18n_seen.jsonl')
LOGF = os.path.join(HERE, 'i18n_hotkey.log')
PIDF = os.path.join(HERE, 'i18n_hotkey.pid')

KANA = re.compile(r'[\u3041-\u309f\u30a0-\u30ff\u30fc]')
CJK = re.compile(r'[\u4e00-\u9fff]')
user32 = ctypes.windll.user32


def say(msg):
    line = '%s %s' % (time.strftime('%m-%d %H:%M:%S'), msg)
    try:
        with open(LOGF, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass
    try:
        print(msg, flush=True)
    except Exception:
        pass


def load_table():
    try:
        return json.load(open(TABLE, encoding='utf-8'))
    except Exception:
        return {}


def is_translated(s, table, vals=None):
    """已经翻过的判定：命中热表 key，或**等于热表里的某个中文值**（`中文（日文）` 形态）。

    为什么用「值集合」而不是猜括号：`坐骑管理·长按（マウント管理（長押し））` 有嵌套括号，
    用 `rfind('（')` 切会把日文留在头部 → 误判成未翻（本轮实测误记了一条）。
    """
    if s in table:
        return True
    if vals is None:
        vals = set(table.values())
    if s in vals:
        return True
    i = s.find('（')
    if i > 0 and s.endswith('）'):
        head = s[:i]
        return (not KANA.search(head)) and bool(CJK.search(head))
    return False


def record(items, table, tag):
    """把未翻串追加进 seen（去重计数）。返回本轮新增条数。"""
    now = time.strftime('%Y-%m-%d %H:%M:%S')
    store = {}
    if os.path.exists(SEEN):
        for line in open(SEEN, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            store[d['text']] = d
    new = 0
    unt = []
    vals = set(table.values())
    for s in items:
        if not s or not KANA.search(s):
            continue
        if is_translated(s, table, vals):
            continue
        unt.append(s)
        d = store.get(s)
        if d:
            d['n'] = d.get('n', 1) + 1
            d['last'] = now
        else:
            store[s] = {'text': s, 'first': now, 'last': now, 'n': 1, 'tag': tag}
            new += 1
    with open(SEEN, 'w', encoding='utf-8') as f:
        for k in sorted(store):
            f.write(json.dumps(store[k], ensure_ascii=False) + '\n')
    return len(unt), new


def apply_screen(table):
    """装 tick（如未装）→ 隐水印 → 热表应用。返回 (changed, hid, texts)。"""
    ok, _st = UH.ready()
    if not ok:
        for ns, name, method in (
            ('UnityEngine.EventSystems', 'EventSystem', 'Update'),
            ('Lens.Framework.Managers', 'LuaManager', 'Update'),
        ):
            out = UH.cmd({'cmd': 'mainhook', 'ns': ns, 'name': name,
                          'method': method, 'wait_ms': 600})
            if isinstance(out, dict) and out.get('ok'):
                break
    hid = 0
    try:
        d = json.load(open(HIDE, encoding='utf-8'))
        names = d.get('hide') if isinstance(d, dict) else d
    except Exception:
        names = []
    for name in names or []:
        go, _ = UH.find_go(name)
        if go:
            UH.set_active(go, False)
            hid += 1
    items = IL.scan()
    if items is None:
        return -1, hid, 0
    hit = [s for s in items if s in table]
    changed = 0
    for s in hit:
        n = IL.set_one(s, table[s])
        if n > 0:
            changed += n
    return changed, hid, len(items)


def report():
    if not os.path.exists(SEEN):
        print('no seen file yet: %s' % SEEN)
        return 0
    rows = []
    for line in open(SEEN, encoding='utf-8'):
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    rows.sort(key=lambda d: -d.get('n', 1))
    table = load_table()
    vals = set(table.values())
    pats = []
    try:
        pats = [p for p in json.load(open(os.path.join(HERE, 'i18n_patterns.json'), encoding='utf-8'))
                if p.get('re')]
    except Exception:
        pass

    def covered(s):
        if is_translated(s, table, vals):
            return True
        for p in pats:
            try:
                if re.match(p['re'], s):
                    return True
            except Exception:
                continue
        return False

    todo = [d for d in rows if not covered(d['text'])]
    done = [d for d in rows if covered(d['text'])]
    print('SEEN|%d 条|待翻 %d|已覆盖 %d|%s' % (len(rows), len(todo), len(done), SEEN))
    for d in todo:
        print('  TODO n=%-3d first=%s  %r' % (d.get('n', 1), d.get('first', '')[:16], d['text']))
    for d in done[:10]:
        print('  OK   n=%-3d %r' % (d.get('n', 1), d['text'][:70]))
    return 0


def main():
    argv = sys.argv[1:]
    if '--report' in argv:
        return report()
    if '--selftest' in argv:
        table = load_table()
        changed, hid, texts = apply_screen(table)
        items = IL.scan() or []
        unt, new = record(items, table, 'selftest')
        print('SELFTEST|texts=%d|changed=%d|wm=%d|untranslated=%d|new=%d'
              % (texts, changed, hid, unt, new))
        return 0
    period = 15.0
    if '--period' in argv:
        period = float(argv[argv.index('--period') + 1])
    vk = 0xC0
    if '--vk' in argv:
        vk = int(argv[argv.index('--vk') + 1], 0)
    auto = '--no-auto' not in argv
    # 单实例
    if os.path.exists(PIDF):
        try:
            old = int(open(PIDF, encoding='utf-8').read().strip() or 0)
        except Exception:
            old = 0
        if old:
            try:
                os.kill(old, 0)
                say('ALREADY_RUNNING|pid=%d' % old)
                return 0
            except OSError:
                pass
    open(PIDF, 'w', encoding='utf-8').write(str(os.getpid()))
    say('START|pid=%d|vk=0x%X|period=%.0fs|auto=%s' % (os.getpid(), vk, period, auto))
    last_auto = 0.0
    prev_down = False
    while True:
        try:
            down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if down and not prev_down:
                table = load_table()
                changed, hid, texts = apply_screen(table)
                if changed < 0:
                    say('HOT|agent_down')
                else:
                    say('HOT|apply|texts=%d|hit=table|changed=%d|wm=%d' % (texts, changed, hid))
                    items = IL.scan() or []
                    unt, new = record(items, table, 'hotkey')
                    say('GRAB|texts=%d|untranslated=%d|new=%d' % (len(items), unt, new))
            prev_down = down
            if auto and time.time() - last_auto >= period:
                last_auto = time.time()
                table = load_table()
                items = IL.scan()
                if items:
                    unt, new = record(items, table, 'auto')
                    say('GRAB|texts=%d|untranslated=%d|new=%d' % (len(items), unt, new))
            time.sleep(0.05)
        except KeyboardInterrupt:
            break
        except Exception as exc:
            say('ERR|%r' % (exc,))
            time.sleep(1.0)
    say('STOP|pid=%d' % os.getpid())
    try:
        os.remove(PIDF)
    except Exception:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
