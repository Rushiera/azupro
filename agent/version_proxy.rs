#![allow(non_snake_case, non_upper_case_globals, clippy::all)]

//! azupro 段 1：version.dll 代理（DLL 搜索顺序劫持）
//!
//! 落点：游戏根 `AZUPRO_JP\version.dll`（纯新增文件；删掉即回滚）。
//! UnityPlayer.dll 静态导入 VERSION.dll 的 3 个 A 版函数 → 加载器按 app 目录优先命中本文件。
//! 本文件把全部导出转发到 System32\version.dll，并在加载后起一个线程写探针日志，
//! 记录：pid / 本 DLL 路径 / GameAssembly 与 UnityPlayer 基址 / il2cpp 导出可解析性。
//!
//! 判据（段 1）：游戏根出现 azur_agent.log 且进程名/pid 对得上，游戏仍能到 pagePlatformLogin。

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

/// 取 System32\version.dll 句柄（懒加载；避开自引用）
fn sys32() -> H {
    let v = SYS.get_or_init(|| unsafe {
        let name: Vec<u16> = "C:\\Windows\\System32\\version.dll"
            .encode_utf16()
            .chain(std::iter::once(0))
            .collect();
        LoadLibraryW(name.as_ptr()) as usize
    });
    *v as H
}

#[inline]
fn proc(name: &[u8]) -> F {
    let m = sys32();
    if m.is_null() {
        return std::ptr::null_mut();
    }
    unsafe { GetProcAddress(m, name.as_ptr()) }
}

macro_rules! fwd {
    ($sym:ident, $($arg:ident : $ty:ty),* $(,)?) => {
        #[no_mangle]
        pub extern "system" fn $sym($($arg: $ty),*) -> i32 {
            let p = proc(concat!(stringify!($sym), "\0").as_bytes());
            if p.is_null() {
                return 0;
            }
            let f: extern "system" fn($($ty),*) -> i32 = unsafe { std::mem::transmute(p) };
            f($($arg),*)
        }
    };
}

macro_rules! fwd_u32 {
    ($sym:ident, $($arg:ident : $ty:ty),* $(,)?) => {
        #[no_mangle]
        pub extern "system" fn $sym($($arg: $ty),*) -> u32 {
            let p = proc(concat!(stringify!($sym), "\0").as_bytes());
            if p.is_null() {
                return 0;
            }
            let f: extern "system" fn($($ty),*) -> u32 = unsafe { std::mem::transmute(p) };
            f($($arg),*)
        }
    };
}

// ---- UnityPlayer 必需（3，A 版）----
fwd!(GetFileVersionInfoA, f: *const u8, h: u32, len: u32, data: *mut c_void);
fwd_u32!(GetFileVersionInfoSizeA, f: *const u8, handle: *mut u32);
fwd!(VerQueryValueA, block: *const c_void, sub: *const u8, buf: *mut *mut c_void, len: *mut u32);

// ---- 其余导出（防其它模块静态导入失败）----
fwd!(GetFileVersionInfoW, f: *const u16, h: u32, len: u32, data: *mut c_void);
fwd_u32!(GetFileVersionInfoSizeW, f: *const u16, handle: *mut u32);
fwd!(VerQueryValueW, block: *const c_void, sub: *const u16, buf: *mut *mut c_void, len: *mut u32);
fwd!(GetFileVersionInfoExA, fl: u32, f: *const u8, h: *mut c_void, len: u32, data: *mut c_void);
fwd!(GetFileVersionInfoExW, fl: u32, f: *const u16, h: *mut c_void, len: u32, data: *mut c_void);
fwd_u32!(GetFileVersionInfoSizeExA, fl: u32, f: *const u8, handle: *mut u32);
fwd_u32!(GetFileVersionInfoSizeExW, fl: u32, f: *const u16, handle: *mut u32);
fwd!(GetFileVersionInfoByHandle, fl: u32, hf: *mut c_void, data: *mut c_void, len: u32);
fwd_u32!(VerLanguageNameA, lang: u32, buf: *mut u8, cch: u32);
fwd_u32!(VerLanguageNameW, lang: u32, buf: *mut u16, cch: u32);
fwd_u32!(
    VerFindFileA, fl: u32, fnm: *const u8, windir: *const u8, appdir: *const u8,
    curdir: *mut u8, curlen: *mut u32, destdir: *mut u8, destlen: *mut u32
);
fwd_u32!(
    VerFindFileW, fl: u32, fnm: *const u16, windir: *const u16, appdir: *const u16,
    curdir: *mut u16, curlen: *mut u32, destdir: *mut u16, destlen: *mut u32
);
fwd_u32!(
    VerInstallFileA, fl: u32, src: *const u8, dest: *const u8, srcdir: *const u8,
    destdir: *const u8, curdir: *const u8, tmp: *mut u8, tmplen: *mut u32
);
fwd_u32!(
    VerInstallFileW, fl: u32, src: *const u16, dest: *const u16, srcdir: *const u16,
    destdir: *const u16, curdir: *const u16, tmp: *mut u16, tmplen: *mut u32
);

// ---- 探针线程 ----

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

fn log_line(msg: &str) {
    let pid = unsafe { GetCurrentProcessId() };
    let line = format!("[{:?}] pid={} {}\n", std::time::SystemTime::now(), pid, msg);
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
    unsafe { Sleep(1500) }; // 等 loader lock 释放
    log_line("AGENT LOADED (version.dll proxy)");
    log_line(&format!("own_dir={}", own_dir()));
    log_line(&format!("sys32_version={:#x}", sys32() as usize));
    log_line(&format!(
        "resolve: GetFileVersionInfoA={:p} VerQueryValueA={:p}",
        proc(b"GetFileVersionInfoA\0"),
        proc(b"VerQueryValueA\0")
    ));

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
                "il2cpp: domain_get={:p} domain_get_assemblies={:p} class_from_name={:p} runtime_invoke={:p}",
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
