#![allow(non_snake_case, non_upper_case_globals, clippy::all)]

//! azupro B 组实验：`bcrypt.dll` 代理（1 个被导入函数 + 全量导出转发）
//! 目的：判定 ACE 的检测是「已知劫持名单（version 在内）」还是「exe 目录下一切系统同名 DLL」。
//! 纯转发，不起线程、不写日志、不碰任何模块——尽量把变量降到只剩「模块本身」。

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
        let name: Vec<u16> = "C:\\Windows\\System32\\bcrypt.dll"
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

// x64 下整型/指针参数都在 rcx/rdx/r8/r9 + 栈；统一 8 参数签名可安全转发
// （多余参数落在 shadow space 之后不被读取；BCrypt 全族无浮点参数）。
macro_rules! fwd {
    ($sym:ident) => {
        #[no_mangle]
        pub extern "system" fn $sym(
            a: u64, b: u64, c: u64, d: u64, e: u64, f: u64, g: u64, h: u64,
        ) -> i32 {
            let p = proc_(concat!(stringify!($sym), "\0").as_bytes());
            if p.is_null() {
                return -1073741275i32; // STATUS_ENTRYPOINT_NOT_FOUND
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
    BCryptAddContextFunction,
    BCryptAddContextFunctionProvider,
    BCryptCloseAlgorithmProvider,
    BCryptConfigureContext,
    BCryptConfigureContextFunction,
    BCryptCreateContext,
    BCryptCreateHash,
    BCryptCreateMultiHash,
    BCryptDecrypt,
    BCryptDeleteContext,
    BCryptDeriveKey,
    BCryptDeriveKeyCapi,
    BCryptDeriveKeyPBKDF2,
    BCryptDestroyHash,
    BCryptDestroyKey,
    BCryptDestroySecret,
    BCryptDuplicateHash,
    BCryptDuplicateKey,
    BCryptEncrypt,
    BCryptEnumAlgorithms,
    BCryptEnumContextFunctionProviders,
    BCryptEnumContextFunctions,
    BCryptEnumContexts,
    BCryptEnumProviders,
    BCryptEnumRegisteredProviders,
    BCryptExportKey,
    BCryptFinalizeKeyPair,
    BCryptFinishHash,
    BCryptFreeBuffer,
    BCryptGenRandom,
    BCryptGenerateKeyPair,
    BCryptGenerateSymmetricKey,
    BCryptGetFipsAlgorithmMode,
    BCryptGetProperty,
    BCryptHash,
    BCryptHashData,
    BCryptImportKey,
    BCryptImportKeyPair,
    BCryptKeyDerivation,
    BCryptOpenAlgorithmProvider,
    BCryptProcessMultiOperations,
    BCryptQueryContextConfiguration,
    BCryptQueryContextFunctionConfiguration,
    BCryptQueryContextFunctionProperty,
    BCryptQueryProviderRegistration,
    BCryptRegisterConfigChangeNotify,
    BCryptRegisterProvider,
    BCryptRemoveContextFunction,
    BCryptRemoveContextFunctionProvider,
    BCryptResolveProviders,
    BCryptSecretAgreement,
    BCryptSetAuditingInterface,
    BCryptSetContextFunctionProperty,
    BCryptSetProperty,
    BCryptSignHash,
    BCryptUnregisterConfigChangeNotify,
    BCryptUnregisterProvider,
    BCryptVerifySignature,
);
