#![allow(non_snake_case, non_upper_case_globals, dead_code, clippy::all)]

//! azupro 段 3a/3b：`dwmapi.dll` 代理 + HTTP 命令面 + **il2cpp 只读探针**
//!
//! 命令面（127.0.0.1:18781）：
//!   GET  /                 → 状态
//!   POST /cmd {"cmd":"ping" | "state" | "il2cpp"}
//!   POST /cmd {"cmd":"classes"} → 找 `UnityEngine.UI.InputField` 类，列方法名（只读）
//!   POST /cmd {"cmd":"find"}    → 调 `UnityEngine.Object.FindObjectsOfType(InputField)`，返回实例数（只读）
//!
//! 判据：classes 出现 set_text/get_text；find 返回实例数 ≥1（登录页有邮箱/验证码两个输入框）。

use std::ffi::{c_void, CStr};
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
    fn VirtualQuery(addr: *const c_void, buf: *mut Mbi, len: usize) -> usize;
}

/// `MEMORY_BASIC_INFORMATION`（x64 = 48 字节）。
/// 只用于 scanmem 的「哪些区域可读」判定——判据必须靠 State/Type/Protect 三元组，
/// 单看 Protect 会把 MEM_MAPPED 区也扫进来（读未映射页会 AV 崩游戏）。
#[repr(C)]
struct Mbi {
    base: usize,
    alloc_base: usize,
    alloc_protect: u32,
    _a1: u32,
    region_size: usize,
    state: u32,
    protect: u32,
    typ: u32,
    _a2: u32,
}

#[link(name = "psapi")]
unsafe extern "system" {
    fn EnumProcessModules(h: *mut c_void, arr: *mut *mut c_void, cb: u32, needed: *mut u32) -> i32;
    fn GetModuleFileNameExW(h: *mut c_void, m: *mut c_void, buf: *mut u16, n: u32) -> u32;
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

// ---- 无名序号导出（2026-12-11）：只为对齐系统 dwmapi 的导出序号契约 ----
// 系统 dwmapi：Base=100、103 项（100..202），其中 59 项只有序号没有名字。
// 我们的代理默认 Base=1、44 项 ⇒ 任何「按序号取」的模块（加壳壳层重建 IAT 的常规做法）
// 全部错位，表现为启动弹「无法定位序数 N 于 dwmapi.dll」，点确认后游戏仍能起。
// 这 59 个空实现 + `dwmapi.def` 的 NONAME 占位让序号区间与系统一致
// （判据：tools/pe_exports.py 对照 → 103 项 / range=100..202 / 44 具名）。
macro_rules! stub_noop {
    ($($n:ident),* $(,)?) => {
        $( #[no_mangle] pub extern "system" fn $n() -> i32 { 0 } )*
    };
}

stub_noop!(
    zu_stub_103, zu_stub_104, zu_stub_105, zu_stub_106, zu_stub_107, zu_stub_108,
    zu_stub_109, zu_stub_110,
    zu_stub_112, zu_stub_113, zu_stub_114,
    zu_stub_124, zu_stub_132,
    zu_stub_138, zu_stub_139, zu_stub_140, zu_stub_141, zu_stub_142,
    zu_stub_144, zu_stub_145, zu_stub_146, zu_stub_147, zu_stub_148,
    zu_stub_150, zu_stub_151, zu_stub_152, zu_stub_153, zu_stub_154, zu_stub_155,
    zu_stub_157, zu_stub_158, zu_stub_159, zu_stub_160, zu_stub_161, zu_stub_162,
    zu_stub_163, zu_stub_164, zu_stub_165, zu_stub_166, zu_stub_167, zu_stub_168,
    zu_stub_169, zu_stub_170, zu_stub_171, zu_stub_172, zu_stub_173, zu_stub_174,
    zu_stub_175, zu_stub_176, zu_stub_177, zu_stub_178, zu_stub_179, zu_stub_180,
    zu_stub_181, zu_stub_182,
    zu_stub_184, zu_stub_185, zu_stub_186, zu_stub_187,
);

// ---- il2cpp 绑定 ----

struct Il2 {
    domain_get: extern "system" fn() -> *mut c_void,
    // il2cpp 真实签名：`const Il2CppAssembly* const* il2cpp_domain_get_assemblies(const Il2CppDomain*, size_t* size)`
    // —— size 是 **8 字节**（x64）。曾误声明为 *mut u32：被调用方写 8 字节、调用方只给 4 字节栈变量
    //    → 越界写 4 字节覆盖相邻变量（现象：rva 的 want 打印 0x0 / il2cpp 的 domain 打印 0x0）。
    //   静态证据：GameAssembly.dll `il2cpp_domain_get_assemblies` @RVA 0x11a0be0 里 `mov [rbx], rcx`（8 字节存）。
    domain_get_assemblies: extern "system" fn(*mut c_void, *mut usize) -> *mut *mut c_void,
    assembly_get_image: extern "system" fn(*mut c_void) -> *mut c_void,
    image_get_name: extern "system" fn(*mut c_void) -> *const i8,
    class_from_name: extern "system" fn(*mut c_void, *const i8, *const i8) -> *mut c_void,
    class_get_methods: extern "system" fn(*mut c_void, *mut *mut c_void) -> *mut c_void,
    class_get_method_from_name:
        extern "system" fn(*mut c_void, *const i8, i32) -> *mut c_void,
    method_get_name: extern "system" fn(*mut c_void) -> *const i8,
    class_get_type: extern "system" fn(*mut c_void) -> *mut c_void,
    type_get_object: extern "system" fn(*mut c_void) -> *mut c_void,
    class_get_name: extern "system" fn(*mut c_void) -> *const i8,
    class_get_namespace: extern "system" fn(*mut c_void) -> *const i8,
    runtime_invoke:
        extern "system" fn(*mut c_void, *mut c_void, *mut *mut c_void, *mut *mut c_void) -> *mut c_void,
    array_length: extern "system" fn(*mut c_void) -> u32,
    image_get_class_count: extern "system" fn(*mut c_void) -> usize,
    image_get_class: extern "system" fn(*mut c_void, usize) -> *mut c_void,
    class_get_fields: extern "system" fn(*mut c_void, *mut *mut c_void) -> *mut c_void,
    field_get_name: extern "system" fn(*mut c_void) -> *const i8,
    field_get_type: extern "system" fn(*mut c_void) -> *mut c_void,
    type_get_name: extern "system" fn(*mut c_void) -> *const i8,
    field_static_get_value: usize,
    field_get_flags: usize,
    field_get_offset: usize,
    string_length: usize,
    string_chars: usize,
    array_addr_with_size: usize,
    array_new: usize,
    object_new: usize,
    field_static_set_value: usize,
    custom_attrs_from_field: usize,
    custom_attrs_has_attr: usize,
    custom_attrs_get_attr: usize,
    method_get_param_count: usize,
    method_get_param: usize,
    method_get_return_type: usize,
    thread_attach: usize,
    string_new: usize,
    class_from_il2cpp_type: usize,
    class_is_enum: usize,
}

static IL2: OnceLock<Option<Il2>> = OnceLock::new();

unsafe fn gp(ga: H, name: &[u8]) -> F {
    GetProcAddress(ga, name.as_ptr())
}

fn il2() -> Option<&'static Il2> {
    IL2.get_or_init(|| {
        let ga = GA_BASE.load(Ordering::Relaxed) as H;
        if ga.is_null() {
            return None;
        }
        unsafe {
            let dg = gp(ga, b"il2cpp_domain_get\0");
            let dga = gp(ga, b"il2cpp_domain_get_assemblies\0");
            let agi = gp(ga, b"il2cpp_assembly_get_image\0");
            let ign = gp(ga, b"il2cpp_image_get_name\0");
            let cfn = gp(ga, b"il2cpp_class_from_name\0");
            let cgm = gp(ga, b"il2cpp_class_get_methods\0");
            let cmfn = gp(ga, b"il2cpp_class_get_method_from_name\0");
            let mgn = gp(ga, b"il2cpp_method_get_name\0");
            let cgt = gp(ga, b"il2cpp_class_get_type\0");
            let tgo = gp(ga, b"il2cpp_type_get_object\0");
            let cgn = gp(ga, b"il2cpp_class_get_name\0");
            let gns = gp(ga, b"il2cpp_class_get_namespace\0");
            let rin = gp(ga, b"il2cpp_runtime_invoke\0");
            let alen = gp(ga, b"il2cpp_array_length\0");
            let igcc = gp(ga, b"il2cpp_image_get_class_count\0");
            let igc = gp(ga, b"il2cpp_image_get_class\0");
            let cgf = gp(ga, b"il2cpp_class_get_fields\0");
            let fgn = gp(ga, b"il2cpp_field_get_name\0");
            let fgt = gp(ga, b"il2cpp_field_get_type\0");
            let tgn = gp(ga, b"il2cpp_type_get_name\0");
            let fsv = gp(ga, b"il2cpp_field_static_get_value\0");
            let fgf = gp(ga, b"il2cpp_field_get_flags\0");
            let fgo = gp(ga, b"il2cpp_field_get_offset\0");
            let slen = gp(ga, b"il2cpp_string_length\0");
            let schars = gp(ga, b"il2cpp_string_chars\0");
            let aaws = gp(ga, b"il2cpp_array_addr_with_size\0");
            let anew = gp(ga, b"il2cpp_array_new\0");
            let onew = gp(ga, b"il2cpp_object_new\0");
            let fss = gp(ga, b"il2cpp_field_static_set_value\0");
            let caf = gp(ga, b"il2cpp_custom_attrs_from_field\0");
            let cah = gp(ga, b"il2cpp_custom_attrs_has_attr\0");
            let cag = gp(ga, b"il2cpp_custom_attrs_get_attr\0");
            let mpc = gp(ga, b"il2cpp_method_get_param_count\0");
            let mpg = gp(ga, b"il2cpp_method_get_param\0");
            let mrt = gp(ga, b"il2cpp_method_get_return_type\0");
            let tatt = gp(ga, b"il2cpp_thread_attach\0");
            let snew = gp(ga, b"il2cpp_string_new\0");
            let cfit = gp(ga, b"il2cpp_class_from_il2cpp_type\0");
            let cie = gp(ga, b"il2cpp_class_is_enum\0");
            if [
                dg as usize, dga as usize, agi as usize, ign as usize, cfn as usize, cgm as usize,
                cmfn as usize, mgn as usize, cgt as usize, tgo as usize, cgn as usize, gns as usize,
                rin as usize, alen as usize, igcc as usize, igc as usize,
                cgf as usize, fgn as usize, fgt as usize, tgn as usize,
            ]
            .iter()
            .any(|x| *x == 0)
            {
                return None;
            }
            Some(Il2 {
                domain_get: std::mem::transmute(dg),
                domain_get_assemblies: std::mem::transmute(dga),
                assembly_get_image: std::mem::transmute(agi),
                image_get_name: std::mem::transmute(ign),
                class_from_name: std::mem::transmute(cfn),
                class_get_methods: std::mem::transmute(cgm),
                class_get_method_from_name: std::mem::transmute(cmfn),
                method_get_name: std::mem::transmute(mgn),
                class_get_type: std::mem::transmute(cgt),
                type_get_object: std::mem::transmute(tgo),
                class_get_name: std::mem::transmute(cgn),
                class_get_namespace: std::mem::transmute(gns),
                runtime_invoke: std::mem::transmute(rin),
                array_length: std::mem::transmute(alen),
                image_get_class_count: std::mem::transmute(igcc),
                image_get_class: std::mem::transmute(igc),
                class_get_fields: std::mem::transmute(cgf),
                field_get_name: std::mem::transmute(fgn),
                field_get_type: std::mem::transmute(fgt),
                type_get_name: std::mem::transmute(tgn),
                field_static_get_value: fsv as usize,
                field_get_flags: fgf as usize,
                field_get_offset: fgo as usize,
                string_length: slen as usize,
                string_chars: schars as usize,
                array_addr_with_size: aaws as usize,
                array_new: anew as usize,
                object_new: onew as usize,
                field_static_set_value: fss as usize,
                custom_attrs_from_field: caf as usize,
                custom_attrs_has_attr: cah as usize,
                custom_attrs_get_attr: cag as usize,
                method_get_param_count: mpc as usize,
                method_get_param: mpg as usize,
                method_get_return_type: mrt as usize,
                thread_attach: tatt as usize,
                string_new: snew as usize,
                class_from_il2cpp_type: cfit as usize,
                class_is_enum: cie as usize,
            })
        }
    })
    .as_ref()
}

fn cstr(p: *const i8) -> String {
    if p.is_null() {
        return String::new();
    }
    unsafe { CStr::from_ptr(p).to_string_lossy().to_string() }
}

/// 遍历所有 assembly 的 image，找指定命名空间的类。
fn find_class(ns: &str, name: &str) -> Option<(*mut c_void, String)> {
    let i = il2()?;
    let ns_s = format!("{}\0", ns);
    let nm_s = format!("{}\0", name);
    unsafe {
        let domain = (i.domain_get)();
        if domain.is_null() {
            return None;
        }
        let mut n: usize = 0;
        let arr = (i.domain_get_assemblies)(domain, &mut n);
        if arr.is_null() {
            return None;
        }
        for k in 0..n {
            let asm = *arr.add(k as usize);
            if asm.is_null() {
                continue;
            }
            let img = (i.assembly_get_image)(asm);
            if img.is_null() {
                continue;
            }
            let cls = (i.class_from_name)(img, ns_s.as_ptr() as *const i8, nm_s.as_ptr() as *const i8);
            if !cls.is_null() {
                let iname = cstr((i.image_get_name)(img));
                return Some((cls, iname));
            }
        }
    }
    None
}

/// 全库类名扫描：遍历所有 assembly/image 的类，按关键字（大小写不敏感、匹配 ns.name）过滤。
/// 用途：metadata 加密导致类名不在二进制明文里，只能从运行时拿——这是「在源码里找」的入口。
fn scan_classes_json(keyword: &str, limit: usize) -> String {
    let i = match il2() {
        Some(i) => i,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    let kw = keyword.to_lowercase();
    let mut out: Vec<String> = Vec::new();
    let mut total = 0usize;
    unsafe {
        let domain = (i.domain_get)();
        if domain.is_null() {
            return "{\"ok\":false,\"error\":\"domain_null\"}".to_string();
        }
        let mut n: usize = 0;
        let arr = (i.domain_get_assemblies)(domain, &mut n);
        if arr.is_null() {
            return "{\"ok\":false,\"error\":\"assemblies_null\"}".to_string();
        }
        for k in 0..n {
            let asm = *arr.add(k as usize);
            if asm.is_null() {
                continue;
            }
            let img = (i.assembly_get_image)(asm);
            if img.is_null() {
                continue;
            }
            let iname = cstr((i.image_get_name)(img));
            let cc = (i.image_get_class_count)(img);
            for c in 0..cc {
                let cls = (i.image_get_class)(img, c);
                if cls.is_null() {
                    continue;
                }
                let cname = cstr((i.class_get_name)(cls));
                let ns = cstr((i.class_get_namespace)(cls));
                let full = if ns.is_empty() {
                    cname.clone()
                } else {
                    format!("{}.{}", ns, cname)
                };
                if !kw.is_empty() && !full.to_lowercase().contains(&kw) {
                    continue;
                }
                total += 1;
                if out.len() < limit {
                    out.push(format!(
                        "{{\"cls\":\"{}\",\"asm\":\"{}\",\"ptr\":\"{:p}\"}}",
                        json_escape(&full),
                        json_escape(&iname),
                        cls
                    ));
                }
            }
        }
    }
    format!(
        "{{\"ok\":true,\"keyword\":\"{}\",\"total\":{},\"items\":[{}]}}",
        json_escape(keyword),
        total,
        out.join(",")
    )
}

/// 列类的方法：名字 + MethodInfo 指针 + 编译后代码地址 + RVA。
/// 用途：字段名解释不了二进制时，方法体是唯一可读的真相（GameAssembly 未加壳）。
fn methods_json(ns: &str, name: &str) -> String {
    let i = match il2() {
        Some(i) => i,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    let ga = GA_BASE.load(Ordering::Relaxed);
    let mut out: Vec<String> = Vec::new();
    unsafe {
        let mut it: *mut c_void = std::ptr::null_mut();
        loop {
            let m = (i.class_get_methods)(cls, &mut it);
            if m.is_null() {
                break;
            }
            let mname = cstr((i.method_get_name)(m));
            let code = *(m as *const usize);
            let rva = if ga != 0 && code > ga { code - ga } else { 0 };
            out.push(format!(
                "{{\"name\":\"{}\",\"ptr\":\"{:p}\",\"code\":\"{:#x}\",\"rva\":\"{:#x}\"}}",
                json_escape(&mname),
                m,
                code,
                rva
            ));
        }
    }
    format!(
        "{{\"ok\":true,\"class\":\"{}\",\"image\":\"{}\",\"ga\":\"{:#x}\",\"methods\":[{}]}}",
        json_escape(name),
        json_escape(&image),
        ga,
        out.join(",")
    )
}

fn classes_json(ns: &str, name: &str, filter: &str) -> String {
    if il2().is_none() {
        return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string();
    }
    match find_class(ns, name) {
        None => "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
        Some((cls, image)) => {
            let i = il2().unwrap();
            let mut names: Vec<String> = Vec::new();
            unsafe {
                let mut iter: *mut c_void = std::ptr::null_mut();
                let mut guard = 0;
                loop {
                    let m = (i.class_get_methods)(cls, &mut iter);
                    if m.is_null() || guard > 400 {
                        break;
                    }
                    let n = cstr((i.method_get_name)(m));
                    let hit = filter.is_empty()
                        || n.to_lowercase().contains(&filter.to_lowercase());
                    if hit {
                        names.push(n);
                    }
                    if names.len() >= 120 {
                        break;
                    }
                    guard += 1;
                }
            }
            format!(
                "{{\"ok\":true,\"class\":\"{}\",\"image\":\"{}\",\"text_methods\":[{}]}}",
                cstr(unsafe { (i.class_get_name)(cls) }),
                image,
                names
                    .iter()
                    .map(|s| format!("\"{}\"", s))
                    .collect::<Vec<_>>()
                    .join(",")
            )
        }
    }
}

fn find_json(ns: &str, name: &str) -> String {
    if il2().is_none() {
        return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string();
    }
    let ui = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"inputfield_not_found\"}".to_string(),
    };
    let obj = match find_class("UnityEngine", "Object") {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"object_class_not_found\"}".to_string(),
    };
    let i = il2().unwrap();
    unsafe {
        let m1 = (i.class_get_method_from_name)(obj.0, b"FindObjectsOfType\0".as_ptr() as *const i8, 1);
        let m2 = (i.class_get_method_from_name)(obj.0, b"FindObjectsByType\0".as_ptr() as *const i8, 2);
        let typ = (i.class_get_type)(ui.0);
        if typ.is_null() {
            return "{\"ok\":false,\"error\":\"type_null\"}".to_string();
        }
        let tobj = (i.type_get_object)(typ);
        if tobj.is_null() {
            return "{\"ok\":false,\"error\":\"type_object_null\"}".to_string();
        }
        let mut params: [*mut c_void; 2] = [tobj, std::ptr::null_mut()];
        let mut exc: *mut c_void = std::ptr::null_mut();
        let (used, method) = if !m1.is_null() {
            ("FindObjectsOfType", m1)
        } else if !m2.is_null() {
            ("FindObjectsByType", m2)
        } else {
            return "{\"ok\":false,\"error\":\"find_method_not_found\"}".to_string();
        };
        params[1] = 0 as *mut c_void; // FindObjectsSortMode.None
        let ret = (i.runtime_invoke)(method, std::ptr::null_mut(), params.as_mut_ptr(), &mut exc);
        if !exc.is_null() {
            return format!("{{\"ok\":false,\"error\":\"exception\",\"method\":\"{}\"}}", used);
        }
        if ret.is_null() {
            return format!("{{\"ok\":false,\"error\":\"null_return\",\"method\":\"{}\"}}", used);
        }
        let count = (i.array_length)(ret);
        format!(
            "{{\"ok\":true,\"method\":\"{}\",\"count\":{},\"array\":\"{:p}\",\"type\":\"{:p}\"}}",
            used, count, ret, typ
        )
    }
}

fn search_json(ns_sub: &str, name_sub: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    let mut out: Vec<String> = Vec::new();
    unsafe {
        let domain = (i.domain_get)();
        if domain.is_null() {
            return "{\"ok\":false,\"error\":\"domain_null\"}".to_string();
        }
        let mut n: usize = 0;
        let arr = (i.domain_get_assemblies)(domain, &mut n);
        if arr.is_null() {
            return "{\"ok\":false,\"error\":\"assemblies_null\"}".to_string();
        }
        'outer: for k in 0..n as usize {
            let asm = *arr.add(k);
            if asm.is_null() {
                continue;
            }
            let img = (i.assembly_get_image)(asm);
            if img.is_null() {
                continue;
            }
            let cnt = (i.image_get_class_count)(img);
            for ci in 0..cnt {
                let cls = (i.image_get_class)(img, ci);
                if cls.is_null() {
                    continue;
                }
                let nm = cstr((i.class_get_name)(cls));
                let ns = cstr((i.class_get_namespace)(cls));
                let full = if ns.is_empty() { nm.clone() } else { format!("{}.{}", ns, nm) };
                let hit_ns = ns_sub.is_empty()
                    || full.to_lowercase().contains(&ns_sub.to_lowercase());
                let hit_nm = name_sub.is_empty()
                    || nm.to_lowercase().contains(&name_sub.to_lowercase());
                if hit_ns && hit_nm {
                    out.push(format!("\"{}\"", full));
                    if out.len() >= 80 {
                        break 'outer;
                    }
                }
            }
        }
    }
    format!(
        "{{\"ok\":true,\"count\":{},\"classes\":[{}]}}",
        out.len(),
        out.join(",")
    )
}

fn fields_json(ns: &str, name: &str) -> String {
    if il2().is_none() {
        return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string();
    }
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    let i = il2().unwrap();
    let mut out: Vec<String> = Vec::new();
    unsafe {
        let mut iter: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut iter);
            if f.is_null() || guard > 200 {
                break;
            }
            let nm = cstr((i.field_get_name)(f));
            let ty = cstr((i.type_get_name)((i.field_get_type)(f)));
            out.push(format!("{}:{}", nm, ty));
            guard += 1;
        }
    }
    format!(
        "{{\"ok\":true,\"class\":\"{}\",\"image\":\"{}\",\"fields\":[{}]}}",
        cstr(unsafe { (i.class_get_name)(cls) }),
        image,
        out.iter().map(|s| format!("\"{}\"", s)).collect::<Vec<_>>().join(",")
    )
}

