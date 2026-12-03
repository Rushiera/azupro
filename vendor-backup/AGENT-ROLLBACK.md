# azupro — 游戏目录新增文件回滚清单

> 写面：第三方安装目录 `D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\`
> 原则：只**新增**，不替换官方文件；回滚 = 删除新增项。

---

## 一、当前新增项

| # | 路径 | 大小 | 类型 | 用途 | 落盘 |
|:--:|:--|--:|:--|:--|:--|
| 1 | `AZUPRO_JP\version.dll` | 151,040 B | DLL 代理（Rust cdylib） | DLL 搜索顺序劫持：UnityPlayer 静态导入 VERSION.dll 的 3 个 A 版函数 → app 目录优先命中本文件。转发全部 17 个导出到 `System32\version.dll`，加载后起线程写探针日志（`azur_agent.log`） | 2026-12-03 |

**源码**：`workspace:azupro/agent/version_proxy.rs`
**构建**：`rustc --edition 2021 --crate-type cdylib -O -o version.dll version_proxy.rs`
**导出核对**：17 个（`workspace:azupro/run/pe_exports.py` 实读）

## 二、回滚

```
删除 D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\version.dll
删除 D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\azur_agent.log（可选，日志无功能作用）
```

删除后游戏回到官方加载行为（`version.dll` 从 System32 取）。无其它残留。

## 三、其它已改动项（此前会话，保留）

| 项 | 位置 | 备份 / 回滚 |
|:--|:--|:--|
| `resources.assets` 29 处 URL 等长替换 + 2 处 Detect 开关 | `AZUPRO_JP\AzurPromiliaJP_Data\resources.assets` | 原件 `workspace:azupro/vendor-backup/resources.assets.orig`（sha256 `df93ce71…`），复制回去即恢复 |

## 四、判据

- 注入成立：游戏根出现 `azur_agent.log`，内容含 `AGENT LOADED` 与本节进程 pid。
- 不破坏：游戏仍能走到 `pagePlatformLogin`（`versionType:LineRelease`）。
- 不破坏兜底：`System32\version.dll` 仍被正常调用（日志里 `sys32_version` 非 0，且游戏无「找不到入口点」报错）。
