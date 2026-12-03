# -*- coding: utf-8 -*-
"""只读：Frida 侦察 GameAssembly 的 il2cpp 导出与 QuickStartRuntime 类。"""
import json
import sys

import frida

PID = int(sys.argv[1]) if len(sys.argv) > 1 else 0

JS = r"""
const SIGS = {
  "il2cpp_domain_get": ["pointer", []],
  "il2cpp_domain_get_assemblies": ["pointer", ["pointer", "pointer"]],
  "il2cpp_assembly_get_image": ["pointer", ["pointer"]],
  "il2cpp_image_get_name": ["pointer", ["pointer"]],
  "il2cpp_class_from_name": ["pointer", ["pointer", "pointer", "pointer"]],
  "il2cpp_class_get_methods": ["pointer", ["pointer", "pointer"]],
  "il2cpp_method_get_name": ["pointer", ["pointer"]],
  "il2cpp_method_get_param_count": ["uint32", ["pointer"]],
  "il2cpp_class_get_fields": ["pointer", ["pointer", "pointer"]],
  "il2cpp_field_get_name": ["pointer", ["pointer"]],
  "il2cpp_thread_attach": ["pointer", ["pointer"]],
  "il2cpp_runtime_invoke": ["pointer", ["pointer", "pointer", "pointer", "pointer"]],
  "il2cpp_string_new": ["pointer", ["pointer"]],
  "il2cpp_object_unbox": ["pointer", ["pointer"]],
  "il2cpp_class_get_namespace": ["pointer", ["pointer"]],
  "il2cpp_class_get_name": ["pointer", ["pointer"]]
};

let fn = {};
let missing = [];
for (const n in SIGS) {
  try { fn[n] = new NativeFunction(Module.getExportByName("GameAssembly.dll", n), SIGS[n][0], SIGS[n][1]); }
  catch (e) { missing.push(n); }
}

rpc.exports = {
  recon: function () {
    const out = { missing: missing, images: [], quick: null, error: null };
    if (missing.length) return out;
    try {
      const domain = fn["il2cpp_domain_get"]();
      fn["il2cpp_thread_attach"](domain);
      const count = Memory.alloc(4);
      const asms = fn["il2cpp_domain_get_assemblies"](domain, count);
      const n = count.readU32();
      for (let i = 0; i < n; i++) {
        const asm = asms.add(i * Process.pointerSize).readPointer();
        const img = fn["il2cpp_assembly_get_image"](asm);
        const name = fn["il2cpp_image_get_name"](img).readCString();
        out.images.push(name);
        const cls = fn["il2cpp_class_from_name"](img, Memory.allocUtf8String("Azur.Gameplay.QuickStart"), Memory.allocUtf8String("QuickStartRuntime"));
        if (!cls.isNull()) {
          const methods = [];
          const iter = Memory.alloc(Process.pointerSize);
          iter.writePointer(NULL);
          while (true) {
            const m = fn["il2cpp_class_get_methods"](cls, iter);
            if (m.isNull()) break;
            methods.push({
              name: fn["il2cpp_method_get_name"](m).readCString(),
              argc: fn["il2cpp_method_get_param_count"](m)
            });
          }
          const fields = [];
          const fiter = Memory.alloc(Process.pointerSize);
          fiter.writePointer(NULL);
          while (true) {
            const f = fn["il2cpp_class_get_fields"](cls, fiter);
            if (f.isNull()) break;
            fields.push(fn["il2cpp_field_get_name"](f).readCString());
          }
          out.quick = { image: name, methods: methods, fields: fields };
          break;
        }
      }
    } catch (e) {
      out.error = String(e) + "\n" + (e.stack || "");
    }
    return out;
  }
};
"""


def main():
    session = frida.attach(PID)
    script = session.create_script(JS)
    msgs = []
    script.on("message", lambda m, d: msgs.append(m))
    script.load()
    try:
        res = script.exports_sync.recon()
    finally:
        session.detach()
    print(json.dumps({"pid": PID, "rpc": res, "messages": msgs}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