/// 读字段上的自定义属性（默认 `[ProtoBuf.ProtoMember]`）：字段名 / 类型 / 属性对象各字段值。
/// 用途：protobuf-net 的字段号只存在于 `ProtoMemberAttribute.tag` 字段里，类上没有 WriteTo 可读。
fn attrs_json(ns: &str, name: &str, attr_ns: &str, attr_name: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    if i.custom_attrs_from_field == 0 || i.custom_attrs_has_attr == 0 || i.custom_attrs_get_attr == 0 {
        return "{\"ok\":false,\"error\":\"export_missing\"}".to_string();
    }
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    let (acls, aimage) = match find_class(attr_ns, attr_name) {
        Some(v) => v,
        None => {
            return format!(
                "{{\"ok\":false,\"error\":\"attr_class_not_found\",\"attr\":\"{}.{}\"}}",
                json_escape(attr_ns),
                json_escape(attr_name)
            )
        }
    };
    let (caf, cah, cag, fgo) = unsafe {
        (
            std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> *mut c_void>(
                i.custom_attrs_from_field,
            ),
            std::mem::transmute::<usize, extern "system" fn(*mut c_void, *mut c_void) -> i32>(
                i.custom_attrs_has_attr,
            ),
            std::mem::transmute::<usize, extern "system" fn(*mut c_void, *mut c_void) -> *mut c_void>(
                i.custom_attrs_get_attr,
            ),
            std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(
                i.field_get_offset,
            ),
        )
    };
    let mut out: Vec<String> = Vec::new();
    let mut hits = 0usize;
    unsafe {
        let mut iter: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut iter);
            if f.is_null() || guard > 300 {
                break;
            }
            guard += 1;
            let nm = cstr((i.field_get_name)(f));
            let ty = cstr((i.type_get_name)((i.field_get_type)(f)));
            let info = caf(f);
            let mut attrs: Vec<String> = Vec::new();
            if !info.is_null() && cah(info, acls) != 0 {
                let obj = cag(info, acls);
                if !obj.is_null() {
                    hits += 1;
                    let mut aiter: *mut c_void = std::ptr::null_mut();
                    let mut aguard = 0;
                    let mut kv: Vec<String> = Vec::new();
                    loop {
                        let af = (i.class_get_fields)(acls, &mut aiter);
                        if af.is_null() || aguard > 40 {
                            break;
                        }
                        aguard += 1;
                        let anm = cstr((i.field_get_name)(af));
                        let aty = cstr((i.type_get_name)((i.field_get_type)(af)));
                        let off = fgo(af) as usize;
                        let val = read_value((obj as *mut u8).add(off), &aty);
                        kv.push(format!(
                            "\"{}\":\"{}\"",
                            json_escape(&anm),
                            val.replace('"', "'")
                        ));
                    }
                    attrs.push(format!(
                        "{{\"type\":\"{}.{}\",\"values\":{{{}}}}}",
                        json_escape(attr_ns),
                        json_escape(attr_name),
                        kv.join(",")
                    ));
                }
            }
            out.push(format!(
                "{{\"field\":\"{}\",\"type\":\"{}\",\"attrs\":[{}]}}",
                json_escape(&nm),
                json_escape(&ty),
                attrs.join(",")
            ));
        }
    }
    format!(
        "{{\"ok\":true,\"class\":\"{}\",\"image\":\"{}\",\"attr_class\":\"{}\",\"attr_image\":\"{}\",\"with_attr\":{},\"fields\":[{}]}}",
        json_escape(name),
        json_escape(&image),
        json_escape(attr_name),
        json_escape(&aimage),
        hits,
        out.join(",")
    )
}

// ---- 静态字段读 / 实例字段读（本轮新增） ----

fn read_str_at(ptr: *mut c_void) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return String::new(),
    };
    if ptr.is_null() || i.string_length == 0 || i.string_chars == 0 {
        return String::new();
    }
    unsafe {
        let len: i32 = std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(
            i.string_length,
        )(ptr);
        if len <= 0 || len > 8192 {
            return format!("<il2cpp_string len={}>", len);
        }
        let chars = std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> *const u16>(
            i.string_chars,
        )(ptr);
        if chars.is_null() {
            return String::new();
        }
        let s = String::from_utf16_lossy(std::slice::from_raw_parts(chars, len as usize));
        json_escape(&s)
    }
}

/// 判 Il2CppType 是否 enum（值类型，按 4 字节读）。导出缺失时返回 false（行为回退到原样）。
fn ty_is_enum(tp: *mut c_void) -> bool {
    unsafe {
        let i = match il2() {
            Some(v) => v,
            None => return false,
        };
        if i.class_from_il2cpp_type == 0 || i.class_is_enum == 0 || tp.is_null() {
            return false;
        }
        let cls = std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> *mut c_void>(
            i.class_from_il2cpp_type,
        )(tp);
        if cls.is_null() {
            return false;
        }
        std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> u8>(i.class_is_enum)(cls) != 0
    }
}

fn read_value(raw: *mut u8, ty: &str) -> String {
    unsafe {
        match ty {
            "System.Boolean" => format!("{}", *raw != 0),
            "System.Byte" => format!("{}", *raw),
            "System.Int16" => format!("{}", *(raw as *const i16)),
            "System.UInt16" => format!("{}", *(raw as *const u16)),
            "System.Int32" => format!("{}", *(raw as *const i32)),
            "System.UInt32" => format!("{}", *(raw as *const u32)),
            "System.Int64" => format!("{}", *(raw as *const i64)),
            "System.UInt64" => format!("{}", *(raw as *const u64)),
            "System.Single" => format!("{}", *(raw as *const f32)),
            "System.Double" => format!("{}", *(raw as *const f64)),
            "System.String" => {
                let p = *(raw as *const usize) as *mut c_void;
                if p.is_null() {
                    "null".to_string()
                } else {
                    format!("\"{}\"", read_str_at(p))
                }
            }
            _ => {
                let p = *(raw as *const usize);
                if ty.ends_with("[]") {
                    let arr = p as *mut c_void;
                    let i = match il2() {
                        Some(v) => v,
                        None => return "null".to_string(),
                    };
                    if arr.is_null() || i.array_addr_with_size == 0 {
                        return "null".to_string();
                    }
                    let n = (i.array_length)(arr);
                    let show = n.min(64) as usize;
                    let elem = if ty.starts_with("System.Byte") { 1 } else { 8 };
                    let data = std::mem::transmute::<usize, extern "system" fn(*mut c_void, i32, usize) -> *mut u8>(
                        i.array_addr_with_size,
                    )(arr, elem, 0);
                    let mut hex = String::new();
                    if !data.is_null() {
                        for k in 0..show {
                            hex.push_str(&format!("{:02x}", *(data.add(k))));
                        }
                    }
                    format!("array(len={},hex={})", n, hex)
                } else {
                    format!("0x{:x}", p)
                }
            }
        }
    }
}

fn statics_json(ns: &str, name: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    if i.field_static_get_value == 0 || i.field_get_flags == 0 {
        return "{\"ok\":false,\"error\":\"export_missing\"}".to_string();
    }
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    let mut out: Vec<String> = Vec::new();
    unsafe {
        let fsv = std::mem::transmute::<usize, extern "system" fn(*mut c_void, *mut c_void)>(
            i.field_static_get_value,
        );
        let fgf =
            std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(i.field_get_flags);
        let mut iter: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut iter);
            if f.is_null() || guard > 300 {
                break;
            }
            guard += 1;
            let flags = fgf(f);
            // FieldAttributes.Static = 0x10
            if flags & 0x10 == 0 {
                continue;
            }
            let nm = cstr((i.field_get_name)(f));
            let ftype = (i.field_get_type)(f);
            let ty = cstr((i.type_get_name)(ftype));
            let ty_read = if ty_is_enum(ftype) {
                "System.UInt32".to_string()
            } else {
                ty.clone()
            };
            let mut buf = [0u8; 8];
            fsv(f, buf.as_mut_ptr() as *mut c_void);
            out.push(format!("\"{}\":\"{}\"", nm, read_value(buf.as_mut_ptr(), &ty_read)));
        }
    }
    format!(
        "{{\"ok\":true,\"class\":\"{}\",\"image\":\"{}\",\"statics\":{{{}}}}}",
        cstr(unsafe { (i.class_get_name)(cls) }),
        image,
        out.join(",")
    )
}

fn getfield_json(ns: &str, name: &str, field: &str, obj_hex: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    let (cls, _image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    let objp: usize = usize::from_str_radix(obj_hex.trim_start_matches("0x"), 16).unwrap_or(0);
    unsafe {
        let mut iter: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut iter);
            if f.is_null() || guard > 300 {
                break;
            }
            guard += 1;
            if cstr((i.field_get_name)(f)) != field {
                continue;
            }
            let ftype = (i.field_get_type)(f);
            let ty = cstr((i.type_get_name)(ftype));
            // 🔴 enum 是值类型（4 字节）。按引用读 8 字节会拼上相邻字段 ⇒ 读成垃圾（实测 `_currentBattleType` = 0x5f9d370002627879）。
            let ty_read = if ty_is_enum(ftype) {
                "System.UInt32".to_string()
            } else {
                ty.clone()
            };
            let mut buf = [0u8; 8];
            let flags = if i.field_get_flags != 0 {
                std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(
                    i.field_get_flags,
                )(f)
            } else {
                0
            };
            if flags & 0x10 != 0 {
                if i.field_static_get_value == 0 {
                    return "{\"ok\":false,\"error\":\"export_missing\"}".to_string();
                }
                std::mem::transmute::<usize, extern "system" fn(*mut c_void, *mut c_void)>(
                    i.field_static_get_value,
                )(f, buf.as_mut_ptr() as *mut c_void);
            } else {
                if objp == 0 || i.field_get_offset == 0 {
                    return "{\"ok\":false,\"error\":\"need_obj\"}".to_string();
                }
                let off: usize = std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> usize>(
                    i.field_get_offset,
                )(f);
                let src = (objp + off) as *const u8;
                std::ptr::copy_nonoverlapping(src, buf.as_mut_ptr(), 8);
            }
            return format!(
                "{{\"ok\":true,\"field\":\"{}\",\"type\":\"{}\",\"value\":\"{}\"}}",
                field,
                ty,
                read_value(buf.as_mut_ptr(), &ty_read)
            );
        }
    }
    "{\"ok\":false,\"error\":\"field_not_found\"}".to_string()
}

fn setstatic_json(ns: &str, name: &str, field: &str, value: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    if i.field_static_set_value == 0 {
        return "{\"ok\":false,\"error\":\"export_missing\"}".to_string();
    }
    let (cls, _image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    unsafe {
        let mut iter: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut iter);
            if f.is_null() || guard > 300 {
                break;
            }
            guard += 1;
            if cstr((i.field_get_name)(f)) != field {
                continue;
            }
            let ty = cstr((i.type_get_name)((i.field_get_type)(f)));
            let mut buf = [0u8; 8];
            match ty.as_str() {
                "System.Boolean" => {
                    buf[0] = if value == "true" || value == "1" { 1 } else { 0 };
                }
                "System.Int32" | "System.UInt32" => {
                    let v: u32 = value.parse().unwrap_or(0);
                    buf[..4].copy_from_slice(&v.to_le_bytes());
                }
                "System.Int64" | "System.UInt64" => {
                    let v: u64 = value.parse().unwrap_or(0);
                    buf.copy_from_slice(&v.to_le_bytes());
                }
                _ => return "{\"ok\":false,\"error\":\"unsupported_type\",\"type\":\"\"}".to_string(),
            }
            std::mem::transmute::<usize, extern "system" fn(*mut c_void, *mut c_void)>(
                i.field_static_set_value,
            )(f, buf.as_mut_ptr() as *mut c_void);
            let mut rb = [0u8; 8];
            std::mem::transmute::<usize, extern "system" fn(*mut c_void, *mut c_void)>(
                i.field_static_get_value,
            )(f, rb.as_mut_ptr() as *mut c_void);
            return format!(
                "{{\"ok\":true,\"field\":\"{}\",\"type\":\"{}\",\"now\":\"{}\"}}",
                field,
                ty,
                read_value(rb.as_mut_ptr(), &ty)
            );
        }
    }
    "{\"ok\":false,\"error\":\"field_not_found\"}".to_string()
}

fn peek_json(addr_s: &str, len: usize) -> String {
    let a: usize = usize::from_str_radix(addr_s.trim_start_matches("0x"), 16).unwrap_or(0);
    if a == 0 || len == 0 || len > 256 {
        return "{\"ok\":false,\"error\":\"bad_args\"}".to_string();
    }
    let mut s = String::new();
    unsafe {
        for k in 0..len {
            s.push_str(&format!("{:02x}", *((a + k) as *const u8)));
        }
    }
    format!("{{\"ok\":true,\"addr\":\"{:#x}\",\"hex\":\"{}\"}}", a, s)
}

fn udptest_json(port: u16) -> String {
    static STARTED: AtomicUsize = AtomicUsize::new(0);
    if STARTED.swap(1, Ordering::SeqCst) != 0 {
        return format!("{{\"ok\":true,\"already\":true,\"port\":{}}}", port);
    }
    std::thread::spawn(move || match std::net::UdpSocket::bind(("127.0.0.1", port)) {
        Ok(s) => {
            log_line(&format!("UDPTEST listening 127.0.0.1:{}", port));
            let mut buf = [0u8; 4096];
            loop {
                match s.recv_from(&mut buf) {
                    Ok((n, peer)) => log_line(&format!(
                        "UDPTEST recv n={} peer={} head={}",
                        n,
                        peer,
                        hexhead(buf.as_ptr(), n)
                    )),
                    Err(e) => {
                        log_line(&format!("UDPTEST err {}", e));
                        break;
                    }
                }
            }
        }
        Err(e) => log_line(&format!("UDPTEST bind fail 127.0.0.1:{} {}", port, e)),
    });
    format!("{{\"ok\":true,\"listening\":true,\"port\":{}}}", port)
}

/// 按 il2cpp klass 指针扫本进程私有可写内存，找对象实例（对象头首 8 字节 = `Il2CppClass*`）。
/// 为什么在进程内做：外部 python 读 HIGH 完整性进程被拒（`OpenProcess err 5`）。
/// 用法：`{"cmd":"scanmem","klass":"0xe196eb10","limit":8,"maxmb":2048}`。
/// 判据：命中地址回填 `getfield`（`obj=<addr>`）能读出实例字段；扫到即证明该类型有活实例。
fn scanmem_json(klass_s: &str, limit: usize, maxmb: usize) -> String {
    let target = usize::from_str_radix(klass_s.trim_start_matches("0x"), 16).unwrap_or(0);
    if target == 0 {
        return "{\"ok\":false,\"error\":\"bad_klass\"}".to_string();
    }
    let want = target as u64;
    let cap = maxmb.saturating_mul(1024 * 1024);
    let mut hits: Vec<String> = Vec::new();
    let mut addr: usize = 0x1_0000;
    let mut scanned: usize = 0;
    unsafe {
        while addr < 0x0000_7FFF_FFFF_FFFF && hits.len() < limit && scanned < cap {
            let mut mbi: Mbi = std::mem::zeroed();
            if VirtualQuery(addr as *const c_void, &mut mbi, std::mem::size_of::<Mbi>()) == 0 {
                break;
            }
            let base = mbi.base;
            let size = mbi.region_size;
            if size == 0 {
                break;
            }
            // 只扫「已提交 + 私有 + 读/写」：托管堆就是这三条；映射区（MEM_MAPPED）跳过防 AV。
            let usable = mbi.state == 0x1000
                && mbi.typ == 0x20000
                && (mbi.protect == 0x04 || mbi.protect == 0x40);
            if usable && size < (1usize << 31) {
                let mut p = base;
                let end = base + size;
                while p + 8 <= end && hits.len() < limit {
                    if *(p as *const u64) == want {
                        hits.push(format!("{:#x}", p));
                    }
                    p += 8;
                }
                scanned += size;
            }
            addr = base + size;
        }
    }
    format!(
        "{{\"ok\":true,\"klass\":\"{:#x}\",\"scanned_mb\":{},\"count\":{},\"hits\":[{}]}}",
        target,
        scanned / (1024 * 1024),
        hits.len(),
        hits
            .iter()
            .map(|s| format!("\"{}\"", s))
            .collect::<Vec<_>>()
            .join(",")
    )
}

/// 按字节串扫本进程内存（**含 MEM_IMAGE 映射段**，与 scanmem 只扫 MEM_PRIVATE 不同）。
///
/// 为什么需要：`AssetBundle.SetAssetBundleDecryptKey` 的 native 实现把 key 写进
/// UnityPlayer 的 `.data`（MEM_IMAGE）；`scanmem` 扫不到映射段，peek 又只能逐地址读。
/// 用它可以把「运行时才出现的 16 字节」在全进程里定位到具体地址。
///
/// 用法：`{"cmd":"scanbytes","hex":"41414242434344","limit":32,"maxmb":4096}`。
/// 判据：命中地址回填 `peek` 能读出同一串；地址落在 image 段 = 全局变量，落在私有堆 = 托管对象。
fn scanbytes_json(hex_s: &str, limit: usize, maxmb: usize) -> String {
    let h = hex_s.trim_start_matches("0x");
    if h.len() < 2 || h.len() % 2 != 0 {
        return "{\"ok\":false,\"error\":\"bad_hex\"}".to_string();
    }
    let mut needle: Vec<u8> = Vec::new();
    let mut i = 0;
    while i + 2 <= h.len() {
        match u8::from_str_radix(&h[i..i + 2], 16) {
            Ok(v) => needle.push(v),
            Err(_) => return "{\"ok\":false,\"error\":\"bad_hex\"}".to_string(),
        }
        i += 2;
    }
    if needle.is_empty() {
        return "{\"ok\":false,\"error\":\"bad_hex\"}".to_string();
    }
    let cap = maxmb.saturating_mul(1024 * 1024);
    let mut hits: Vec<String> = Vec::new();
    let mut addr: usize = 0x1_0000;
    let mut scanned: usize = 0;
    let nlen = needle.len();
    let first = needle[0];
    unsafe {
        while addr < 0x0000_7FFF_FFFF_FFFF && hits.len() < limit && scanned < cap {
            let mut mbi: Mbi = std::mem::zeroed();
            if VirtualQuery(addr as *const c_void, &mut mbi, std::mem::size_of::<Mbi>()) == 0 {
                break;
            }
            let base = mbi.base;
            let size = mbi.region_size;
            if size == 0 {
                break;
            }
            let prot = mbi.protect & 0xFF;
            // PAGE_GUARD(0x100) / PAGE_NOACCESS(0x01) 必须显式排除：
            // 2026-12-14 事故 —— 上面把 protect 只做 & 0xFF，带 guard 位的页会被当可读，
            // 逐字节读触发 STATUS_GUARD_PAGE_VIOLATION(0x80000001)，把游戏进程直接打死。
            let guard = (mbi.protect & 0x100) != 0;
            let readable = mbi.state == 0x1000
                && !guard
                && prot != 0x01
                && (prot == 0x02
                    || prot == 0x04
                    || prot == 0x08
                    || prot == 0x20
                    || prot == 0x40
                    || prot == 0x80);
            if readable && size < (1usize << 31) {
                let pb = base as *const u8;
                let mut off = 0usize;
                while off + nlen <= size && hits.len() < limit {
                    if *pb.add(off) == first {
                        let mut ok = true;
                        let mut k = 1usize;
                        while k < nlen {
                            if *pb.add(off + k) != needle[k] {
                                ok = false;
                                break;
                            }
                            k += 1;
                        }
                        if ok {
                            hits.push(format!("{:#x}", base + off));
                        }
                    }
                    off += 1;
                }
                scanned += size;
            }
            addr = base + size;
        }
    }
    format!(
        "{{\"ok\":true,\"needle\":\"{}\",\"scanned_mb\":{},\"count\":{},\"hits\":[{}]}}",
        h,
        scanned / (1024 * 1024),
        hits.len(),
        hits.iter()
            .map(|s| format!("\"{}\"", s))
            .collect::<Vec<_>>()
            .join(",")
    )
}

/// 观测面汇总：一条命令回答「收到几个 UDP 包 / 其中 KCP 特征几条 / 来源是谁 / 读没读走」。
/// 判据：`rxPkts > 0` = UDP socket 上确有 `ret > 0` 的读（包到且被读走）；
///       `rxEagain` 远大于 `rxPkts` = 轮询空转（真没包）；`tcpPkts > 0` = 钩子活着。
fn udpstats_json() -> String {
    let g = |a: &AtomicUsize| a.load(Ordering::Relaxed);
    format!(
        "{{\"ok\":true,\"calls\":{},\"udp\":{},\"fromGate\":{},\"fromTest\":{},\"fromOther\":{},\
         \"len32\":{},\"len33\":{},\"len36\":{},\"len189\":{},\"lenOther\":{},\"small\":{},\
         \"cand\":{},\"candKcp\":{},\"lastLen\":{},\"lastPort\":{},\"logged\":{},\
         \"rxPkts\":{},\"rxBytes\":{},\"tcpPkts\":{},\"rxUnknown\":{},\
         \"rx32\":{},\"rx33\":{},\"rx36\":{},\"rx48\":{},\"rx57\":{},\"rx83\":{},\"rx189\":{},\"rxOther\":{},\
         \"rxLastLen\":{},\"rxLastSock\":{},\"rxEagain\":{},\"rxPending\":{},\"rxErrOther\":{},\"rxFromNull\":{}}}",
        g(&HOOK_CALLS),
        g(&UDP_PKTS),
        g(&UDP_FROM_GATE),
        g(&UDP_FROM_TEST),
        g(&UDP_FROM_OTHER),
        g(&UDP_LEN_32),
        g(&UDP_LEN_33),
        g(&UDP_LEN_36),
        g(&UDP_LEN_189),
        g(&UDP_LEN_OTHER),
        g(&UDP_SMALL),
        g(&CAND_PKTS),
        g(&CAND_KCP),
        g(&UDP_LAST_LEN),
        g(&UDP_LAST_PORT),
        g(&HOOK_PKTS),
        g(&RX_PKTS),
        g(&RX_BYTES),
        g(&RX_TCP_PKTS),
        g(&RX_TYPE_UNKNOWN),
        g(&RX_LEN_32),
        g(&RX_LEN_33),
        g(&RX_LEN_36),
        g(&RX_LEN_48),
        g(&RX_LEN_57),
        g(&RX_LEN_83),
        g(&RX_LEN_189),
        g(&RX_LEN_OTHER),
        g(&RX_LAST_LEN),
        g(&RX_LAST_SOCK),
        g(&RX_EAGAIN),
        g(&RX_PENDING),
        g(&RX_ERR_OTHER),
        g(&RX_FROM_NULL)
    )
}

