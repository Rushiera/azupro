# -*- coding: utf-8 -*-
"""探针 k70：场景闸 Check(102) 实读 + 登录链 a1 观测（todo #68 / #71 的运行时半）。

与 `probe.py` 的分工：probe.py 管 KCP 收包口径（rxPkts / 实例 / poke）；
本探针管 **登录链的托管面**：静态字段（LoginManager 状态）、UI 组件实例（Button.onClick 可程序化触发）、
gate 事件计数（四帧是否发出）、客户端日志段（DealGameEnter 之后走了哪个分支）。

用法
  py-run workspace:azupro/raw/azupro/run/probe_k70.py --tag k70 --actions "wait_agent,wait_engine,statics:Lens.Gameplay.Login/LoginManager"
  py-run workspace:azupro/raw/azupro/run/probe_k70.py --tag k70b --actions "scan:Check,scan:Open,find:UnityEngine.UI/Button/"

动作（逗号分隔；参数用 ':' 追加，'/' 分段）
  wait_agent[:秒]          等 18781 就绪（默认 420）
  wait_engine[:秒]         等新 MJLog（创建时刻 > 启动时刻）出现 pagePlatformLogin
  statics:<ns>/<name>      读类的全部静态字段
  fields:<ns>/<name>       读类的实例字段表
  getfield:<ns>/<name>/<field>     读静态字段单值
  scan:<keyword>[:limit]   scan 类（大小写不敏感）
  methods:<ns>/<name>      列方法（含 RVA）
  find:<ns>/<name>/<filter>        列场景内组件实例（Unity UI 自动化入口）
  invoke:<ns>/<name>/<method>[:args[:obj]]   异步调用 + 轮询 invout
  gate[:n]                 抓 gate 日志尾部 n 行 + ev 计数
  log[:n]                  抓客户端日志新增 n 行
  sleep:秒
  mark:<note>              写一条带 note 的事件（分段用）

输出 run/<tag>_probe.jsonl（事件名兼容 round.py report 的 s/verdict 之外的自定义事件）
判据：每个动作只记「读到什么 / 没读到 + 缺什么」；**不把推断写成实读**（G-观测面 §六-3）。
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
CLIENT_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"

T0 = time.time()
F = None
GATE_LOG = None


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    F.write(json.dumps(o, ensure_ascii=False) + "\n")
    F.flush()


def post_json(obj, timeout=20.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:300]}


def get_root(timeout=2.0):
    with urllib.request.urlopen(AGENT + "/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def new_log(not_before):
    best = None
    try:
        for n in os.listdir(CLIENT_DIR):
            if not n.startswith("MJLog_"):
                continue
            p = os.path.join(CLIENT_DIR, n)
            c = os.path.getctime(p)
            if c > not_before and (best is None or c > best[0]):
                best = (c, p)
    except Exception:
        return None
    return best[1] if best else None


def log_tail(path, off):
    try:
        with open(path, "rb") as f:
            f.seek(off)
            b = f.read()
        return b.decode("utf-8", "replace"), off + len(b)
    except Exception:
        return "", off


class Ctx:
    def __init__(self):
        self.log_path = None
        self.log_off = 0


# ---------- 动作 ----------

def a_wait_agent(c, arg):
    dl = time.time() + float(arg or 420)
    while time.time() < dl:
        try:
            info = get_root(1.5)
            rec("agent_up", pid=info.get("pid"), ga=info.get("game_assembly"))
            return True
        except Exception:
            time.sleep(0.5)
    rec("fail", why="agent_not_up")
    return False


def a_wait_engine(c, arg):
    dl = time.time() + float(arg or 420)
    while time.time() < dl:
        p = new_log(T0)
        if p:
            try:
                with open(p, "r", encoding="utf-8", errors="replace") as f:
                    txt = f.read()
            except Exception:
                txt = ""
            if "pagePlatformLogin" in txt:
                c.log_path = p
                c.log_off = 0
                rec("platform_login", path=p, size=len(txt))
                return True
        time.sleep(1.0)
    rec("fail", why="platform_login_timeout")
    return False


def _split(arg):
    return (arg or "").split("/")


def a_statics(c, arg):
    p = _split(arg)
    if len(p) < 2:
        rec("fail", why="bad_arg_statics")
        return True
    try:
        o = post_json({"cmd": "statics", "ns": p[0], "name": p[1]})
    except Exception as e:
        rec("statics", ns=p[0], name=p[1], err=str(e))
        return True
    rec("statics", ns=p[0], name=p[1], raw=o)
    return True


def a_fields(c, arg):
    p = _split(arg)
    if len(p) < 2:
        rec("fail", why="bad_arg_fields")
        return True
    try:
        o = post_json({"cmd": "fields", "ns": p[0], "name": p[1]})
    except Exception as e:
        rec("fields", ns=p[0], name=p[1], err=str(e))
        return True
    rec("fields", ns=p[0], name=p[1], raw=o)
    return True


def a_getfield(c, arg):
    p = _split(arg)
    if len(p) < 3:
        rec("fail", why="bad_arg_getfield")
        return True
    try:
        o = post_json({"cmd": "getfield", "ns": p[0], "name": p[1],
                       "field": p[2], "obj": p[3] if len(p) > 3 else ""})
    except Exception as e:
        rec("getfield", field=p[2], err=str(e))
        return True
    rec("getfield", ns=p[0], name=p[1], field=p[2], value=o.get("value"),
        type=o.get("type"), err=o.get("error"))
    return True


def a_scan(c, arg):
    p = (arg or "").split(":")
    kw = p[0]
    lim = int(p[1]) if len(p) > 1 and p[1].isdigit() else 60
    try:
        o = post_json({"cmd": "scan", "keyword": kw, "limit": lim}, timeout=60.0)
    except Exception as e:
        rec("scan", keyword=kw, err=str(e))
        return True
    items = o.get("items") or []
    rec("scan", keyword=kw, count=o.get("count"), shown=len(items),
        names=[(it.get("cls") or it.get("name")) for it in items[:40]])
    return True


def a_methods(c, arg):
    p = _split(arg)
    try:
        o = post_json({"cmd": "methods", "ns": p[0], "name": p[1] if len(p) > 1 else ""}, timeout=60.0)
    except Exception as e:
        rec("methods", ns=p[0], err=str(e))
        return True
    rec("methods", ns=p[0], name=p[1] if len(p) > 1 else "", raw=o)
    return True


def a_find(c, arg):
    p = _split(arg)
    ns = p[0] if p else "UnityEngine.UI"
    name = p[1] if len(p) > 1 else "Button"
    flt = p[2] if len(p) > 2 else ""
    try:
        o = post_json({"cmd": "find", "ns": ns, "name": name, "filter": flt}, timeout=60.0)
    except Exception as e:
        rec("find", ns=ns, name=name, filter=flt, err=str(e))
        return True
    rec("find", ns=ns, name=name, filter=flt, raw=o)
    return True


def a_invoke(c, arg):
    p = (arg or "").split(":")
    np_ = _split(p[0])
    args = p[1] if len(p) > 1 else ""
    obj = p[2] if len(p) > 2 else ""
    body = {"cmd": "invoke", "ns": np_[0], "name": np_[1] if len(np_) > 1 else "",
            "method": np_[2] if len(np_) > 2 else "", "args": args, "obj": obj}
    try:
        post_json(body, timeout=15.0)
    except Exception as e:
        rec("invoke", method=body["method"], err=str(e))
        return True
    dl = time.time() + 15
    out = None
    while time.time() < dl:
        time.sleep(0.2)
        try:
            out = post_json({"cmd": "invout"}, timeout=10.0)
        except Exception:
            continue
        if isinstance(out, dict) and "raw" in out:
            continue
        s = json.dumps(out, ensure_ascii=False)
        if s and "running" not in s:
            break
    rec("invoke", ns=body["ns"], name=body["name"], method=body["method"],
        args=args, obj=obj, result=out)
    return True


def a_gate(c, arg):
    n = int(arg or 6)
    if not GATE_LOG or not os.path.exists(GATE_LOG):
        rec("gate_skip", why="no_gate_log", path=GATE_LOG)
        return True
    counts = {}
    last = []
    try:
        with open(GATE_LOG, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                ev = o.get("ev")
                counts[ev] = counts.get(ev, 0) + 1
                last.append(o)
    except Exception as e:
        rec("gate", err=str(e))
        return True
    tail = [{"ev": o.get("ev"), "t": o.get("t"),
             "msgId": o.get("msgId"), "len": o.get("len"), "frames": o.get("frames"),
             "peer": o.get("peer")} for o in last[-n:]]
    rec("gate", counts=counts, tail=tail)
    return True


def a_log(c, arg):
    n = int(arg or 20)
    if not c.log_path:
        p = new_log(T0 - 5)
        c.log_path = p
    if not c.log_path:
        rec("log_skip", why="no_log")
        return True
    txt, c.log_off = log_tail(c.log_path, c.log_off)
    lines = [x for x in txt.splitlines() if x.strip()]
    rec("client_log", path=c.log_path, lines=len(lines), tail=lines[-n:])
    return True


def a_mark(c, arg):
    rec("mark", note=arg or "")
    return True


def a_sleep(c, arg):
    time.sleep(float(arg or 1))
    return True


ACTS = {
    "wait_agent": a_wait_agent,
    "wait_engine": a_wait_engine,
    "statics": a_statics,
    "fields": a_fields,
    "getfield": a_getfield,
    "scan": a_scan,
    "methods": a_methods,
    "find": a_find,
    "invoke": a_invoke,
    "gate": a_gate,
    "log": a_log,
    "mark": a_mark,
    "sleep": a_sleep,
}


def main(argv):
    global F, GATE_LOG
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    tag = "k70"
    actions = "wait_agent,wait_engine,log:20"
    for i, a in enumerate(argv):
        if a == "--tag" and i + 1 < len(argv):
            tag = argv[i + 1]
        if a == "--actions" and i + 1 < len(argv):
            actions = argv[i + 1]
        if a == "--gate-log" and i + 1 < len(argv):
            GATE_LOG = os.path.abspath(argv[i + 1])
    if not GATE_LOG:
        cand = os.path.join(RUN, "gate_k70.jsonl")
        GATE_LOG = cand

    out = os.path.join(RUN, tag + "_probe.jsonl")
    F = open(out, "w", encoding="utf-8")
    rec("start", tag=tag, actions=actions, gate_log=GATE_LOG)
    print("probe %s → %s" % (tag, out))

    c = Ctx()
    for spec in actions.split(","):
        spec = spec.strip()
        if not spec:
            continue
        name, _, arg = spec.partition(":")
        fn = ACTS.get(name)
        if not fn:
            rec("fail", why="unknown_action", action=name)
            continue
        try:
            ok = fn(c, arg)
        except Exception as e:
            rec("fail", why="action_error", action=name, err=str(e))
            ok = False
        print("  %-28s %s" % (spec[:28], "ok" if ok else "stop"))
        if not ok:
            break
    rec("done")
    F.close()
    print("done → %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
