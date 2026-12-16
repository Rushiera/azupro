# run/ — 实验脚本与产物索引

> 基线：2026-12-14 14:4x（`*.py` 实测 **552** 个 · 本页提到 **65 + §五 补登记 ~30**；余为 bench 一次性探针，处置见 §五）· 全部一次性脚本平铺（**不移动、不删**：`F-推理现场/` 的「复跑」段按路径引用它们）
> 这页回答：现役件是哪几个、某个前缀属于哪条线、要改探针从哪抄。
> 判据：找任何一件，本页三步内命中；找不到就去 `_archive`（不存在）或判例里查路径。

---

## 一、现役件（改动这些才会影响当前实验）

| 件 | 作用 | 判据 / 用法 |
|:--|:--|:--|
| **`azur_backup.py`**（2026-12-12 新增） | **存档 + 服务端码定时快照与一键整体回滚**：每 180 s 拍 `data/azur.sqlite`（sqlite3 backup API 热备，失败退化 db+wal+shm 复制）+ `LurukaPS/src`、`configs` 树（树哈希不变则复用 tgz）；内容寻址存 `backups/objects/`；**只在游戏进程在跑时**按 180 s 拍（游戏不在不拍）；**不设上限、不自动删**（`--gc` 仅手动诊断） | `--once` · `--period 180`（常驻）· `--status` · `--list` · `--gc [--apply]` · `--restore <ts\|latest> [--apply] [--force-stop]`；判据 = `SNAP\|<ts>\|rev=\|map=\|tasks=\|db=` 与 `--status` 的 `age_s/stale`；回滚前自动把现役存 `vendor-backup/pre-restore-<ts>/`，32001 有 node 时拒绝恢复（`--force-stop` 才停）；**取代 2026-12-12 09:47 停用的 `k292_autobackup.py`**（其 `data-backups/` 5 份历史快照保留不删） |
| **`round.py`** | 实验轮现场检查 + 占轮 + 探针结果收敛 | `status` / `preflight [--candidate <ver>]` / `claim` / `release` / `report <jsonl>`；**`--candidate`** = 候选轮通道（部署件 == `agent/dwmapi_mods_<ver>.dll` → `[WARN]` 不 BLOCK，lock 记 `candidate`；前置 selftest 8/8，收工必写判定）；口径表 → `ccbp:L3/azupro/G-观测面.md` |
| **`probe.py`** | 统一探针骨架（阶段机 + 动作列表）——一轮可验多假设 | `--tag X --actions "wait_engine,stats,wait_round,instance,kcp,poke:k48,sleep:3,stats,log,judge:rxPkts>=1"`；输出 `<tag>_probe.jsonl` |
| **`deploy_agent.py`** | 部署 agent dll：游戏在跑则拒 + 原子写 tmp→replace + SHA 核对 + 备份 + `deploy_log.jsonl` | `--ver v10` / `--dry` / `--restore` / `--wait 100` |
| **`known_good.json`** | **期望部署版本指针**（`pointer` / `sha256` / `bytes` / `why`）——`round.py status`·`preflight` 只认它，不认 mtime 最新 | 换指针 = 改本文件 + 一次真机 A/B；见 `agent/build_agent.py` 结尾 NOTE |
| `agent/build_agent.py`（跨目录） | 编译 agent：`rustc -O --crate-type cdylib`，产物名自动带会话后缀 | `--suffix s5 --version 12` → `agent/dwmapi_mods_v12_s5.dll`；**不覆盖已有件** |
| `agent/check_export_sig.py`（跨目录） | 导出签名静态验证：PE 导出表 + capstone 反汇编，看某导出参数的写宽度（判 ABI 声明对不对） | `py check_export_sig.py <GameAssembly.dll> [导出名]`；判据 = 反汇编里 `mov qword ptr [rbx], rcx`（8 字节写）；已用于 `il2cpp_domain_get_assemblies`（`*mut u32` 应 `*mut usize`，todo #74） |
| **`selftest_host.py`** | 离线口径自检：独立进程加载 agent dll 跑 `selftest`（不占 32001、不起游戏） | `--ver v10 [--wait 90]`；判据 = `GET /` 的 pid == 本进程 pid 且 `pass:true` |
| `gate_server.py` | 正式闸（**唯一现役**，2026-12-05 起已含 #103）：TCP 32001 + UDP KCP + 5001 解析 + 5014 应答 + GCM 加解密 + poke 热触发 + 5001 应答帧序列（`build_login_frames`：`5014 → 5011 → [5015 仅 reconnect, enter_type=3] → 5001`，seq/pushSeq 重建、5001 字段 2·9·10·14）+ 9103 后 11055 | `--reply-token --reply-enter-game --gcm-echo [--worldmap --wm-five] [--wm-mode-file \| --scene-mode N \| --wm-mode-seq a,b] [--ab-data] --log run/gate_<tag>.jsonl` |
| **`gate_k155.py`** | ⚠ **已被主文件吸收（#118a 2026-12-05）——只看不跑**：原 #103 对齐副本，产出已并入 `gate_server.py`；保留仅供 `k155_selftest.py gate_k155` 回归对照 | `--reply-token --reply-enter-game --gcm-echo --worldmap --log run/gate_k155x.jsonl`（**不要再拿它跑实验轮**） |
| **`k155_frames_check.py`** | 从 `tcp_ack_sent.hex` **独立走帧**（GCM 帧头 5..24 明文；5014 弱加密 deob）并按契约校验：顺序 / seq·push / 5015 体 `0803` / 5001 字段 2·9·10·14 | `k155_frames_check.py <gate.jsonl> [sinceHH:MM:SS] [--verbose]`；退出码 0 = 全 PASS |
| **`k155_selftest.py`** | 离线自检（不占端口、不起游戏）：reconnect=false/true 两组帧 + 「错序必须被检出」负对照 + 11055 体 + **`handler-send`（fake conn 直驱 `handle_tcp_data`，覆盖拼接/sendall/日志/checker，判例 `bytes-join-bytes-selftest-gap` 的离线复现面）** | `k155_selftest.py [gate_server\|gate_k155]`（默认主文件）；判据 = `ALL_PASS`（5 项） |
| **`k155_watch.py`** | 轮内盯盘：`REQ/ACK/WM/MODE/G9100` 五类事件逐条打印；见到 ACK+MODE 后等第二次 ACK（reconnect 观察） | `k155_watch.py <gate.jsonl> [超时=240] [sinceHH:MM:SS]` |
| **`k155_online.py`** | 读 `AzurWorld.get_Instance → get_OnlineMode / get_IsMulitPlayerOnlineMode / get_CurWorldId`（invoke 按 method 名配对轮询） | `k155_online.py`；判据 = boxed `+0x10` = `1` / `false` / `700` |
| **`k221_ping_read.py`** | 读客户端 `MainHeartPingCache`（`Azur.Gameplay.Core.Net`）：`GetLastPing` / `GetAveragePing` / `GetMinPing` / `GetMaxPing` / `get_Count`——判 UI「999 ms」是否已修 | `k221_ping_read.py [--tag X]` → `run/k221_<tag>.json`；判据 = 1–5 ms。⚠ 已知：本机两次 `invoke` 只回 `state=running`（15–20 s 未 settle），**未取得数值**（`F/2026-12-10_launch-clean-and-gate-fixes/` §一-9） |
| **`replies.py`** | **契约应答层**：按台账 `rsp` + proto 字段号给每个请求合法应答（真体 13 条 / null-rsp 空体 / 未登记 rsp 空体）；9105 世界点、9132 传送真体在此 | gate 内 `import replies as rp` → `rp.build(mid, req)`；写侧开关 `gate_server --contract-reply`（默认开）/ `--no-contract-reply`；自检 `k226_contract_reply_selftest.py` |
| **`k222_unwired_inventory.py`** | 「客户端发了什么 / 我们回了什么」三态对照（FULL / EMPTY / NONE），未接线清单来源 | `k222_unwired_inventory.py <gate_*.jsonl> [--json out]`；判据 = NONE/EMPTY 逐条可追到 id+name |
| **`k223_coverage_join.py`** | 未接线 id × 台账 × proto 字段 join（拼体前的依据） | `k223_coverage_join.py [--inv k222_union.json]` → `run/k223_plan.json` |
| **`k224_cov_search.py`** | 按关键词检索 1021 条协议台账（找某一动作面有哪些 msgId） | `k224_cov_search.py world unit npc --status registered-local` |
| **`k225_proto_peek.py`** | 按名字导出 proto message 定义（拼体前取字段号，不猜） | `k225_proto_peek.py SCDayWeatherSync WorldObj …` |
| **`k226_contract_reply_selftest.py`** | 契约层离线自检 14 例（9105 点数 / 10784 / 5900 / 18030 / 9134 / null 组 / 9132 传送 / skip 组） | `k226_contract_reply_selftest.py`；判据 = `ALL_PASS` |
| **`k227_worldobj_static.py`** | 世界物件放置面静态统计（`worldmap_<city>` 的 appearCond / interactOptions / spawner 分布 + 与 `world_spawner` 关联） | `k227_worldobj_static.py [cityId …]`（默认 701 700）；判据 = 条件行数 / spawner 分布可复跑 |
| **`k228_e8_callers.py`** | IDB 坏时的「谁调用某方法」：扫 `.text` 的 E8/E9 rel32 + `script.json` 方法表映射名字 | `k228_e8_callers.py <GameAssembly.dll> <target_rva_hex>`；判据 = `raw_hits` + 调用者列表（Lua / 指针调用扫不到，见 `F/2026-12-10_worldobj-static-original-data/`） |
| **`wm_hide_all.py`** | **水印全量隐藏**：场景内 `includeInactive` + `Resources` 资产面两路合并去重 → 逐个 `SetActive(false)`（prefab 的 SetActive 抛错被 pcall 兜住并计数）；`--list` 只读逐对象 `self/hier/scene` | `wm_hide_all.py [--list]`；判据 = `--list` 的 `hier=` 全 false / `hid=` 是本次真实改动数；🔴 两个假 0：`GameObject.Find` 只回**第一个激活**的同名对象（3 份 `[WaterMark]` 只隐一份）· `FindObjectsOfType(type)` **默认排除 inactive**（隐藏后枚举为 0）；60 s 刷新后自动补隐 = `k274_wm_guard.py` → `F/2026-12-11_watermark-mechanism/` |
| **`start_game.py`** | **起游戏的唯一入口**：前置四件（无残留 · vstring 容器独占 `FREE` · 32001/8443 在位 · agent 只告警）→ `Popen` 起 → 等「新游戏进程 + 新 MJLog + 窗口」（**盯新 pid，不盯启动器句柄**：`-start=azurpromilia_launcher` 会 fork 后自己退出）→ 置前（Alt trick）→ 回执 JSON | `start_game.py [--dry|--verify|--kill-residual|--no-focus|--wait N]`；判据 `criteria{new_mjlog,hwnd,focus_is_game}`，`VERDICT=START_OK/START_PARTIAL/BLOCK|…/DRY|…/VERIFY_OK` |
| **`k236_vstr_audit.py` / `k237_probe_snap.py` / `k238_vstr_bytes.py`** | vstring 容器取证三件：全量坏槽审计（可指定任意 `.r`）/ 指定 key 的 offset·len·字节（含快照对比）/ 字节搜索 + 快照结构带差异 | `k236 [<file.r>] [--json out]` · `k237 [file …]` · `k238` |
| **`k312`–`k326`（幻影/材质面 · 2026-12-11）** | 运行时只读渲染取证：`k312` 场景 SMR 全量 · `k313` 全 Renderer 的 shader/材质分布 · `k314` 按材质名筛（`--props`）· `k315` 材质色槽探针（`HasProperty` 逐项探，绕 `Shader.GetPropertyCount()` 恒 0）· `k316` bounds · `k317/k318` 网格资源名（走 `MeshFilter`）· `k319` 全场景颜色普查 · `k322` SMR 父链 · `k323` MPB 探针 · `k324` 角色子节点 · `k325` 组件+材质 · `k326` `EffectMaterialHelper.material` | 全部 `py-run workspace:azupro/raw/azupro/run/<件>.py [关键词]`；前置 `live_up.py --tick-only`（判据 `TICK\|ready=1`）；读数与判定 → `F/2026-12-11_ghostfade-material-truth/`；🔴 XLua 实例方法**必须冒号**（`c:GetChild(i)` / `c.gameObject:GetComponent(T)`，点号 → `exc` 且无日志） |
| **`k327`–`k342`（shader 面 · 2026-12-17 首轮 + 提取）** | 离线 shader 普查：`k327` bundle_names 统计（Shader 476 / 22 包 / SVC 330）· `k329` 22 包名册 → `shader_census.json`（388 名 · 属性/kw/sub）· `k330`/`k331` blob 格式（lz4 → DXBC + 反射区）· `k333` SVC → `svc_census.json`（1,114 行 / 335 shader）· `k334` 按名抽 DXBC → `CatTemp\azupro-shader\dxbc\` · `k335` DXBC chunk 解析 · `k336` blob 布局 · `k337` 主包 DXBC 计数 → `shader_stats.json`（63,364 / 1,133.3 MB）· `k338` 并集统计（属性 2,980 · kw 436） | `py-run workspace:azupro/raw/azupro/run/k3xx_*.py`；域 `ccbp:L3/azupro/S-shader面.md` · 判定 `2026-12-17_shader-surface-census/` · `k339` 体积（182 MB / 103.9 MB / 1,133.3 MB）· `k340` 全量提取 → `CatTemp/azupro-shader/shaders/`（476 / 63,544 DXBC）· `k342` 材质→shader 全量 → `materials.jsonl` / `shader_usage.json`（4,911 / 105 shader） |
| **`k239_disasm.py`** | 按 VA 或 RVA 反汇编任意方法（`pefile` + `capstone`）——IDB 坏（bad B-tree）时的读码面 | `k239_disasm.py 0x67E9D90 --n 400`（RVA 自动按 ImageBase 归一） |
| **`k240…k246`（`#167` 修复链）** | 读错取证→修复→复验：`k240` ReadString Error 统计（key/offset/mod4096/size）· `k241` 「len 跨 4 KB 块」枚举 · `k242` 单 key 搬非跨块位 · `k243` 校验 `_sym` 修复（差异必须全落 mod[0,23]）· `k244` bad_utf8 的 CUR vs BAK 分类 · `k245` 批量修复（pairs 重建 + 非跨块追加）· `k246` 被引用串跨块检出（修后必须 0） | 判据全文 → `F/2026-12-10_vstring-cross-block-selftest/` · `H-本地化面.md` §十七 |
| `gate_crypto.py` | 握手与帧库：X25519 / HKDF / GateGcmCipher / 5001·5014 编解码 | `selftest_gate_e2e.py` 自测 6/6 |
| `gate_server_x25519.json` | 服务端密钥对（**持久**：客户端重连不能换 pub） | 删掉 = 换钥，客户端会 `MatchesKey` 失败 |
| `gate_material.json` | 最近一次派生出的 40 B material | 双向加解密对账 |
| `gate_poke.json` | gate 的热触发口（改文件 → 同一 socket 发包） | 字段 `tag/host/port/hex/count/interval_ms` |
| `token_body.hex` | 5014 应答体（gate 每次热读，改体不必重启） | `gen_token_body_v2.py` 生成 |
| `obf_key.hex` | 体混淆 127 B keystream | 反解 5001 用 |
| `k65e_probe.py` | 最新探针（v7 口径：`rxPkts`/`rxBytes`/`rxFromNull` + 同轮 Kcp 双读） | 一轮一 jsonl；用 `round.py report` 收敛 |
| **`pd_fields.py`** | 读 **nested 类型**的字段（name / offset）：`Type 对象 → RuntimeType.GetFields(52) → FieldInfo+24 = Il2CppField*`；`fields` 命令对 nested 一律 `class_not_found` | `pd_fields.py 0x<TypeObjPtr>`（类型对象先用 `Assembly.GetType("Protocal.Cs.PlayerData")` 取）；🔴 读 protobuf 模型别用 `MetaType.GetFields()`（一调即崩，见 `G-观测面.md` §三） |
| **`mk_sc_enter_data_k161.py`** | 生成 `SCEnterGame` 的 `data`（PlayerData）体 → `sc_enter_data_k161.hex`；四变体 `v0`（空）/ `v1`（heros+group_mgrs）/ `v2`（+battle_infos）/ `v3`（+basic_info） | `--variant v2 --conf 101010 --gui 10001`；🔴 `conf_id` 必须是 `hero` 表内 id（否则编队仍空，`F/2026-12-05_formation-data/` §四） |
| **`k161c_check_data.py`** | 上机前校验 data 体字段树（字段号 / 线型 / 子消息长度），防 len off-by-one 把编码错误当实验失败 | `k161c_check_data.py [hexfile]`；判据 = 打印出的字段树与预期类型逐层对齐（v2 = 106 B） |
| **`k161_tables_probe.py`** | 离线读表：`hero` 表 id 列表 / 任意表前 N 行（MMap 解码后的 `content.bin` + `k158_index.json`） | `k161_tables_probe.py [表名] [行数]`；例 `hero 60` → 28 行真实 conf_id |
| `k161b_hexdump.py` | `content.bin` 偏移 hexdump + 邻近 u32 + 字符串搜索（查表内字符串池格式用） | `k161b_hexdump.py <offset> <len> [--find <utf8>]` |
| `gate_k161.py` | ⚠ **一次性副本**（2026-12-05 编队轮的 `gate_server.py` 快照，含 `--data-file`）：只作该轮复跑入口，实验轮一律用 `gate_server.py` | `--data-file sc_enter_data_k161.hex --wm-body-file worldmap_notify.k161.hex` 等 |
| **`ab_judge.py`** | A/B 对照判据：gate `ab_data` 时刻 × 客户端日志分窗，统计 NRE / DealGameEnter / InitGame / roleUid | `ab_judge.py <gate.jsonl> <MJLog.log>`；栈帧行（无时间戳）归上一条带时间戳的行 |
| **`wait_ab.py`** | 等 gate 日志出现 N 条 `ab_data` 或超时（起轮后阻塞等待用） | `wait_ab.py <gate.jsonl> [目标条数=4] [超时秒=110]` |
| **`k70_pdc.py`** | **无触发**等四帧（不 invoke / 不点击）：等 agent → 等最新 MJLog `pagePlatformLogin` → `scan SCEnterGame` → 等 gate `tcp_ack_sent` → `scanmem` ×4 → 读 `+0x29/+0x2C/+0x34/+0x3C` | `k70_pdc.py --gate-log <绝对路径>`；输出 `k73_<HHMMSS>.jsonl`；现状：四帧必到、字段扫不到（`F-推理现场/2026-12-04_gate-fields-and-rva-lookup/`） |
| **`k73_scan2.py`** | 交叉引用扫：先取 `PlayerData` 实例集合，再要求 `SCEnterGame` 候选某 qword 恰等于其中一员（绕开「首 8=klass」同义反复） | `k73_scan2.py [--wait-ack 秒] [--gate-log <绝对路径>]`；现状 161 候选 0 命中（对象生命周期太短） |
| **`newest_files.py`** | 列最近 N 分钟被改过的文件——判「另一会话是否还在干活」/ 找本轮产物 | `newest_files.py <dir> [分钟=5] [条数=40]` |
| **`k77_s3_round.py`** | 候选版本真机 A/B 四判据（`rva` 可用 / 四帧 `frames=4` / settle 内 `ping` 全成功且进程活）：一个时间窗内出 `PASS/FAIL/BLOCK` | `k77_s3_round.py --gate-log <绝对路径> --settle 40 --wait-round 300`；输出 `k77_s3_round.jsonl`；⚠ 长跑（>120 s）→ 用 `proc-start` 起，别用 `py-run` |
| **`k78_wait.py`** | 等 gate 日志出现 `tcp_ack_sent frames=4`（可指定 `since` 时刻，避免匹配旧轮） | `k78_wait.py <gate.jsonl> [超时=100] [sinceHH:MM:SS]`；判据 = 输出 `FRAMES4\|peer=…\|t=…` |
| **`k78_click.py`** | 延迟后点击游戏客户区 (100,100) 并置前——**Unity 后台不推进登录链**，这是「到 `pagePlatformLogin` 后零 gate 连接」的处置 | `k78_click.py [延迟=25] [x=100] [y=100]`；判据 = `activate` 回 `foreground:true`（⚠ 回 `false` 时点击会送给前台别的窗口，改 `bring_game.py`） |
| **`bring_game.py`** | 前台锁绕行：`ShowWindow` → `SetWindowPos TOPMOST`（读回判据）→ 模拟 ALT 按下 → `AttachThreadInput` + `SetForegroundWindow`+`BringWindowToTop`+`SetFocus` → detach → ALT 抬起 → `ClientToScreen`+`mouse_event` 点击 → `hold` 后撤 TOPMOST | `bring_game.py [x=960] [y=540] [holdSec=3] [topmostOnly=0]`；判据 = 回执 `foreground=True` **且**客户端出现 `LButton:OnClick`（或 `hookstate.hits` 增量）→ `F-推理现场/2026-12-04_foreground-lock-and-bring-tool/` |
| **`k78_dllstr.py`** | 按字节特征判别 agent 的 `pbmeta` 实现：`first_miss_at=` + ` tag=` + ` req=` = `pbmeta3_text`（indexer）；无 ` tag=` = `pbmeta_text`（GetFields） | `k78_dllstr.py <dll> [dll2 …]`；结论表 → `F-推理现场/2026-12-04_pbmeta3-unwarmed-crash/` |
| **`k77_pbout.py`** | 轮询 `18781` 的 `pbout` 直到非 `running`（pbmeta 异步结果取回） | `k77_pbout.py [超时=60]`；判据 = `DONE\|polls=…` + 结果文本 |
| `probe_server.py` | 本地探针（8443）：`resources.assets` 29 处 URL 指向它 | `probe_requests.jsonl` 记全部请求 |
| `hosts_block.py` | ACE/遥测域名屏蔽（6 域名，幂等 + revert + 备份） | `apply` / `revert` / `add` |
| `close_msgbox.py` | 关 ACE 弹窗（宿主是 csrss，进程杀不掉） | `PostMessage` 枚举 `#32770` |
| `elevate_run.py` + `elevated_helper.py` | 一次 UAC 常驻提权 helper（18780） | 收尾用 `closer.py` |

