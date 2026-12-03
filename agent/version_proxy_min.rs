#![allow(non_snake_case, non_upper_case_globals, clippy::all)]

//! azupro 段 1 对照实验 A：**纯转发** version.dll（不起线程、不写日志、不碰任何模块）
//! 目的：区分「模块本身非系统版本被检测」与「我们线程的行为被检测」。

use std::ffi::c_void;
use std::sync::OnceLock;

type H = *mut c_void;
type F = *mut c_void;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn LoadLibraryW(n: *const u16) -> H;
    fn GetProcAddress(m: H, n: *const u8) -> F;
}

static SYS: OnceLock<usize> = OnceLock::new();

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

fwd!(GetFileVersionInfoA, f: *const u8, h: u32, len: u32, data: *mut c_void);
fwd_u32!(GetFileVersionInfoSizeA, f: *const u8, handle: *mut u32);
fwd!(VerQueryValueA, block: *const c_void, sub: *const u8, buf: *mut *mut c_void, len: *mut u32);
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
