#![allow(non_snake_case, dead_code, unused_unsafe)]

//! azupro 诊断件：进程早期补丁。
//!
//! 由 IFEO `VerifierDlls` 注入到目标进程的最早期，在壳发出 `LoadLibrary("d3d9.dll")` 之前
//! 把进程的 ErrorMode 置上 `SEM_FAILCRITICALERRORS | SEM_NOOPENFILEERRORBOX`——
//! 让 loader 遇到「找不到序数」时**不弹硬错误框**，直接让 LoadLibrary 返回失败。
//!
//! 判据：游戏目录出现 `early_patch.log`（本 DLL 被加载）；启动游戏无「找不到序数」框；
//! 游戏仍能正常起来（壳对加载失败有容错——用户实测点确定后可继续）。

use std::ffi::c_void;
use std::io::Write;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn SetErrorMode(mode: u32) -> u32;
    fn GetModuleFileNameW(m: *mut c_void, buf: *mut u16, n: u32) -> u32;
    fn GetCurrentProcessId() -> u32;
}

const SEM_FAILCRITICALERRORS: u32 = 0x0001;
const SEM_NOGPFAULTERRORBOX: u32 = 0x0002;
const SEM_NOOPENFILEERRORBOX: u32 = 0x8000;

fn log_line(msg: &str) {
    unsafe {
        let mut buf = vec![0u16; 1024];
        let n = GetModuleFileNameW(std::ptr::null_mut(), buf.as_mut_ptr(), 1024) as usize;
        let exe = String::from_utf16_lossy(&buf[..n]);
        let dir = match exe.rfind('\\') {
            Some(i) => exe[..i].to_string(),
            None => String::from("."),
        };
        let pid = GetCurrentProcessId();
        let line = format!("pid={} {}\n", pid, msg);
        if let Ok(mut f) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(std::path::Path::new(&dir).join("early_patch.log"))
        {
            let _ = f.write_all(line.as_bytes());
        }
    }
}

extern "system" fn on_load() {
    unsafe {
        let old = SetErrorMode(0);
        let new = old | SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX;
        SetErrorMode(new);
        log_line(&format!(
            "EARLY PATCH loaded, ErrorMode old={:#x} new={:#x}",
            old, new
        ));
    }
}

#[used]
#[link_section = ".CRT$XCU"]
static INIT: extern "system" fn() = on_load;

// verifier 协议导出（AppVerifier 的 VerifierDlls 机制会尝试调用；返回 1 = 启用）
#[no_mangle]
pub extern "system" fn VerifierDllInitialize(_flags: u32) -> i32 {
    log_line("VerifierDllInitialize called");
    1
}

#[no_mangle]
pub extern "system" fn VerifierDllTerminate() -> i32 {
    0
}