/// 观测面自检（todo #68 ①）：进程内自环造已知 UDP/TCP 流量，逐项验证计数器是否按其定义增长。
///
/// 为什么需要：2026-12-03 连续出现三轮「假 0」（`udp` 只按 from 记、`rxPkts` 在 from 为空时整条
/// 读路径隐形），每次都要靠一次起游戏才发现口径坏了。本命令把「钩子在跑且口径正确」变成可跑的自检。
///
/// 判据（全部通过才 `pass:true`）：
///   rxPkts +4 · rxBytes +227 · rx48 +3 · rx83 +1（3×48 B + 1×83 B，经 `recv` 读 = 客户端实际路径）
///   tcpPkts ≥ +1（TCP read 走 recv → note_nofrom → SOCK_STREAM）
///   rxFromNull 不变（`recv` 不带 from，不应记入该桶）
/// 直接调 ws2_32!recv（4 参数、无 from）——这正是 .NET `Socket.Receive` 在 connected UDP 上
/// 走的路径（`KcpSocket.ProcessReceivePackets` 栈实测），所以自检必须打这条，而不是 WSARecv。
///
/// 2026-12-03 教训与后续（v12 已修）：第一版用 `WSARecv` 自检，**进程直接 AV（0xC0000005）**——
/// `hook_wsarecv` 的 `copy_len=18` 从未被真实调用过（客户端不跳这条），trampoline 切在
/// `+15: mov [rsp+0x20],rdi`（15..19）的中间。修法 = 按 capstone 实测指令边界改为 20
/// （`agent/disasm_ws2.py`），并给自检加一条 WSARecv 冒烟项——未验证的 hook 路径必须先经自检，
/// 再谈结论（判例 `2026-12-03_selftest-exposes-wsarecv-hook-crash`）。
fn recv_once(sock: usize, buf: &mut [u8]) -> i32 {
    unsafe {
        let name: Vec<u16> = "ws2_32.dll\0".encode_utf16().collect();
        let m = GetModuleHandleW(name.as_ptr());
        if m.is_null() {
            return -99;
        }
        let p = GetProcAddress(m, b"recv\0".as_ptr());
        if p.is_null() {
            return -98;
        }
        let f: extern "system" fn(usize, *mut u8, i32, i32) -> i32 = std::mem::transmute(p);
        f(sock, buf.as_mut_ptr(), buf.len() as i32, 0)
    }
}

/// 直接调 ws2_32!WSARecv（经我们的 inline hook / trampoline）读一次。
/// 这正是 v8 崩溃的那条路径：`copy_len` 修成指令边界（20）后，它必须能正常返回。
/// 返回值 (rc, n)：rc==0 且 n==期望长度 才算通。
fn wsarecv_once(sock: usize, buf: &mut [u8]) -> (i32, i32) {
    unsafe {
        let name: Vec<u16> = "ws2_32.dll\0".encode_utf16().collect();
        let m = GetModuleHandleW(name.as_ptr());
        if m.is_null() {
            return (-99, -1);
        }
        let p = GetProcAddress(m, b"WSARecv\0".as_ptr());
        if p.is_null() {
            return (-98, -1);
        }
        let f: extern "system" fn(
            usize,
            *mut WsaBuf,
            u32,
            *mut u32,
            *mut u32,
            *mut c_void,
            *mut c_void,
        ) -> i32 = std::mem::transmute(p);
        let mut b = WsaBuf {
            len: buf.len() as u32,
            buf: buf.as_mut_ptr(),
        };
        let mut n: u32 = 0;
        let mut flags: u32 = 0;
        let rc = f(
            sock,
            &mut b,
            1,
            &mut n,
            &mut flags,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
        );
        (rc, n as i32)
    }
}

fn selftest_json() -> String {
    use std::io::{Read, Write};
    use std::net::{TcpListener, TcpStream, UdpSocket};
    use std::os::windows::io::AsRawSocket;

    let g = |a: &AtomicUsize| a.load(Ordering::Relaxed);
    let b = [
        ("rxPkts", g(&RX_PKTS)),
        ("rxBytes", g(&RX_BYTES)),
        ("rx48", g(&RX_LEN_48)),
        ("rx83", g(&RX_LEN_83)),
        ("tcpPkts", g(&RX_TCP_PKTS)),
        ("rxFromNull", g(&RX_FROM_NULL)),
        ("cand", g(&CAND_PKTS)),
    ];

    let mut udp_read = 0i32;
    let mut tcp_read = 0i32;
    let mut wsarecv_read = 0i32;
    let mut err = String::new();

    match (
        UdpSocket::bind(("127.0.0.1", 0)),
        UdpSocket::bind(("127.0.0.1", 0)),
    ) {
        (Ok(a), Ok(snd)) => match a.local_addr() {
            Ok(target) => {
                let sa = a.as_raw_socket() as usize;
                for _ in 0..3 {
                    let _ = snd.send_to(&[0x41u8; 48], target);
                }
                for _ in 0..3 {
                    let mut buf = [0u8; 256];
                    if recv_once(sa, &mut buf) > 0 {
                        udp_read += 1;
                    }
                }
                let _ = snd.send_to(&[0x42u8; 83], target);
                let mut buf = [0u8; 256];
                if recv_once(sa, &mut buf) > 0 {
                    udp_read += 1;
                }
                // WSARecv 路径冒烟（v12）：接收 socket 先 connect（同步 WSARecv 无 from）。
                // 这一项直接打 v8 崩过的 trampoline，copy_len 修错就是 AV，修对才 rc==0。
                if let (Ok(a2), Ok(s2)) = (
                    UdpSocket::bind(("127.0.0.1", 0)),
                    UdpSocket::bind(("127.0.0.1", 0)),
                ) {
                    if let (Ok(ta2), Ok(ts2)) = (a2.local_addr(), s2.local_addr()) {
                        if a2.connect(ts2).is_ok() {
                            let _ = s2.send_to(&[0x43u8; 48], ta2);
                            let mut b2 = [0u8; 256];
                            let (rc, n) = wsarecv_once(a2.as_raw_socket() as usize, &mut b2);
                            if rc == 0 && n == 48 {
                                wsarecv_read = 1;
                            } else {
                                err.push_str(&format!("wsarecv_rc{}_n{};", rc, n));
                            }
                        } else {
                            err.push_str("wsarecv_connect;");
                        }
                    }
                } else {
                    err.push_str("wsarecv_bind;");
                }
            }
            Err(_) => err.push_str("udp_addr;"),
        },
        _ => err.push_str("udp_bind;"),
    }

    if let Ok(l) = TcpListener::bind(("127.0.0.1", 0)) {
        if let Ok(addr) = l.local_addr() {
            std::thread::spawn(move || {
                if let Ok((mut s, _)) = l.accept() {
                    let _ = s.write_all(b"PING");
                }
            });
            if let Ok(mut c) = TcpStream::connect(addr) {
                let mut b4 = [0u8; 4];
                if let Ok(n) = c.read(&mut b4) {
                    tcp_read = n as i32;
                }
            }
        }
    } else {
        err.push_str("tcp_bind;");
    }

    let after = [
        ("rxPkts", g(&RX_PKTS)),
        ("rxBytes", g(&RX_BYTES)),
        ("rx48", g(&RX_LEN_48)),
        ("rx83", g(&RX_LEN_83)),
        ("tcpPkts", g(&RX_TCP_PKTS)),
        ("rxFromNull", g(&RX_FROM_NULL)),
        ("cand", g(&CAND_PKTS)),
    ];
    // cand = 所有「无 from 读」的成功次数（含 TCP）——期望 4 UDP + 1 WSARecv + 1 TCP = 6。
    // 这一项同时自证 `cand` 不能当 UDP 指标用（G 域 §二 ❌）。
    // WSARecv 的 48 B 走同一批计数器：rxPkts 4→5 / rxBytes 227→275 / rx48 3→4。
    let expect = [5i64, 275, 4, 1, 1, 0, 6];
    let mut items: Vec<String> = Vec::new();
    let mut all_ok = true;
    for i in 0..b.len() {
        let d = after[i].1 as i64 - b[i].1 as i64;
        let ok = if i == 4 { d >= 1 } else { d == expect[i] };
        if !ok {
            all_ok = false;
        }
        items.push(format!(
            "{{\"name\":\"{}\",\"base\":{},\"now\":{},\"delta\":{},\"expect\":{},\"ok\":{}}}",
            b[i].0, b[i].1, after[i].1, d, expect[i], ok
        ));
    }
    // 第 8 项：WSARecv 冒烟（不进计数器口径，单独判 rc/n —— 它赌的是 trampoline 完整）
    if wsarecv_read != 1 {
        all_ok = false;
    }
    items.push(format!(
        "{{\"name\":\"wsarecv\",\"base\":0,\"now\":{},\"delta\":{},\"expect\":1,\"ok\":{}}}",
        wsarecv_read,
        wsarecv_read,
        wsarecv_read == 1
    ));
    format!(
        "{{\"ok\":true,\"pass\":{},\"udp_read\":{},\"tcp_read\":{},\"err\":\"{}\",\"items\":[{}]}}",
        all_ok,
        udp_read,
        tcp_read,
        json_escape(&err),
        items.join(",")
    )
}

// ---- 基础工具 ----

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

/// 解析「已加载模块」的导入表，返回 d3d9.dll 的导入项（import / delay 两类）。
/// 判据：返回值里出现 "ORDINAL 137" 即为需求方；只有 NAME 说明是按名字导入。
unsafe fn module_imports_d3d9(base: usize) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    if base == 0 {
        return out;
    }
    let b = base as *const u8;
    if *(b as *const u16) != 0x5A4D {
        return out;
    }
    let e_lfanew = *(b.add(0x3C) as *const u32) as usize;
    if *(b.add(e_lfanew) as *const u32) != 0x0000_4550 {
        return out;
    }
    let coff = b.add(e_lfanew + 4);
    let _optsz = *(coff.add(16) as *const u16) as usize;
    let opt = coff.add(20);
    let plus = *(opt as *const u16) == 0x20B;
    let dd = opt.add(if plus { 112 } else { 96 });
    let mut dirs = [(0u32, 0u32); 16];
    let mut i = 0usize;
    while i < 16 {
        dirs[i] = (
            *(dd.add(i * 8) as *const u32),
            *(dd.add(i * 8 + 4) as *const u32),
        );
        i += 1;
    }
    let mut kinds = 0usize;
    while kinds < 2 {
        let is_delay = kinds == 1;
        let idx = if is_delay { 13usize } else { 1usize };
        kinds += 1;
        let rva = dirs[idx].0 as usize;
        if rva == 0 {
            continue;
        }
        let step = if is_delay { 32usize } else { 20usize };
        let mut off = rva;
        loop {
            let d = b.add(off);
            let (namerva, thunk) = if is_delay {
                (
                    *(d.add(4) as *const u32) as usize,
                    *(d.add(16) as *const u32) as usize,
                )
            } else {
                let oft = *(d as *const u32) as usize;
                let ft = *(d.add(16) as *const u32) as usize;
                (
                    *(d.add(12) as *const u32) as usize,
                    if oft != 0 { oft } else { ft },
                )
            };
            if namerva == 0 {
                break;
            }
            let mut nm: Vec<u8> = Vec::new();
            let mut k = 0usize;
            loop {
                let c = *b.add(namerva + k);
                if c == 0 || k > 260 {
                    break;
                }
                nm.push(c);
                k += 1;
            }
            let name = String::from_utf8_lossy(&nm).to_lowercase();
            if name == "d3d9.dll" {
                let tstep = if plus { 8usize } else { 4usize };
                let mut t = thunk;
                loop {
                    let v = if plus {
                        *(b.add(t) as *const u64)
                    } else {
                        *(b.add(t) as *const u32) as u64
                    };
                    if v == 0 {
                        break;
                    }
                    let flag: u64 = if plus { 1u64 << 63 } else { 1u64 << 31 };
                    let kind = if is_delay { "delay" } else { "import" };
                    if v & flag != 0 {
                        out.push(format!("{} ORDINAL {}", kind, v & 0xFFFF));
                    } else {
                        let nrva = (v as u32 & 0x7FFF_FFFF) as usize;
                        let mut s: Vec<u8> = Vec::new();
                        let mut q = 0usize;
                        loop {
                            let c = *b.add(nrva + 2 + q);
                            if c == 0 || q > 260 {
                                break;
                            }
                            s.push(c);
                            q += 1;
                        }
                        out.push(format!("{} NAME {}", kind, String::from_utf8_lossy(&s)));
                    }
                    t += tstep;
                }
            }
            off += step;
        }
    }
    out
}

/// 枚举自身进程全部模块 + 每个模块的 d3d9 导入项，写 azur_mods.txt，HTTP 只回摘要。
fn modules_dump() -> String {
    unsafe {
        let hp = GetCurrentProcess();
        let mut arr: [*mut c_void; 2048] = [std::ptr::null_mut(); 2048];
        let mut needed: u32 = 0;
        let bytes = (arr.len() * std::mem::size_of::<*mut c_void>()) as u32;
        if EnumProcessModules(hp, arr.as_mut_ptr(), bytes, &mut needed) == 0 {
            return "{\"ok\":false,\"error\":\"enum_failed\"}".to_string();
        }
        let slot = std::mem::size_of::<*mut c_void>();
        let n = (needed as usize / slot).min(arr.len());
        let mut lines: Vec<String> = Vec::new();
        let mut d3d: Vec<String> = Vec::new();
        let mut i = 0usize;
        while i < n {
            let h = arr[i];
            let mut buf = [0u16; 1024];
            let len = GetModuleFileNameExW(hp, h, buf.as_mut_ptr(), 1024) as usize;
            let path = String::from_utf16_lossy(&buf[..len.min(1024)]);
            lines.push(format!("{:#x}\t{}", h as usize, path));
            for hit in module_imports_d3d9(h as usize) {
                d3d.push(format!("{}\t{}", path, hit));
            }
            i += 1;
        }
        let mut text = format!("modules={}\nd3d9_refs={}\n--- MODULES ---\n", n, d3d.len());
        text.push_str(&lines.join("\n"));
        text.push_str("\n--- D3D9 ---\n");
        text.push_str(&d3d.join("\n"));
        text.push('\n');
        let out = std::path::Path::new(&own_dir()).join("azur_mods.txt");
        let _ = std::fs::write(&out, &text);
        format!(
            "{{\"ok\":true,\"modules\":{},\"d3d9_refs\":{},\"file\":\"{}\"}}",
            n,
            d3d.len(),
            json_escape(&out.to_string_lossy())
        )
    }
}

fn module_base(name: &str) -> usize {
    let w: Vec<u16> = name.encode_utf16().chain(std::iter::once(0)).collect();
    unsafe { GetModuleHandleW(w.as_ptr()) as usize }
}

// ---- IAT 钩子：ws2_32 收包（判定客户端是否真收到我们的 UDP） ----
#[link(name = "kernel32")]
unsafe extern "system" {
    fn VirtualProtect(addr: *mut c_void, size: usize, newp: u32, old: *mut u32) -> i32;
    fn FlushInstructionCache(h: *mut c_void, addr: *const c_void, size: usize) -> i32;
    fn GetCurrentProcess() -> *mut c_void;
    fn VirtualAlloc(addr: *mut c_void, size: usize, typ: u32, protect: u32) -> *mut c_void;
}

/// 目标函数头部内联跳转（拷贝整条指令到 trampoline，再跳回）。
/// copy_len 必须落在**指令边界**上，且 >= 14（`jmp [rip+0]` 占 14 字节）。
/// 边界依据 = `agent/disasm_ws2.py`（capstone 实测 ws2_32，2026-12-03）：
///   recv=16 · recvfrom=16 · WSARecvFrom=15 · **WSARecv=20**
/// （旧值 18 切在 `+15: mov [rsp+0x20],rdi`（15..19）中间 → trampoline 里是半条指令 →
///   v8 自检一调即 AV `0xC0000005`；判例 `2026-12-03_selftest-exposes-wsarecv-hook-crash`）
fn inline_hook(target: usize, hook: usize, copy_len: usize) -> usize {
    if target == 0 || copy_len < 14 {
        return 0;
    }
    unsafe {
        let tramp = VirtualAlloc(std::ptr::null_mut(), 128, 0x3000, 0x40);
        if tramp.is_null() {
            return 0;
        }
        let t = tramp as *mut u8;
        std::ptr::copy_nonoverlapping(target as *const u8, t, copy_len);
        // jmp [rip+0] + target+copy_len
        *t.add(copy_len) = 0xFF;
        *t.add(copy_len + 1) = 0x25;
        *(t.add(copy_len + 2) as *mut u32) = 0;
        *(t.add(copy_len + 6) as *mut u64) = (target + copy_len) as u64;
        FlushInstructionCache(GetCurrentProcess(), tramp, copy_len + 14);

        let mut old = 0u32;
        VirtualProtect(target as *mut c_void, copy_len, 0x40, &mut old);
        let p = target as *mut u8;
        *p = 0xFF;
        *p.add(1) = 0x25;
        *(p.add(2) as *mut u32) = 0;
        *(p.add(6) as *mut u64) = hook as u64;
        for k in 14..copy_len {
            *p.add(k) = 0x90;
        }
        let mut o2 = 0u32;
        VirtualProtect(target as *mut c_void, copy_len, old, &mut o2);
        FlushInstructionCache(GetCurrentProcess(), target as *const c_void, copy_len);
        tramp as usize
    }
}

static ORIG_RECVFROM: AtomicUsize = AtomicUsize::new(0);
static ORIG_WSARECVFROM: AtomicUsize = AtomicUsize::new(0);
static ORIG_RECV: AtomicUsize = AtomicUsize::new(0);
static ORIG_WSARECV: AtomicUsize = AtomicUsize::new(0);
static CAND_PKTS: AtomicUsize = AtomicUsize::new(0);
static CAND_KCP: AtomicUsize = AtomicUsize::new(0);
static HOOK_PKTS: AtomicUsize = AtomicUsize::new(0);
static HOOK_CALLS: AtomicUsize = AtomicUsize::new(0);
static UDP_PKTS: AtomicUsize = AtomicUsize::new(0);
static UDP_FROM_GATE: AtomicUsize = AtomicUsize::new(0);
static UDP_FROM_TEST: AtomicUsize = AtomicUsize::new(0);
static UDP_FROM_OTHER: AtomicUsize = AtomicUsize::new(0);
static UDP_LEN_32: AtomicUsize = AtomicUsize::new(0);
static UDP_LEN_33: AtomicUsize = AtomicUsize::new(0);
static UDP_LEN_36: AtomicUsize = AtomicUsize::new(0);
static UDP_LEN_189: AtomicUsize = AtomicUsize::new(0);
static UDP_LEN_OTHER: AtomicUsize = AtomicUsize::new(0);
static UDP_SMALL: AtomicUsize = AtomicUsize::new(0);
static UDP_LAST_LEN: AtomicUsize = AtomicUsize::new(0);
static UDP_LAST_PORT: AtomicUsize = AtomicUsize::new(0);

// ---- todo #65：收包「返回值」记账（判「包没到 socket」还是「到了被读走」）----
/// UDP（SOCK_DGRAM）socket 上 `ret > 0` 的次数与字节数——`rxPkts ≥ 7` = gate 的包真到且被读。
static RX_PKTS: AtomicUsize = AtomicUsize::new(0);
static RX_BYTES: AtomicUsize = AtomicUsize::new(0);
/// TCP（SOCK_STREAM）上 `ret > 0` 的次数——钩子活性对照（HTTP 流量必然读成功）。
static RX_TCP_PKTS: AtomicUsize = AtomicUsize::new(0);
/// `getsockopt(SO_TYPE)` 取不到类型的次数（socket 已关 / 导出缺失）。
static RX_TYPE_UNKNOWN: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_32: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_33: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_36: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_48: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_57: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_83: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_189: AtomicUsize = AtomicUsize::new(0);
static RX_LEN_OTHER: AtomicUsize = AtomicUsize::new(0);
static RX_LAST_LEN: AtomicUsize = AtomicUsize::new(0);
static RX_LAST_SOCK: AtomicUsize = AtomicUsize::new(0);
/// `ret <= 0` 的错误分桶：10035 = WSAEWOULDBLOCK（真没包）· 997 = WSA_IO_PENDING（异步读在途）。
static RX_EAGAIN: AtomicUsize = AtomicUsize::new(0);
static RX_PENDING: AtomicUsize = AtomicUsize::new(0);
static RX_ERR_OTHER: AtomicUsize = AtomicUsize::new(0);
/// `recvfrom` / `WSARecvFrom` 成功但 from 为空（connected UDP）的次数——按 socket 类型补记账。
static RX_FROM_NULL: AtomicUsize = AtomicUsize::new(0);

