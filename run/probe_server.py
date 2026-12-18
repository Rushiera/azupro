# -*- coding: utf-8 -*-
"""本地账号探针 v5：get-auth/user-login 返回最大兼容信封 + 身份字段变体（穷举命中）。"""
import json
import os
import datetime
import hashlib
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\probe_requests.jsonl"
LOG_ROT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\probe_requests.1.jsonl"
LOG_MAX = 64 * 1024 * 1024   # 2026-12-14：单文件上限 64 MB，超出即轮转（历史：单文件涨到 504 MB，把 QualityCheck / 兜底仓提交拦死）
os.makedirs(os.path.dirname(LOG), exist_ok=True)


def rotate_log():
    """满 64 MB 就把现役改名成 .1（只留一代）——日志是流水不是判据源，不设归档。"""
    try:
        if os.path.getsize(LOG) >= LOG_MAX:
            os.replace(LOG, LOG_ROT)
    except OSError:
        pass

IDENT = {
    "OpenID": "local-admin", "OpenId": "local-admin", "openid": "local-admin",
    "open_id": "local-admin", "OpenID2": "local-admin",
    "UID": "10001", "Uid": "10001", "uid": "10001",
    "ID": "10001", "UID2": "10001", "PID": "10001",
    "State": 1, "RegChannel": "pc", "TransCode": "local",
    "DeviceID": "7a5bc7a0b37a206b7c6d322ab8d6e0cdddfa858c",
    "CreatedAt": "2026-01-01T00:00:00Z", "Birthday": "2000-01-01",
    "UserID": "10001", "UserId": "10001", "user_id": "10001",
    "PlayerID": "10001", "player_id": "10001",
    "Token": "local-token", "token": "local-token",
    "AccessToken": "local-token", "access_token": "local-token", "Access_Token": "local-token",
    "UserName": "admin", "Username": "admin", "username": "admin",
    "user_name": "admin", "NickName": "admin", "Nickname": "admin",
    "nickname": "admin", "Name": "admin", "name": "admin",
    "Secret": "local-secret", "secret": "local-secret",
    "Session": "local-session", "session": "local-session",
    "SessionId": "local-session", "session_id": "local-session",
    "Auth": "local-auth", "AuthCode": "local-auth", "auth": "local-auth",
    "auth_code": "local-auth", "authCode": "local-auth",
    "Type": "yostar", "type": "yostar",
    "CheckAccount": 1, "checkAccount": 1, "check_account": 1,
}


def mk(extra=None):
    d = dict(IDENT)
    if extra:
        d.update(extra)
    # 用户对象 / 用户信息对象（部分 SDK 会取 data.user）
    user = dict(d)
    payload = {
        # 小写信封
        "code": 0, "msg": "", "message": "",
        "data": d, "DATA": d,
        "result": d, "Result": d,
        "user": user, "User": user,
        "userInfo": user, "UserInfo": user,
        # 大写信封
        "Code": 0, "Msg": "", "Message": "",
        "Data": d, "R_CODE": 0, "R_MSG": "", "R_DATA": d,
        "ResultCode": 0, "ErrorCode": 0, "ErrorMessage": "",
        # 成功标志
        "ok": True, "success": True, "Success": True, "error": None,
        # 身份字段平铺
        **d,
    }
    payload.update(d)
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


R_SEND = mk({"expire": 300})
R_AUTH = mk()
R_LOGIN = mk()

