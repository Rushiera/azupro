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

// ---- il2cpp 绑定 ----

struct Il2 {
    domain_get: extern "system" fn() -> *mut c_void,
    domain_get_assemblies: extern "system" fn(*mut c_void, *mut u32) -> *mut *mut c_void,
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
        let mut n: u32 = 0;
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
        let mut n: u32 = 0;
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
        let mut n: u32 = 0;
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
            let ty = cstr((i.type_get_name)((i.field_get_type)(f)));
            let mut buf = [0u8; 8];
            fsv(f, buf.as_mut_ptr() as *mut c_void);
            out.push(format!("\"{}\":\"{}\"", nm, read_value(buf.as_mut_ptr(), &ty)));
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
            let ty = cstr((i.type_get_name)((i.field_get_type)(f)));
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
                read_value(buf.as_mut_ptr(), &ty)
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

/// 观测面汇总：一条命令回答「收到几个 UDP 包 / 其中 KCP 特征几条 / 来源是谁」。
/// 判据：udp > 0 说明入站可达；fromGate > 0 说明 gate 线确有回包；len189 说明 KCP 帧已到。
fn udpstats_json() -> String {
    let g = |a: &AtomicUsize| a.load(Ordering::Relaxed);
    format!(
        "{{\"ok\":true,\"calls\":{},\"udp\":{},\"fromGate\":{},\"fromTest\":{},\"fromOther\":{},\
         \"len32\":{},\"len33\":{},\"len36\":{},\"len189\":{},\"lenOther\":{},\"small\":{},\
         \"cand\":{},\"candKcp\":{},\"lastLen\":{},\"lastPort\":{},\"logged\":{}}}",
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
        g(&HOOK_PKTS)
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

/// 目标函数头部 16 字节内联跳转（拷贝整条指令到 trampoline，再跳回）。
/// copy_len 必须落在指令边界上（实读字节后确定：recvfrom=16，WSARecvFrom=15）。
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
        if let Some(src) = parse_from(from, fromlen) {
            note_udp("recvfrom", &src, n as usize, buf);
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
            if let Some(src) = parse_from(from, fromlen) {
                let bp = unsafe { (*bufs).buf };
                let bl = unsafe { (*bufs).len } as usize;
                note_udp("WSARecvFrom", &src, n.min(bl), bp);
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
    HOOK_CALLS.fetch_add(1, Ordering::Relaxed);
    if n > 0 {
        note_nofrom("recv", n as usize, buf);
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
    HOOK_CALLS.fetch_add(1, Ordering::Relaxed);
    if rc == 0 && !recvd.is_null() && !bufs.is_null() {
        let n = unsafe { *recvd } as usize;
        if n > 0 {
            let bp = unsafe { (*bufs).buf };
            let bl = unsafe { (*bufs).len } as usize;
            note_nofrom("WSARecv", n.min(bl), bp);
        }
    }
    rc
}

/// 无 from 的收包（recv / WSARecv 路径）：只记「像 KCP」的短包，避免被 HTTP 噪音淹没。
/// 判据：KCP 外层 8B UdpSignature 全 0，或长度落在实测特征值（32/33/36/189）。
fn is_kcp_like(n: usize, head: *const u8) -> bool {
    if n == 189 || n == 32 || n == 33 || n == 36 {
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

fn note_nofrom(tag: &str, n: usize, head: *const u8) {
    CAND_PKTS.fetch_add(1, Ordering::Relaxed);
    if !is_kcp_like(n, head) {
        return;
    }
    CAND_KCP.fetch_add(1, Ordering::Relaxed);
    if HOOK_PKTS.fetch_add(1, Ordering::Relaxed) < 400 {
        log_line(&format!("UDPCAND {} n={} head={}", tag, n, hexhead(head, n.min(32))));
    }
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
        // copy_len 由内存实读字节定：recv 头部 4+4+4+1+1+2=16；WSARecv 4+4+5+5=18。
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
            let tr = inline_hook(wrc, hook_wsarecv as *const () as usize, 18);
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
        ensure_ga();
        let cmd = extract_str(body, "cmd").unwrap_or_default();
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
            "find" => find_json(
                &extract_str(body, "ns").unwrap_or_else(|| "UnityEngine.UI".to_string()),
                &extract_str(body, "name").unwrap_or_else(|| "InputField".to_string()),
            ),
            other => format!(
                "{{\"ok\":false,\"error\":\"unknown_cmd\",\"cmd\":\"{}\"}}",
                json_escape(other)
            ),
        };
    }
    "{\"ok\":false,\"error\":\"not_found\"}".to_string()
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
        let mut clen = 0usize;
        for line in lines {
            if let Some(v) = line.to_ascii_lowercase().strip_prefix("content-length:") {
                clen = v.trim().parse().unwrap_or(0);
                break;
            }
        }
        let body = if clen > 0 {
            match text.find("\r\n\r\n") {
                Some(i) => text[i + 4..].to_string(),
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
            if argc < 0 || i.method_get_param_count == 0 {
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
        if f_nm.is_null() {
            return "ERR valuemember_name_missing".to_string();
        }
        let off_nm = fgo(f_nm) as usize;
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
            hit += 1;
            s.push_str(&format!("{} {}\n", k, nm));
        }
        s.push_str(&format!("hit={}\n", hit));
        s
    }
}