---

## 二、前缀 → 线（找东西第一跳）

| 前缀 / 形态 | 属于哪条线 | 状态 |
|:--|:--|:--|
| `k63_*` `k64*` `k65*` `kcp_*` | 探针族（每轮一版，硬编码路径逐步收敛） | 历史；现役 = `k65e_probe.py` |
| `gate_*` | 闸族（`gate_probe.py` → `gate_kcp_probe.py` → `gate_server.py`） | 现役 = `gate_server.py` |
| `gate_k*.jsonl` `k65e_probe.jsonl` `kcp_watch.jsonl` | 一轮一文件的事件日志 | 判定记录的原始证据 |
| `kcp_netstat_*.txt` | 每轮 UDP 表快照（含 peer pid） | 到达性判据的旁证 |
| `meta_*` | `global-metadata.dat` 结构探索 | 历史（metadata 加密，转运行时） |
| `pe_*` `disasm_at` `find_*` `hex_*` `bin_header` | PE / 字节级静态分析 | 通用小工具，可复用 |
| `analyze_5001_fields` `body_analyze` `deobf*` `parse_real_5001` | 帧体反混淆与字段分析 | 可复用 |
| `prefs_*` `quickstart*` `set_launch_options` `unity_prefs_hash` | Unity PlayerPrefs / QuickStart 调试开关 | 已判 `empty`（release 不生效） |
| `early_patch*` `install_appinit` `install_devoverride` `appinit_state` `devoverride_state` `ifeo_state` `uninstall_*` `cleanup_*` `verify_b` | 早期注入通道（AppInit / IFEO / DevOverride） | **已废**（`windows-injection-channels-fail` 判例） |
| `d3d9_proxy*` `d3d9_result.json` `watcher_d3d9` | d3d9 代理 + PEB 伪装 | **线关闭**（壳 `+0x22d5499` 栈溢出崩） |
| `dwmapi*.dll` `swap_mods.py` `wait_mods.py` `watcher_mods.py` | 注入 agent 部署/替换/等就绪 | 现役路线（部署件在 `agent/`，本目录的是历史副本）；**权威版本 = `run/known_good.json`，产物名带会话后缀 `dwmapi_mods_v<N>_<suffix>.dll`** |
| `read_*` `tail_*` `grep_*` `log_*` `print_player_log_range` `jsonl_last` `range.py` `wait_log.py` `timeline.py` `ticks_to_time` | 日志取证小件 | **高频**，缺了就手写 grep |
| `scan_*` `find_obj` `find_instance` `mem_scan` `update*` | 内存扫描与符号定位 | 部分被 agent `scan`/`scanmem` 取代 |
| `sdk_*` `sign_*` `crack_client_sign` `extract_sign_pairs` | SDK / 签名面 | 已闭环（`client_sign` 复现） |
| `ace_scan` `ace_survey` `integrity_probe` `proc_integrity` | ACE 分型与完整性 | ACE 线已收口（改字节 route rejected） |
| `screen_grab_test` `pil-grab.png` `shot-*.png` | 屏幕取证 | 一次性 |
| `send_udp` `udp_send*` `net_sample` | UDP 手工发包 | 被 `gate_poke.json` 取代 |
| `frida_check` `frida_recon` | Frida 探测 | 未采用 |
| `*.dll/.pdb/.lib/.exp` | 本地编译产物副本 | 权威在 `agent/` |