# quick-login / user-detail：按 YoStar SDK 的 IL2CPP 元数据实读字段与类型构造——
#   ResponseResult<T> { code:int, msg:string, data:T }
#   LoginEntity      { Code:int, Msg:string, Data:Login }
#   Login            { IsNew:int, AgeVerifyMethod:int, UserInfo:UserInfo, Yostar:LoginYostar,
#                      UID2:long, Token:string, DEFAULT:string, ICON_SIZE:string, SORT:List<string> }
#   UserInfo         { ID:string, UID2:long, PID:string, Token:string, Birthday:string,
#                      RegChannel:string, TransCode:string, State:long, DeviceID:string, CreatedAt:long }
# 🔴 CreatedAt 是 Int64（epoch 秒）：写成 ISO 串会让整包反序列化失败 → Data=null → DealUserInfo NRE。
_USERINFO = {
    "ID": "10001", "UID2": 10001, "PID": "JP-AZUPRO", "Token": "local-token",
    "Birthday": "2000-01-01", "RegChannel": "pc", "TransCode": "local",
    "State": 1, "DeviceID": "7a5bc7a0b37a206b7c6d322ab8d6e0cdddfa858c",
    "CreatedAt": 1767225600,
}
_LOGIN_DATA = {
    "IsNew": 0, "AgeVerifyMethod": 0, "UID2": 10001, "Token": "local-token",
    "DEFAULT": "", "ICON_SIZE": "", "SORT": [], "UserInfo": _USERINFO,
}
R_QUICKLOGIN = json.dumps(
    {
        "code": 0, "msg": "", "data": _LOGIN_DATA,
        "Code": 0, "Msg": "", "Data": _LOGIN_DATA,
        "R_CODE": 0, "R_MSG": "",
        "LOGIN_UID": "10001", "LOGIN_UID_2": "10001", "LOGIN_TOKEN": "local-token",
        "LOGIN_NAME": "admin", "LOGIN_PLATFORM": 1,
    },
    ensure_ascii=False,
).encode("utf-8")
R_DETAIL = R_QUICKLOGIN
PATCH_CORE = {
    "code": 0,
    "msg": "",
    "success": True,
    "versionType": 0,
    "isWhite": True,
    "isShowAll": True,
    "whiteUser": True,
    "whiteAccount": "admin@local.com",
    "whiteAccounts": ["admin@local.com"],
    "whiteUuId": "7a5bc7a0b37a206b7c6d322ab8d6e0cdddfa858c",
    "whiteUuIds": ["7a5bc7a0b37a206b7c6d322ab8d6e0cdddfa858c"],
    "appVer": "1.0.0.16",
    "latestVer": "1.0.0.16",
    "nowVersion": "1.0.0.16",
    "newVersion": "1.0.0.16",
    "version": "1.0.0.16",
    "hotVersion": "3075915.3075915.3075915.3075915.3075915",
    "pkgUrl": "",
    "patchList": [],
    "serverList": [],
    "hotHistoryList": [],
    "forceUpdate": False,
    "packageIsClose": False,
    "PackageIsClose": False,
}
SLOT_VERSION = {
    "versionType": "LineRelease",
    "isWhite": True,
    "isShowAll": True,
    "version": "1.0.0.16",
    "appVer": "1.0.0.16",
    "latestVer": "1.0.0.16",
    "hotVersion": "3075915.3075915.3075915.3075915.3075915",
    "pkgUrl": "",
    "patchList": [],
    "forceUpdate": False,
    "packageIsClose": False,
}
NOW = int(datetime.datetime.now().timestamp())

# 水印三件套 A/B 开关（todo #79 · 2026-12-04）：
# `/patch` 应答的 `waterMark{}` 会被客户端写进 `InfoManager.m_waterMaskAccessKeyId /
# AccessKeySecret / Url`（实例偏移 +344/+352/+360），而进场景投递器 `sub_185FBF0A0`
# 在 PC 上要求三者**非空**，否则走 FAIL 出口（`F-推理现场/2026-12-04_infomanager-watermask-gate/`）。
# 开关：本目录 `patch_watermark.json` 存在 → 取其 accessKeyId / accessKeySecret / url；
#       不存在 → 维持原状（三项空串）。改文件后需重启本进程（模块级常量）。
WM_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "patch_watermark.json")
WATERMARK = {"accessKeyId": "", "accessKeySecret": "", "url": ""}
try:
    with open(WM_FILE, "r", encoding="utf-8") as _wm:
        WATERMARK.update(json.load(_wm))
    print("waterMark loaded from patch_watermark.json:", WATERMARK)
except FileNotFoundError:
    pass
except Exception as _e:
    print("waterMark load failed:", _e)

SERVER_INFO = {
    "name": "prd",
    "type": 4,
    "addr": "127.0.0.1",
    "port": 32001,
    "bakGate": "[]",
    "state": 0,
    "version": "",
    "tag": "2001",
    "tls": False,
    "desc": "local",
    "timestamp": NOW,
    "pay": "",
    "id": 9362,
    "zoneId": 908,
    "clientLog": "http://127.0.0.1:8443/client-log-azurpromilia-jp--------",
    "clientLogBurst": "1,2,500",
    "hotTag": 1,
}
R_PATCH = json.dumps(
    {
        "api": "PatchV1",
        "data": {
            "status": 4,
            "pkgUrl": "https://azurpromilia.jp/PCdownload",
            "zoneId": 908,
            "buildPipe": 1,
            "jobName": "P3.Daily.PC.JP.OB1.0.Release",
            "version": "1.0.0.16",
            "waterMark": WATERMARK,
            "serverSlots": {"releaseServer": {"serverInfo": [SERVER_INFO]}},
            "hotSlots": {"releaseHot": "3075915.3075915.3075915.3075915.3075915"},
            "returnAll": 0,
            "isWhite": 0,
            "isForceHot": False,
        },
        "code": 0,
        "message": "OK",
        "extra": "",
        "timestamp": NOW,
    },
    ensure_ascii=False,
).encode("utf-8")


