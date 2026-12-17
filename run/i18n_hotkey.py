# -*- coding: utf-8 -*-
"""i18n_hotkey —— 日志式自动抓取 + 手动快捷键应用（她按键就把当前这一屏贴好）。

两件事：
  ① **自动抓取（日志式）**：每 `--period` 秒扫一遍屏上文本，把「含假名且还没翻」的串追加进
     `run/i18n_seen.jsonl`（去重、带首末次时间与次数）——她回头找我时我据此补齐。
  ② **快捷键应用**：她按键 → 「装 tick → 隐水印 → 热表 + 模式串应用」一套，边按边生效，不重启。

为什么要有 ②：live 层改的是内存实例，UI 重建就会掉；与其自动轮询（实测撞了三个墙），
不如由她「看到哪一屏，按一下」，一次性把那一屏贴好并留档。

判据（都落 `run/i18n_hotkey.log`，**回显命中的 VK** 是 `#171` 的判据）：
  `HOT|vk=0x??|ms=…|texts=n|hit=h|changed=c|miss=m|wm=w`   每次触发一行
  `KEY|vk=0x??|sc=0x??|NAME`                              `--probe`：她按哪个键就报哪个
  `GRAB|texts=n|untranslated=u|new=k`                      每轮自动抓取
  `ONCE|…`                                                 `--once` 跑一次就退（量延迟 / 验通道）

用法：
  py-run workspace:azupro/raw/azupro/run/i18n_hotkey.py                  # 常驻（proc-start 推荐）
  py-run workspace:azupro/raw/azupro/run/i18n_hotkey.py --once           # 跑一次就退（延迟 / 命中 / 漏网）
  py-run workspace:azupro/raw/azupro/run/i18n_hotkey.py --probe          # 按键识别模式（只报键，不应用）
  py-run workspace:azupro/raw/azupro/run/i18n_hotkey.py --vk 0xC0,0xBF   # 指定触发键（默认 6 键轮询）
  py-run workspace:azupro/raw/azupro/run/i18n_hotkey.py --report         # 未翻清单（按次数）
"""
import ctypes
import json
import os
import re
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ui_hide as UH    # noqa: E402
import i18n_live as IL  # noqa: E402
import wm_hide_all as WM  # noqa: E402

TABLE = os.path.join(HERE, 'i18n_live.json')
HIDE = os.path.join(HERE, 'ui_hide.json')
PATTERNS = os.path.join(HERE, 'i18n_patterns.json')
SEEN = os.path.join(HERE, 'i18n_seen.jsonl')
LOGF = os.path.join(HERE, 'i18n_hotkey.log')
PIDF = os.path.join(HERE, 'i18n_hotkey.pid')

KANA = re.compile(r'[\u3041-\u309f\u30a0-\u30ff\u30fc]')
CJK = re.compile(r'[\u4e00-\u9fff]')
user32 = ctypes.windll.user32

# 默认轮询的触发键：反引号/`~`、`/?`、`\|`、OEM_8、OEM_102、F8。
# 为什么要一组而不是一个（#171）：07:35:17 与 07:56:58 两次 HOT 都是 0xC0 触发的，
# 说明 0xC0 本身能读到；她后续「按了没反应」到底是按到别的键还是别的原因，
# 靠「一次按键回显一个 VK」把这件事一次定死，再收敛成单键。
VK_DEFAULT = [0xC0, 0xBF, 0xDC, 0xDF, 0xE2, 0x77]
VK_NAME = {
    0xC0: 'OEM_3(`~)', 0xBF: 'OEM_2(/?)', 0xDC: 'OEM_5(\\|)', 0xDF: 'OEM_8',
    0xDB: 'OEM_4([{)', 0xDD: 'OEM_6(]})', 0xBA: 'OEM_1(;:)', 0xBB: 'OEM_PLUS(=+)',
    0xBC: 'OEM_COMMA(,<)', 0xBD: 'OEM_MINUS(-_)', 0xBE: 'OEM_PERIOD(.>)',
    0xC1: 'OEM_AX', 0xDE: 'OEM_6\'', 0xE2: 'OEM_102(<>)',
    0x77: 'F8', 0x70: 'F1', 0x71: 'F2', 0x72: 'F3', 0x73: 'F4', 0x74: 'F5',
    0x75: 'F6', 0x76: 'F7', 0x78: 'F9', 0x79: 'F10', 0x7A: 'F11', 0x7B: 'F12',
    0x2D: 'INSERT', 0x2E: 'DELETE', 0x24: 'HOME', 0x23: 'END', 0x21: 'PRIOR',
    0x22: 'NEXT', 0x13: 'PAUSE', 0x91: 'SCROLL',
}
# `--probe` 时不报的键：字母/数字（会被游戏移动键刷屏）、修饰键、空格回车等常用键。
PROBE_SKIP = set(range(0x30, 0x3A)) | set(range(0x41, 0x5B)) | {
    0x01, 0x02, 0x03, 0x04, 0x05, 0x06,
    0x08, 0x09, 0x0D, 0x10, 0x11, 0x12, 0x14, 0x15, 0x20,
    0x25, 0x26, 0x27, 0x28, 0x5B, 0x5C, 0x5D, 0x60, 0x61, 0x62,
    0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x6B, 0x6C,
    0x6D, 0x6E, 0x6F, 0x90, 0x91, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5,
}