---

## 三、新探针怎么写（从现役件抄，不复制整份）

1. 文件头先写**三态判据**（`arrived` / `read_then_dropped` / `inconclusive`）——不允许跑完再解释数据。
2. 复用 `round.py` 的现场检查，不重复探测端口/进程。
3. 计数器只取 `G-观测面.md §二` 表里 ✅ 的字段；用 ❌ 的字段等于自带假 0。
4. 窗口内多假设写成时间片（范式：`k63_multi.py` 依次喂 plain / sign / self），不要一次游戏只验一个。
5. 输出统一 `run/<tag>_probe.jsonl`，事件名沿用 `start/s/agent_up/platform_login/klass/udp_first/latch/sample/stats_final/gate_side/verdict/done/fail`——这样 `round.py report` 直接能收敛。

---

## 四、清理判据（什么时候可以删）

- 判例 / 推理现场「复跑」段引用了 → **不删**。
- 已被现役件完全取代且无判定记录引用 → 可移入 `run/_archive/`（同轮在 `F-推理现场/_index.md` 对应行加注）。
- 一次性的日志 / 截图 / 编译中间件（`*.pdb`/`*.lib`/`*.exp`/`mods_out.txt`）→ 可清，产物权威在 `agent/`。

**当前不清理**：279 项里绝大多数被判定记录引用，清理成本高于收益；先用本页做索引。

