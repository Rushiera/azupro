#![allow(non_snake_case, non_upper_case_globals, clippy::all)]

//! azupro 段 2：`dwmapi.dll` 代理 + agent 线程 + 进程内 HTTP 命令面（127.0.0.1:18781）
//!
//! 已验证前置（2026-12-03）：dwmapi 真被 app-dir 命中（own_module 实锤）、ACE 不拦、
//! 游戏照常到 PatchSlot:OnPatchSuccess、il2cpp 四导出可解析。
//!
//! 本版新增：
//!   GET  /            → 状态（pid / 模块路径 / GA 基址 / il2cpp 就绪）
//!   POST /cmd         → {"cmd":"ping"|"state"|"il2cpp"}
//!   il2cpp 命令会真调 `il2cpp_domain_get` + `il2cpp_domain_get_assemblies`，
//!   返回 domain 指针与 assembly 数量——这是「进程内可调用 il2cpp」的消费点判据。

use std::ffi::c_void;
use std::io::{Read, Write};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::OnceLock;
use std::time::Instant;

type H = *mut c_void;
type F = *mut c_void;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn LoadLibraryW(n: *const u16) -> H;
    fn GetProcAddress(m: H, n: *const u8) -> F;
    fn GetModuleHandleW(n: *const u16) -> H;
    fn CreateThread(
        a: *mut c_void,
        s: usize,
        f: extern "system" fn(*mut c_void) -> u32,
        p: *mut c_void,
        fl: u32,
        id: *mut u32,
    ) -> *mut c_void;
    fn Sleep(ms: u32);
    fn GetCurrentProcessId() -> u32;
    fn GetModuleFileNameW(m: H, buf: *mut u16, n: u32) -> u32;
}

static SYS: OnceLock<usize> = OnceLock::new();
static GA_BASE: AtomicUsize = AtomicUsize::new(0);
static UP_BASE: AtomicUsize = AtomicUsize::new(0);
static START: OnceLock<Instant> = OnceLock::new();

fn sys32() -> H {
    let v = SYS.get_or_init(|| unsafe {
        let name: Vec<u16> = "C:\\Windows\\System32\\dwmapi.dll"
            .encode_utf16()
            .chain(std::iter::once(0))
            .collect();
        LoadLibraryW(name.as_ptr()) as usize
    });
    *v as H
}

#[inline]
fn proc_(name: &[u8]) -> F {
    let m = sys32();
    if m.is_null() {
        return std::ptr::null_mut();
    }
    unsafe { GetProcAddress(m, name.as_ptr()) }
}

macro_rules! fwd {
    ($sym:ident) => {
        #[no_mangle]
        pub extern "system" fn $sym(
            a: u64, b: u64, c: u64, d: u64, e: u64, f: u64, g: u64, h: u64,
        ) -> i32 {
            let p = proc_(concat!(stringify!($sym), "\0").as_bytes());
            if p.is_null() {
                return -2147467263i32;
            }
            let fp: extern "system" fn(u64, u64, u64, u64, u64, u64, u64, u64) -> i32 =
                unsafe { std::mem::transmute(p) };
            fp(a, b, c, d, e, f, g, h)
        }
    };
}

macro_rules! fwds {
    ($($n:ident),* $(,)?) => { $( fwd!($n); )* };
}

fwds!(
    DllCanUnloadNow,
    DllGetClassObject,
    DwmAttachMilContent,
    DwmDefWindowProc,
    DwmDetachMilContent,
    DwmEnableBlurBehindWindow,
    DwmEnableComposition,
    DwmEnableMMCSS,
    DwmExtendFrameIntoClientArea,
    DwmFlush,
    DwmGetColorizationColor,
    DwmGetCompositionTimingInfo,
    DwmGetGraphicsStreamClient,
    DwmGetGraphicsStreamTransformHint,
    DwmGetTransportAttributes,
    DwmGetUnmetTabRequirements,
    DwmGetWindowAttribute,
    DwmInvalidateIconicBitmaps,
    DwmIsCompositionEnabled,
    DwmModifyPreviousDxFrameDuration,
    DwmQueryThumbnailSourceSize,
    DwmRegisterThumbnail,
    DwmRenderGesture,
    DwmSetDxFrameDuration,
    DwmSetIconicLivePreviewBitmap,
    DwmSetIconicThumbnail,
    DwmSetPresentParameters,
    DwmSetWindowAttribute,
    DwmShowContact,
    DwmTetherContact,
    DwmTetherTextContact,
    DwmTransitionOwnedWindow,
    DwmUnregisterThumbnail,
    DwmUpdateThumbnailProperties,
    DwmpAllocateSecurityDescriptor,
    DwmpDxGetWindowSharedSurface,
    DwmpDxUpdateWindowSharedSurface,
    DwmpDxgiIsThreadDesktopComposited,
    DwmpEnableDDASupport,
    DwmpFreeSecurityDescriptor,
    DwmpGetColorizationParameters,
    DwmpRenderFlick,
    DwmpSetColorizationParameters,
    DwmpUpdateProxyWindowForCapture,
);