# ---------- 官方 JP /patch 巡检（2026-12-18 · 主理人：本地应答不变，启动时顺带问一次官方） ----------
# 客户端每次 /version-a/.../patch 都落到本地（重写 URL）；这里在回完本地 R_PATCH 之后，
# 后台线程再按官方签名（client_sign = sha256(body + launchSecret)）POST 一次官方 JP /patch：
#   · 有更新（official hot/version ≠ 本地）→ 只提醒（print + official_patch_update.json）+ 记录地址（patch URL / getcdn cdn）；
#   · 本地应答与后续流程完全不变（不下载、不卡）。
# 读：`run/official_patch_check.jsonl`（每次巡检一行）· `run/official_patch_update.json`（有更新时覆盖写）。
OFFICIAL_PATCH_URL = "https://version.azurpromilia.jp/version/client/v1_0/patch"
OFFICIAL_GETCDN_URL = "https://version.azurpromilia.jp/version/client/v1_0/getcdn"
RUN_DIR = os.path.dirname(os.path.abspath(__file__))
OFFICIAL_CHECK_LOG = os.path.join(RUN_DIR, "official_patch_check.jsonl")
OFFICIAL_UPDATE_FILE = os.path.join(RUN_DIR, "official_patch_update.json")
LOCAL_PATCH_HOT = "3075915.3075915.3075915.3075915.3075915"

# ---------- 2026-12-18 资源缺口下载（更新流 + 官方 CDN）----------
# 开关（都放在 run/ 下；文件不存在 = 旧行为）：
#   patch_hot_override.json  {"releaseHot": "<五段>"} → /patch 用其覆盖 hotSlots.releaseHot
#   official_manifests/<basename>  → /project-3/... 命中即 200 原样回（manifest / .hash）
#   probe_cdn_redirect.on          → 未命中的 /project-3/... .r 回 302 → 官方 JP CDN
#   probe_cdn_relay.on             → 未命中的 /project-3/... .r 由本进程中继官方 JP CDN
PATCH_HOT_OVERRIDE = os.path.join(RUN_DIR, "patch_hot_override.json")
OFFICIAL_DIR = os.path.join(RUN_DIR, "official_manifests")
CDN_REDIRECT_ON = os.path.join(RUN_DIR, "probe_cdn_redirect.on")
CDN_RELAY_ON = os.path.join(RUN_DIR, "probe_cdn_relay.on")
GAP_DL_LOG = os.path.join(RUN_DIR, "gap_dl_log.jsonl")
OFFICIAL_CDN = "https://pjs-static.azurpromilia.jp"


def _patch_body():
    """有 run/patch_hot_override.json 时覆盖 /patch 的 hotSlots.releaseHot（实验开关）。"""
    try:
        with open(PATCH_HOT_OVERRIDE, "r", encoding="utf-8") as f:
            ov = json.load(f).get("releaseHot")
        if ov:
            doc = json.loads(R_PATCH.decode("utf-8"))
            doc["data"]["hotSlots"]["releaseHot"] = ov
            return json.dumps(doc, ensure_ascii=False).encode("utf-8")
    except FileNotFoundError:
        pass
    except Exception as e:
        print("patch_hot_override failed:", repr(e))
    return R_PATCH
LOCAL_PATCH_VERSION = "1.0.0.16"
_LAST_OFFICIAL_PROBE = [0.0]   # 冷却（秒）：同一进程 300 s 内只查一次，游戏反复重登不刷屏


def _load_launch_secret():
    p = os.path.normpath(os.path.join(RUN_DIR, "..", "baseline", "appConfig.json"))
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f).get("launchSecret", "")