try:
    user32.MapVirtualKeyW.restype = ctypes.c_uint
    user32.MapVirtualKeyW.argtypes = [ctypes.c_uint, ctypes.c_uint]
except Exception:
    pass


def vk_name(vk):
    return VK_NAME.get(vk, 'VK_%02X' % vk)


def key_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def scan_code(vk):
    try:
        return int(user32.MapVirtualKeyW(vk, 0)) & 0xFF
    except Exception:
        return 0


def tb():
    """异常摘要（压成一行）——给日志用：单次异常不结束常驻进程。"""
    return traceback.format_exc().replace('\n', ' | ')[:900]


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


def load_patterns():
    try:
        return [p for p in json.load(open(PATTERNS, encoding='utf-8')) if p.get('re')]
    except Exception:
        return []


def is_translated(s, table, vals=None):
    """已经翻过的判定——规则单点在 `i18n_live.looks_translated`（热表命中 / 值集合 / 剥标签 / `中文（日文）`）。"""
    return IL.looks_translated(s, table, vals)


def record(items, table, tag):
    """把未翻串追加进 seen（去重计数）。返回 (未翻条数, 本轮新增条数)。"""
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


def apply_screen(table, pats=None, do_hide=True):
    """装 tick（如未装）→ 隐水印 → 热表 + 模式串**一次批量**改完。

    返回 dict（texts / hit / changed / miss / miss0 / wm / items）或 None（agent 不回话）。
    `miss` = 屏上含假名、既不在热表也不被模式覆盖的串数——**这才是「按了没反应」的量化口径**。
    """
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
    # 🔴 写前硬闸（2026-12-11 事故的结构补偿）：tick 装不上 = 没有主线程消费点，
    # 此时任何 hide / DoString 都从 HTTP 线程写 Unity → Lua 栈溢出崩（H-本地化面 §18.3）。
    # 历史：`i18n_hotkey.py` 在游戏起动瞬间（Main 场景未到、mainhook 装不上）仍继续写，崩了两次。
    # 判据：这条闸让「装不上」变成一次 ABORT 日志，而不是一次崩溃。
    if not UH.ready()[0]:
        return {'texts': 0, 'hit': 0, 'changed': 0, 'miss': 0, 'miss0': [],
                'wm': 0, 'items': [], 'abort': 'no_main_thread',
                'hide_ms': 0, 'scan_ms': 0, 'apply_ms': 0}
    hid = 0
    t_hide = time.time()
    try:
        d = json.load(open(HIDE, encoding='utf-8'))
        names = d.get('hide') if isinstance(d, dict) else d
    except Exception:
        names = []
    if do_hide:
        for name in names or []:
            # `wait=0.6`：已隐藏时 `GameObject.Find` 回 null，旧默认 2 s 的等待纯属白等
            # （实测一次 fire 2518 ms 里约 2 s 耗在这里）
            go, _ = UH.find_go(name, wait=0.6)
            if go:
                UH.set_active(go, False)
                hid += 1
        # 每 10 轮补一次全量（`Find` 只回**第一个激活**的同名对象——实测有 3 份 `[WaterMark]`，
        # 换页 / 切场景新建的实例只有 includeInactive+Resources 那一路捡得到；todo #179）。
        apply_screen.n = getattr(apply_screen, 'n', 0) + 1
        if apply_screen.n % 10 == 1:
            r = WM.hide_all(wait=1.5)
            if r and 'hid=' in r and 'hid=0' not in r:
                print('WM_ALL|%s' % r)
    hide_ms = int((time.time() - t_hide) * 1000)
    t_scan = time.time()
    items = IL.scan()
    scan_ms = int((time.time() - t_scan) * 1000)
    if items is None:
        return None
    if pats is None:
        pats = load_patterns()
    pairs, miss = IL.build_pairs(items, table, pats)
    t_apply = time.time()
    changed = IL.set_many(pairs) if pairs else 0
    apply_ms = int((time.time() - t_apply) * 1000)
    return {'texts': len(items), 'hit': len(pairs), 'changed': changed,
            'miss': len(miss), 'miss0': miss[:3], 'wm': hid, 'items': items,
            'hide_ms': hide_ms, 'scan_ms': scan_ms, 'apply_ms': apply_ms}