// ---- 工具 ----

fn own_dir() -> String {
    unsafe {
        let mut buf = vec![0u16; 1024];
        let n = GetModuleFileNameW(std::ptr::null_mut(), buf.as_mut_ptr(), 1024) as usize;
        let s = String::from_utf16_lossy(&buf[..n]);
        match s.rfind('\\') {
            Some(i) => s[..i].to_string(),
            None => String::from("."),
        }
    }
}

fn own_module() -> String {
    unsafe {
        let w: Vec<u16> = "dwmapi.dll\0".encode_utf16().collect();
        let h = GetModuleHandleW(w.as_ptr());
        let mut buf = vec![0u16; 1024];
        let n = GetModuleFileNameW(h, buf.as_mut_ptr(), 1024) as usize;
        String::from_utf16_lossy(&buf[..n])
    }
}

fn log_line(msg: &str) {
    let pid = unsafe { GetCurrentProcessId() };
    let line = format!("pid={} {}\n", pid, msg);
    let mut paths = vec![std::env::temp_dir().join("azur_agent.log")];
    paths.push(std::path::Path::new(&own_dir()).join("azur_agent.log"));
    for p in paths {
        if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(&p) {
            let _ = f.write_all(line.as_bytes());
        }
    }
}

fn module_base(name: &str) -> usize {
    let w: Vec<u16> = name.encode_utf16().chain(std::iter::once(0)).collect();
    unsafe { GetModuleHandleW(w.as_ptr()) as usize }
}

fn json_escape(s: &str) -> String {
    s.replace('\\', "\\\\").replace('"', "\\\"").replace('\n', " ")
}

fn state_json() -> String {
    let pid = unsafe { GetCurrentProcessId() };
    let up = START.get().map(|t| t.elapsed().as_millis()).unwrap_or(0);
    format!(
        "{{\"ok\":true,\"pid\":{},\"uptime_ms\":{},\"module\":\"{}\",\"game_assembly\":\"{:#x}\",\"unity_player\":\"{:#x}\"}}",
        pid,
        up,
        json_escape(&own_module()),
        GA_BASE.load(Ordering::Relaxed),
        UP_BASE.load(Ordering::Relaxed)
    )
}

/// 真调 il2cpp：domain_get + domain_get_assemblies，返回 domain 指针与 assembly 数。
fn il2cpp_json() -> String {
    let ga = GA_BASE.load(Ordering::Relaxed) as H;
    if ga.is_null() {
        return "{\"ok\":false,\"error\":\"game_assembly_not_loaded\"}".to_string();
    }
    unsafe {
        let p_dg = GetProcAddress(ga, b"il2cpp_domain_get\0".as_ptr());
        let p_dga = GetProcAddress(ga, b"il2cpp_domain_get_assemblies\0".as_ptr());
        if p_dg.is_null() || p_dga.is_null() {
            return "{\"ok\":false,\"error\":\"export_missing\"}".to_string();
        }
        let f_dg: extern "system" fn() -> *mut c_void = std::mem::transmute(p_dg);
        let f_dga: extern "system" fn(*mut c_void, *mut u32) -> *mut *mut c_void =
            std::mem::transmute(p_dga);
        let domain = f_dg();
        if domain.is_null() {
            return "{\"ok\":false,\"error\":\"domain_null\"}".to_string();
        }
        let mut count: u32 = 0;
        let arr = f_dga(domain, &mut count);
        format!(
            "{{\"ok\":true,\"domain\":\"{:p}\",\"assemblies\":{},\"array\":\"{:p}\"}}",
            domain, count, arr
        )
    }
}