def _official_post(url, body_obj, secret):
    body = json.dumps(body_obj, ensure_ascii=False, separators=(",", ":"))
    sign = hashlib.sha256((body + secret).encode("utf-8")).hexdigest().lower()
    req = urllib.request.Request(url, data=body.encode("utf-8"))
    req.add_header("Content-Type", "application/json")
    req.add_header("client_sign", sign)
    req.add_header("User-Agent", "BestHTTP/2 v2.7.0")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def official_patch_probe():
    """向官方 JP /patch 问一次并比本地；有更新只提醒 + 记录地址（不改本地应答）。"""
    rec = {"t": datetime.datetime.now().isoformat(timespec="seconds"),
           "local_version": LOCAL_PATCH_VERSION, "local_hot": LOCAL_PATCH_HOT}
    try:
        secret = _load_launch_secret()
        ts = int(time.time())
        body = {"zoneId": 908, "buildPipe": 1, "channel": "alpha_debug",
                "jobName": "P3.Daily.PC.JP.OB1.0.Release",
                "version": LOCAL_PATCH_VERSION, "hotVersion": LOCAL_PATCH_HOT, "timestamp": ts,
                "udid": "7a5bc7a0b37a206b7c6d322ab8d6e0cdddfa858c", "account": "", "mac": None,
                "lang": "jp", "subchannel": "", "serverTag": 0}
        j = _official_post(OFFICIAL_PATCH_URL, body, secret)
        d = j.get("data") or {}
        off_hot = (d.get("hotSlots") or {}).get("releaseHot", "")
        off_ver = d.get("version", "")
        changed = (bool(off_hot) and off_hot != LOCAL_PATCH_HOT) or (bool(off_ver) and off_ver != LOCAL_PATCH_VERSION)
        rec.update({"ok": True, "official_version": off_ver, "official_releaseHot": off_hot, "changed": changed})
        if changed:
            try:
                cdn_body = {"zoneId": 908, "buildPipe": 1, "channel": None, "jobName": None,
                            "version": None, "hotVersion": None, "timestamp": 0, "udid": None,
                            "account": None, "mac": None, "lang": "jp", "subchannel": None, "serverTag": 0}
                cd = (_official_post(OFFICIAL_GETCDN_URL, cdn_body, secret).get("data") or {})
                rec["official_cdn"] = cd.get("cdn", "")
                rec["official_cdnBak"] = cd.get("cdnBak", [])
            except Exception as e:  # CDN 查不到不影响「有更新」提醒
                rec["cdn_err"] = repr(e)[:200]
            upd = {"detected_at": rec["t"], "official_version": off_ver, "official_releaseHot": off_hot,
                   "local_version": LOCAL_PATCH_VERSION, "local_hot": LOCAL_PATCH_HOT,
                   "official_patch": OFFICIAL_PATCH_URL, "official_cdn": rec.get("official_cdn", ""),
                   "note": "官方有更新（本地应答未改，仅提醒）。"}
            with open(OFFICIAL_UPDATE_FILE, "w", encoding="utf-8") as f:
                json.dump(upd, f, ensure_ascii=False)
            print("[OFFICIAL_PATCH] UPDATE: " + json.dumps(upd, ensure_ascii=False))
    except Exception as e:
        rec.update({"ok": False, "err": repr(e)[:300]})
    try:
        with open(OFFICIAL_CHECK_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _kick_official_probe():
    now = time.time()
    if now - _LAST_OFFICIAL_PROBE[0] < 300:
        return
    _LAST_OFFICIAL_PROBE[0] = now
    try:
        threading.Thread(target=official_patch_probe, daemon=True).start()
    except Exception:
        pass


R_CDN = json.dumps(
    {
        "api": "GetCdnV1",
        "data": {
            # 2026-12-03（todo #29）：CDN 指向本地——切断对 pjs-static.azurpromilia.jp 的依赖。
            # 官方 CDN 不可达时客户端会在 CDN 面等待/重试，是「启动进 gate 时快时慢」的嫌疑面。
            # 本地未实现 manifest 下发，/project-3/ 一律 404（见 H._reply），请求路径进 probe_requests.jsonl。
            "cdn": "http://127.0.0.1:8443/project-3/",
            "cdnBak": ["http://127.0.0.1:8443/project-3/"],
        },
        "code": 0,
        "message": "OK",
        "extra": "",
        "timestamp": NOW,
    },
    ensure_ascii=False,
).encode("utf-8")


# /getaccount（todo #96 · 2026-12-04）：离线资源分类开关。
# 形状两源：① `dump.cs` `GameLaunchResponse`(TypeDefIndex 44465) = { int code; string message;
#   long timestamp; string extra; GameLaunchResponseData data }，其 data.isOld 是 bool(+0x80)；
# ② LurukaPS `src/server.js:554`（`GetAccountV1`）回 `{…, isOld: true}`，源码注释：离线资源分类
#   走 `ResCheckManager 0x61EA310` 的原生失败回落 = 「老账号资源」。
# 本轮只动 isOld 一个变量（最小变量原则）；`pid` / `resHotUpdateVersion` 保持缺省。
R_ACCOUNT = json.dumps(
    {
        "api": "GetAccountV1",
        "code": 0,
        "message": "OK",
        "extra": "",
        "timestamp": NOW,
        "data": {"isOld": True},
    },
    ensure_ascii=False,
).encode("utf-8")


class H(BaseHTTPRequestHandler):
    # keep-alive：默认 HTTP/1.0 应答后关连接，客户端复用旧连接写失败（Request Failed: Unable to write data），
    # 表现为 patch 第三次请求偶发不来（#53 实验）。所有响应都带 Content-Length，可安全升 1.1。
    protocol_version = "HTTP/1.1"

    def _log(self):
        try:
            ln = int(self.headers.get("Content-Length") or 0)
        except Exception:
            ln = 0
        body = self.rfile.read(ln) if ln else b""
        rec = {
            "t": datetime.datetime.now().isoformat(timespec="milliseconds"),
            "method": self.command, "path": self.path,
            "headers": dict(self.headers),
            "body_len": len(body),
            "body_head": body[:4000].decode("latin-1", "replace"),
        }
        rotate_log()
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def _reply(self):
        rec = self._log()
        p = rec["path"]
        # CDN 面（todo #29）：本地不实现 manifest / 资源下发——一律 404，让客户端 CDN 层快速失败，
        # 而不是挂在外网超时上。请求路径全部进 probe_requests.jsonl，用于下一步补内容。
        if p.startswith("/project-3/"):
            self._project3(p)
            return
        if "/yostar/send-code" in p:
            body = R_SEND
        elif "/yostar/get-auth" in p:
            body = R_AUTH
        elif "/user/quick-login" in p:
            body = R_QUICKLOGIN
        elif "/user/detail" in p:
            body = R_DETAIL
        elif "/user/login" in p:
            body = R_LOGIN
        elif "/version-a/version/client/v1_0/patch" in p:
            body = _patch_body()
        elif "/version-a/version/client/v1_0/predownloadconf" in p:
            body = b"{}"
        elif "/version-a/version/client/v1_0/getcdn" in p:
            body = R_CDN
        elif "/version-a/version/client/v1_0/getaccount" in p:
            body = R_ACCOUNT
        else:
            body = mk()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        if "/version-a/version/client/v1_0/patch" in p:
            _kick_official_probe()

    def _gap_log(self, rec):
        rec["t"] = datetime.datetime.now().isoformat(timespec="milliseconds")
        try:
            with open(GAP_DL_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def _project3(self, p):
        """/project-3/...：本地 official_manifests 有就 200；否则 .r 走 302 / 中继；其余 404。"""
        base = os.path.basename(p.split("?")[0])
        local = os.path.join(OFFICIAL_DIR, base)
        if os.path.isfile(local):
            with open(local, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if base.endswith(".r") and os.path.exists(CDN_REDIRECT_ON):
            url = OFFICIAL_CDN + p
            self.send_response(302)
            self.send_header("Location", url)
            self.send_header("Content-Length", "0")
            self.end_headers()
            self._gap_log({"kind": "redirect", "name": base, "url": url})
            return
        if base.endswith(".r") and os.path.exists(CDN_RELAY_ON):
            self._relay_cdn(p, base)
            return
        self.send_response(404)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _relay_cdn(self, p, base):
        """把 /project-3/... 中继到官方 JP CDN（逐块写回；记 gap_dl_log.jsonl）。"""
        t0 = time.time()
        url = OFFICIAL_CDN + p
        sent = False
        got = 0
        total = 0
        err = ""
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "azurpro-probe-relay/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                total = int(r.headers.get("Content-Length") or 0)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(total))
                self.end_headers()
                sent = True
                while True:
                    chunk = r.read(262144)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    got += len(chunk)
        except Exception as e:
            err = repr(e)[:200]
            if not sent:
                try:
                    self.send_response(502)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                except Exception:
                    pass
        self._gap_log({"kind": "relay", "name": base, "url": url,
                       "status": (200 if sent and not err else 502),
                       "bytes": got, "content_length": total,
                       "ms": int((time.time() - t0) * 1000), "err": err})

    do_GET = _reply
    do_POST = _reply
    do_PUT = _reply

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("0.0.0.0", 8443), H).serve_forever()