/// 解析 sockaddr_in 来源。非 AF_INET / 未填（TCP 收包走 recvfrom 时 from 通常为 null）
/// 返回 None——这是把 UDP 与 HTTP 噪音分开的唯一判据，不靠长度猜。
fn parse_from(from: *const u8, fromlen: *const i32) -> Option<String> {
    unsafe {
        if from.is_null() || fromlen.is_null() || *fromlen < 16 {
            return None;
        }
        if *(from as *const u16) != 2 {
            return None;
        }
        let port = u16::from_be_bytes([*from.add(2), *from.add(3)]);
        let ip = [*from.add(4), *from.add(5), *from.add(6), *from.add(7)];
        Some(format!("{}.{}.{}.{}:{}", ip[0], ip[1], ip[2], ip[3], port))
    }
}

/// UDP 收包记账：按来源端口与长度分桶，逐条日志受 HOOK_PKTS 预算约束（400）。
fn note_udp(tag: &str, src: &str, n: usize, head: *const u8) {
    UDP_PKTS.fetch_add(1, Ordering::Relaxed);
    let port: usize = src
        .rsplit(':')
        .next()
        .and_then(|p| p.parse().ok())
        .unwrap_or(0);
    match port {
        32001 => {
            UDP_FROM_GATE.fetch_add(1, Ordering::Relaxed);
        }
        32099 => {
            UDP_FROM_TEST.fetch_add(1, Ordering::Relaxed);
        }
        _ => {
            UDP_FROM_OTHER.fetch_add(1, Ordering::Relaxed);
        }
    }
    match n {
        32 => {
            UDP_LEN_32.fetch_add(1, Ordering::Relaxed);
        }
        33 => {
            UDP_LEN_33.fetch_add(1, Ordering::Relaxed);
        }
        36 => {
            UDP_LEN_36.fetch_add(1, Ordering::Relaxed);
        }
        189 => {
            UDP_LEN_189.fetch_add(1, Ordering::Relaxed);
        }
        _ => {
            UDP_LEN_OTHER.fetch_add(1, Ordering::Relaxed);
        }
    }
    if n <= 256 {
        UDP_SMALL.fetch_add(1, Ordering::Relaxed);
    }
    UDP_LAST_LEN.store(n, Ordering::Relaxed);
    UDP_LAST_PORT.store(port, Ordering::Relaxed);
    if HOOK_PKTS.fetch_add(1, Ordering::Relaxed) < 400 {
        log_line(&format!(
            "UDPRECV {} src={} n={} head={}",
            tag,
            src,
            n,
            hexhead(head, n.min(32))
        ));
    }
}

fn hexhead(buf: *const u8, n: usize) -> String {
    let mut s = String::new();
    unsafe {
        for k in 0..n.min(48) {
            s.push_str(&format!("{:02x}", *buf.add(k)));
        }
    }
    s
}

extern "system" fn hook_recvfrom(
    s: usize,
    buf: *mut u8,
    len: i32,
    flags: i32,
    from: *mut u8,
    fromlen: *mut i32,
) -> i32 {
    let orig = ORIG_RECVFROM.load(Ordering::Relaxed);
    if orig == 0 {
        return -1;
    }
    let f: extern "system" fn(usize, *mut u8, i32, i32, *mut u8, *mut i32) -> i32 =
        unsafe { std::mem::transmute(orig) };
    let n = f(s, buf, len, flags, from, fromlen);
    HOOK_CALLS.fetch_add(1, Ordering::Relaxed);
    if n > 0 {
        match parse_from(from, fromlen) {
            Some(src) => note_udp("recvfrom", &src, n as usize, buf),
            None => {
                // 无 from（connected UDP 用 recvfrom + NULL from 的情形）：按 socket 类型记账，
                // 否则这条读路径对 rxPkts 完全隐形（todo #65 的假 0 洞）。
                RX_FROM_NULL.fetch_add(1, Ordering::Relaxed);
                note_nofrom(s, "recvfrom", n as usize, buf);
            }
        }
    }
    n
}

#[repr(C)]
struct WsaBuf {
    len: u32,
    buf: *mut u8,
}

extern "system" fn hook_wsarecvfrom(
    s: usize,
    bufs: *mut WsaBuf,
    count: u32,
    recvd: *mut u32,
    flags: *mut u32,
    from: *mut u8,
    fromlen: *mut i32,
    ov: *mut c_void,
    cb: *mut c_void,
) -> i32 {
    let orig = ORIG_WSARECVFROM.load(Ordering::Relaxed);
    if orig == 0 {
        return -1;
    }
    let f: extern "system" fn(
        usize,
        *mut WsaBuf,
        u32,
        *mut u32,
        *mut u32,
        *mut u8,
        *mut i32,
        *mut c_void,
        *mut c_void,
    ) -> i32 = unsafe { std::mem::transmute(orig) };
    let rc = f(s, bufs, count, recvd, flags, from, fromlen, ov, cb);
    HOOK_CALLS.fetch_add(1, Ordering::Relaxed);
    if rc == 0 && !recvd.is_null() {
        let n = unsafe { *recvd } as usize;
        if n > 0 && !bufs.is_null() {
            let bp = unsafe { (*bufs).buf };
            let bl = unsafe { (*bufs).len } as usize;
            match parse_from(from, fromlen) {
                Some(src) => note_udp("WSARecvFrom", &src, n.min(bl), bp),
                None => {
                    RX_FROM_NULL.fetch_add(1, Ordering::Relaxed);
                    note_nofrom(s, "WSARecvFrom", n.min(bl), bp);
                }
            }
        }
    }
    rc
}

extern "system" fn hook_recv(s: usize, buf: *mut u8, len: i32, flags: i32) -> i32 {
    let orig = ORIG_RECV.load(Ordering::Relaxed);
    if orig == 0 {
        return -1;
    }
    let f: extern "system" fn(usize, *mut u8, i32, i32) -> i32 = unsafe { std::mem::transmute(orig) };
    let n = f(s, buf, len, flags);
    let err = if n > 0 { 0 } else { wsa_err() };
    HOOK_CALLS.fetch_add(1, Ordering::Relaxed);
    if n > 0 {
        note_nofrom(s, "recv", n as usize, buf);
    } else {
        count_io_err(err);
    }
    n
}

extern "system" fn hook_wsarecv(
    s: usize,
    bufs: *mut WsaBuf,
    count: u32,
    recvd: *mut u32,
    flags: *mut u32,
    ov: *mut c_void,
    cb: *mut c_void,
) -> i32 {
    let orig = ORIG_WSARECV.load(Ordering::Relaxed);
    if orig == 0 {
        return -1;
    }
    let f: extern "system" fn(
        usize,
        *mut WsaBuf,
        u32,
        *mut u32,
        *mut u32,
        *mut c_void,
        *mut c_void,
    ) -> i32 = unsafe { std::mem::transmute(orig) };
    let rc = f(s, bufs, count, recvd, flags, ov, cb);
    let err = if rc == 0 { 0 } else { wsa_err() };
    HOOK_CALLS.fetch_add(1, Ordering::Relaxed);
    if rc == 0 && !recvd.is_null() && !bufs.is_null() {
        let n = unsafe { *recvd } as usize;
        if n > 0 {
            let bp = unsafe { (*bufs).buf };
            let bl = unsafe { (*bufs).len } as usize;
            note_nofrom(s, "WSARecv", n.min(bl), bp);
        }
    } else if rc != 0 {
        count_io_err(err);
    }
    rc
}

/// KCP 特征判定：外层 8B UdpSignature 全 0，或长度落在实测特征值（32/33/36/48/57/83/189）。
fn is_kcp_like(n: usize, head: *const u8) -> bool {
    if n == 189 || n == 32 || n == 33 || n == 36 || n == 48 || n == 57 || n == 83 {
        return true;
    }
    if n < 8 || head.is_null() {
        return false;
    }
    unsafe {
        for k in 0..8 {
            if *head.add(k) != 0 {
                return false;
            }
        }
    }
    true
}

/// 无 from 的收包（recv / WSARecv 路径）：先按 socket 类型分流，再按**返回值**记账（todo #65）。
/// 判据：`rxPkts` = UDP（SOCK_DGRAM）上 ret>0 的次数——包真到本进程且被读走；
///       `tcpPkts` > 0 是钩子活性对照（HTTP 流量必然读成功，钩子死了它也会是 0）；
///       长度分桶看 gate 的 48 B poke / 57 B 单帧是否落地。
fn note_nofrom(sock: usize, tag: &str, n: usize, head: *const u8) {
    CAND_PKTS.fetch_add(1, Ordering::Relaxed);
    match sock_kind(sock) {
        2 => {
            RX_PKTS.fetch_add(1, Ordering::Relaxed);
            RX_BYTES.fetch_add(n, Ordering::Relaxed);
            RX_LAST_LEN.store(n, Ordering::Relaxed);
            RX_LAST_SOCK.store(sock, Ordering::Relaxed);
            let bucket = match n {
                32 => &RX_LEN_32,
                33 => &RX_LEN_33,
                36 => &RX_LEN_36,
                48 => &RX_LEN_48,
                57 => &RX_LEN_57,
                83 => &RX_LEN_83,
                189 => &RX_LEN_189,
                _ => &RX_LEN_OTHER,
            };
            bucket.fetch_add(1, Ordering::Relaxed);
            if HOOK_PKTS.fetch_add(1, Ordering::Relaxed) < 400 {
                log_line(&format!(
                    "UDPRX {} sock={:#x} n={} head={}",
                    tag,
                    sock,
                    n,
                    hexhead(head, n.min(32))
                ));
            }
        }
        1 => {
            RX_TCP_PKTS.fetch_add(1, Ordering::Relaxed);
        }
        _ => {
            RX_TYPE_UNKNOWN.fetch_add(1, Ordering::Relaxed);
        }
    }
    if !is_kcp_like(n, head) {
        return;
    }
    CAND_KCP.fetch_add(1, Ordering::Relaxed);
}

/// `ret <= 0` 的错误分桶。10035 = 真没包；997 = 异步读在途（WSARecv + overlapped 会走这条）。
fn count_io_err(code: i32) {
    match code {
        10035 => {
            RX_EAGAIN.fetch_add(1, Ordering::Relaxed);
        }
        997 => {
            RX_PENDING.fetch_add(1, Ordering::Relaxed);
        }
        _ => {
            RX_ERR_OTHER.fetch_add(1, Ordering::Relaxed);
        }
    }
}

/// `getsockopt(SO_TYPE)`：2 = SOCK_DGRAM（UDP）· 1 = SOCK_STREAM（TCP）· 0 = 取不到（已关 / 无导出）。
/// 这是把 UDP 读与 TCP 读分开的唯一判据——不按长度猜。
fn sock_kind(s: usize) -> u8 {
    static FN: OnceLock<usize> = OnceLock::new();
    let p = *FN.get_or_init(|| unsafe {
        let w: Vec<u16> = "ws2_32.dll\0".encode_utf16().collect();
        let m = GetModuleHandleW(w.as_ptr());
        if m.is_null() {
            return 0;
        }
        GetProcAddress(m, b"getsockopt\0".as_ptr()) as usize
    });
    if p == 0 || s == 0 {
        return 0;
    }
    let f: extern "system" fn(usize, i32, i32, *mut i8, *mut i32) -> i32 =
        unsafe { std::mem::transmute(p) };
    let mut val: i32 = 0;
    let mut len: i32 = 4;
    let rc = f(s, 0xffff, 0x1008, &mut val as *mut i32 as *mut i8, &mut len);
    if rc != 0 {
        return 0;
    }
    match val {
        2 => 2,
        1 => 1,
        _ => 0,
    }
}

/// 线程局部 last-error（只用于给 `ret <= 0` 分桶）。
fn wsa_err() -> i32 {
    static FN: OnceLock<usize> = OnceLock::new();
    let p = *FN.get_or_init(|| unsafe {
        let w: Vec<u16> = "ws2_32.dll\0".encode_utf16().collect();
        let m = GetModuleHandleW(w.as_ptr());
        if m.is_null() {
            return 0;
        }
        GetProcAddress(m, b"WSAGetLastError\0".as_ptr()) as usize
    });
    if p == 0 {
        return 0;
    }
    let f: extern "system" fn() -> i32 = unsafe { std::mem::transmute(p) };
    f()
}

fn rd_u16(p: usize) -> u16 {
    unsafe { *(p as *const u16) }
}
fn rd_u32(p: usize) -> u32 {
    unsafe { *(p as *const u32) }
}
fn rd_u64(p: usize) -> u64 {
    unsafe { *(p as *const u64) }
}

fn cstr_at(p: usize) -> String {
    unsafe { CStr::from_ptr(p as *const i8).to_string_lossy().to_string() }
}

/// 在 module 的导入表里把 ws2_32 的指定函数替换成我们的钩子，返回命中数。
fn patch_iat(module: usize, targets: &[(&str, usize)]) -> usize {
    if module == 0 || rd_u16(module) != 0x5A4D {
        return 0;
    }
    let nt = module + rd_u32(module + 0x3C) as usize;
    if rd_u32(nt) != 0x00004550 {
        return 0;
    }
    let opt = nt + 24;
    let magic = rd_u16(opt);
    if magic != 0x20B {
        return 0;
    }
    let dir = opt + 112 + 8; // Import directory entry
    let imp_rva = rd_u32(dir) as usize;
    let imp_size = rd_u32(dir + 4) as usize;
    if imp_rva == 0 {
        return 0;
    }
    let mut hits = 0usize;
    let mut off = 0usize;
    while off + 20 <= imp_size {
        let desc = module + imp_rva + off;
        let name_rva = rd_u32(desc + 12) as usize;
        let oft = rd_u32(desc + 0) as usize;
        let ft = rd_u32(desc + 16) as usize;
        if name_rva == 0 || ft == 0 {
            break;
        }
        let dll = cstr_at(module + name_rva).to_lowercase();
        if dll.contains("ws2_32") {
            let mut i = 0usize;
            loop {
                let slot = module + ft + i * 8;
                let cur = rd_u64(slot) as usize;
                if cur == 0 {
                    break;
                }
                let mut fname = String::new();
                if oft != 0 {
                    let ot = rd_u32(module + oft + i * 8) as usize;
                    if ot != 0 && (ot as u64) < 0x8000_0000_0000_0000u64 {
                        fname = cstr_at(module + ot + 2);
                    }
                }
                for (t, hook) in targets {
                    if !fname.is_empty() && fname.eq_ignore_ascii_case(t) {
                        let mut old = 0u32;
                        unsafe {
                            VirtualProtect(slot as *mut c_void, 8, 0x04, &mut old);
                            *(slot as *mut u64) = *hook as u64;
                            let mut o2 = 0u32;
                            VirtualProtect(slot as *mut c_void, 8, old, &mut o2);
                            FlushInstructionCache(
                                GetCurrentProcess(),
                                slot as *const c_void,
                                8,
                            );
                        }
                        hits += 1;
                        log_line(&format!("IAT hook {} {} -> ok", dll, fname));
                    }
                }
                i += 1;
                if i > 4096 {
                    break;
                }
            }
        }
        off += 20;
    }
    hits
}

fn patch_delay(module: usize, targets: &[(&str, usize)]) -> usize {
    if module == 0 || rd_u16(module) != 0x5A4D {
        return 0;
    }
    let nt = module + rd_u32(module + 0x3C) as usize;
    if rd_u32(nt) != 0x00004550 {
        return 0;
    }
    let opt = nt + 24;
    if rd_u16(opt) != 0x20B {
        return 0;
    }
    let dir = opt + 112 + 8 * 13; // Delay Import Directory
    let rva = rd_u32(dir) as usize;
    let size = rd_u32(dir + 4) as usize;
    if rva == 0 {
        return 0;
    }
    let mut hits = 0usize;
    let mut off = 0usize;
    while off + 32 <= size {
        let d = module + rva + off;
        let name_rva = rd_u32(d + 4) as usize;
        let iat = rd_u32(d + 12) as usize;
        let int = rd_u32(d + 16) as usize;
        if name_rva == 0 || iat == 0 || int == 0 {
            break;
        }
        let dll = cstr_at(module + name_rva).to_lowercase();
        let mut i = 0usize;
        loop {
            let slot = module + iat + i * 8;
            let cur = rd_u64(slot) as usize;
            if cur == 0 {
                break;
            }
            let ent = rd_u32(module + int + i * 8) as usize;
            let mut fname = String::new();
            if ent != 0 && (ent as u64) < 0x8000_0000_0000_0000u64 {
                fname = cstr_at(module + ent + 2);
            }
            for (t, hook) in targets {
                if !fname.is_empty() && fname.eq_ignore_ascii_case(t) {
                    let mut old = 0u32;
                    unsafe {
                        VirtualProtect(slot as *mut c_void, 8, 0x04, &mut old);
                        *(slot as *mut u64) = *hook as u64;
                        let mut o2 = 0u32;
                        VirtualProtect(slot as *mut c_void, 8, old, &mut o2);
                    }
                    hits += 1;
                    log_line(&format!("DELAY hook {} {} -> ok", dll, fname));
                }
            }
            i += 1;
            if i > 4096 {
                break;
            }
        }
        off += 32;
    }
    hits
}

