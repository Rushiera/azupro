#![allow(non_snake_case, dead_code, unused_unsafe)]

//! azupro 诊断件：AppInit 版早期补丁。
//!
//! 通过 `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows\AppInit_DLLs`
//! 在 `user32.dll` 加载时注入；**只对 AzurPromiliaJP 进程生效**：
//! 把 ErrorMode 置上 `SEM_FAILCRITICALERRORS | SEM_NOOPENFILEERRORBOX`，
//! 让 loader 遇到「找不到序数」时不弹硬错误框，直接让 LoadLibrary 返回失败。
//!
//! 判据：游戏目录 `early_patch.log` 出现一行带时间戳的记录（含 exe 名）。

use std::ffi::c_void;
use std::io::Write;

#[repr(C)]
struct SYSTEMTIME {
    w_year: u16,
    w_month: u16,
    w_day_of_week: u16,
    w_day: u16,
    w_hour: u16,
    w_minute: u16,
    w_second: u16,
    w_milliseconds: u16,
}

#[link(name = "kernel32")]
unsafe extern "system" {
    fn SetErrorMode(mode: u32) -> u32;
    fn GetModuleFileNameW(m: *mut c_void, buf: *mut u16, n: u32) -> u32;
    fn GetCurrentProcessId() -> u32;
    fn GetLocalTime(st: *mut SYSTEMTIME);
}

const SEM_FAILCRITICALERRORS: u32 = 0x0001;
const SEM_NOGPFAULTERRORBOX: u32 = 0x0002;
const SEM_NOOPENFILEERRORBOX: u32 = 0x8000;

fn exe_path() -> String {
    unsafe {
        let mut buf = vec![0u16; 1024];
        let n = GetModuleFileNameW(std::ptr::null_mut(), buf.as_mut_ptr(), 1024) as usize;
        String::from_utf16_lossy(&buf[..n])
    }
}

fn now_stamp() -> String {
    unsafe {
        let mut st = SYSTEMTIME {
            w_year: 0,
            w_month: 0,
            w_day_of_week: 0,
            w_day: 0,
            w_hour: 0,
            w_minute: 0,
            w_second: 0,
            w_milliseconds: 0,
        };
        GetLocalTime(&mut st);
        format!(
            "{:04}-{:02}-{:02} {:02}:{:02}:{:02}.{:03}",
            st.w_year, st.w_month, st.w_day, st.w_hour, st.w_minute, st.w_second, st.w_milliseconds
        )
    }
}

fn log_line(msg: &str) {
    let exe = exe_path();
    let dir = match exe.rfind('\\') {
        Some(i) => exe[..i].to_string(),
        None => String::from("."),
    };
    let pid = unsafe { GetCurrentProcessId() };
    let line = format!("{} pid={} exe={} {}\n", now_stamp(), pid, exe, msg);
    if let Ok(mut f) = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(std::path::Path::new(&dir).join("early_patch.log"))
    {
        let _ = f.write_all(line.as_bytes());
    }
}

extern "system" fn on_load() {
    let exe = exe_path().to_lowercase();
    if !exe.contains("azurpromiliajp") {
        return;
    }
    unsafe {
        let old = SetErrorMode(0);
        let new = old | SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX;
        SetErrorMode(new);
        log_line(&format!(
            "APPINIT PATCH applied, ErrorMode old={:#x} new={:#x}",
            old, new
        ));
    }
}

#[used]
#[link_section = ".CRT$XCU"]
static INIT: extern "system" fn() = on_load;
