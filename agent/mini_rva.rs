// 最小复现：rva_lookup_ctx 的 want 参数 + format! 绑定（todo #74）
fn rva_lookup_ctx(want: u64, blen: usize, cmd: &str) -> String {
    let mut out: Vec<String> = Vec::new();
    let mut scanned = 0usize;
    let truncated = false;
    for i in 0..10usize {
        scanned += i;
    }
    if want == 0x3f131c0 {
        out.push("{\"hit\":\"yes\"}".to_string());
    }
    format!(
        "{{\"ok\":true,\"build\":\"v14lit-s1\",\"cmd\":\"{}\",\"want\":\"{:#x}\",\"lit\":\"{:x}\",\"blen\":{},\"scanned\":{},\"truncated\":{},\"hits\":[{}]}}",
        cmd, want, 0x3f131c0u64, blen, scanned, truncated, out.join(",")
    )
}

fn main() {
    println!("{}", rva_lookup_ctx(0x3f131c0, 20, "gate102"));
    println!("{}", rva_lookup_ctx(0x777, 17, "litparam"));
    println!("{}", rva_lookup_ctx(0, 16, "rva"));
}
