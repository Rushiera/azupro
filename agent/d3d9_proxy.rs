#![allow(non_snake_case, non_upper_case_globals, dead_code, unused_unsafe)]

//! azupro 诊断件：`d3d9.dll` 代理。
//!
//! 目的：验证「某个模块在向 d3d9.dll 索取序数 137」的假设——
//!   ① 导出系统 d3d9 的两个真实入口（按名转发）；
//!   ② 额外导出 **序数 137**（stub），满足索取方的导入解析；
//!   ③ 加载瞬间抓调用栈，落到 `d3d9_proxy.log`，用来点名「谁在加载 d3d9」。
//!
//! 判据：d3d9_proxy.log 出现记录 = 有模块加载了 d3d9；「找不到序数」框消失 = 假设成立。

use std::ffi::c_void;
use std::io::Write;

type H = *mut c_void;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn LoadLibraryW(n: *const u16) -> H;
    fn GetProcAddress(m: H, n: *const u8) -> *mut c_void;
    fn GetCurrentProcessId() -> u32;
    fn CreateThread(
        a: *mut c_void,
        s: usize,
        f: extern "system" fn(*mut c_void) -> u32,
        p: *mut c_void,
        fl: u32,
        id: *mut u32,
    ) -> *mut c_void;
    fn Sleep(ms: u32);
    fn GetModuleHandleW(n: *const u16) -> H;
    fn GetModuleFileNameW(m: H, buf: *mut u16, n: u32) -> u32;
    fn RtlCaptureStackBackTrace(skip: u32, cap: u32, buf: *mut *mut c_void, hash: *mut u32) -> u16;
}

#[link(name = "psapi")]
unsafe extern "system" {
    fn EnumProcessModules(h: *mut c_void, arr: *mut *mut c_void, cb: u32, needed: *mut u32) -> i32;
    fn GetModuleFileNameExW(h: *mut c_void, m: *mut c_void, buf: *mut u16, n: u32) -> u32;
}

#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetCurrentProcess() -> *mut c_void;
}

static mut STACK: [usize; 24] = [0; 24];
static mut STACK_N: usize = 0;
static mut TICK: u64 = 0;

fn sys_d3d9() -> H {
    unsafe {
        let name: Vec<u16> = "C:\\Windows\\System32\\d3d9.dll\0".encode_utf16().collect();
        LoadLibraryW(name.as_ptr())
    }
}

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
    let line = format!("pid={} {}\n", pid, msg);
    let mut paths = vec![std::env::temp_dir().join("d3d9_proxy.log")];
    paths.push(std::path::Path::new(&own_dir()).join("d3d9_proxy.log"));
    for p in paths {
        if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(&p) {
            let _ = f.write_all(line.as_bytes());
        }
    }
}

/// 把地址映射到「模块名+偏移」，用于点名调用方。
unsafe fn addr_to_module(addr: usize) -> String {
    let hp = GetCurrentProcess();
    let mut arr: [*mut c_void; 1024] = [std::ptr::null_mut(); 1024];
    let mut needed: u32 = 0;
    let cb = (arr.len() * std::mem::size_of::<*mut c_void>()) as u32;
    if EnumProcessModules(hp, arr.as_mut_ptr(), cb, &mut needed) == 0 {
        return String::from("?");
    }
    let n = (needed as usize / std::mem::size_of::<*mut c_void>()).min(arr.len());
    let mut i = 0usize;
    while i < n {
        let base = arr[i] as usize;
        let mut buf = [0u16; 1024];
        let len = GetModuleFileNameExW(hp, arr[i], buf.as_mut_ptr(), 1024) as usize;
        let path = String::from_utf16_lossy(&buf[..len.min(1024)]);
        // 粗略上界：读 PE 的 SizeOfImage
        let mut size = 64usize * 1024 * 1024;
        let b = base as *const u8;
        if *(b as *const u16) == 0x5A4D {
            let e = *(b.add(0x3C) as *const u32) as usize;
            if *(b.add(e) as *const u32) == 0x0000_4550 {
                let opt = b.add(e + 4 + 20);
                let plus = *(opt as *const u16) == 0x20B;
                let sz_off = if plus { opt.add(56) } else { opt.add(56) };
                size = *(sz_off as *const u32) as usize;
            }
        }
        if addr >= base && addr < base + size.max(0x1000) {
            return format!("{}+0x{:x}", path, addr - base);
        }
        i += 1;
    }
    format!("0x{:x}", addr)
}

extern "system" fn report_thread(_: *mut c_void) -> u32 {
    unsafe {
        Sleep(1000);
        let n = STACK_N;
        let mut lines = vec![format!("LOAD tick={} frames={}", TICK, n)];
        let mut i = 0usize;
        while i < n.min(24) {
            if STACK[i] != 0 {
                lines.push(format!("  #{} 0x{:x} {}", i, STACK[i], addr_to_module(STACK[i])));
            }
            i += 1;
        }
        log_line(&lines.join("\n"));
    }
    0
}

extern "system" fn on_load() {
    unsafe {
        TICK += 1;
        let mut buf = [std::ptr::null_mut::<c_void>(); 24];
        let n = RtlCaptureStackBackTrace(0, 24, buf.as_mut_ptr(), std::ptr::null_mut()) as usize;
        STACK_N = n;
        let mut i = 0usize;
        while i < n.min(24) {
            STACK[i] = buf[i] as usize;
            i += 1;
        }
        CreateThread(
            std::ptr::null_mut(),
            0,
            report_thread,
            std::ptr::null_mut(),
            0,
            std::ptr::null_mut(),
        );
    }
}

#[used]
#[link_section = ".CRT$XCU"]
static INIT: extern "system" fn() = on_load;

// ---- 真实入口（按名转发到系统 d3d9）----

#[no_mangle]
pub extern "system" fn Direct3DCreate9(sdk: u32) -> *mut c_void {
    unsafe {
        let m = sys_d3d9();
        if m.is_null() {
            return std::ptr::null_mut();
        }
        let p = GetProcAddress(m, b"Direct3DCreate9\0".as_ptr());
        if p.is_null() {
            return std::ptr::null_mut();
        }
        let f: extern "system" fn(u32) -> *mut c_void = std::mem::transmute(p);
        f(sdk)
    }
}

#[no_mangle]
pub extern "system" fn Direct3DCreate9Ex(sdk: u32, out: *mut *mut c_void) -> i32 {
    unsafe {
        let m = sys_d3d9();
        if m.is_null() {
            return -2147467263i32;
        }
        let p = GetProcAddress(m, b"Direct3DCreate9Ex\0".as_ptr());
        if p.is_null() {
            return -2147467263i32;
        }
        let f: extern "system" fn(u32, *mut *mut c_void) -> i32 = std::mem::transmute(p);
        f(sdk, out)
    }
}

// ---- 序数 137 stub（.def 里绑定到 @137）----

#[no_mangle]
pub extern "system" fn zu_stub_137() -> i32 {
    log_line("STUB137 called");
    0
}