fn handle_request(method: &str, path: &str, body: &str) -> String {
    if method == "GET" && (path == "/" || path.starts_with("/state")) {
        return state_json();
    }
    if path.starts_with("/cmd") {
        let cmd = extract_str(body, "cmd").unwrap_or_default();
        return match cmd.as_str() {
            "ping" => format!(
                "{{\"ok\":true,\"pong\":true,\"pid\":{}}}",
                unsafe { GetCurrentProcessId() }
            ),
            "state" => state_json(),
            "il2cpp" => il2cpp_json(),
            other => format!("{{\"ok\":false,\"error\":\"unknown_cmd\",\"cmd\":\"{}\"}}", json_escape(other)),
        };
    }
    "{\"ok\":false,\"error\":\"not_found\"}".to_string()
}

/// 极简 JSON 取值：找 "key":"value" 或 "key":123。
fn extract_str(body: &str, key: &str) -> Option<String> {
    let k = format!("\"{}\"", key);
    let i = body.find(&k)? + k.len();
    let rest = &body[i..];
    let rest = rest.trim_start().strip_prefix(':')?.trim_start();
    if let Some(r) = rest.strip_prefix('"') {
        let end = r.find('"')?;
        Some(r[..end].to_string())
    } else {
        let end = rest.find(|c: char| c == ',' || c == '}').unwrap_or(rest.len());
        Some(rest[..end].trim().to_string())
    }
}

fn http_thread() {
    let listener = match std::net::TcpListener::bind("127.0.0.1:18781") {
        Ok(l) => l,
        Err(e) => {
            log_line(&format!("HTTP bind failed: {}", e));
            return;
        }
    };
    log_line("HTTP listening 127.0.0.1:18781");
    for stream in listener.incoming() {
        let mut s = match stream {
            Ok(s) => s,
            Err(_) => continue,
        };
        let mut buf = [0u8; 8192];
        let n = match s.read(&mut buf) {
            Ok(n) => n,
            Err(_) => continue,
        };
        let text = String::from_utf8_lossy(&buf[..n]).to_string();
        let mut lines = text.lines();
        let first = lines.next().unwrap_or("");
        let mut parts = first.split_whitespace();
        let method = parts.next().unwrap_or("");
        let path = parts.next().unwrap_or("/");
        // Content-Length
        let mut clen = 0usize;
        for line in lines {
            if let Some(v) = line.to_ascii_lowercase().strip_prefix("content-length:") {
                clen = v.trim().parse().unwrap_or(0);
                break;
            }
        }
        let body = if clen > 0 {
            match text.find("\r\n\r\n") {
                Some(i) => {
                    let have = &text[i + 4..];
                    have.to_string()
                }
                None => String::new(),
            }
        } else {
            String::new()
        };
        let resp = handle_request(method, path, &body);
        let out = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
            resp.len(),
            resp
        );
        let _ = s.write_all(out.as_bytes());
        let _ = s.flush();
        log_line(&format!("HTTP {} {} -> {}", method, path, resp));
    }
}

// ---- agent 线程 ----

extern "system" fn agent_thread(_: *mut c_void) -> u32 {
    let _ = START.set(Instant::now());
    unsafe { Sleep(500) };
    log_line("AGENT LOADED (dwmapi.dll proxy + http)");
    log_line(&format!("own_module={}", own_module()));

    let mut ga = 0usize;
    let mut up = 0usize;
    for i in 0..20 {
        if ga == 0 {
            ga = module_base("GameAssembly.dll");
            GA_BASE.store(ga, Ordering::Relaxed);
        }
        if up == 0 {
            up = module_base("UnityPlayer.dll");
            UP_BASE.store(up, Ordering::Relaxed);
        }
        if ga != 0 && up != 0 {
            log_line(&format!("modules i={} UnityPlayer={:#x} GameAssembly={:#x}", i, up, ga));
            break;
        }
        unsafe { Sleep(1000) };
    }
    if ga == 0 {
        log_line("WARN GameAssembly.dll not found within 20s");
    }

    // HTTP 起在独立线程，不阻塞 agent 线程
    std::thread::spawn(http_thread);
    log_line("AGENT THREAD DONE");
    0
}

#[used]
#[link_section = ".CRT$XCU"]
static INIT: extern "system" fn() = bootstrap;

extern "system" fn bootstrap() {
    unsafe {
        CreateThread(
            std::ptr::null_mut(),
            0,
            agent_thread,
            std::ptr::null_mut(),
            0,
            std::ptr::null_mut(),
        );
    }
}