---

## 五、2026-12-14 补登记（现役但一直没进表）+ bench 件处置

> 起因：`todo K/R4-4`（`#192`）与 `K/R4-20`（`#149b`）——「每个现役件都能从 README 查到入口，不靠记忆」。
> 实读：`run/*.py` 共 **552** 个，本页提到 **65** 个。缺的 487 个里绝大多数是 12-02～12-09 的一次性探针
> （`k63_*`～`k200_*`、`scan_*`、`meta_*`、`prefs_*`、`bundle_*` …），按 §二 前缀族归线、按 F 记录反查即可；
> **下面这批是现在还在用的**，逐一给「怎么调 + 判据」。

| 件 | 作用 | 怎么调 / 判据 |
|:--|:--|:--|
| **`watch_mjlog.py`** | **常驻只读采集器**：增量跟最新 3 份 MJLog，抓 `Error` 行 + 前 4 行 + 整段栈 → `run/logprobe/mjlog_err.jsonl`；异常不退出 | `py-run run/watch_mjlog.py [--interval 3] [--context 4]`；判据 = `logprobe/mjlog_err.jsonl` 的 mtime 在 10 min 内（`round.py status` 的「辅助 :」行会直报，2026-12-14 加） |
| **`align_err_requests.py`** | 采集到的错误 × `request_log` ±30 s 对齐（判「这个错误是不是服务端往返引起」） | `py-run run/align_err_requests.py [--out x.txt]`；判据 = 抽样 `zero_window` 比例（窗口 0 请求 ⇒ 不来自服务端） |
| **`accounts.py`** | 账号层：`list` / `create` / `use` / `show` / `set` / `export-data`；存档在 `run/accounts/<id>.json` | `py-run run/accounts.py list`；gate 默认读 active 账号（`--no-account` 回退） |
| **`i18n_live.py`** | 热层文本翻译：`--scan` 扫屏 / `--apply --json` 应用热表 / `--watch --period N` 常驻 | `py-run run/i18n_live.py --scan`；🔴 必须先 `live_up.py --tick-only`（`TICK\|ready=1`） |
| **`i18n_hotkey.py`** | 常驻热层：15 s 抓「含假名未翻」进 `run/i18n_seen.jsonl` + 2.5 s 应用热表 + 反引号手动应用 | `py-run run/i18n_hotkey.py [--once\|--probe\|--report]`；判据 = `WATCH\|…\|miss=N` / `GRAB\|untranslated=N` |
| **`ui_hide.py`** | 按对象名隐藏 UI（水印等）：`--list` / `--hide` / `--show` | `py-run run/ui_hide.py --list`；单点只隐第一个激活同名对象 ⇒ 全量用 `wm_hide_all.py` |
| **`udp_sink.py`** | **32001 UDP 哑监听（必常驻）**：LurukaPS 只占 TCP，UDP 无人听会 ICMP → 客户端弹「网络异常」 | `py-run run/udp_sink.py [--probe]`；判据 = `--probe` 回 `listening=1` |
| **`k232_luru_start.py`** | 起 LurukaPS（Node，detach）+ 就绪判据；**`--luru` 缺省 = 旧 LurukaPS-main，传 `D:\Mau\WorkSpace\azupro` 起新主仓**（新主仓要 `--tables …\azupro\Tables\Tables`，2026-12-16 加） | `py-run run/k232_luru_start.py --http-port 20001 [--game-port 32001] [--luru <工程根>] [--tables <Tables内层>]`；判据 = 32001 `ESTABLISHED` + `data/luru-start.log` READY |
| **`k233_luru_gap.py`** | 协议覆盖矩阵（protocol 1021 / registered-local 460 / 客户端实发过的 id） | `py-run run/k233_luru_gap.py`；判据 = 三数 + 未实现清单 |
| **`k234_luru_db.py`** | 只读 `azur.sqlite`（账号 / 角色 / `request_log` 计数） | `py-run run/k234_luru_db.py [--table t]` |
| **`k289_reqlog_tail.py`** | `request_log` 尾窗（她刚做了什么请求） | `py-run run/k289_reqlog_tail.py --tail 40` |
| **`luru_req_tail.py` / `luru_req_msg.py`** | 请求流尾部 / 单条明细（带 body） | `py-run run/luru_req_tail.py [N]` · `py-run run/luru_req_msg.py <id>` |
| **`k229_log_errors.py`** | 日志错误聚类（模块 × 异常 × 抛点 + 小时表） | `py-run run/k229_log_errors.py <MJLog> [--json out]` |
| **`k235_log_modules.py`** | 模块行数矩阵（含「去重模式 / 最大单模式」——判 tick 刷屏） | `py-run run/k235_log_modules.py <MJLog>` |
| **`k187_fg.py`** | 前台 / 焦点判定（`is_game_foreground` + `foreground.text`） | `py-run run/k187_fg.py`；判据 = 她不在用才允许上机 |
| **`k190_forbid_read.py`** | 输入禁用读数（`GetForbidInput(0..30)` 双轮 + map 三口径 + 任务面） | `py-run run/k190_forbid_read.py --tag <t> [--wait 120] [--clean 7,27]` |
| **`k209_taskrecovery.py`** | `TaskRecoveryHandler` 状态（`0x54/0x58`） | `py-run run/k209_taskrecovery.py --tag <t>` |
| **`k219_mask_state.py` / `k220_mask_join.py`** | 遮罩面客户端采样 / 与 gate 台账联合判据（六种 VERDICT） | `k219 --probe` · `k219 --for 120` · `k220 <gate.jsonl> <k219.jsonl>` |
| **`k256_text_surface.py`** | 屏上 TMP 文本面全量（含非激活对象 / 子类扫描） | `py-run run/k256_text_surface.py` |
| **`k283`–`k288`（2026-12-12 六件）** | `k283` 副本怪组静态探针 · `k284` 只读玩家档 · `k285` 运行时上下文 · `k286` 方法调用点反汇编 · `k287` 方法名反查 · `k288` 生成启动 bat（`azurpro-start.bat` / `azurpro-hotlayer.bat`）+ `inject_game.ps1`（2026-12-15：第 8 步参数引号 + 读 `injector/last_inject.txt`） | 全部 `py-run run/<件>.py [参数]`；`k288_write_bat.py` 改 bat 只能改它再跑（bat 是产物） |
| **`k290`–`k293`（改库三件 + 经验）** | `k290_rewind_task.py` 回滚任务节点 · `k291_rollback_tower.py` 回滚塔副本 · `k293_set_player_exp.py` 改经验（均须先停 node） | `py-run run/<件>.py <参数> [--apply]`；判据 = 自带备份 + 打印 BEFORE/AFTER |
| **`pe_exports.py` / `pe_ordinal.py`** | PE 导出表逐序号对照（判 def 与系统 dwmapi 是否同序）/ 按序号导入审计 | `py-run run/pe_exports.py <dll> --ref C:/Windows/System32/dwmapi.dll`；判据 = `base=100 / named=44 / 100..202` 全对齐 |
| **`gen_dwmapi_def.py`** | 生成 `agent/dwmapi.def`（**只列 44 具名**；`NONAME` 占位实测卡启动） | `py-run run/gen_dwmapi_def.py` → 改 def 后必须重跑 `pe_exports --ref` |
| **`probe_dialog.py`** | 枚举 `#32770` 弹窗全文（含 ACE / SDK 错误框；csrss 桌面的框抓不到） | `py-run run/probe_dialog.py` |
| **`post_hold.py` / `hold_key.py` / `elevate_run.py`** | 输入注入三件：`PostMessage`（不抢前台）/ 提权 `SendInput` / 一次性 UAC 提权 helper（18780） | `py-run run/elevate_run.py <python> run/post_hold.py --vk 87 --ms 3000`；🔴 对 high 完整性游戏 `PostMessage` 被 UIPI 丢；判据 = `GetIsIdle()` 变 0 或位置变化，不认 `SendInput` 返回值 |
| **`shot_game.py` / `shot_win.py` / `shot.py`** | 截图（游戏窗口 / 指定窗口 / 屏） | `py-run run/shot_game.py [--out x.png]` |
| **`tail_file.py` / `tail_lines.py` / `tail_scan.py` / `tail_slice.py`** | 大日志尾窗四件（末 N 行 / 相对窗口含栈 / 关键词尾窗 / 时段切片） | `py-run run/tail_file.py <log> 6`；判据 = 行数 + 窗口边界自证 |
| **`hold_key.py`**（同上） | 提权 `SendInput` 长按 | 回执必带 `sizeof(INPUT)` / `down` / `up` / `GetLastError` |

**bench 件处置（487 − 上表 ≈ 455 个）**：一次性探针，**不逐一登记、不移动、不删**（F 记录按路径引用）。
判据：① 需要复跑某条判定时，从 `F-推理现场/<日期>_<候选>/record.md` 的「复跑」段拿路径；
② 某件被第二条判定记录用到，就补进上表（一次一条，按消费频率长）；
③ 前缀族见 §二——`k6x/k7x` 探针族、`meta_*`、`scan_*`、`prefs_*`、`bundle_*`、`find_*` 都在其中。

