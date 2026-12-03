#![allow(non_snake_case, non_upper_case_globals, dead_code, unused_unsafe, static_mut_refs)]

//! azupro d3d9 代理 v3：序数 137 + **PEB 路径伪装** + **磁盘改名**（不碰 ACE 文件）。
//!
//! 目标（todo #63 ①）：
//!   ① 满足壳对 `d3d9.dll` 序数 137 的导入解析（继承 v2）；
//!   ② 把自己在 PEB 模块表里的 `FullDllName` 改成 `C:\Windows\System32\d3d9.dll`
//!      （`GetModuleFileNameW` 同源，一并被伪装）——ACE 若按「模块路径不在 System32」判定劫持则不命中；
//!   ③ 磁盘上把 `d3d9.dll` 改名为 `d3d9.dll.loaded`——ACE 若看「目录里有劫持件」则不命中；
//!      模块已映射，运行不受影响。
//!
//! 顺序必须「先取真实路径改名 → 再改 PEB」：`GetModuleFileNameW` 读的就是 PEB 的 FullDllName。
//!
//! 判据：无「找不到序数 137」+ 无「要求删除 d3d9.dll」+ 无 `(3,1021,17026)` + 游戏活过 90 s。
//! 日志：`%TEMP%\d3d9_proxy.log` 与「自身目录\d3d9_proxy.log」各写一份。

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
    fn GetModuleFileNameW(m: H, buf: *mut u16, n: u32) -> u32;
    fn GetModuleHandleW(n: *const u16) -> H;
    fn MoveFileW(from: *const u16, to: *const u16) -> i32;
    fn GetCurrentProcess() -> *mut c_void;
    fn RtlCaptureStackBackTrace(skip: u32, cap: u32, buf: *mut *mut c_void, hash: *mut u32) -> u16;
}

#[link(name = "psapi")]
unsafe extern "system" {
    fn EnumProcessModules(h: *mut c_void, arr: *mut *mut c_void, cb: u32, needed: *mut u32) -> i32;
    fn GetModuleFileNameExW(h: *mut c_void, m: *mut c_void, buf: *mut u16, n: u32) -> u32;
}

static mut STACK: [usize; 24] = [0; 24];
static mut STACK_N: usize = 0;
static mut TICK: u64 = 0;

/// PEB 里伪装用的 UTF-16 路径（静态存储，生命周期 = 进程）。
static mut FAKE_BUF: [u16; 64] = [0; 64];

#[repr(C)]
struct UnicodeString {
    length: u16,
    max_len: u16,
    buffer: *mut u16,
}

#[repr(C)]
struct ListEntry {
    flink: *mut ListEntry,
    blink: *mut ListEntry,
}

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
        let s = String::from_utf16_lossy(&buf[..n.min(1024)]);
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
        let mut size = 64usize * 1024 * 1024;
        let b = base as *const u8;
        if *(b as *const u16) == 0x5A4D {
            let e = *(b.add(0x3C) as *const u32) as usize;
            if *(b.add(e) as *const u32) == 0x0000_4550 {
                let opt = b.add(e + 4 + 20);
                let sz_off = opt.add(56);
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
        // 复核：伪装后 GetModuleFileNameW 应返回 System32 路径
        let mut buf = [0u16; 1024];
        let hn: Vec<u16> = "d3d9.dll\0".encode_utf16().collect();
        let hm = GetModuleHandleW(hn.as_ptr());
        let len = GetModuleFileNameW(hm, buf.as_mut_ptr(), 1024) as usize;
        let now = String::from_utf16_lossy(&buf[..len.min(1024)]);
        lines.push(format!("CHECK module_file_name={} len={}", now, len));
        log_line(&lines.join("\n"));
    }
    0
}

unsafe fn peb_ptr() -> *mut u8 {
    let p: *mut u8;
    std::arch::asm!("mov {}, gs:[0x60]", out(reg) p, options(nostack, preserves_flags));
    p
}

/// BaseDllName 与给定 ASCII 名比较（忽略大小写）。
unsafe fn base_name_eq(u: *const UnicodeString, want: &str) -> bool {
    let wb = (*u).buffer;
    if wb.is_null() {
        return false;
    }
    let n = ((*u).length as usize) / 2;
    let want_u: Vec<u16> = want.encode_utf16().collect();
    if n != want_u.len() {
        return false;
    }
    let mut i = 0usize;
    while i < n {
        let a = *wb.add(i);
        let b = want_u[i];
        let al = if (65..=90).contains(&a) { a + 32 } else { a };
        let bl = if (65..=90).contains(&b) { b + 32 } else { b };
        if al != bl {
            return false;
        }
        i += 1;
    }
    true
}

/// 把 PEB 中自身 `LDR_DATA_TABLE_ENTRY.FullDllName` 改成 `C:\Windows\System32\d3d9.dll`。
/// 成功 = 找到自身条目并改写（GetModuleFileNameW 随之为假路径）。
unsafe fn disguise_peb() -> bool {
    let s = "C:\\Windows\\System32\\d3d9.dll";
    let u: Vec<u16> = s.encode_utf16().collect();

    let peb = peb_ptr();
    let ldr = *(peb.add(0x18) as *const *mut u8);
    if ldr.is_null() {
        return false;
    }
    let head = ldr.add(0x28) as *mut ListEntry; // InMemoryOrderModuleList
    let mut cur = (*head).flink;
    let mut guard = 0usize;
    while cur != head && guard < 2048 {
        guard += 1;
        let entry = (cur as *mut u8).sub(0x10);
        let bn = entry.add(0x58) as *const UnicodeString; // BaseDllName
        if base_name_eq(bn, "d3d9.dll") {
            let full = entry.add(0x48) as *mut UnicodeString; // FullDllName
            // v6：**原地改内容**，不换 Buffer 指针（Buffer 仍是 loader 分配的那块，壳若读/释放都安全）
            let buf = (*full).buffer;
            if buf.is_null() {
                return false;
            }
            let cap = ((*full).max_len as usize) / 2;
            let n = u.len().min(cap.saturating_sub(1));
            if n == 0 {
                return false;
            }
            let mut i = 0usize;
            while i < n {
                *buf.add(i) = u[i];
                i += 1;
            }
            *buf.add(n) = 0;
            (*full).length = (n * 2) as u16;
            return true;
        }
        cur = (*cur).flink;
    }
    false
}

/// 磁盘改名：`d3d9.dll` → `d3d9.dll.loaded`（必须在 disguise_peb 之前调用，否则取到假路径）。
unsafe fn rename_self_file() -> bool {
    // 🔴 必须用自身模块句柄：传 nullptr 取到的是**宿主 exe**（实测把 AzurPromiliaJP.exe 改成了 .loaded）
    let self_name: Vec<u16> = "d3d9.dll\0".encode_utf16().collect();
    let hm = GetModuleHandleW(self_name.as_ptr());
    if hm.is_null() {
        return false;
    }
    let mut p = vec![0u16; 1024];
    let n = GetModuleFileNameW(hm, p.as_mut_ptr(), 1024) as usize;
    if n == 0 || n >= 1024 {
        return false;
    }
    p.truncate(n);
    let mut dst = p.clone();
    for c in ".loaded".encode_utf16() {
        dst.push(c);
    }
    dst.push(0);
    p.push(0);
    MoveFileW(p.as_ptr(), dst.as_ptr()) != 0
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
        // v6：只做 PEB **原地**伪装（不 rename、不换 Buffer 指针）
        let disguised = disguise_peb();
        log_line(&format!("PATCH disguise_peb={} (v6: inplace)", disguised));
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