fn install_hooks(ga: usize) {
    let _ = ga;
    // 1) inline hook：ws2_32 导出（Unity 运行时 GetProcAddress 解析，导入表里没有）
    let w: Vec<u16> = "ws2_32.dll\0".encode_utf16().collect();
    let ws = unsafe { GetModuleHandleW(w.as_ptr()) } as usize;
    if ws != 0 {
        let rf = unsafe { GetProcAddress(ws as H, b"recvfrom\0".as_ptr()) } as usize;
        let wrf = unsafe { GetProcAddress(ws as H, b"WSARecvFrom\0".as_ptr()) } as usize;
        if rf != 0 {
            let tr = inline_hook(rf, hook_recvfrom as *const () as usize, 16);
            log_line(&format!("INLINE hook recvfrom @{:#x} tramp={:#x}", rf, tr));
            if tr != 0 {
                ORIG_RECVFROM.store(tr, Ordering::Relaxed);
            }
        }
        if wrf != 0 {
            let tr = inline_hook(wrf, hook_wsarecvfrom as *const () as usize, 15);
            log_line(&format!("INLINE hook WSARecvFrom @{:#x} tramp={:#x}", wrf, tr));
            if tr != 0 {
                ORIG_WSARECVFROM.store(tr, Ordering::Relaxed);
            }
        }
        // 无 from 的收包路径：UDP 若在 connected socket 上收，走的是 recv / WSARecv。
        // copy_len 一律取 capstone 实测指令边界（agent/disasm_ws2.py）：
        //   recv=16（+0/+5/+10/+15/+16）· WSARecv=20（+0/+5/+10/+15/+20）
        //   WSARecv 旧值 18 落在 +15 的 mov（15..19）中间 → v8 一调即 AV，已改 20。
        let rc_fn = unsafe { GetProcAddress(ws as H, b"recv\0".as_ptr()) } as usize;
        let wrc = unsafe { GetProcAddress(ws as H, b"WSARecv\0".as_ptr()) } as usize;
        if rc_fn != 0 {
            let tr = inline_hook(rc_fn, hook_recv as *const () as usize, 16);
            log_line(&format!("INLINE hook recv @{:#x} tramp={:#x}", rc_fn, tr));
            if tr != 0 {
                ORIG_RECV.store(tr, Ordering::Relaxed);
            }
        }
        if wrc != 0 {
            let tr = inline_hook(wrc, hook_wsarecv as *const () as usize, 20);
            log_line(&format!("INLINE hook WSARecv @{:#x} tramp={:#x}", wrc, tr));
            if tr != 0 {
                ORIG_WSARECV.store(tr, Ordering::Relaxed);
            }
        }
    }
    // 2) IAT / 延迟导入扫描（实测 0 命中，保留作回归）
    let targets: [(&str, usize); 2] = [
        ("recvfrom", hook_recvfrom as *const () as usize),
        ("WSARecvFrom", hook_wsarecvfrom as *const () as usize),
    ];
    let mut n = 0usize;
    for m in ["GameAssembly.dll", "UnityPlayer.dll", "AzurPromiliaJP.exe"] {
        let base = module_base(m);
        if base == 0 {
            continue;
        }
        let h = patch_iat(base, &targets);
        log_line(&format!("IAT scan {} base={:#x} hits={}", m, base, h));
        let hd = patch_delay(base, &targets);
        log_line(&format!("DELAY scan {} base={:#x} hits={}", m, base, hd));
        n += h + hd;
    }
    let n = n;
    log_line(&format!(
        "IAT hooks installed: {} (recvfrom_orig={:#x} wsarecvfrom_orig={:#x})",
        n,
        ORIG_RECVFROM.load(Ordering::Relaxed),
        ORIG_WSARECVFROM.load(Ordering::Relaxed)
    ));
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

/// GameAssembly 惰性解析：DLL 注入早于 Base.dll 解密加载 GameAssembly，
/// 启动期 20 s 内取不到；这里每次命令面调用都补一次，避免 GA_BASE 永久为 0。
fn ensure_ga() -> usize {
    let cur = GA_BASE.load(Ordering::Relaxed);
    if cur != 0 {
        return cur;
    }
    let ga = module_base("GameAssembly.dll");
    if ga != 0 {
        GA_BASE.store(ga, Ordering::Relaxed);
        log_line(&format!("GameAssembly resolved lazily base={:#x}", ga));
    }
    ga
}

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
        let f_dga: extern "system" fn(*mut c_void, *mut usize) -> *mut *mut c_void =
            std::mem::transmute(p_dga);
        let domain = f_dg();
        if domain.is_null() {
            return "{\"ok\":false,\"error\":\"domain_null\"}".to_string();
        }
        let mut count: usize = 0;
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
        // 探针（todo #74 二分定位第一层）：不经 extract_str / il2cpp / rva_lookup_ctx，
        // 直接把常量用 `{:x}` 与 `{:#x}` 两种形态回显——先证「分发 + 格式化」这一层是否正常。
        if body.contains("lit102") {
            return format!(
                "{{\"ok\":true,\"probe\":\"lit102\",\"lit\":\"{:x}\",\"lit0x\":\"{:#x}\"}}",
                0x3f131c0u64, 0x3f131c0u64
            );
        }
        if body.contains("litparam") {
            return rva_lookup_ctx(0x777u64, body.len(), "litparam");
        }
        ensure_ga();
        let cmd = extract_str(body, "cmd").unwrap_or_default();
        // 命令名内嵌十六进制：`{"cmd":"rva3f131c0"}` —— 绕开参数提取（本轮该路径实测取不到值）。
        if let Some(hexpart) = cmd.strip_prefix("rva") {
            if !hexpart.is_empty() {
                let t = hexpart.trim_start_matches('x');
                return rva_lookup_ctx(u64::from_str_radix(t, 16).unwrap_or(0), body.len(), &cmd);
            }
        }
        // 固定别名：0x3F131C0 = `DealGameEnter` L167 调的场景闸（`Check(102,1,0)`）。
        // 字符串解析路径本轮实测恒得 0（见 F 记录），故给出不依赖解析的入口。
        if cmd == "gate102" {
            return rva_lookup_ctx(0x3f131c0, body.len(), &cmd);
        }
        return match cmd.as_str() {
            "ping" => format!(
                "{{\"ok\":true,\"pong\":true,\"pid\":{}}}",
                unsafe { GetCurrentProcessId() }
            ),
            "state" => state_json(),
            "il2cpp" => il2cpp_json(),
            "fields" => fields_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
            ),
            "tf" => tf_json(
                &extract_str(body, "type").unwrap_or_default(),
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
                &extract_str(body, "field").unwrap_or_default(),
            ),
            "search" => search_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
            ),
            "classes" => classes_json(
                &extract_str(body, "ns").unwrap_or_else(|| "UnityEngine.UI".to_string()),
                &extract_str(body, "name").unwrap_or_else(|| "InputField".to_string()),
                &extract_str(body, "filter").unwrap_or_default(),
            ),
            "statics" => statics_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
            ),
            "getfield" => getfield_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
                &extract_str(body, "field").unwrap_or_default(),
                &extract_str(body, "obj").unwrap_or_default(),
            ),
            "setstatic" => setstatic_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
                &extract_str(body, "field").unwrap_or_default(),
                &extract_str(body, "value").unwrap_or_default(),
            ),
            "peek" => peek_json(
                &extract_str(body, "addr").unwrap_or_default(),
                extract_str(body, "len")
                    .unwrap_or_else(|| "32".to_string())
                    .parse()
                    .unwrap_or(32),
            ),
            "udptest" => udptest_json(
                extract_str(body, "port")
                    .unwrap_or_else(|| "32099".to_string())
                    .parse()
                    .unwrap_or(32099),
            ),
            "udpstats" => udpstats_json(),
            "selftest" => selftest_json(),
            "scanmem" => scanmem_json(
                &extract_str(body, "klass").unwrap_or_default(),
                extract_str(body, "limit")
                    .unwrap_or_else(|| "8".to_string())
                    .parse()
                    .unwrap_or(8),
                extract_str(body, "maxmb")
                    .unwrap_or_else(|| "2048".to_string())
                    .parse()
                    .unwrap_or(2048),
            ),
            "scanbytes" => scanbytes_json(
                &extract_str(body, "hex").unwrap_or_default(),
                extract_str(body, "limit")
                    .unwrap_or_else(|| "32".to_string())
                    .parse()
                    .unwrap_or(32),
                extract_str(body, "maxmb")
                    .unwrap_or_else(|| "4096".to_string())
                    .parse()
                    .unwrap_or(4096),
            ),
            "scan" => scan_classes_json(
                &extract_str(body, "keyword").unwrap_or_default(),
                extract_str(body, "limit")
                    .unwrap_or_else(|| "80".to_string())
                    .parse()
                    .unwrap_or(80),
            ),
            "pbmeta" => {
                pbmeta_async(
                    extract_str(body, "ns").unwrap_or_default(),
                    extract_str(body, "name").unwrap_or_default(),
                );
                "started".to_string()
            }
            "pbout" => pb_result_slot().lock().unwrap().clone(),
            "invoke" => {
                invoke_async(
                    extract_str(body, "ns").unwrap_or_default(),
                    extract_str(body, "name").unwrap_or_default(),
                    extract_str(body, "method").unwrap_or_default(),
                    extract_str(body, "args").unwrap_or_default(),
                    extract_str(body, "obj").unwrap_or_default(),
                );
                "started".to_string()
            }
            "invout" => invoke_slot().lock().unwrap().clone(),
            "sig" => sig_text(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
                &extract_str(body, "method").unwrap_or_default(),
            ),
            "attrs" => attrs_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
                &extract_str(body, "attrns").unwrap_or_else(|| "ProtoBuf".to_string()),
                &extract_str(body, "attrname")
                    .unwrap_or_else(|| "ProtoMemberAttribute".to_string()),
            ),
            "methods" => methods_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
            ),
            "rva" => rva_lookup_ctx(parse_hex_arg(body), body.len(), &cmd),
            "find" => find_json(
                &extract_str(body, "ns").unwrap_or_else(|| "UnityEngine.UI".to_string()),
                &extract_str(body, "name").unwrap_or_else(|| "InputField".to_string()),
            ),
            "mainhook" => mainhook_json(
                &extract_str(body, "ns").unwrap_or_default(),
                &extract_str(body, "name").unwrap_or_default(),
                &extract_str(body, "method").unwrap_or_default(),
                extract_str(body, "wait_ms")
                    .unwrap_or_else(|| "250".to_string())
                    .parse()
                    .unwrap_or(250),
                extract_str(body, "allow_static")
                    .map(|v| v == "1" || v == "true")
                    .unwrap_or(false),
            ),
            "mainstate" => mainstate_json(),
            "mainoff" => mainoff_json(),
            // 进场景三闸（todo #75）：DealGameEnter 入口快照 + QueryBool(102) 强制真
            "hookcb" => hookcb_json(),
            "hookstate" => hookstate_json(),
            "force102" => force102_json(&extract_str(body, "on").unwrap_or_default()),
            "qbstat" => qbstat_json(),
            "hookscene" => hookscene_json(),
            "posthook" => posthook_json(&extract_str(body, "which").unwrap_or_default()),
            "poststate" => poststate_json(),
            "scene" => scene_json(),
            "mods" => modules_dump(),
            other => format!(
                "{{\"ok\":false,\"error\":\"unknown_cmd\",\"cmd\":\"{}\"}}",
                json_escape(other)
            ),
        };
    }
    "{\"ok\":false,\"error\":\"not_found\"}".to_string()
}

/// 按 RVA 反查托管方法（类全名 / 程序集 / 方法名 / MethodInfo 指针）。
/// 用途：伪代码里只有 `sub_XXXXXXXXX`，而 `invoke` 需要 ns/name —— 这条命令把两者接上；
/// 也用于「`class_from_name` 找不到的类」（nested / 未导出）——这里直接按 image 的类表遍历。
/// 从请求体里取一个十六进制数（RVA）：优先按 key 取，取不到就在 body 里找第一个 `0x…` 串。
/// 为什么要兜底：agent 的 `extract_str` 是按 `"key"` 子串定位的——命令名与参数名同名时会先命中命令值
/// （本轮实测：`{"cmd":"rva","rva":"…"}` 取到空 → want=0）。
fn parse_hex_arg(body: &str) -> u64 {
    for k in ["target", "addr", "rvaptr"] {
        if let Some(s) = extract_str(body, k) {
            let t = s.trim_start_matches("0x").trim_start_matches("0X");
            if let Ok(v) = u64::from_str_radix(t, 16) {
                return v;
            }
        }
    }
    if let Some(i) = body.find("0x") {
        let rest = &body[i + 2..];
        let end = rest
            .find(|c: char| !c.is_ascii_hexdigit())
            .unwrap_or(rest.len());
        if let Ok(v) = u64::from_str_radix(&rest[..end], 16) {
            return v;
        }
    }
    0
}

fn rva_lookup(want: u64) -> String {
    rva_lookup_ctx(want, 0usize, "")
}

fn rva_lookup_ctx(want: u64, blen: usize, cmd: &str) -> String {
    // ---- 探针（todo #74 二分第二层）----
    // 把 want 在「入口」与「format 前」各快照一次：
    //   wentry = 形参入口值（调用点是否传对）
    //   wnear  = format 前重新 store 的值（执行中是否被破坏）
    //   ws     = 入口立即格式化的 String（独立于末尾 format! 的绑定）
    static WANT_ENTRY: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    static WANT_NEAR: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    WANT_ENTRY.store(want, Ordering::SeqCst);
    let want_s: String = format!("{:x}", want);
    let want_bb = std::hint::black_box(want);
    let i = match il2() {
        Some(i) => i,
        None => return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string(),
    };
    let ga = GA_BASE.load(Ordering::Relaxed);
    if ga == 0 {
        return "{\"ok\":false,\"error\":\"ga_not_ready\"}".to_string();
    }
    let mut out: Vec<String> = Vec::new();
    let mut scanned = 0usize;
    let mut truncated = false;
    unsafe {
        let domain = (i.domain_get)();
        if domain.is_null() {
            return "{\"ok\":false,\"error\":\"domain_null\"}".to_string();
        }
        let mut n: usize = 0;
        let arr = (i.domain_get_assemblies)(domain, &mut n);
        if arr.is_null() {
            return "{\"ok\":false,\"error\":\"assemblies_null\"}".to_string();
        }
        'outer: for k in 0..n {
            let asm = *arr.add(k as usize);
            if asm.is_null() {
                continue;
            }
            let img = (i.assembly_get_image)(asm);
            if img.is_null() {
                continue;
            }
            let iname = cstr((i.image_get_name)(img));
            let cc = (i.image_get_class_count)(img);
            for c in 0..cc {
                let cls = (i.image_get_class)(img, c);
                if cls.is_null() {
                    continue;
                }
                let mut it: *mut c_void = std::ptr::null_mut();
                loop {
                    let m = (i.class_get_methods)(cls, &mut it);
                    if m.is_null() {
                        break;
                    }
                    scanned += 1;
                    let code = *(m as *const usize);
                    if code > ga && ((code - ga) as u64) == want {
                        let cname = cstr((i.class_get_name)(cls));
                        let ns = cstr((i.class_get_namespace)(cls));
                        let full = if ns.is_empty() {
                            cname.clone()
                        } else {
                            format!("{}.{}", ns, cname)
                        };
                        let mname = cstr((i.method_get_name)(m));
                        out.push(format!(
                            "{{\"class\":\"{}\",\"ns\":\"{}\",\"name\":\"{}\",\"asm\":\"{}\",\"method\":\"{}\",\"ptr\":\"{:p}\",\"rva\":\"{:#x}\"}}",
                            json_escape(&full),
                            json_escape(&ns),
                            json_escape(&cname),
                            json_escape(&iname),
                            json_escape(&mname),
                            m,
                            want
                        ));
                        if out.len() >= 8 {
                            truncated = true;
                            break 'outer;
                        }
                    }
                }
            }
        }
    }
    WANT_NEAR.store(want, Ordering::SeqCst);
    let w_entry = WANT_ENTRY.load(Ordering::SeqCst);
    let w_near = WANT_NEAR.load(Ordering::SeqCst);
    format!(
        "{{\"ok\":true,\"build\":\"v16hook-b\",\"cmd\":\"{}\",\"want\":\"{:#x}\",\"wentry\":\"{:#x}\",\"wnear\":\"{:#x}\",\"wbb\":\"{:#x}\",\"ws\":\"{}\",\"lit\":\"{:x}\",\"blen\":{},\"scanned\":{},\"truncated\":{},\"hits\":[{}]}}",
        json_escape(cmd),
        want,
        w_entry,
        w_near,
        want_bb,
        want_s,
        0x3f131c0u64,
        blen,
        scanned,
        truncated,
        out.join(",")
    )
}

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

fn find_bytes(hay: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.is_empty() || hay.len() < needle.len() {
        return None;
    }
    let mut i = 0usize;
    while i + needle.len() <= hay.len() {
        if &hay[i..i + needle.len()] == needle {
            return Some(i);
        }
        i += 1;
    }
    None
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
        let mut raw: Vec<u8> = Vec::new();
        let mut tmp = [0u8; 8192];
        let mut head_end: Option<usize> = None;
        let mut clen = 0usize;
        loop {
            let k = match s.read(&mut tmp) {
                Ok(0) => break,
                Ok(k) => k,
                Err(_) => break,
            };
            raw.extend_from_slice(&tmp[..k]);
            if head_end.is_none() {
                if let Some(p) = find_bytes(&raw, b"\r\n\r\n") {
                    head_end = Some(p);
                    let head = String::from_utf8_lossy(&raw[..p]).to_string();
                    for line in head.lines() {
                        if let Some(v) = line.to_ascii_lowercase().strip_prefix("content-length:") {
                            clen = v.trim().parse().unwrap_or(0);
                            break;
                        }
                    }
                }
            }
            if let Some(p) = head_end {
                if raw.len() >= p + 4 + clen {
                    break;
                }
            }
            if raw.len() > (1 << 20) {
                break;
            }
        }
        let text = String::from_utf8_lossy(&raw).to_string();
        let mut lines = text.lines();
        let first = lines.next().unwrap_or("");
        let mut parts = first.split_whitespace();
        let method = parts.next().unwrap_or("");
        let path = parts.next().unwrap_or("/");
        let body = match head_end {
            Some(p) if clen > 0 => {
                let start = p + 4;
                let end = (start + clen).min(raw.len());
                String::from_utf8_lossy(&raw[start..end]).to_string()
            }
            _ => String::new(),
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

extern "system" fn agent_thread(_: *mut c_void) -> u32 {
    let _ = START.set(Instant::now());
    unsafe { Sleep(500) };
    log_line("AGENT LOADED (dwmapi proxy + il2cpp probe)");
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

    install_hooks(ga);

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

// ---- protobuf-net 类型模型：字段号（2026-12-03 新增，纯文本输出） ----

/// 在类自身方法表里按「名字 + 参数个数」找 MethodInfo；argc < 0 = 不限制。
fn find_method_by_name(cls: *mut c_void, name: &str, argc: i32) -> *mut c_void {
    let i = match il2() {
        Some(v) => v,
        None => return std::ptr::null_mut(),
    };
    unsafe {
        let mut it: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let m = (i.class_get_methods)(cls, &mut it);
            if m.is_null() || guard > 900 {
                break;
            }
            guard += 1;
            if cstr((i.method_get_name)(m)) != name {
                continue;
            }
            if argc < 0 {
                return m;
            }
            let cnt: i32 =
                std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(
                    i.method_get_param_count,
                )(m);
            if cnt == argc {
                return m;
            }
        }
    }
    std::ptr::null_mut()
}

/// 在类字段表里按名字找 FieldInfo。
fn find_field_by_name(cls: *mut c_void, name: &str) -> *mut c_void {
    let i = match il2() {
        Some(v) => v,
        None => return std::ptr::null_mut(),
    };
    unsafe {
        let mut it: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut it);
            if f.is_null() || guard > 400 {
                break;
            }
            guard += 1;
            if cstr((i.field_get_name)(f)) == name {
                return f;
            }
        }
    }
    std::ptr::null_mut()
}

/// 方法签名清单：名字 + 返回类型 + 各参数类型（只在需要确认重载时用）。
fn sig_text(ns: &str, name: &str, method: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "ERR il2cpp_not_ready".to_string(),
    };
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "ERR class_not_found".to_string(),
    };
    if i.method_get_param_count == 0 || i.method_get_param == 0 || i.method_get_return_type == 0 {
        return "ERR export_missing".to_string();
    }
    let (mpc, mpg, mrt) = unsafe {
        (
            std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(
                i.method_get_param_count,
            ),
            std::mem::transmute::<usize, extern "system" fn(*mut c_void, u32) -> *mut c_void>(
                i.method_get_param,
            ),
            std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> *mut c_void>(
                i.method_get_return_type,
            ),
        )
    };
    let mut s = format!("class={} image={}\n", name, image);
    unsafe {
        let mut it: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let m = (i.class_get_methods)(cls, &mut it);
            if m.is_null() || guard > 900 {
                break;
            }
            guard += 1;
            let mn = cstr((i.method_get_name)(m));
            if !method.is_empty() && mn != method {
                continue;
            }
            let n = mpc(m);
            let mut ps: Vec<String> = Vec::new();
            for k in 0..n {
                ps.push(cstr((i.type_get_name)(mpg(m, k as u32))));
            }
            s.push_str(format!("{} ret={} params=[{}]\n", mn, cstr((i.type_get_name)(mrt(m))), ps.join(", ")).as_str());
        }
    }
    s
}

/// 从 protobuf-net 类型模型读字段号：RuntimeTypeModel.Default[Type].GetFields() → ValueMember.fieldNumber。
/// 用途：`[ProtoMember(n)]` 标在属性上，il2cpp 无 property 级 custom attribute API。
fn pbmeta_text(ns: &str, name: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "ERR il2cpp_not_ready".to_string(),
    };
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "ERR class_not_found".to_string(),
    };
    let rtm = match find_class("ProtoBuf", "RuntimeTypeModel") {
        Some(v) => v,
        None => return "ERR rtm_not_found".to_string(),
    };
    let meta_cls = match find_class("ProtoBuf", "MetaType") {
        Some(v) => v,
        None => return "ERR metatype_not_found".to_string(),
    };
    let vbm = match find_class("ProtoBuf", "ValueMember") {
        Some(v) => v,
        None => return "ERR valuemember_not_found".to_string(),
    };
    let fgo = unsafe {
        std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(i.field_get_offset)
    };
    unsafe {
        let type_obj = (i.type_get_object)((i.class_get_type)(cls));
        if type_obj.is_null() {
            return "ERR type_object_null".to_string();
        }
        log_line("pbmeta step1 type_obj_ok");
        let m_def = find_method_by_name(rtm.0, "get_Default", 0);
        if m_def.is_null() {
            return "ERR get_default_missing".to_string();
        }
        let mut exc: *mut c_void = std::ptr::null_mut();
        let model = (i.runtime_invoke)(m_def, std::ptr::null_mut(), std::ptr::null_mut(), &mut exc);
        if model.is_null() || !exc.is_null() {
            return "ERR default_null".to_string();
        }
        let mut meta: *mut c_void = std::ptr::null_mut();
        let m_item = find_method_by_name(rtm.0, "get_Item", 1);
        if !m_item.is_null() {
            let mut params: [*mut c_void; 1] = [type_obj];
            exc = std::ptr::null_mut();
            meta = (i.runtime_invoke)(m_item, model, params.as_mut_ptr(), &mut exc);
            if !exc.is_null() {
                meta = std::ptr::null_mut();
            }
        }
        if meta.is_null() {
            let m_add = find_method_by_name(rtm.0, "Add", 2);
            if !m_add.is_null() {
                let mut params: [*mut c_void; 2] = [type_obj, 1usize as *mut c_void];
                exc = std::ptr::null_mut();
                meta = (i.runtime_invoke)(m_add, model, params.as_mut_ptr(), &mut exc);
                if !exc.is_null() {
                    meta = std::ptr::null_mut();
                }
            }
        }
        if meta.is_null() {
            return "ERR meta_null".to_string();
        }
        log_line(&format!("pbmeta step3 meta={:p}", meta));
        let m_fields = find_method_by_name(meta_cls.0, "GetFields", 0);
        if m_fields.is_null() {
            return "ERR getfields_missing".to_string();
        }
        exc = std::ptr::null_mut();
        let arr = (i.runtime_invoke)(m_fields, meta, std::ptr::null_mut(), &mut exc);
        if arr.is_null() || !exc.is_null() {
            return "ERR fields_null".to_string();
        }
        let cnt = (i.array_length)(arr);
        let aaws = std::mem::transmute::<usize, extern "system" fn(*mut c_void, i32, usize) -> *mut u8>(
            i.array_addr_with_size,
        );
        let data = aaws(arr, 8, 0);
        let f_fn = find_field_by_name(vbm.0, "fieldNumber");
        let f_nm = find_field_by_name(vbm.0, "name");
        if f_fn.is_null() || f_nm.is_null() || data.is_null() {
            return "ERR layout".to_string();
        }
        let off_fn = fgo(f_fn) as usize;
        let off_nm = fgo(f_nm) as usize;
        log_line(&format!("pbmeta step5 count={} data_null={}", cnt, data.is_null()));
        let mut s = format!("class={} image={} count={}\n", name, image, cnt);
        for k in 0..cnt.min(64) as usize {
            let vm = *(data.add(k * 8) as *const usize) as *mut u8;
            if vm.is_null() {
                continue;
            }
            let fnum = *(vm.add(off_fn) as *const i32);
            let nmptr = *(vm.add(off_nm) as *const usize) as *mut c_void;
            s.push_str(format!("{} {}\n", fnum, read_str_at(nmptr)).as_str());
        }
        s
    }
}

// ---- 托管调用异步执行（2026-12-03：thread_attach 可能与主线程互锁，必须与 HTTP 线程隔离） ----

static PB_RESULT: OnceLock<std::sync::Mutex<String>> = OnceLock::new();

fn pb_result_slot() -> &'static std::sync::Mutex<String> {
    PB_RESULT.get_or_init(|| std::sync::Mutex::new(String::from("idle")))
}

/// 后台线程里 attach 到 il2cpp 域后跑 pbmeta_text；结果写 PB_RESULT，HTTP 侧只读状态。
fn pbmeta_async(ns: String, name: String) {
    std::thread::spawn(move || {
        log_line(&format!("pbmeta thread start {} {}", ns, name));
        {
            let mut g = pb_result_slot().lock().unwrap();
            *g = String::from("running");
        }
        if let Some(i) = il2() {
            if i.thread_attach != 0 {
                unsafe {
                    let dg: extern "system" fn() -> *mut c_void = std::mem::transmute(i.domain_get);
                    let ta: extern "system" fn(*mut c_void) -> *mut c_void =
                        std::mem::transmute(i.thread_attach);
                    log_line("pbmeta pre-attach");
                    let d = dg();
                    let t = ta(d);
                    log_line(&format!("pbmeta attached domain={:p} thread={:p}", d, t));
                }
            } else {
                log_line("pbmeta no thread_attach export");
            }
        } else {
            log_line("pbmeta il2cpp_not_ready");
        }
        let out = pbmeta3_text(&ns, &name);
        log_line(&format!("pbmeta done: {}", out.lines().next().unwrap_or("")));
        let mut g = pb_result_slot().lock().unwrap();
        *g = out;
    });
}

