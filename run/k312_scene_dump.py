# -*- coding: utf-8 -*-
"""k312 —— 运行时读当前场景渲染面（只读，不写任何 Unity 对象）。

用途：她站在「想要的那个模型」旁边时，把当前场景的 SkinnedMeshRenderer 全量
（名字 / 材质 / 位置 / 根名）+ 其中 shader 或材质名含 ghost 的（含 _Color）读回来。

通道：`LuaManager.DoString` → `Debug.Log('AZU_I18N::K312::…')` → 扫最新 MJLog 尾部。
前置：热层 tick 在位（`mainstate.ready=1`，`live_up.py --tick-only`）。
判据：回执 `SCENE=<名> SMR_N=<n> GHOST_N=<m>`，`SMR_N` 与客户端实际实例数一致。

用法：
  py-run workspace:azupro/raw/azupro/run/k312_scene_dump.py            # 基础：场景 + SMR 全量 + ghost 命中
  py-run workspace:azupro/raw/azupro/run/k312_scene_dump.py --mr       # 另扫 MeshRenderer 的 ghost 命中
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import i18n_live as IL  # noqa: E402

LUA_SMR = " ".join([
    "local S=CS.UnityEngine.SceneManagement.SceneManager.GetActiveScene();",
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.SkinnedMeshRenderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local g={}; local all={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local m=r.sharedMaterial;",
    "  local mn=m and m.name or ''; local sh=m and m.shader and m.shader.name or '';",
    "  local p=r.transform.position; local ps=string.format('%.1f/%.1f/%.1f',p.x,p.y,p.z);",
    "  local rt=r.transform.root.name;",
    "  all[#all+1]=r.name .. R .. mn .. R .. ps .. R .. rt;",
    "  local lm=string.lower(mn); local ls=string.lower(sh);",
    "  if string.find(lm,'ghost') or string.find(ls,'ghost') then",
    "    local c='-';",
    "    if m and m.HasProperty('_Color') then local v=m:GetColor('_Color');",
    "      c=string.format('%.4f_%.4f_%.4f_%.4f',v.r,v.g,v.b,v.a) end",
    "    g[#g+1]=r.name .. R .. mn .. R .. sh .. R .. c .. R .. ps .. R .. rt;",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K312::SCENE=' .. S.name .. ' SMR_N=' .. tostring(a.Length) ..",
    "  ' GHOST_N=' .. tostring(#g) .. '##G##' .. table.concat(g,'@@') .. '##A##' .. table.concat(all,'@@'))",
])

LUA_MR = " ".join([
    "local R=string.char(9);",
    "local T=typeof(CS.UnityEngine.MeshRenderer);",
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T);",
    "local g={};",
    "for i=0,a.Length-1 do",
    "  local r=a[i]; local m=r.sharedMaterial;",
    "  local mn=m and m.name or ''; local sh=m and m.shader and m.shader.name or '';",
    "  local lm=string.lower(mn); local ls=string.lower(sh);",
    "  if string.find(lm,'ghost') or string.find(ls,'ghost') then",
    "    local p=r.transform.position;",
    "    g[#g+1]=r.name .. R .. mn .. R .. sh .. R .. string.format('%.1f/%.1f/%.1f',p.x,p.y,p.z);",
    "  end;",
    "end;",
    "CS.UnityEngine.Debug.Log('AZU_I18N::K312MR::N=' .. tostring(a.Length) .. ' GHOST_N=' .. tostring(#g) ..",
    "  '##' .. table.concat(g,'@@'))",
])


def split_rows(s):
    return [x for x in s.split('@@') if x.strip()]


def main():
    use_mr = '--mr' in sys.argv
    payload = IL.run(LUA_SMR, wait=1.5)
    print('RAW_SMR|%s' % (payload[:200] if payload else None))
    if payload and 'K312::' in payload:
        body = payload.split('K312::', 1)[1]
        parts = body.split('##A##')
        head = parts[0]
        ghost = ''
        if '##G##' in head:
            head, ghost = head.split('##G##', 1)
        print('HEAD|%s' % head)
        rows = split_rows(ghost)
        print('GHOST_rows=%d' % len(rows))
        for ln in rows:
            print('G| ' + ln.replace('\t', ' | '))
        if len(parts) > 1:
            rows2 = split_rows(parts[1])
            print('ALL_N=%d' % len(rows2))
            for ln in rows2:
                print('S| ' + ln.replace('\t', ' | '))
    if use_mr:
        payload2 = IL.run(LUA_MR, wait=1.5)
        print('RAW_MR|%s' % (payload2[:200] if payload2 else None))
        if payload2 and 'K312MR::' in payload2:
            body = payload2.split('K312MR::', 1)[1]
            head, _, rows = body.partition('##')
            print('MR_HEAD|%s' % head)
            for ln in split_rows(rows):
                print('M| ' + ln.replace('\t', ' | '))


if __name__ == '__main__':
    main()