def _pmatch(p, s):
    try:
        return bool(re.match(p['re'], s))
    except Exception:
        return False


def fmt_result(res, ms):
    if res is None:
        return 'agent_down|ms=%d' % ms
    if res.get('abort'):
        return 'ABORT|%s|ms=%d' % (res['abort'], ms)
    tail = ''
    if res['miss0']:
        tail = '|miss0=' + json.dumps(res['miss0'], ensure_ascii=False)
    return ('ms=%d|texts=%d|hit=%d|changed=%d|miss=%d|wm=%d|hide=%d|scan=%d|apply=%d%s'
            % (ms, res['texts'], res['hit'], res['changed'], res['miss'], res['wm'],
               res.get('hide_ms', -1), res.get('scan_ms', -1), res.get('apply_ms', -1), tail))


def fire(vk, table, burst=3):
    """一次按键：先应用，再在 ~2 s 内补贴 `burst` 轮。

    为什么要补贴（2026-12-10 她实测「按了没反应、过一会儿又有」）：页面正在重建时，
    我们帖到的是**旧实例**，新实例还没生成；补贴几轮才能贴到重建后的对象。
    判据：`HOTB` 行的 `changed>0` 就是「这一轮有新对象需要贴」；`hit=0` 即页面已稳定，提前收。
    """
    res = None
    for i in range(1 + burst):
        if i:
            time.sleep(0.7)
        t0 = time.time()
        r = apply_screen(table, do_hide=(i == 0))
        ms = int((time.time() - t0) * 1000)
        if i == 0:
            res = r
            say('HOT|vk=0x%02X|%s|%s' % (vk, vk_name(vk), fmt_result(r, ms)))
        else:
            say('HOTB|round=%d|%s' % (i, fmt_result(r, ms)))
        if r is None:
            break
        if i and not r['hit']:
            break
    if res:
        unt, new = record(res['items'], table, 'hotkey')
        say('GRAB|texts=%d|untranslated=%d|new=%d' % (len(res['items']), unt, new))
    return res


def probe():
    """按键识别：轮询 0x08..0xFE（跳过字母数字与修饰键），按哪个键就报哪个。"""
    say('PROBE|start|range=0x08..0xFE|skip=letters/digits/modifiers')
    prev = {}
    while True:
        try:
            for vk in range(0x08, 0x100):
                if vk in PROBE_SKIP:
                    continue
                d = key_down(vk)
                if d and not prev.get(vk):
                    say('KEY|vk=0x%02X|sc=0x%02X|%s' % (vk, scan_code(vk), vk_name(vk)))
                prev[vk] = d
            time.sleep(0.03)
        except KeyboardInterrupt:
            break
        except Exception as exc:
            say('ERR|%r' % (exc,))
            time.sleep(1.0)
    say('PROBE|stop')
    return 0