// ---- 进程内调用托管方法（「直接接线」的能力底座）----
//
// 用途：不等网络链路，直接在客户端进程里调用任意托管方法/读返回值。
// 为什么异步：托管调用必须先 `il2cpp_thread_attach`，且不能放在 HTTP 监听线程里
// （会与服务启动互锁，2026-12-03 实测：18781 永不监听）→ 照抄 pbmeta 的独立线程模式。
// 用法：POST /cmd {"cmd":"invoke","ns":..,"name":..,"method":..,"args":"true","obj":"0x.."}
//       读结果 POST /cmd {"cmd":"invout"}
// args 用 `|` 分隔，每项：`true/false` · 整数 · `f:1.5` · `str:xxx` · `obj:0x...` · `hex:0011aabb`（byte[]）。
static INVOKE_SLOT: OnceLock<std::sync::Mutex<String>> = OnceLock::new();

fn invoke_slot() -> &'static std::sync::Mutex<String> {
    INVOKE_SLOT.get_or_init(|| std::sync::Mutex::new(String::from("idle")))
}

// ===== 主线程执行队列（2026-12-10 追加）=====
// 为什么：`invoke` 原路径是 `std::thread::spawn` —— Unity API（`FindObjectsOfType` / `text=` / Lua）
// 在非主线程调用会崩。实测：`a[i].text=中文` 之后 agent 18781 直接 reset、游戏进程重建。
// 做法：`mainhook` 在**主线程**的某个方法上装 inline hook，hook 里先转发原函数再消费队列；
// 队列元素就是一次 invoke 的五个字段，消费时走同一套 `invoke_text`，结果仍写 `invout` 槽。
// 这条改完，**Lua / set_text 这类写操作才安全**，也才能做到「改翻译不重启」。
static MAIN_Q: OnceLock<std::sync::Mutex<Vec<(String, String, String, String, String)>>> = OnceLock::new();
static MAIN_ON: AtomicUsize = AtomicUsize::new(0);
static MAIN_DONE: AtomicUsize = AtomicUsize::new(0);
/// 槽数：每槽独立 target / mi / 旧指针 / 命中数——杜绝「幂等跳过却误报成功」。
const MAIN_SLOTS: usize = 4;
static MAIN_TARGET: [AtomicUsize; MAIN_SLOTS] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];
static MAIN_MI: [AtomicUsize; MAIN_SLOTS] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];
static MAIN_ORIG: [AtomicUsize; MAIN_SLOTS] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];
static MAIN_HITS: [AtomicUsize; MAIN_SLOTS] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];
/// 1 = 该槽的 hook 至少被调过一次（= 这个点确实在跑，队列有人消费）。
static MAIN_TICK: [AtomicUsize; MAIN_SLOTS] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];

fn main_q() -> &'static std::sync::Mutex<Vec<(String, String, String, String, String)>> {
    MAIN_Q.get_or_init(|| std::sync::Mutex::new(Vec::new()))
}

/// 主线程 hook 体：先转发原方法（保证不改行为），再从队列里取最多 4 个 invoke 执行。
/// 调用约定：IL2CPP 实例方法 = `(Il2CppObject* this, const MethodInfo* mi)`，**两个都要转发**
/// —— 旧版只转 `this`，rdx 被 Rust 函数体改掉 ⇒ 原方法读到坏 mi。
fn hook_mslot_body(slot: usize, this: usize, mi: usize) {
    MAIN_HITS[slot].fetch_add(1, Ordering::Relaxed);
    MAIN_TICK[slot].store(1, Ordering::Relaxed);
    let orig = MAIN_ORIG[slot].load(Ordering::Relaxed);
    if orig != 0 {
        let f: extern "C" fn(usize, usize) = unsafe { std::mem::transmute(orig) };
        f(this, mi);
    }
    for _ in 0..4 {
        let job = match main_q().try_lock() {
            Ok(mut v) => {
                if v.is_empty() {
                    None
                } else {
                    Some(v.remove(0))
                }
            }
            Err(_) => None,
        };
        match job {
            Some((ns, name, method, args, obj)) => {
                let out = invoke_text(&ns, &name, &method, &args, &obj);
                if let Ok(mut s) = invoke_slot().try_lock() {
                    *s = out;
                }
                MAIN_DONE.fetch_add(1, Ordering::Relaxed);
            }
            None => break,
        }
    }
}

extern "C" fn hook_mslot0(this: usize, mi: usize) {
    hook_mslot_body(0, this, mi);
}
extern "C" fn hook_mslot1(this: usize, mi: usize) {
    hook_mslot_body(1, this, mi);
}
extern "C" fn hook_mslot2(this: usize, mi: usize) {
    hook_mslot_body(2, this, mi);
}
extern "C" fn hook_mslot3(this: usize, mi: usize) {
    hook_mslot_body(3, this, mi);
}

/// 槽 → hook 函数地址（每槽一个独立函数，杜绝多点共用 trampoline 的串位）。
fn main_slot_hook(slot: usize) -> usize {
    match slot {
        0 => hook_mslot0 as *const () as usize,
        1 => hook_mslot1 as *const () as usize,
        2 => hook_mslot2 as *const () as usize,
        _ => hook_mslot3 as *const () as usize,
    }
}

/// 写 8 字节到指定地址（先解页保护）。`MethodInfo` 在只读页里，直接写会 AV。
fn ptr_write_usize(addr: usize, val: usize) -> bool {
    if addr == 0 {
        return false;
    }
    unsafe {
        let p = addr as *mut usize;
        let mut old = 0u32;
        if VirtualProtect(p as *mut c_void, 8, 0x04, &mut old) == 0 {
            return false;
        }
        *p = val;
        let mut o2 = 0u32;
        VirtualProtect(p as *mut c_void, 8, old, &mut o2);
        FlushInstructionCache(GetCurrentProcess(), p as *const c_void, 8);
    }
    true
}

/// 某个 `MethodInfo` 的签名：(返回类型名, 参数个数)。取不到返回 `("", -1)`。
fn method_sig(m: *mut c_void) -> (String, i32) {
    let i = match il2() {
        Some(v) => v,
        None => return (String::new(), -1),
    };
    if m.is_null() || i.method_get_param_count == 0 || i.method_get_return_type == 0 {
        return (String::new(), -1);
    }
    unsafe {
        let mpc: extern "system" fn(*mut c_void) -> i32 =
            std::mem::transmute(i.method_get_param_count);
        let mrt: extern "system" fn(*mut c_void) -> *mut c_void =
            std::mem::transmute(i.method_get_return_type);
        let rt = cstr((i.type_get_name)(mrt(m))).to_string();
        (rt, mpc(m))
    }
}

fn main_slot_free() -> usize {
    for s in 0..MAIN_SLOTS {
        if MAIN_ORIG[s].load(Ordering::Relaxed) == 0 {
            return s;
        }
    }
    usize::MAX
}

/// 队列有人消费吗：`MAIN_ON=1` 且至少一个槽真的被调过（`tick=1`）。
/// 没有 tick 就退回旧线程路径——否则一次失败装点会让 `invoke` 永远卡在 `running`。
fn main_ready() -> bool {
    if MAIN_ON.load(Ordering::Relaxed) != 1 {
        return false;
    }
    for s in 0..MAIN_SLOTS {
        if MAIN_TICK[s].load(Ordering::Relaxed) == 1 {
            return true;
        }
    }
    false
}

/// `{"cmd":"mainhook","ns":..,"name":..,"method":..[,"wait_ms":250][,"allow_static":1]}`
/// —— 装主线程消费点。三条硬约束（`record.md` §11.3，写死在代码里）：
///   ① 签名必须是 `System.Void` + 0 参数，否则 `bad_signature` 直接拒
///      （`UnityEngine.Time.get_deltaTime` 返回 float → 返回值走 xmm0 → 调用方拿到垃圾 → 崩溃）；
///   ② 每槽独立旧指针，天然支持多点，且不会「幂等跳过却回 ok」（旧版单槽假绿）；
///   ③ 装后等 `wait_ms`（默认 250）看 `hits` 涨；不涨 = 这个点不在跑（或已内联）→ `hits_static`
///      并**自动卸回**（要只看命中不看活性传 `allow_static=1`）。
fn mainhook_json(ns: &str, name: &str, method: &str, wait_ms: u64, allow_static: bool) -> String {
    if il2().is_none() {
        return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string();
    }
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    // argc=0：只要 0 参数的重载（多参重载在这里就是错的点）
    let m = find_method_by_name(cls, method, 0);
    if m.is_null() {
        return "{\"ok\":false,\"error\":\"method_not_found\",\"argc\":0}".to_string();
    }
    let (rt, pc) = method_sig(m);
    if pc != 0 || !(rt == "System.Void" || rt == "void") {
        return format!(
            "{{\"ok\":false,\"error\":\"bad_signature\",\"ret\":\"{}\",\"params\":{},\"why\":\"only void M() can be hooked: non-void loses the return register (xmm0/rax) and crashes Unity\"}}",
            json_escape(&rt),
            pc
        );
    }
    let mi = m as usize;
    let code = unsafe { *(m as *const usize) };
    let mut slot = usize::MAX;
    for s in 0..MAIN_SLOTS {
        if MAIN_MI[s].load(Ordering::Relaxed) == mi && MAIN_ORIG[s].load(Ordering::Relaxed) != 0 {
            slot = s;
            break;
        }
    }
    let already = slot != usize::MAX;
    if !already {
        slot = main_slot_free();
        if slot == usize::MAX {
            return format!(
                "{{\"ok\":false,\"error\":\"slots_full\",\"slots\":{}}}",
                MAIN_SLOTS
            );
        }
        let old = unsafe { *(m as *const usize) };
        if !ptr_write_usize(mi, main_slot_hook(slot)) {
            return "{\"ok\":false,\"error\":\"vprotect_failed\"}".to_string();
        }
        MAIN_TARGET[slot].store(code, Ordering::Relaxed);
        MAIN_MI[slot].store(mi, Ordering::Relaxed);
        MAIN_ORIG[slot].store(old, Ordering::Relaxed);
        MAIN_HITS[slot].store(0, Ordering::Relaxed);
        MAIN_TICK[slot].store(0, Ordering::Relaxed);
        log_line(&format!(
            "MAINPTR hook slot{} {}::{} mi={:#x} code={:#x} old={:#x}",
            slot, name, method, mi, code, old
        ));
    }
    let h0 = MAIN_HITS[slot].load(Ordering::Relaxed);
    if wait_ms > 0 {
        unsafe { Sleep(wait_ms.min(3000) as u32) };
    }
    let h1 = MAIN_HITS[slot].load(Ordering::Relaxed);
    let delta = h1.saturating_sub(h0);
    let tick = MAIN_TICK[slot].load(Ordering::Relaxed);
    if delta == 0 && !allow_static {
        let orig = MAIN_ORIG[slot].load(Ordering::Relaxed);
        if orig != 0 {
            ptr_write_usize(MAIN_MI[slot].load(Ordering::Relaxed), orig);
        }
        MAIN_MI[slot].store(0, Ordering::Relaxed);
        MAIN_ORIG[slot].store(0, Ordering::Relaxed);
        MAIN_TARGET[slot].store(0, Ordering::Relaxed);
        MAIN_HITS[slot].store(0, Ordering::Relaxed);
        MAIN_TICK[slot].store(0, Ordering::Relaxed);
        return format!(
            "{{\"ok\":false,\"error\":\"hits_static\",\"image\":\"{}\",\"code\":\"{:#x}\",\"wait_ms\":{},\"hits\":{},\"why\":\"hits not growing: this point is not being called (not per-frame / inlined); auto-unhooked. pass allow_static=1 to keep it for hit-only logging\"}}",
            json_escape(&image),
            code,
            wait_ms,
            delta
        );
    }
    MAIN_ON.store(1, Ordering::Relaxed);
    format!(
        "{{\"ok\":true,\"hooked\":true,\"on\":1,\"slot\":{},\"already\":{},\"image\":\"{}\",\"code\":\"{:#x}\",\"methodinfo\":\"{:#x}\",\"ret\":\"{}\",\"params\":{},\"wait_ms\":{},\"hits\":{},\"tick\":{}}}",
        slot,
        already as u8,
        json_escape(&image),
        code,
        mi,
        json_escape(&rt),
        pc,
        wait_ms,
        delta,
        tick
    )
}

/// `{"cmd":"mainstate"}` —— 主线程队列 / 各槽状态。
/// 判据：`tick=1` 表示该点真在被调；`hits` 不涨 = 这个点不是每帧（或已被内联）。
fn mainstate_json() -> String {
    let q = main_q().try_lock().map(|v| v.len()).unwrap_or(usize::MAX);
    let mut slots: Vec<String> = Vec::new();
    let mut any = 0usize;
    let mut hsum = 0usize;
    for s in 0..MAIN_SLOTS {
        if MAIN_MI[s].load(Ordering::Relaxed) == 0 && MAIN_ORIG[s].load(Ordering::Relaxed) == 0 {
            continue;
        }
        any += 1;
        let h = MAIN_HITS[s].load(Ordering::Relaxed);
        hsum += h;
        slots.push(format!(
            "{{\"slot\":{},\"target\":\"{:#x}\",\"orig\":\"{:#x}\",\"mi\":\"{:#x}\",\"hits\":{},\"tick\":{}}}",
            s,
            MAIN_TARGET[s].load(Ordering::Relaxed),
            MAIN_ORIG[s].load(Ordering::Relaxed),
            MAIN_MI[s].load(Ordering::Relaxed),
            h,
            MAIN_TICK[s].load(Ordering::Relaxed)
        ));
    }
    format!(
        "{{\"ok\":true,\"on\":{},\"hooked\":{},\"ready\":{},\"hits\":{},\"done\":{},\"queued\":{},\"slots\":[{}]}}",
        MAIN_ON.load(Ordering::Relaxed),
        any,
        main_ready() as u8,
        hsum,
        MAIN_DONE.load(Ordering::Relaxed),
        q,
        slots.join(",")
    )
}

/// `{"cmd":"mainoff"}` —— 逃生门：把每槽的 `MethodInfo.methodPointer` 换回原值、关队列消费、清队。
/// 判据：`restored` = 真正换回去的槽数（0 = 本来就没装）。
fn mainoff_json() -> String {
    let mut restored = 0usize;
    for s in 0..MAIN_SLOTS {
        let mi = MAIN_MI[s].load(Ordering::Relaxed);
        let orig = MAIN_ORIG[s].load(Ordering::Relaxed);
        if mi != 0 && orig != 0 && ptr_write_usize(mi, orig) {
            restored += 1;
        }
        MAIN_MI[s].store(0, Ordering::Relaxed);
        MAIN_ORIG[s].store(0, Ordering::Relaxed);
        MAIN_TARGET[s].store(0, Ordering::Relaxed);
        MAIN_HITS[s].store(0, Ordering::Relaxed);
        MAIN_TICK[s].store(0, Ordering::Relaxed);
    }
    MAIN_ON.store(0, Ordering::Relaxed);
    let mut q = 0usize;
    if let Ok(mut v) = main_q().try_lock() {
        q = v.len();
        v.clear();
    }
    format!(
        "{{\"ok\":true,\"on\":0,\"restored\":{},\"queued_dropped\":{}}}",
        restored, q
    )
}

fn invoke_async(ns: String, name: String, method: String, args: String, obj: String) {
    *invoke_slot().lock().unwrap() = String::from("running");
    // 主线程模式：入队，由主线程 hook 消费（Unity API 安全）。
    // 判据用 `main_ready()`：有槽真的被调过才入队，否则退回线程路径（否则 invoke 会永远卡 `running`）。
    if main_ready() {
        if let Ok(mut v) = main_q().try_lock() {
            v.push((ns, name, method, args, obj));
            return;
        }
    }
    std::thread::spawn(move || {
        if let Some(i) = il2() {
            if i.thread_attach != 0 {
                unsafe {
                    let dg: extern "system" fn() -> *mut c_void =
                        std::mem::transmute(i.domain_get);
                    let ta: extern "system" fn(*mut c_void) -> *mut c_void =
                        std::mem::transmute(i.thread_attach);
                    ta(dg());
                }
            }
            let out = invoke_text(&ns, &name, &method, &args, &obj);
            *invoke_slot().lock().unwrap() = out;
        } else {
            *invoke_slot().lock().unwrap() = String::from("ERR il2cpp_not_ready");
        }
    });
}

fn invoke_text(ns: &str, name: &str, method: &str, args: &str, obj_s: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "ERR il2cpp_not_ready".to_string(),
    };
    let (cls, _image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "ERR class_not_found".to_string(),
    };
    let toks: Vec<&str> = if args.trim().is_empty() {
        Vec::new()
    } else {
        args.split('|').map(|s| s.trim()).collect()
    };
    let m = find_method_by_name(cls, method, toks.len() as i32);
    if m.is_null() {
        return format!("ERR method_not_found {} argc={}", method, toks.len());
    }
    let gpt: Option<extern "system" fn(*mut c_void, u32) -> *mut c_void> = if i.method_get_param != 0
    {
        Some(unsafe { std::mem::transmute(i.method_get_param) })
    } else {
        None
    };
    let grt: Option<extern "system" fn(*mut c_void) -> *mut c_void> = if i.method_get_return_type != 0
    {
        Some(unsafe { std::mem::transmute(i.method_get_return_type) })
    } else {
        None
    };
    let mut slots: Vec<u64> = vec![0u64; toks.len().max(1)];
    let mut argvals: Vec<*mut c_void> = vec![std::ptr::null_mut(); toks.len()];
    unsafe {
        for k in 0..toks.len() {
            let ty = match gpt {
                Some(f) => f(m, k as u32),
                None => std::ptr::null_mut(),
            };
            let tn = if ty.is_null() {
                String::new()
            } else {
                cstr((i.type_get_name)(ty))
            };
            let tv = toks[k];
            if let Some(rest) = tv.strip_prefix("obj:") {
                argvals[k] =
                    usize::from_str_radix(rest.trim_start_matches("0x"), 16).unwrap_or(0) as *mut c_void;
                continue;
            }
            if let Some(rest) = tv.strip_prefix("str:") {
                let c: Vec<u8> = rest.bytes().chain(std::iter::once(0)).collect();
                if i.string_new != 0 {
                    let f: extern "system" fn(*const i8) -> *mut c_void =
                        std::mem::transmute(i.string_new);
                    argvals[k] = f(c.as_ptr() as *const i8);
                }
                continue;
            }
            if let Some(rest) = tv.strip_prefix("hex:") {
                // byte[] 参数：原生构造 Il2CppArray（不走托管转换，避免跨调用 GC 窗口）
                let hex = rest.trim();
                if hex.len() % 2 != 0 {
                    return format!("ERR bad_hex odd_len={}", hex.len());
                }
                let n = hex.len() / 2;
                if n > 1048576 {
                    return format!("ERR bad_hex too_long={}", n);
                }
                let hb = hex.as_bytes();
                let hv = |c: u8| -> Option<u8> {
                    match c {
                        b'0'..=b'9' => Some(c - b'0'),
                        b'a'..=b'f' => Some(c - b'a' + 10),
                        b'A'..=b'F' => Some(c - b'A' + 10),
                        _ => None,
                    }
                };
                let mut bytes: Vec<u8> = Vec::with_capacity(n);
                for j in 0..n {
                    match (hv(hb[2 * j]), hv(hb[2 * j + 1])) {
                        (Some(hi), Some(lo)) => bytes.push((hi << 4) | lo),
                        _ => return format!("ERR bad_hex at_byte={}", j),
                    }
                }
                let (bcls, _) = match find_class("System", "Byte") {
                    Some(v) => v,
                    None => return "ERR byte_class_not_found".to_string(),
                };
                if i.array_new == 0 {
                    return "ERR array_new_missing".to_string();
                }
                let anew: extern "system" fn(*mut c_void, usize) -> *mut c_void =
                    std::mem::transmute(i.array_new);
                let arr = anew(bcls, n);
                if arr.is_null() {
                    return "ERR array_new_null".to_string();
                }
                if i.array_addr_with_size != 0 {
                    let f: extern "system" fn(*mut c_void, i32, usize) -> *mut u8 =
                        std::mem::transmute(i.array_addr_with_size);
                    for j in 0..n {
                        *f(arr, 1, j) = bytes[j];
                    }
                } else {
                    std::ptr::copy_nonoverlapping(bytes.as_ptr(), (arr as *mut u8).add(32), n);
                }
                argvals[k] = arr;
                continue;
            }
            // 值类型参数：runtime_invoke 要「指向值的指针」，不能传盒装对象（实测踩过）
            match tn.as_str() {
                "System.Single" => {
                    let f: f32 = tv.parse().unwrap_or(0.0);
                    slots[k] = f.to_bits() as u64;
                }
                "System.Int64" | "System.UInt64" => {
                    slots[k] = tv.parse::<i64>().unwrap_or(0) as u64;
                }
                _ => {
                    slots[k] = if tv == "true" || tv == "1" {
                        1
                    } else {
                        tv.parse::<i64>().unwrap_or(0) as u64
                    };
                }
            }
            argvals[k] = &mut slots[k] as *mut u64 as *mut c_void;
        }
        let objp = usize::from_str_radix(obj_s.trim_start_matches("0x"), 16).unwrap_or(0) as *mut c_void;
        let mut exc: *mut c_void = std::ptr::null_mut();
        let r = (i.runtime_invoke)(
            m,
            objp,
            if argvals.is_empty() {
                std::ptr::null_mut()
            } else {
                argvals.as_mut_ptr()
            },
            &mut exc,
        );
        let rtn = match grt {
            Some(f) => {
                let ty = f(m);
                if ty.is_null() {
                    String::new()
                } else {
                    cstr((i.type_get_name)(ty))
                }
            }
            None => String::new(),
        };
        // 返回值：引用类型直接指针；值类型被 boxed（Il2CppObject 头 16 B，值本体从 +16 起）
        // 🔴 历史缺陷：曾写 `add(8)`（bool）/ `.add(2)`（int32，= +8 B），读到的是 monitor 字段（恒 0）
        //   → 所有 bool/int 返回值一律显示 0。判据：`String.IsNullOrEmpty("")` 应回 1，旧版回 0。
        //   判例 `L3/history/azupro/2026-12-04_invoke-boxed-value-offset8_判例.md`
        let rv = if r.is_null() {
            "null".to_string()
        } else {
            match rtn.as_str() {
                "System.Boolean" => format!("{}", *(r as *const u8).add(16)),
                "System.Int32" => format!("{}", *(r as *const i32).add(4)),
                "System.Void" => "void".to_string(),
                _ => format!("{:p}", r),
            }
        };
        // 盒内原始字节（+8..+32）：值类型偏移争议时用它定案，不再靠猜
        let mut hdr = String::new();
        if !r.is_null() {
            for k in 8..32 {
                hdr.push_str(&format!("{:02x}", *(r as *const u8).add(k)));
            }
        }
        format!(
            "OK method={} argc={} ret_type={} ret={} exc={:p} hdr={}",
            method,
            toks.len(),
            rtn,
            rv,
            exc,
            hdr
        )
    }
}

