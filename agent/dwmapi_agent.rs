#![allow(non_snake_case, non_upper_case_globals, clippy::all)]

//! azupro：`dwmapi.dll` 代理 + agent 线程
//! 背景：bcrypt 假阴性（api-set 重定向到 System32，exe 根的同名文件从未被加载）；
//!       version.dll 是真劫持但被 ACE 名单点名。本组换 dwmapi 验证：
//!       ① 是否真被 app-dir 命中（看进程模块路径）② 是否在 ACE 名单内。

use std::ffi::c_void;
use std::io::Write;
use std::sync::OnceLock;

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
                return -2147467263i32; // E_NOTIMPL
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

// ---- agent 线程 ----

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

fn own_module_path() -> String {
    unsafe {
        let mut buf = vec![0u16; 1024];
        let h = {
            let w: Vec<u16> = "dwmapi.dll\0".encode_utf16().collect();
            GetModuleHandleW(w.as_ptr())
        };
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

extern "system" fn agent_thread(_: *mut c_void) -> u32 {
    unsafe { Sleep(800) };
    log_line("AGENT LOADED (dwmapi.dll proxy)");
    log_line(&format!("own_module={}", own_module_path()));
    log_line(&format!("own_dir={}", own_dir()));

    let mut ga = 0usize;
    let mut up = 0usize;
    for i in 0..20 {
        if ga == 0 {
            ga = module_base("GameAssembly.dll");
        }
        if up == 0 {
            up = module_base("UnityPlayer.dll");
        }
        if ga != 0 && up != 0 {
            log_line(&format!("modules i={} UnityPlayer={:#x} GameAssembly={:#x}", i, up, ga));
            break;
        }
        unsafe { Sleep(1000) };
    }
    if ga == 0 {
        log_line("WARN GameAssembly.dll not found within 20s");
    } else {
        let ga_h = ga as H;
        unsafe {
            let dg = GetProcAddress(ga_h, b"il2cpp_domain_get\0".as_ptr());
            let dga = GetProcAddress(ga_h, b"il2cpp_domain_get_assemblies\0".as_ptr());
            let cfn = GetProcAddress(ga_h, b"il2cpp_class_from_name\0".as_ptr());
            let inv = GetProcAddress(ga_h, b"il2cpp_runtime_invoke\0".as_ptr());
            log_line(&format!(
                "il2cpp: domain_get={:p} assemblies={:p} class_from_name={:p} runtime_invoke={:p}",
                dg, dga, cfn, inv
            ));
        }
    }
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