def parse_vks(argv):
    if '--vk' not in argv:
        return list(VK_DEFAULT)
    raw = argv[argv.index('--vk') + 1]
    vks = []
    for part in raw.split(','):
        part = part.strip()
        if not part:
            continue
        try:
            vks.append(int(part, 0))
        except ValueError:
            continue
    return vks or list(VK_DEFAULT)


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
    pats = load_patterns()

    def covered(s):
        if is_translated(s, table, vals):
            return True
        return any(_pmatch(p, s) for p in pats)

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
    if IL.game_form() == 'cn':
        say('SKIP|form=cn|国服自带中文，不做翻译')
        return 0
    if '--report' in argv:
        return report()
    if '--selftest' in argv:
        table = load_table()
        t0 = time.time()
        res = apply_screen(table)
        ms = int((time.time() - t0) * 1000)
        print('SELFTEST|%s' % fmt_result(res, ms))
        return 0
    if '--once' in argv:
        table = load_table()
        t0 = time.time()
        res = apply_screen(table)
        ms = int((time.time() - t0) * 1000)
        line = 'ONCE|%s' % fmt_result(res, ms)
        say(line)
        if res:
            unt, new = record(res['items'], table, 'once')
            say('GRAB|texts=%d|untranslated=%d|new=%d' % (len(res['items']), unt, new))
        return 0
    if '--probe' in argv:
        if not claim_pid():
            return 0
        try:
            return probe()
        finally:
            release_pid()
    period = 15.0
    if '--period' in argv:
        period = float(argv[argv.index('--period') + 1])
    vks = parse_vks(argv)
    auto = '--no-auto' not in argv
    ap = 2.5
    if '--apply-period' in argv:
        ap = float(argv[argv.index('--apply-period') + 1])
    if not claim_pid():
        return 0
    say('START|pid=%d|vk=%s|period=%.0fs|apply=%.1fs|auto=%s'
        % (os.getpid(), ','.join('0x%02X' % v for v in vks), period, ap, auto))
    last_auto = 0.0
    last_apply = 0.0
    prev = {}
    try:
        while True:
            # 边沿两条腿：`GetAsyncKeyState` 的**低位**（自上次调用以来按过，会锁存）+ 高位（当前按住）。
            # 只用高位时，一次按键若落在 auto-grab 的 `scan()`（≈150–400 ms）里会整次漏掉 ——
            # 那正是「按了没反应」里最难查的一类（`#171`）。
            fired = []
            for vk in vks:
                st = user32.GetAsyncKeyState(vk)
                latched = bool(st & 0x0001)
                held = bool(st & 0x8000)
                if latched or (held and not prev.get(vk)):
                    fired.append(vk)
                prev[vk] = held
            for vk in fired:
                try:
                    fire(vk, load_table())
                except Exception:
                    say('ERR|fire|' + tb())
            if auto and time.time() - last_apply >= ap:
                last_apply = time.time()
                try:
                    table = load_table()
                    r = apply_screen(table, do_hide=False)
                    if r and r['hit']:
                        say('WATCH|texts=%d|hit=%d|changed=%d|miss=%d'
                            % (r['texts'], r['hit'], r['changed'], r['miss']))
                    if r and time.time() - last_auto >= period:
                        last_auto = time.time()
                        unt, new = record(r['items'], table, 'auto')
                        say('GRAB|texts=%d|untranslated=%d|new=%d'
                            % (len(r['items']), unt, new))
                except Exception:
                    say('ERR|watch|' + tb())
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    except Exception:
        say('FATAL|' + tb())
    finally:
        say('STOP|pid=%d' % os.getpid())
        release_pid()
    return 0


def claim_pid():
    """单实例：已有活进程就不启动（旧版这里直接杀，现改为拒绝并报旧 pid）。"""
    if os.path.exists(PIDF):
        try:
            old = int(open(PIDF, encoding='utf-8').read().strip() or 0)
        except Exception:
            old = 0
        if old:
            try:
                os.kill(old, 0)
                say('ALREADY_RUNNING|pid=%d' % old)
                return False
            except OSError:
                pass
    open(PIDF, 'w', encoding='utf-8').write(str(os.getpid()))
    return True


def release_pid():
    try:
        os.remove(PIDF)
    except Exception:
        pass


if __name__ == '__main__':
    sys.exit(main())