/// 用 MetaType.GetFieldNumber(属性名) 逐个查字段号。
/// 为什么不用 GetFields()：它会构建 serializer，实测让进程崩（2026-12-03）。
fn pbmeta2_text(ns: &str, name: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "ERR il2cpp_not_ready".to_string(),
    };
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "ERR class_not_found".to_string(),
    };
    let rtm = match find_class("ProtoBuf", "RuntimeTypeModel") {
        Some(v) => v,
        None => return "ERR rtm_not_found".to_string(),
    };
    let meta_cls = match find_class("ProtoBuf", "MetaType") {
        Some(v) => v,
        None => return "ERR metatype_not_found".to_string(),
    };
    if i.string_new == 0 {
        return "ERR no_string_new".to_string();
    }
    unsafe {
        let type_obj = (i.type_get_object)((i.class_get_type)(cls));
        if type_obj.is_null() {
            return "ERR type_object_null".to_string();
        }
        let m_def = find_method_by_name(rtm.0, "get_Default", 0);
        if m_def.is_null() {
            return "ERR get_default_missing".to_string();
        }
        let mut exc: *mut c_void = std::ptr::null_mut();
        let model = (i.runtime_invoke)(m_def, std::ptr::null_mut(), std::ptr::null_mut(), &mut exc);
        if model.is_null() || !exc.is_null() {
            return "ERR default_null".to_string();
        }
        let m_item = find_method_by_name(rtm.0, "get_Item", 1);
        if m_item.is_null() {
            return "ERR get_item_missing".to_string();
        }
        let mut params: [*mut c_void; 1] = [type_obj];
        exc = std::ptr::null_mut();
        let meta = (i.runtime_invoke)(m_item, model, params.as_mut_ptr(), &mut exc);
        if meta.is_null() || !exc.is_null() {
            return "ERR meta_null".to_string();
        }
        let m_gfn = find_method_by_name(meta_cls.0, "GetFieldNumber", 1);
        if m_gfn.is_null() {
            return "ERR getfieldnumber_missing".to_string();
        }
        let snew: extern "system" fn(*const i8) -> *mut c_void = std::mem::transmute(i.string_new);
        let mut s = format!("class={} image={} meta={:p}\n", name, image, meta);
        let mut it: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut it);
            if f.is_null() || guard > 300 {
                break;
            }
            guard += 1;
            let fname = cstr((i.field_get_name)(f));
            if !fname.starts_with("__pbn__") {
                continue;
            }
            let prop = fname[7..].to_string();
            let send = format!("{}\0", prop);
            let pstr = snew(send.as_ptr() as *const i8);
            let mut ps: [*mut c_void; 1] = [pstr];
            let mut e2: *mut c_void = std::ptr::null_mut();
            let ret = (i.runtime_invoke)(m_gfn, meta, ps.as_mut_ptr(), &mut e2);
            if ret.is_null() || !e2.is_null() {
                s.push_str(&format!("{} ERR\n", prop));
            } else {
                let v = *((ret as *mut u8).add(0x10) as *const i32);
                s.push_str(&format!("{} {}\n", prop, v));
            }
        }
        s
    }
}

/// 按「名字 + 参数类型名」找重载（同名同参数数的多个重载靠类型名区分）。
fn find_method_by_params(cls: *mut c_void, name: &str, params: &[&str]) -> *mut c_void {
    let i = match il2() {
        Some(v) => v,
        None => return std::ptr::null_mut(),
    };
    if i.method_get_param_count == 0 || i.method_get_param == 0 {
        return std::ptr::null_mut();
    }
    unsafe {
        let mpc = std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(
            i.method_get_param_count,
        );
        let mpg = std::mem::transmute::<usize, extern "system" fn(*mut c_void, u32) -> *mut c_void>(
            i.method_get_param,
        );
        let mut it: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let m = (i.class_get_methods)(cls, &mut it);
            if m.is_null() || guard > 900 {
                break;
            }
            guard += 1;
            if cstr((i.method_get_name)(m)) != name {
                continue;
            }
            let n = mpc(m) as usize;
            if n != params.len() {
                continue;
            }
            let mut ok = true;
            for k in 0..n {
                let t = cstr((i.type_get_name)(mpg(m, k as u32)));
                if t != params[k] {
                    ok = false;
                    break;
                }
            }
            if ok {
                return m;
            }
        }
    }
    std::ptr::null_mut()
}

/// 用 MetaType 的 indexer `this[int 字段号]` 反向枚举 1..30，读回 ValueMember.name。
/// 为什么不用 GetFields()：它构建 serializer，实测崩；indexer 只查字典。
fn pbmeta3_text(ns: &str, name: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return "ERR il2cpp_not_ready".to_string(),
    };
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return "ERR class_not_found".to_string(),
    };
    let rtm = match find_class("ProtoBuf", "RuntimeTypeModel") {
        Some(v) => v,
        None => return "ERR rtm_not_found".to_string(),
    };
    let meta_cls = match find_class("ProtoBuf", "MetaType") {
        Some(v) => v,
        None => return "ERR metatype_not_found".to_string(),
    };
    let vbm = match find_class("ProtoBuf", "ValueMember") {
        Some(v) => v,
        None => return "ERR valuemember_not_found".to_string(),
    };
    let int32 = match find_class("System", "Int32") {
        Some(v) => v,
        None => return "ERR int32_not_found".to_string(),
    };
    if i.object_new == 0 || i.field_get_offset == 0 {
        return "ERR export_missing".to_string();
    }
    let fgo = unsafe {
        std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(i.field_get_offset)
    };
    let onew =
        unsafe { std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> *mut c_void>(i.object_new) };
    unsafe {
        let type_obj = (i.type_get_object)((i.class_get_type)(cls));
        if type_obj.is_null() {
            return "ERR type_object_null".to_string();
        }
        let m_def = find_method_by_name(rtm.0, "get_Default", 0);
        if m_def.is_null() {
            return "ERR get_default_missing".to_string();
        }
        let mut exc: *mut c_void = std::ptr::null_mut();
        let model = (i.runtime_invoke)(m_def, std::ptr::null_mut(), std::ptr::null_mut(), &mut exc);
        if model.is_null() || !exc.is_null() {
            return "ERR default_null".to_string();
        }
        let m_rtm_item = find_method_by_params(rtm.0, "get_Item", &["System.Type"]);
        if m_rtm_item.is_null() {
            return "ERR rtm_indexer_missing".to_string();
        }
        let mut p0: [*mut c_void; 1] = [type_obj];
        exc = std::ptr::null_mut();
        let meta = (i.runtime_invoke)(m_rtm_item, model, p0.as_mut_ptr(), &mut exc);
        if meta.is_null() || !exc.is_null() {
            return "ERR meta_null".to_string();
        }
        let m_item = find_method_by_params(meta_cls.0, "get_Item", &["System.Int32"]);
        if m_item.is_null() {
            return "ERR meta_indexer_missing".to_string();
        }
        let f_nm = find_field_by_name(vbm.0, "name");
        let f_fn = find_field_by_name(vbm.0, "fieldNumber");
        let f_mt = find_field_by_name(vbm.0, "memberType");
        if f_nm.is_null() || f_fn.is_null() || f_mt.is_null() {
            return "ERR valuemember_fields_missing".to_string();
        }
        let off_nm = fgo(f_nm) as usize;
        let off_fn = fgo(f_fn) as usize;
        let off_mt = fgo(f_mt) as usize;
        let m_req = find_method_by_name(vbm.0, "get_IsRequired", 0);
        let mut s = format!("class={} image={} meta={:p}\n", name, image, meta);
        let mut hit = 0;
        let mut exc_n = 0;
        for k in 1..=40i32 {
            let mut kv: i32 = k;
            let mut ps: [*mut c_void; 1] = [(&mut kv as *mut i32) as *mut c_void];
            let mut e2: *mut c_void = std::ptr::null_mut();
            let vm = (i.runtime_invoke)(m_item, meta, ps.as_mut_ptr(), &mut e2);
            if vm.is_null() || !e2.is_null() {
                if exc_n == 0 {
                    exc_n += 1;
                    s.push_str(&format!("first_miss_at={}\n", k));
                }
                continue;
            }
            let nmptr = *(vm.add(off_nm) as *const usize) as *mut c_void;
            let nm = if nmptr.is_null() {
                String::from("?")
            } else {
                read_str_at(nmptr)
            };
            let fnum = *(vm.add(off_fn) as *const i32);
            let mtptr = *(vm.add(off_mt) as *const usize) as *mut c_void;
            let tname = if mtptr.is_null() {
                String::from("?")
            } else {
                cstr((i.type_get_name)(mtptr))
            };
            let mut req = 0u8;
            if !m_req.is_null() {
                let mut e3: *mut c_void = std::ptr::null_mut();
                let r = (i.runtime_invoke)(m_req, vm, std::ptr::null_mut(), &mut e3);
                if !r.is_null() && e3.is_null() {
                    req = if *(r as *const u8).add(16) != 0 { 1 } else { 0 };
                }
            }
            hit += 1;
            s.push_str(&format!("{} tag={} {} {} req={}\n", k, fnum, nm, tname, req));
        }
        s.push_str(&format!("hit={}\n", hit));
        s
    }
}

// ---- nested 类型入口（2026-12-03 · L2 PlayerData）----
// 为什么单独开这套：IL2CPP 的 image 哈希表只登记顶层类型，`class_from_name` 查不到 nested
// （如 Protocal.Cs.PlayerData → fields 报 class_not_found）。可走的入口有两个：
//   ① System.Type 对象 +16 = Il2CppType*，Il2CppType +0 = klass（本项目实测：
//      0x171024b240 → 0x44faf1d0 → data=0x7f25ec60，type 字段 = 0x12 CLASS）
//   ② 已知类 + 字段名 → field_get_type → Il2CppType* → 同上

/// 统一的错误体；与既有命令同形（ok=false + error）。
fn json_err(code: &str) -> String {
    format!("{{\"ok\":false,\"error\":\"{}\"}}", code)
}

/// 解析 klass：三入口——`type`（Type 对象指针）/ `ns`+`name` / `ns`+`name`+`field`（下钻到字段类型）。
unsafe fn resolve_klass(
    i: &Il2,
    type_s: &str,
    ns: &str,
    name: &str,
    field: &str,
) -> Result<*mut c_void, String> {
    let mut cls: *mut c_void;
    if !type_s.trim().is_empty() {
        let p = usize::from_str_radix(type_s.trim().trim_start_matches("0x"), 16).unwrap_or(0);
        if p == 0 {
            return Err(json_err("bad_type_ptr"));
        }
        let t = *((p + 16) as *const usize);
        if t == 0 {
            return Err(json_err("type_core_null"));
        }
        cls = *(t as *const usize) as *mut c_void;
    } else {
        cls = match find_class(ns, name) {
            Some(v) => v.0,
            None => return Err(json_err("class_not_found")),
        };
    }
    if cls.is_null() {
        return Err(json_err("klass_null"));
    }
    if !field.trim().is_empty() {
        let mut iter: *mut c_void = std::ptr::null_mut();
        let mut found: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut iter);
            if f.is_null() || guard > 400 {
                break;
            }
            guard += 1;
            if cstr((i.field_get_name)(f)) == field {
                found = f;
                break;
            }
        }
        if found.is_null() {
            return Err(format!(
                "{{\"ok\":false,\"error\":\"field_not_found\",\"field\":\"{}\"}}",
                json_escape(field)
            ));
        }
        let t = (i.field_get_type)(found);
        if t.is_null() {
            return Err(json_err("field_type_null"));
        }
        cls = *(t as *const usize) as *mut c_void;
        if cls.is_null() {
            return Err(json_err("field_klass_null"));
        }
    }
    Ok(cls)
}

/// 列字段：名 / 类型 / 偏移。`fields` 的 nested 版（偏移是关键——handler 按偏移解引用）。
fn tf_json(type_s: &str, ns: &str, name: &str, field: &str) -> String {
    let i = match il2() {
        Some(v) => v,
        None => return json_err("il2cpp_not_ready"),
    };
    if i.field_get_offset == 0 {
        return json_err("export_missing");
    }
    let fgo: extern "system" fn(*mut c_void) -> i32 =
        unsafe { std::mem::transmute(i.field_get_offset) };
    unsafe {
        let cls = match resolve_klass(i, type_s, ns, name, field) {
            Ok(v) => v,
            Err(e) => return e,
        };
        let cname = cstr((i.class_get_name)(cls));
        let cns = cstr((i.class_get_namespace)(cls));
        let mut out: Vec<String> = Vec::new();
        let mut iter: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let f = (i.class_get_fields)(cls, &mut iter);
            if f.is_null() || guard > 400 {
                break;
            }
            guard += 1;
            let nm = cstr((i.field_get_name)(f));
            let ty = (i.field_get_type)(f);
            let tn = if ty.is_null() {
                String::new()
            } else {
                cstr((i.type_get_name)(ty))
            };
            out.push(format!(
                "{{\"n\":\"{}\",\"t\":\"{}\",\"off\":{}}}",
                json_escape(&nm),
                json_escape(&tn),
                fgo(f)
            ));
        }
        format!(
            "{{\"ok\":true,\"ns\":\"{}\",\"class\":\"{}\",\"klass\":\"{:p}\",\"count\":{},\"fields\":[{}]}}",
            json_escape(&cns),
            json_escape(&cname),
            cls,
            out.len(),
            out.join(",")
        )
    }
}

// ===================== 进场景三闸：运行时取证（todo #75 / 交接口 §13.3-1） =====================
//
// 两条目标：
//   ① **四闸字段实读**：`reconnect` = `SCEnterGame+41`(u8) · 三 bool = `+44/+52/+60`(u8) ·
//      `data` = `+32`(qword)。旧路线 `scanmem` 事后扫对象已 rejected（hit 是「值出现位置」，
//      `F-推理现场/2026-12-04_gate-fields-and-rva-lookup/`）→ 新路线 = 在
//      `LoginManager.DealGameEnter` **入口**取 `rdx`(msg) 并快照 `msg+32..80`。
//   ② **`Check(102)` 强制为真**：`DealGameEnter` L167 的 `sub_183F131C0(102,1,0)`
//      = `Azur.Gameplay.Table.TDGameTable.QueryBool(WATER_MASK_IS_MASK_OPEN, true)`
//      （RVA `0x3f131c0`，实读 `false`）。本 hook 只拦 `ConstType == 102`，其余原样转发。
//
// 入口 ABI（`reports/login/pseudo/LoginManager__DealGameEnter.c` L1）：
//   `char LoginManager__DealGameEnter(unsigned int a1, __int64 a2, __int64 a3)` → RCX=result、RDX=msg、R8=a3
// `QueryBool`（`reports/check102/pseudo/__Check_3F131C0.c` L2）：`(unsigned int a1, unsigned __int8 a2)`，RCX=ConstType、DL=默认值
// `copy_len = 15`：两函数前 15 字节都是 `mov [rsp+0x20],rbx(5) / mov [rsp+0x18],r8(5) / push rdi(1) / sub rsp,0xNN(4)`，
// 全部**非 RIP 相对**且落在指令边界（`agent/disasm_rva.py` 实测 2026-12-04；落在 RIP 上的前缀不能用）。
static CB_ORIG: AtomicUsize = AtomicUsize::new(0);
static CB_TARGET: AtomicUsize = AtomicUsize::new(0);
static CB_HITS: AtomicUsize = AtomicUsize::new(0);
static CB_RESULT: AtomicUsize = AtomicUsize::new(0);
static CB_MSG: AtomicUsize = AtomicUsize::new(0);
static CB_AT: AtomicUsize = AtomicUsize::new(0);
/// msg+32 起 48 字节快照（+32 data / +41 reconnect / +44 / +52 / +60 三 bool）。
static mut CB_SNAP: [u8; 48] = [0u8; 48];

static QB_ORIG: AtomicUsize = AtomicUsize::new(0);
static QB_TARGET: AtomicUsize = AtomicUsize::new(0);
static QB_CALLS: AtomicUsize = AtomicUsize::new(0);
static QB_N102: AtomicUsize = AtomicUsize::new(0);
static QB_FORCED: AtomicUsize = AtomicUsize::new(0);
static QB_LAST102: AtomicUsize = AtomicUsize::new(0);
/// 1 = 把 `QueryBool(102, …)` 的返回值强制成 true（其余常量不拦）。
static QB_ON: AtomicUsize = AtomicUsize::new(0);

fn now_ms() -> usize {
    START.get()
        .map(|t| t.elapsed().as_millis() as usize)
        .unwrap_or(0)
}

/// `LoginManager.DealGameEnter` 入口：记 result/msg 并快照 `msg+32..80`，然后把原函数完整跑完。
extern "system" fn hook_deal_enter(a1: usize, a2: usize, a3: usize) -> u8 {
    CB_HITS.fetch_add(1, Ordering::Relaxed);
    CB_RESULT.store(a1, Ordering::Relaxed);
    CB_MSG.store(a2, Ordering::Relaxed);
    CB_AT.store(now_ms(), Ordering::Relaxed);
    unsafe {
        let dst = std::ptr::addr_of_mut!(CB_SNAP) as *mut u8;
        if a2 != 0 {
            let p = (a2 + 32) as *const u8;
            for k in 0..48 {
                *dst.add(k) = *p.add(k);
            }
        } else {
            for k in 0..48 {
                *dst.add(k) = 0;
            }
        }
    }
    let n = CB_HITS.load(Ordering::Relaxed);
    if n <= 5 {
        log_line(&format!(
            "HOOK DealGameEnter hit={} result={} msg={:#x} reconnect={} b44={} b52={} b60={}",
            n,
            a1 as u32 as i32,
            a2,
            snap_u8(9),
            snap_u8(12),
            snap_u8(20),
            snap_u8(28)
        ));
    }
    let orig = CB_ORIG.load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(usize, usize, usize) -> u8 = unsafe { std::mem::transmute(orig) };
    f(a1, a2, a3)
}

fn snap_u8(i: usize) -> u8 {
    unsafe { (std::ptr::addr_of!(CB_SNAP) as *const u8).add(i).read_volatile() }
}

/// `TDGameTable.QueryBool` 入口：`ConstType == 102` 且开关打开时直接返回 true；
/// 其余（含 102 未开开关时）完整转发给原函数，并记下 102 的真实返回值。
extern "system" fn hook_query_bool(a1: usize, a2: usize, a3: usize) -> u8 {
    QB_CALLS.fetch_add(1, Ordering::Relaxed);
    let orig = QB_ORIG.load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(usize, usize, usize) -> u8 = unsafe { std::mem::transmute(orig) };
    if (a1 & 0xffff_ffff) == 102 {
        QB_N102.fetch_add(1, Ordering::Relaxed);
        if QB_ON.load(Ordering::Relaxed) != 0 {
            QB_FORCED.fetch_add(1, Ordering::Relaxed);
            return 1;
        }
        let r = f(a1, a2, a3);
        QB_LAST102.store(r as usize, Ordering::Relaxed);
        return r;
    }
    f(a1, a2, a3)
}

/// 按 `ns / class / method` 取编译后代码地址（`MethodInfo` 第一个字段）。
fn method_code(ns: &str, name: &str, method: &str) -> (usize, usize, String) {
    let (cls, image) = match find_class(ns, name) {
        Some(v) => v,
        None => return (0, 0, String::new()),
    };
    let m = find_method_by_name(cls, method, -1);
    if m.is_null() {
        return (0, 0, image);
    }
    let code = unsafe { *(m as *const usize) };
    (code, m as usize, image)
}

/// `{"cmd":"hookcb"}` —— 装 `DealGameEnter` 入口 hook（幂等）。
fn hookcb_json() -> String {
    let already = CB_ORIG.load(Ordering::Relaxed) != 0;
    let (code, mi, image) = method_code("Lens.Gameplay.Login", "LoginManager", "DealGameEnter");
    if code == 0 {
        return format!(
            "{{\"ok\":false,\"error\":\"method_not_found\",\"image\":\"{}\"}}",
            json_escape(&image)
        );
    }
    if !already {
        let tr = inline_hook(code, hook_deal_enter as *const () as usize, 15);
        log_line(&format!(
            "INLINE hook DealGameEnter @{:#x} tramp={:#x}",
            code, tr
        ));
        if tr == 0 {
            return "{\"ok\":false,\"error\":\"inline_hook_failed\"}".to_string();
        }
        CB_TARGET.store(code, Ordering::Relaxed);
        CB_ORIG.store(tr, Ordering::Relaxed);
    }
    format!(
        "{{\"ok\":true,\"hooked\":true,\"already\":{},\"image\":\"{}\",\"code\":\"{:#x}\",\"methodinfo\":\"{:#x}\",\"tramp\":\"{:#x}\",\"hits\":{}}}",
        already as u8,
        json_escape(&image),
        code,
        mi,
        CB_ORIG.load(Ordering::Relaxed),
        CB_HITS.load(Ordering::Relaxed)
    )
}

/// `{"cmd":"hookstate"}` —— 读 `DealGameEnter` 最近一次入口快照（四闸字段）。
fn hookstate_json() -> String {
    let mut hex = String::new();
    for i in 0..48 {
        hex.push_str(&format!("{:02x}", snap_u8(i)));
    }
    let data_ptr = unsafe {
        let p = std::ptr::addr_of!(CB_SNAP) as *const u8;
        let mut b = [0u8; 8];
        for k in 0..8 {
            b[k] = *p.add(k);
        }
        u64::from_le_bytes(b)
    };
    format!(
        "{{\"ok\":true,\"hooked\":{},\"hits\":{},\"result\":{},\"result_hex\":\"{:#x}\",\"msg\":\"{:#x}\",\"at_ms\":{},\"data\":\"{:#x}\",\"reconnect\":{},\"b44\":{},\"b52\":{},\"b60\":{},\"snap\":\"{}\"}}",
        (CB_ORIG.load(Ordering::Relaxed) != 0) as u8,
        CB_HITS.load(Ordering::Relaxed),
        CB_RESULT.load(Ordering::Relaxed) as u32 as i32,
        CB_RESULT.load(Ordering::Relaxed),
        CB_MSG.load(Ordering::Relaxed),
        CB_AT.load(Ordering::Relaxed),
        data_ptr,
        snap_u8(9),
        snap_u8(12),
        snap_u8(20),
        snap_u8(28),
        hex
    )
}

/// `{"cmd":"qbstat"}` —— `QueryBool` hook 计数（calls / 102 命中 / 强制次数 / 未强制时 102 的真值）。
fn qbstat_json() -> String {
    format!(
        "{{\"ok\":true,\"hooked\":{},\"on\":{},\"target\":\"{:#x}\",\"tramp\":\"{:#x}\",\"calls\":{},\"n102\":{},\"forced\":{},\"last102\":{}}}",
        (QB_ORIG.load(Ordering::Relaxed) != 0) as u8,
        QB_ON.load(Ordering::Relaxed),
        QB_TARGET.load(Ordering::Relaxed),
        QB_ORIG.load(Ordering::Relaxed),
        QB_CALLS.load(Ordering::Relaxed),
        QB_N102.load(Ordering::Relaxed),
        QB_FORCED.load(Ordering::Relaxed),
        QB_LAST102.load(Ordering::Relaxed)
    )
}

/// `{"cmd":"force102","on":"1|0"}` —— 装 `QueryBool` hook 并开关「102 恒 true」（幂等）。
fn force102_json(on: &str) -> String {
    let want = on.trim() == "1" || on.trim().eq_ignore_ascii_case("true");
    let (code, mi, image) = method_code("Azur.Gameplay.Table", "TDGameTable", "QueryBool");
    if code == 0 {
        return format!(
            "{{\"ok\":false,\"error\":\"method_not_found\",\"image\":\"{}\"}}",
            json_escape(&image)
        );
    }
    if QB_ORIG.load(Ordering::Relaxed) == 0 {
        let tr = inline_hook(code, hook_query_bool as *const () as usize, 15);
        log_line(&format!(
            "INLINE hook QueryBool @{:#x} tramp={:#x}",
            code, tr
        ));
        if tr == 0 {
            return "{\"ok\":false,\"error\":\"inline_hook_failed\"}".to_string();
        }
        QB_TARGET.store(code, Ordering::Relaxed);
        QB_ORIG.store(tr, Ordering::Relaxed);
    }
    QB_ON.store(if want { 1 } else { 0 }, Ordering::Relaxed);
    log_line(&format!(
        "FORCE102 on={} code={:#x} (expected rva 0x3f131c0)",
        QB_ON.load(Ordering::Relaxed),
        code
    ));
    format!(
        "{{\"ok\":true,\"image\":\"{}\",\"code\":\"{:#x}\",\"methodinfo\":\"{:#x}\",\"expect_rva\":\"0x3f131c0\",\"{}\":{}}}",
        json_escape(&image),
        code,
        mi,
        if want { "on" } else { "off" },
        QB_ON.load(Ordering::Relaxed)
    )
}

// ---- 场景流投递器 `sub_185FBF0A0`（RVA 0x5fbf0a0）入口计数 ----
//
// 为什么需要它：`DealGameEnter` L167 的 `Check(102)` 为真才调这个函数（伪代码
// `reports/login/pseudo/LoginManager__DealGameEnter.c` L167–181），它是**判据的机器可核形态**
// ——日志里的 `EnterWorld` / `LoadingCoroutine` 在 `Check(102)=false` 的旧轮里也出现过
// （`D-静态反编译面.md` §15.2 记 2026-12-03 20:30），不足以区分两条路径。
// copy_len = 20：前 20 字节 `mov [rsp+0x10],rsi(5) / mov [rsp+0x18],rdi(5) / push rbp(1) / push r14(2) / push r15(2) / lea rbp,[rsp-0xf](5)`
// 全部非 RIP 相对（`agent/disasm_rva.py` 实测 2026-12-04）。守卫：首 5 字节必须 `48 89 74 24 10`。
const SCENE_RVA: usize = 0x5fbf0a0;
static SCENE_ORIG: AtomicUsize = AtomicUsize::new(0);
static SCENE_HITS: AtomicUsize = AtomicUsize::new(0);
static SCENE_AT: AtomicUsize = AtomicUsize::new(0);
static SCENE_A1: AtomicUsize = AtomicUsize::new(0);
static SCENE_A2: AtomicUsize = AtomicUsize::new(0);
static SCENE_A3: AtomicUsize = AtomicUsize::new(0);

extern "system" fn hook_scene(
    a1: usize,
    a2: usize,
    a3: usize,
    a4: usize,
    a5: usize,
    a6: usize,
    a7: usize,
    a8: usize,
    a9: usize,
    a10: usize,
    a11: usize,
) -> usize {
    SCENE_HITS.fetch_add(1, Ordering::Relaxed);
    SCENE_AT.store(now_ms(), Ordering::Relaxed);
    SCENE_A1.store(a1, Ordering::Relaxed);
    SCENE_A2.store(a2, Ordering::Relaxed);
    SCENE_A3.store(a3, Ordering::Relaxed);
    log_line(&format!(
        "HOOK SceneFlow hit={} at={}ms a1={:#x} a2={:#x} a3={:#x} a4={} a6={} a7={}",
        SCENE_HITS.load(Ordering::Relaxed),
        SCENE_AT.load(Ordering::Relaxed),
        a1,
        a2,
        a3,
        a4,
        a6,
        a7
    ));
    let orig = SCENE_ORIG.load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
    ) -> usize = unsafe { std::mem::transmute(orig) };
    f(a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11)
}

/// `{"cmd":"hookscene"}` —— 装场景流投递器入口计数 hook（幂等）。
fn hookscene_json() -> String {
    let ga = GA_BASE.load(Ordering::Relaxed);
    if ga == 0 {
        return "{\"ok\":false,\"error\":\"game_assembly_not_ready\"}".to_string();
    }
    let target = ga + SCENE_RVA;
    let mut head = [0u8; 5];
    unsafe {
        let p = target as *const u8;
        for k in 0..5 {
            head[k] = *p.add(k);
        }
    }
    let head_hex = format!("{:02x}{:02x}{:02x}{:02x}{:02x}", head[0], head[1], head[2], head[3], head[4]);
    if head_hex != "4889742410" {
        return format!(
            "{{\"ok\":false,\"error\":\"guard_mismatch\",\"target\":\"{:#x}\",\"head\":\"{}\",\"expect\":\"4889742410\"}}",
            target, head_hex
        );
    }
    let already = SCENE_ORIG.load(Ordering::Relaxed) != 0;
    if !already {
        let tr = inline_hook(target, hook_scene as *const () as usize, 20);
        log_line(&format!("INLINE hook SceneFlow @{:#x} tramp={:#x}", target, tr));
        if tr == 0 {
            return "{\"ok\":false,\"error\":\"inline_hook_failed\"}".to_string();
        }
        SCENE_ORIG.store(tr, Ordering::Relaxed);
    }
    format!(
        "{{\"ok\":true,\"hooked\":true,\"already\":{},\"target\":\"{:#x}\",\"tramp\":\"{:#x}\",\"hits\":{}}}",
        already as u8,
        target,
        SCENE_ORIG.load(Ordering::Relaxed),
        SCENE_HITS.load(Ordering::Relaxed)
    )
}

/// `{"cmd":"scene"}` —— 场景流 hook 读数。
fn scene_json() -> String {
    format!(
        "{{\"ok\":true,\"hooked\":{},\"hits\":{},\"at_ms\":{},\"a1\":\"{:#x}\",\"a2\":\"{:#x}\",\"a3\":\"{:#x}\",\"target\":\"{:#x}\"}}",
        (SCENE_ORIG.load(Ordering::Relaxed) != 0) as u8,
        SCENE_HITS.load(Ordering::Relaxed),
        SCENE_AT.load(Ordering::Relaxed),
        SCENE_A1.load(Ordering::Relaxed),
        SCENE_A2.load(Ordering::Relaxed),
        SCENE_A3.load(Ordering::Relaxed),
        GA_BASE.load(Ordering::Relaxed) + SCENE_RVA
    )
}

// ===== Wwise PostEvent 观测钩子（R7 语音面 · 2026-12-14）=====
// 目的：把「这段剧情到底发了哪些 Wwise event」变成日志（本次唯一能区分
//       「事件没发」与「发了没声」的观测点）。
// 三条硬约束：
//   ① 只挂 `AkSoundEngine.PostEvent` 的**确定重载**，挂前用 RVA 校验
//      （base 取自 module_base("GameAssembly.dll")），RVA 不符直接拒绝——
//      挂错重载 = 改错行为 + 崩；
//   ② 全部原样转发（参数顺序不变、返回原值），只在出入口记一行；
//   ③ 日志限量（`POST_CAP`），避免高频点刷屏。
static POST_ORIG: [AtomicUsize; 7] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];
static POST_TARGET: [AtomicUsize; 7] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];
static POST_HITS: [AtomicUsize; 7] = [
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
    AtomicUsize::new(0),
];
static POST_CAP: AtomicUsize = AtomicUsize::new(2000);

/// 读 `Il2CppString`（`+0x10 int32 len` / `+0x14 UTF-16 chars`）。越界一律返回空串。
fn il2str(p: usize) -> String {
    if p < 0x10000 {
        return String::new();
    }
    unsafe {
        let n = *((p + 0x10) as *const i32);
        if n < 0 || n > 256 {
            return String::new();
        }
        let chars = (p + 0x14) as *const u16;
        let mut s = String::new();
        for i in 0..(n as usize) {
            let c = *chars.add(i);
            s.push(char::from_u32(c as u32).unwrap_or('?'));
        }
        s
    }
}

fn post_log(slot: usize, line: &str) {
    let n = POST_HITS[slot].fetch_add(1, Ordering::Relaxed);
    if n < POST_CAP.load(Ordering::Relaxed) {
        log_line(line);
    }
}

/// `PostEvent(uint in_eventID, GameObject in_gameObjectID)`
extern "system" fn post_hook_id2(a1: usize, a2: usize, mi: usize) -> usize {
    let orig = POST_ORIG[0].load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(usize, usize, usize) -> usize = unsafe { std::mem::transmute(orig) };
    let r = f(a1, a2, mi);
    post_log(
        0,
        &format!(
            "POST2ID ev={} go={:#x} ret={}",
            a1 as u32,
            a2,
            r as u32
        ),
    );
    r
}

/// `PostEvent(string in_pszEventName, GameObject in_gameObjectID)`
extern "system" fn post_hook_name2(a1: usize, a2: usize, mi: usize) -> usize {
    let orig = POST_ORIG[1].load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(usize, usize, usize) -> usize = unsafe { std::mem::transmute(orig) };
    let r = f(a1, a2, mi);
    post_log(
        1,
        &format!(
            "POST2NAME ev=\"{}\" go={:#x} ret={}",
            il2str(a1),
            a2,
            r as u32
        ),
    );
    r
}

/// `PostEvent(uint, GameObject, uint, EventCallback, object, uint, AkExternalSourceInfoArray, uint)`（全参版）
extern "system" fn post_hook_id8(
    a1: usize,
    a2: usize,
    a3: usize,
    a4: usize,
    a5: usize,
    a6: usize,
    a7: usize,
    a8: usize,
    mi: usize,
) -> usize {
    let orig = POST_ORIG[2].load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
    ) -> usize = unsafe { std::mem::transmute(orig) };
    let r = f(a1, a2, a3, a4, a5, a6, a7, a8, mi);
    post_log(
        2,
        &format!(
            "POST8 ev={} go={:#x} flags={:#x} cb={:#x} ext={} pid={} ret={}",
            a1 as u32,
            a2,
            a3 as u32,
            a4,
            a6 as u32,
            a8 as u32,
            r as u32
        ),
    );
    r
}

/// `PostEvent(uint, ulong, uint, EventCallback, object, uint, AkExternalSourceInfoArray, uint)`（by-id · ulong 家族全参版）
extern "system" fn post_hook_id8u(
    a1: usize,
    a2: usize,
    a3: usize,
    a4: usize,
    a5: usize,
    a6: usize,
    a7: usize,
    a8: usize,
    mi: usize,
) -> usize {
    let orig = POST_ORIG[3].load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
    ) -> usize = unsafe { std::mem::transmute(orig) };
    let r = f(a1, a2, a3, a4, a5, a6, a7, a8, mi);
    post_log(
        3,
        &format!(
            "POST8U ev={} go={:#x} flags={:#x} ext={} pid={} ret={}",
            a1 as u32,
            a2,
            a3 as u32,
            a6 as u32,
            a8 as u32,
            r as u32
        ),
    );
    r
}

/// `PostEvent(string, ulong, uint, EventCallback, object, uint, AkExternalSourceInfoArray, uint)`（by-name · ulong 家族全参版）
extern "system" fn post_hook_name8u(
    a1: usize,
    a2: usize,
    a3: usize,
    a4: usize,
    a5: usize,
    a6: usize,
    a7: usize,
    a8: usize,
    mi: usize,
) -> usize {
    let orig = POST_ORIG[4].load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
        usize,
    ) -> usize = unsafe { std::mem::transmute(orig) };
    let r = f(a1, a2, a3, a4, a5, a6, a7, a8, mi);
    post_log(
        4,
        &format!(
            "POST8NAME ev=\"{}\" go={:#x} ret={}",
            il2str(a1),
            a2,
            r as u32
        ),
    );
    r
}

/// `PostEvent(uint, ulong, uint, EventCallback, object)`（by-id · 5 参）
extern "system" fn post_hook_id5u(a1: usize, a2: usize, a3: usize, a4: usize, a5: usize, mi: usize) -> usize {
    let orig = POST_ORIG[5].load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(usize, usize, usize, usize, usize, usize) -> usize =
        unsafe { std::mem::transmute(orig) };
    let r = f(a1, a2, a3, a4, a5, mi);
    post_log(
        5,
        &format!(
            "POST5U ev={} go={:#x} flags={:#x} ret={}",
            a1 as u32,
            a2,
            a3 as u32,
            r as u32
        ),
    );
    r
}

/// `PostEvent(string, ulong, uint, EventCallback, object)`（by-name · 5 参）
extern "system" fn post_hook_name5u(a1: usize, a2: usize, a3: usize, a4: usize, a5: usize, mi: usize) -> usize {
    let orig = POST_ORIG[6].load(Ordering::Relaxed);
    if orig == 0 {
        return 0;
    }
    let f: extern "system" fn(usize, usize, usize, usize, usize, usize) -> usize =
        unsafe { std::mem::transmute(orig) };
    let r = f(a1, a2, a3, a4, a5, mi);
    post_log(
        6,
        &format!(
            "POST5NAME ev=\"{}\" go={:#x} ret={}",
            il2str(a1),
            a2,
            r as u32
        ),
    );
    r
}

/// 按「名字 + 参数个数 + 参数类型名序列」找方法（同名重载只能靠类型区分）。
fn find_method_sig(cls: *mut c_void, name: &str, types: &[&str]) -> *mut c_void {
    let i = match il2() {
        Some(v) => v,
        None => return std::ptr::null_mut(),
    };
    unsafe {
        let mut it: *mut c_void = std::ptr::null_mut();
        let mut guard = 0;
        loop {
            let m = (i.class_get_methods)(cls, &mut it);
            if m.is_null() || guard > 900 {
                break;
            }
            guard += 1;
            if cstr((i.method_get_name)(m)) != name {
                continue;
            }
            let cnt = std::mem::transmute::<usize, extern "system" fn(*mut c_void) -> i32>(
                i.method_get_param_count,
            )(m);
            if cnt != types.len() as i32 {
                continue;
            }
            let mut ok = true;
            for (k, want) in types.iter().enumerate() {
                let tp = std::mem::transmute::<usize, extern "system" fn(*mut c_void, i32) -> *mut c_void>(
                    i.method_get_param,
                )(m, k as i32);
                if tp.is_null() || cstr((i.type_get_name)(tp)) != *want {
                    ok = false;
                    break;
                }
            }
            if ok {
                return m;
            }
        }
    }
    std::ptr::null_mut()
}

/// `{"cmd":"posthook","which":"id2|name2|id8"}` —— 装 `AkSoundEngine.PostEvent` 观测钩子（幂等）。
fn posthook_json(which: &str) -> String {
    let plan: (&str, usize, &[&str], usize) = match which {
        "id2" => ("id2", 0, &["System.UInt32", "UnityEngine.GameObject"][..], 0x15F1250),
        "name2" => ("name2", 1, &["System.String", "UnityEngine.GameObject"][..], 0x15F1320),
        "id8" => (
            "id8",
            2,
            &[
                "System.UInt32",
                "UnityEngine.GameObject",
                "System.UInt32",
                "AkCallbackManager.EventCallback",
                "System.Object",
                "System.UInt32",
                "AkExternalSourceInfoArray",
                "System.UInt32",
            ][..],
            0x15F1400,
        ),
        "id8u" => (
            "id8u",
            3,
            &[
                "System.UInt32",
                "System.UInt64",
                "System.UInt32",
                "AkCallbackManager.EventCallback",
                "System.Object",
                "System.UInt32",
                "AkExternalSourceInfoArray",
                "System.UInt32",
            ][..],
            0x15F0C30,
        ),
        "name8u" => (
            "name8u",
            4,
            &[
                "System.String",
                "System.UInt64",
                "System.UInt32",
                "AkCallbackManager.EventCallback",
                "System.Object",
                "System.UInt32",
                "AkExternalSourceInfoArray",
                "System.UInt32",
            ][..],
            0x15F1FD0,
        ),
        "id5u" => (
            "id5u",
            5,
            &[
                "System.UInt32",
                "System.UInt64",
                "System.UInt32",
                "AkCallbackManager.EventCallback",
                "System.Object",
            ][..],
            0x15F0AE0,
        ),
        "name5u" => (
            "name5u",
            6,
            &[
                "System.String",
                "System.UInt64",
                "System.UInt32",
                "AkCallbackManager.EventCallback",
                "System.Object",
            ][..],
            0x15F1CB0,
        ),
        _ => {
            return "{\"ok\":false,\"error\":\"bad_which\",\"allowed\":\"id2|name2|id8|id8u|name8u|id5u|name5u\"}".to_string()
        }
    };
    let (tag, slot, types, want_rva) = plan;
    if il2().is_none() {
        return "{\"ok\":false,\"error\":\"il2cpp_not_ready\"}".to_string();
    }
    let (cls, image) = match find_class("", "AkSoundEngine") {
        Some(v) => v,
        None => return "{\"ok\":false,\"error\":\"class_not_found\"}".to_string(),
    };
    let m = find_method_sig(cls, "PostEvent", types);
    if m.is_null() {
        return format!(
            "{{\"ok\":false,\"error\":\"overload_not_found\",\"which\":\"{}\"}}",
            tag
        );
    }
    let code = unsafe { *(m as *const usize) };
    let base = module_base("GameAssembly.dll");
    let rva = if base != 0 && code > base { code - base } else { 0 };
    if base == 0 || rva != want_rva {
        return format!(
            "{{\"ok\":false,\"error\":\"rva_mismatch\",\"which\":\"{}\",\"rva\":\"{:#x}\",\"want\":\"{:#x}\",\"base\":\"{:#x}\"}}",
            tag, rva, want_rva, base
        );
    }
    if POST_ORIG[slot].load(Ordering::Relaxed) == 0 {
        let hook_fn = match slot {
            0 => post_hook_id2 as *const () as usize,
            1 => post_hook_name2 as *const () as usize,
            2 => post_hook_id8 as *const () as usize,
            3 => post_hook_id8u as *const () as usize,
            4 => post_hook_name8u as *const () as usize,
            5 => post_hook_id5u as *const () as usize,
            _ => post_hook_name5u as *const () as usize,
        };
        let tr = inline_hook(code, hook_fn, 15);
        if tr == 0 {
            return "{\"ok\":false,\"error\":\"inline_hook_failed\"}".to_string();
        }
        POST_TARGET[slot].store(code, Ordering::Relaxed);
        POST_ORIG[slot].store(tr, Ordering::Relaxed);
        log_line(&format!(
            "POSTHOOK {} @{:#x} rva={:#x} tramp={:#x}",
            tag, code, rva, tr
        ));
    }
    format!(
        "{{\"ok\":true,\"which\":\"{}\",\"slot\":{},\"image\":\"{}\",\"code\":\"{:#x}\",\"rva\":\"{:#x}\",\"tramp\":\"{:#x}\",\"hits\":{}}}",
        tag,
        slot,
        json_escape(&image),
        code,
        rva,
        POST_ORIG[slot].load(Ordering::Relaxed),
        POST_HITS[slot].load(Ordering::Relaxed)
    )
}

/// `{"cmd":"poststate"}` —— 各槽的挂载与命中状态（`id2`/`name2`/`id8`/`id8u`/`name8u`/`id5u`/`name5u`）。
fn poststate_json() -> String {
    const NAMES: [&str; 7] = ["id2", "name2", "id8", "id8u", "name8u", "id5u", "name5u"];
    let mut body = String::new();
    for (i, n) in NAMES.iter().enumerate() {
        if i > 0 {
            body.push(',');
        }
        body.push_str(&format!(
            "\"{}\":{{\"on\":{},\"hits\":{}}}",
            n,
            (POST_ORIG[i].load(Ordering::Relaxed) != 0) as u8,
            POST_HITS[i].load(Ordering::Relaxed)
        ));
    }
    format!(
        "{{\"ok\":true,\"cap\":{},{}}}",
        POST_CAP.load(Ordering::Relaxed),
        body
    )
}
