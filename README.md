# CCTV 直播 / 点播 / iOS 媒体保护机制逆向与全模式还原技术手册

> 本手册基于  混淆程序（`live.worker.js` + `wasm_in_live.worker.js.wasm` + `liveplayer_controls.js`）以及实测样本完整逆向成果整理重构，覆盖 **WebAssembly 虚拟化引擎**、**直播（Live）SPS 全模式（Mode 0 / 1 / 2 / 3）**、**点播（VOD）私有 NAL 全分支（Mode 6 / 9 / 10 / 历史兼容）** 与 **iOS 原生 HLS / Service Worker 链路**。  
> 仓库交付的两套离线还原工具（[`tool.py`](tool.py) 与 [`decrypt_cctv_vod.py`](decrypt_cctv_vod.py)）均仅依赖 Python 3 标准库，无需运行浏览器或 WASM 虚拟机即可完成全片逐字节还原。
> 
> ### 感谢Antigravity、 Chatgpt 进行分析 解混淆  
> #### 26.12更新：混淆程序不变 本工具补全了全部分支 修复live模式（tool.py）添加sps mode 2 3 支持
>  # ***此仓库 文章为自己学习研究媒体编码而设，非破解用途，欢迎探讨问题，严禁滥用, 对因擅自使用本项目进行盗版 传播 受版权保护的作品 所造成的侵权行为 法律纠纷 与本项目无关***


---
#### [v26.10 旧版说明](/README_v1.0.md)
## 目录导航

- [1. 全景总览与模式矩阵](#1-全景总览与模式矩阵)
  - [1.1 仓库文件索引与运行环境](#11-仓库文件索引与运行环境)
  - [1.2 端到端保护分层模型](#12-端到端保护分层模型)
  - [1.3 Live 与 VOD 全模式对照总表](#13-live-与-vod-全模式对照总表)
- [2. 快速开始与常用命令](#2-快速开始与常用命令)
  - [2.1 直播流解密与 FFmpeg 严格校验（`tool.py`）](#21-直播流解密与-ffmpeg-严格校验toolpy)
  - [2.2 点播流解密（`decrypt_cctv_vod.py`）](#22-点播流解密decrypt_cctv_vodpy)
- [3. JS / WASM 虚拟机与保护外壳逆向](#3-js--wasm-虚拟机与保护外壳逆向)
  - [3.1 组件指纹与 39 个 WASM 导出表](#31-组件指纹与-39-个-wasm-导出表)
  - [3.2 1.55 MB 虚拟机字节码装载机制（153 个数据段）](#32-155-mb-虚拟机字节码装载机制153-个数据段)
  - [3.3 VM 寄存器架构、控制流平坦化（CFF）与 MBA 混淆](#33-vm-寄存器架构控制流平坦化cff与-mba-混淆)
  - [3.4 `CALL_NATIVE` 与间接函数表 `table[448 + slot]`](#34-call_native-与间接函数表-table448--slot)
  - [3.5 跨层保护、环境检查与反调试陷阱](#35-跨层保护环境检查与反调试陷阱)
- [4. 直播分支（`_CNTV_jsdecLive8`）全模式深度解析](#4-直播分支_cntv_jsdeclive8全模式深度解析)
  - [4.1 TS / PES / NAL 封装边界与防竞争字节剥离](#41-ts--pes--nal-封装边界与防竞争字节剥离)
  - [4.2 SPS 模式识别与分派流程](#42-sps-模式识别与分派流程)
  - [4.3 Mode 0：明文透传](#43-mode-0明文透传)
  - [4.4 Mode 1：固定偏移与 16 轮 TEA](#44-mode-1固定偏移与-16-轮-tea)
  - [4.5 Mode 2：动态步长与 64-bit KeeLoq-16 / TEA-16](#45-mode-2动态步长与-64-bit-keeloq-16--tea-16)
  - [4.6 Mode 3：Speck-32 + 逆 S 盒预解密 + 5 元步长 + KeeLoq / TEA](#46-mode-3speck-32--逆-s-盒预解密--5-元步长--keeloq--tea)
  - [4.7 跨层中间态 XOR 抵消原理（`InitPlayer` 与 `Qu`）](#47-跨层中间态-xor-抵消原理initplayer-与-qu)
- [5. 点播分支（`_CNTV_jsdecVOD8`）全路径审计与解析](#5-点播分支_cntv_jsdecvod8全路径审计与解析)
  - [5.1 状态机结构与私有 NAL (`typ == 25`) 机制](#51-状态机结构与私有-nal-typ--25-机制)
  - [5.2 VOD8 全路径分派树与 Slot 映射](#52-vod8-全路径分派树与-slot-映射)
  - [5.3 `mode == 9` (`0x79 ?? 01 09`) 算法与边界修正](#53-mode--9-0x79--01-09-算法与边界修正)
  - [5.4 `mode == 10` (`0x79 ?? 01 0a`) 自适应模式（528 轮 KeeLoq & 28 轮变体 TEA）](#54-mode--10-0x79--01-0a-自适应模式528-轮-keeloq--28-轮变体-tea)
  - [5.5 `mode == 6`、其他兼容分支与反调试陷阱](#55-mode--6其他兼容分支与反调试陷阱)
- [6. iOS 原生 HLS / Service Worker 链路对照](#6-ios-原生-hls--service-worker-链路对照)
  - [6.1 为什么原生 `<video src="*.m3u8">` 能播放加密 TS](#61-为什么原生-video-srcm3u8-能播放加密-ts)
  - [6.2 Service Worker 拦截与 `_ts_cover` 调用链路](#62-service-worker-拦截与-_ts_cover-调用链路)
  - [6.3 iOS 与桌面端 WASM 二进制指纹对比](#63-ios-与桌面端-wasm-二进制指纹对比)
- [7. MPEG-TS 容器原位写回与校验体系](#7-mpeg-ts-容器原位写回与校验体系)
  - [7.1 为什么保留 TS 封装而非输出裸 H.264](#71-为什么保留-ts-封装而非输出裸-h264)
  - [7.2 原位 PES 写回与 CC 连续性修复](#72-原位-pes-写回与-cc-连续性修复)
  - [7.3 验证层次与核心偏移速查表](#73-验证层次与核心偏移速查表)

---

## 1. 全景总览与模式矩阵

### 1.1 仓库文件索引与运行环境

| 文件 / 目录 | 大小 | 角色说明 |
| :--- | ---: | :--- |
| [`tool.py`](tool.py) | 21,992 B | 直播（Live）全模式独立解密器（支持 SPS Mode 0 / 1 / 2 / 3，含 TS 解析、PAT/PMT 检测、原位写回、CC 修复与 FFmpeg 校验/转 MP4） |
| [`decrypt_cctv_vod.py`](decrypt_cctv_vod.py) | 6,052 B | 点播（VOD）全分支独立解密器（对齐 `_CNTV_jsdecVOD8`，支持 `mode == 9`、`mode == 10`、`mode == 6` 及兼容透传，自动复用 `tool.py` 的 TS 底层） |
| [`version1.0.1/wasm_in_live.worker.js.wasm`](version1.0.1/wasm_in_live.worker.js.wasm) | 92,626 B | 剥离业务逻辑后的 WASM 虚拟机宿主外壳（39 个导出、59 个导入，真正解密算法位于外部装载的字节码中） |
| [`version1.0.1/live.worker.js`](version1.0.1/live.worker.js) | 4,871,689 B | Worker 胶水脚本，内含 153 个数据段组成的 1,558,792 字节 VM 字节码与环境采集逻辑 |
| [`version1.0.1/liveplayer_controls.js`](version1.0.1/liveplayer_controls.js) | 1,995,762 B | 上层播放器控制脚本，包含接收 WASM 输出后的后处理函数 `Qu` 及自定义字符串混淆解码器 |

- **运行依赖**：Python 3.9+（纯标准库，无任何第三方包）；可选 `ffmpeg`（用于 `--verify` 全片无错解码校验与 `--mp4` 无损转封装）。

### 1.2 端到端保护分层模型

播放器对视频的保护并非单一算法，而是由**三层正交机制**叠加构成：

| 保护层次 | 作用对象 | 核心技术手段 | 还原 / 抵消方式 |
| :--- | :--- | :--- | :--- |
| **第一层：载荷稀疏加密** | H.264 Slice（`nal_type` 为 1 或 5 且长度 > 128 字节） | 从 NAL 内保留字节提取密钥，按固定或动态步长稀疏加密 4 字节（KeeLoq）或 8 字节（TEA / 变体 TEA）块，并在外层插入 `0x00 0x00 0x03` 防起始码竞争字节 | 剥离外层防竞争字节后，按对应模式执行逆向块解密 |
| **第二层：跨层中间态扰动** | WASM 解密输出与上层 JS 之间传递的 NAL | WASM 在 NAL 中部连续 XOR 16 字节（掩码由 `_CNTV_InitPlayer` 传入的播放器名称派生）；上层 JS `Qu()` 在送入 MSE 前对同位置再 XOR 相同掩码 | 两者在同一客户端管线内**自动抵消**，离线直接还原最终明文无需该名称 |
| **第三层：程序分析防护** | WASM 与 JS 代码本身 | 自定义字节码虚拟机（1.55 MB）、控制流平坦化（CFF）、混合布尔算术（MBA）、自定义 Base64 + RC4 字符串加密、计时与长度模值反调试 | 通过静态反编译 VM、去平坦化 CFG 与状态机追踪彻底还原底层逻辑 |

```mermaid
flowchart LR
    CDN["加密 MPEG-TS 分片"] --> TS["PAT/PMT/PES 解复用"]
    TS --> EPB["剥离外层 00 00 03 防竞争字节"]
    EPB --> Branch{"流类型分派"}
    Branch -- "Live: SPS nal[2]&3" --> Live["Mode 0 / 1 / 2 / 3 解密"]
    Branch -- "VOD: NAL typ=25 (79 ..)" --> VOD["mode 9 / 10 / 6 / 历史兼容"]
    Live --> Mid["WASM 内部名称掩码 XOR"]
    VOD --> Mid
    Mid --> JS["上层 JS Qu() 再次 XOR 抵消"]
    JS --> Plain["明文 H.264 Slice -> 原位写回 TS / MSE"]
```

### 1.3 Live 与 VOD 全模式对照总表

| 体系 | 模式标识 | 关键入口 / 状态 | 密钥来源与预处理 | 步长策略 | 核心块加密算法 | Python 支持 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Live** | `Mode 0` (`sps[2]&3 == 0`) | `_CNTV_jsdecLive8` (`0x063a68`) | 无 | 无 | 明文透传 | `tool.py` |
| **Live** | `Mode 1` (`sps[2]&3 == 1`) | `_CNTV_jsdecLive8` | 固定 `data[16:32]` | 固定 `80` 字节 | 全 Slice 走 16 轮 TEA（`offset = 32 .. len-7`） | `tool.py` |
| **Live** | `Mode 2` (`sps[2]&3 == 2`) | `_CNTV_jsdecLive8` | `base = data[0] & 7` | 4 元动态表 `[160, 192, 224, 256]`（`v0 & 3`） | `typ==1` 走 64-bit KeeLoq-16；其余走 TEA-16（`offset = 32 .. len-16`） | `tool.py` |
| **Live** | `Mode 3` (`sps[2]&3 == 3`) | `_CNTV_jsdecLive8` | `key_off = (data[0]&7)+8`，先经 19 轮 Speck-32 + 逆 S 盒解开 4B 密钥词 | 5 元动态表 `[160, 192, 224, 256, 288]`（`v0 % 5`） | `typ==5` 走 32-bit KeeLoq-16；其余走 TEA-16（`offset = 32 .. len-16`） | `tool.py` |
| **VOD** | `mode == 9` (`79 ?? 01 09`) | `_CNTV_jsdecVOD8` (`0x1bd8c4e3`) | `start = 5 if typ==5 else 1` | 6 元表 `k[j]\|(160+32*j)`（`k0 % 6`） | `typ==1` 走 Slot 20（KeeLoq-16）；`typ!=1` 走 Slot 21（TEA-16），`offset = 64 .. len-16` | `decrypt_cctv_vod.py` |
| **VOD** | `mode == 10` (`79 ?? 01 0a`) | `_CNTV_jsdecVOD8` (`0x67c904b4`) | `pkt_idx <= 10`: `start`；`> 10`: `len//10` 且 `k[0]^=0x10` | 9 元表（`k0 % 9`） | `typ==1` 走 Slot 18（KeeLoq 16 或 528 轮）；`typ!=1` 走 Slot 21（TEA-16）或 Slot 22（28 轮 `<<3/>>6` 变体 TEA） | `decrypt_cctv_vod.py` |
| **VOD** | `mode == 6` (`79 ?? 01 06`) | `_CNTV_jsdecVOD8` (`0xbaf010e7`) | 头部 16B | 无载荷循环 | 仅做 `0x0f3ea0` 头部 TEA + 16B Caesar 校验，Slice 载荷透传 | `decrypt_cctv_vod.py` |
| **VOD** | 其他 (`mode<9, >10`, `b2!=1`) | `_CNTV_jsdecVOD8` (`0x82e887fe`) | 头部 16B | 无载荷循环 | 仅做 `0x0dbd9c` 头部校验，Slice 载荷透传 | `decrypt_cctv_vod.py` |

---

## 2. 快速开始与常用命令

### 2.1 直播流解密与 FFmpeg 严格校验（`tool.py`）

```bash
# 1. 自动识别 PAT/PMT 中的 H.264 PID 与 SPS Mode 0/1/2/3 并输出还原后的 MPEG-TS
python3 tool.py input_live.bin decrypted_live.ts

# 2. 解密后调用 FFmpeg 执行全片严格错误校验，并无损转封装为 faststart MP4
python3 tool.py input_live.bin decrypted_live.ts \
  --verify \
  --mp4 decrypted_live.mp4 \
  --report live_report.json

# 3. 手动指定视频 PID（支持十进制或 0x 十六进制），或为缺失前置 SPS 的 Mode 1 片段强行指定模式
python3 tool.py input_live.bin decrypted_live.ts --video-pid 0x100 --assume-mode1 --verify
```

| 参数 | 说明 |
| :--- | :--- |
| `input` | 输入原始加密 `.ts` 或 `.bin`（严格要求 188 字节 MPEG-TS 包对齐） |
| `output` | 输出还原后的 `.ts` 文件路径（必须与输入路径不同） |
| `--video-pid` | 手动覆盖 PAT/PMT 自动检测的 H.264 视频 PID |
| `--assume-mode1` | 仅在确认流为 Mode 1 且首帧前缺失 SPS 时使用 |
| `--verify` | 调用 `ffmpeg -v error -xerror -err_detect explode -f mpegts -i <output> -f null -` 进行严格解码检查 |
| `--mp4 PATH` | 校验通过后执行 `-c copy -movflags +faststart` 无损转封装 |
| `--report PATH` | 输出包含输入/输出 SHA-256、`mode`、`nal_counts`、`tea_blocks`、`keeloq_blocks`、`outer_escape_bytes_removed` 的 JSON 报告 |

### 2.2 点播流解密（`decrypt_cctv_vod.py`）

```bash
# 自动识别 79 ?? 01 09 / 79 ?? 01 0a / 79 ?? 01 06 等私有 NAL 标记并还原 MPEG-TS
python3 decrypt_cctv_vod.py sample_3.bin decrypted_vod.ts
```

脚本执行完毕后会在标准输出打印 JSON 统计信息，包含 `video_pid`、`video_pes`、`nal_counts`、`private_nal_modes`（如 `["79010109"]`）、`decrypted_slices` 以及输入/输出文件的 SHA-256 哈希。

---

## 3. JS / WASM 虚拟机与保护外壳逆向

### 3.1 组件指纹与 39 个 WASM 导出表

核心文件指纹（`version1.0.1`）：
- `wasm_in_live.worker.js.wasm`：92,626 字节，SHA-256 `f94a1562f39764f8c538ec26e1259579f179d77dfc027010b64526a7a2157a69`，包含 39 个导出函数与 59 个导入项。
- `live.worker.js`：4,871,689 字节，SHA-256 `6dd48cc73249fe32cbc588d45e172e167d1310965592952b1f4970bd23712738`。
- `liveplayer_controls.js`：1,995,762 字节，SHA-256 `5d2194022dc6b59da24cdae1b95af30df436a64a10e157ee6e19137ac90fe94b`。

WASM 导出符号与 Emscripten JS 绑定对照（节选核心业务接口）：

| WASM 导出 | JS 绑定名 | 职责说明 |
| :--- | :--- | :--- |
| `ca` / `da` / `ea` | `_CNTV_InitPlayer` / `_CNTV_UnInitPlayer` / `_CNTV_UpdatePlayer` | 播放器上下文生命周期管理与初始名称写入 |
| `fa` .. `na` | `_CNTV_jsdecLive0` .. `_CNTV_jsdecLive8` | 直播解密入口（其中 **`na` / `_CNTV_jsdecLive8`** 对应 VM 字节码 `0x063a68`，实现完整 SPS Mode 0–3 分派） |
| `oa` .. `wa` | `_CNTV_jsdecVOD0` .. `_CNTV_jsdecVOD8` | 点播解密入口（其中 **`wa` / `_CNTV_jsdecVOD8`** 对应 VM 字节码 `0x0466d8`，实现私有 NAL `typ == 25` 状态机） |
| `xa` / `ya` | `_GetAudioARG` / `_GetDecryptAudio` | 音频参数与音频解密接口 |
| `Da` / `Ea` / `Fa` / `Ha` | `_free` / `_jsfree` / `_jsmalloc` / `_malloc` | 线性内存分配与跨界释放 |

### 3.2 1.55 MB 虚拟机字节码装载机制（153 个数据段）

WASM 二进制本身只有 92 KB，内部并不直接包含 TEA、KeeLoq 或 H.264 解析代码。核心业务逻辑被编译为自定义虚拟指令集，拆分成 **153 个硬编码字节数组切片**，藏在 `live.worker.js` 中，在 WASM 初始化阶段逐段写入线性内存，最终拼接成 **1,558,792 字节** 的连续字节码镜像：

- **科学计数法偏移陷阱**：提取脚本必须同时识别常规十进制偏移与 JS 科学计数法偏移（如 `256e3`、`512e3`、`768e3`、`1024e3`、`128e4`、`1536e3`），否则字节码会在 256 KB 边界处出现空洞。
- **入口跳板**：WASM 导出函数（如 `na` / `wa`）内部几乎只有十几条指令，其唯一工作是把入口字节码地址（如 `0x063a68` 或 `0x0466d8`）压入栈，并调用 VM 解释器主循环（`func 52`）。

### 3.3 VM 寄存器架构、控制流平坦化（CFF）与 MBA 混淆

对 `func 52` 与字节码的反编译表明，该 VM 采用定长 32 位（部分带 32 位扩展立即数的 64 位）RISC 风格指令集：
- **寄存器与栈帧**：基于 `global7` 维护虚拟栈帧基址（如 `r7`、`r61`），大量使用多达上百个虚拟寄存器。
- **控制流平坦化（CFF）**：大型函数（如 `_CNTV_jsdecLive8`、`0x0466d8` 的 `_CNTV_jsdecVOD8`、以及 `0x0f3ea0`、`0x0dbd9c`）被拆分为数百个基本块（`VOD8` 含 716 个基本块）。每个基本块末尾计算下一个 32 位状态哈希写入 `[r7 + state_reg]`，然后 `goto` 回统一的 `SWITCH` 分发器（如 `VOD8` 的 `0x046748`）。
- **不透明谓词与 MBA（Mixed Boolean-Arithmetic）**：
  - 常量条件跳转常写成 `r17 = (0 %u 2 == 0) | (0 <s 10)`，恒为真，用来干扰静态分析器识别无条件跳转。
  - 简单的异或 `a ^ b` 或按位或 `a | b` 常被展开为 `((~a & b) | (a & ~b))` 或嵌套 `~(~a | ~b)` 与大常数加减抵消（如 `x + 0x47c2843a - y - 0x47c2843a`）。

### 3.4 `CALL_NATIVE` 与间接函数表 `table[448 + slot]`

VM 通过 `CALL_NATIVE_<id>` 调用 WASM 宿主函数及浏览器环境导入：
- `CALL_NATIVE_5`（`func 66`）：`memcpy`
- `CALL_NATIVE_9`（`func 68`）：`memset`
- `CALL_NATIVE_6`（`func 2`）：`env.g()`，返回 `f64` 毫秒级时间戳用于计时反调试
- `CALL_NATIVE_7`（`func 18`）：调用 JS 宿主环境检查（用于反调试与域名校验）
- **`CALL_NATIVE_8`（切片块解密关键桥接）**：在 `wasm.wat` 中并非简单直接 `call`，而是执行：
  ```wat
  (call_indirect (type 0) ... (i32.add (i32.and (reg[arg0]) (i32.const 31)) (i32.const 448)))
  ```
  即按传入的 `slot & 31` 索引 WASM 间接函数表 `table[448..479]`，而这些表项本身又是指向不同加密子程序字节码的 VM Wrapper：

| `slot` | 表索引 | WASM Func | VM 字节码入口 | 实际底层算法 |
| :---: | :---: | :---: | :---: | :--- |
| `0` | `448` | `func 61` | `0x17bec4` | 空操作桩（返回 `i32[r0]`） |
| `18` | `466` | `func 98` | `0x15aae4` | 变长轮数 KeeLoq（`VOD8` `mode == 10` 用于 `typ == 1`，支持 16 轮或 528 轮） |
| `19` | `467` | `func 478` | `0x1699a0` | 辅助解密槽位 |
| `20` | `468` | `func 96` | `0x147270` | 4 次展开的 16 轮 KeeLoq（`VOD8` `mode == 9` 用于 `typ == 1`） |
| `21` | `469` | `func 86` | `0x14f460` | 标准 16 轮 TEA（`<< 4 / >> 5`，用于 IDR / 非 `typ == 1` 块） |
| `22` | `470` | `func 97` | `0x1605c0` | 28 轮变体 TEA（`<< 3 / >> 6`，支持自定义 `delta`，`VOD8` `mode == 10` 启用） |

### 3.5 跨层保护、环境检查与反调试陷阱

1. **JS 字符串混淆**：`liveplayer_controls.js` 使用自定义映射表 Base64 与 RC4 解密运行时字符串，隐藏对域名、DOM、`Qu()` 等敏感 API 的引用。
2. **计时反调试**：借助 `CALL_NATIVE_6` (`env.g()`) 采样关键阶段耗时；若在调试器单步断点停留过久（如超过阈值），会改写状态标志返回错误解码长度。
3. **长度模值反调试陷阱（`len % 511 == 291`）**：在 `VOD8` 中，当去除防竞争字节后的 NAL 长度满足 `len % 511 == 291` 时，会触发 `CALL_NATIVE_7` + 15,921 条指令的巨型校验函数 `0x7ef64`。若环境校验返回 `0`，VM 会执行 `len = len >> 1`（长度右移 1 位），导致后半段切片漏解密而花屏。离线脚本直接按真实长度处理，天然免疫该陷阱。

---

## 4. 直播分支（`_CNTV_jsdecLive8`）全模式深度解析

### 4.1 TS / PES / NAL 封装边界与防竞争字节剥离

MPEG-TS 由连续的 188 字节包组成，加密**仅作用在 H.264 ES 层的视频 Slice 负载内部**，不改变 PAT/PMT、音频 AAC PID、PCR 时钟或 TS 包头。

加密端在加密视频 Slice 后，为了防止密文中意外出现 `0x00 0x00 0x01` 或 `0x00 0x00 0x00` 起始码冲突，会在外层插入一层转义字节 `0x03`（`00 00 03 [00-03]`）。因此，解密任何加密 Slice 前**必须先执行一次外层去转义**（`re.sub(b'\x00\x00\x03(?=[\x00-\x03])', b'\x00\x00', nal)`），且恢复出来的明文自身已是合规 H.264 语法，**不可再重新插入外层 `0x03`**。

### 4.2 SPS 模式识别与分派流程

```text
输入 NAL (按 0x000001 / 0x00000001 分割)
  ├── nal_type == 7 (SPS): mode = nal[2] & 3 (0 / 1 / 2 / 3)
  └── nal_type in (1, 5) 且 len(nal) >= 129:
        └── 剥离外层 00 00 03 转义 -> data
              ├── mode == 0 -> 直接返回
              ├── mode == 1 -> TEA-16 (key=data[16:32], step=80)
              ├── mode == 2 -> 动态步长[4] + (typ==1 ? KeeLoq16(64b) : TEA16)
              └── mode == 3 -> Speck-32/S-box解密钥 + 动态步长[5] + (typ==5 ? KeeLoq16(32b) : TEA16)
```

### 4.3 Mode 0：明文透传

`state.mode == 0` 时，切片未经加密，函数直接透传原始 `nal`，不做防竞争字节剥离或任何块运算。

### 4.4 Mode 1：固定偏移与 16 轮 TEA

- **密钥**：直接取 `data[16:32]`，按小端序解包为 4 个 `uint32`（`k[0..3]`）。
- **步长与区间**：从偏移 `32` 开始，步长固定为 `80` 字节，循环条件为 `offset < len(data) - 7`（即 `range(32, len(data) - 7, 80)`）。
- **块算法**：16 轮标准 TEA 解密（8 字节小端序 `(v0, v1)`，`delta = 0x9e3779b9`，初始 `sum = (0x9e3779b9 * 16) & 0xffffffff = 0xe3779b90`）：
  ```python
  v1 = (v1 - (((v0 << 4) + k2) ^ (v0 + s) ^ ((v0 >> 5) + k3))) & 0xffffffff
  v0 = (v0 - (((v1 << 4) + k0) ^ (v1 + s) ^ ((v1 >> 5) + k1))) & 0xffffffff
  s  = (s - 0x9e3779b9) & 0xffffffff
  ```

### 4.5 Mode 2：动态步长与 64-bit KeeLoq-16 / TEA-16

- **密钥偏移**：`base = data[0] & 7`。
- **动态步长表**：初始化 `arr = [160, 192, 224, 256]`，依次读取 `u32(data[base + j : base + j + 4])`（`j = 0..3`）：
  - 若 `v0 % 160 > 80`，`arr[0] = v0 % 160`；
  - 若 `v1 % 192 > 96`，`arr[1] = v1 % 192`；
  - 若 `v2 % 224 > 112`，`arr[2] = v2 % 224`；
  - 若 `v3 % 256 > 128`，`arr[3] = v3 % 256`；
  - 最终 `stride = arr[v0 & 3]`。
- **循环区间**：`range(32, len(data) - 16, stride)`。
- **算法分派**：
  - `nal_type == 1`（非 IDR）：取 64-bit 密钥 `data[base : base + 8]`，对 4 字节块执行 16 轮 KeeLoq 解密（NLF `0x3a5c742e`，密钥位索引 `(15 - r) & 63`）。
  - `nal_type == 5`（IDR）：取 128-bit 密钥 `data[base : base + 16]`，对 8 字节块执行 16 轮标准 TEA 解密。

### 4.6 Mode 3：Speck-32 + 逆 S 盒预解密 + 5 元步长 + KeeLoq / TEA

Mode 3 是直播中最复杂的模式，在计算步长前会先**原地解密 4 字节密钥词**：
1. **密钥词定位**：`key_off = (data[0] & 7) + 8`。
2. **Speck-32/64 风格 19 轮 16-bit Feistel 密钥扩展 + 逆 S 盒**：
   - 取 8 字节种子 `data[0:8]` 为 4 个 `uint16`（`k0, l0, l1, l2`），异或魔数 `[4951, 9320, 0x9BE1, 0xACE1]` 生成 22 个轮密钥 `round_keys`。
   - 对 `data[key_off : key_off + 4]` 拆成两个 `uint16` 执行 19 轮逆向 Feistel（`ror16(..., 5)`），再通过 256 字节逆 S 盒（`_MODE3_INV_SBOX`）查表替换写回 `data[key_off : key_off + 4]`。
3. **5 元动态步长表**：`arr = [160, 192, 224, 256, 288]`，按半数阈值规则更新后取 `stride = arr[v0 % 5]`。
4. **循环区间与分派**（`range(32, len(data) - 16, stride)`）：
   - `nal_type == 5`（IDR）：注意与 Mode 2 相反，Mode 3 是 IDR 走 **32-bit key KeeLoq-16**（`key_bit = (key32 >> ((15 - r) & 31)) & 1`）。
   - `nal_type == 1`（非 IDR）：走 `data[key_off : key_off + 16]` 的 16 轮标准 TEA。

### 4.7 跨层中间态 XOR 抵消原理（`InitPlayer` 与 `Qu`）

WASM 在块解密后会对 `data` 中点（`len(data) // 2`）起的 16 字节执行一次 XOR，掩码由 `_CNTV_InitPlayer(name)` 的字符串派生。上层播放器 JS `liveplayer_controls.js` 中的 `Qu(t, n)` 紧接着会对同一位置再异或完全相同的 16 字节掩码。由于 `X ^ M ^ M == X`，这一层只保护 WASM 与 JS 之间的内存接口，**最终送到 MSE 的明文完全不依赖 `InitPlayer` 名称**。

---

## 5. 点播分支（`_CNTV_jsdecVOD8`）全路径审计与解析

### 5.1 状态机结构与私有 NAL (`typ == 25`) 机制

与直播通过 SPS 携带模式不同，点播（`VOD8` @ `0x0466d8`，含 716 个状态机块）使用 H.264 私有 NAL 单元（`nal_type == 25`，即首字节 `0x79`）来传递控制标记：
- 遇到 `typ == 25`（格式 `0x79 <b1> <b2> <mode>`）时，VM 将 `nal[1..3]` 写入上下文 `ctx+1636..1638`，并使 64 位帧/包计数器 `u64[ctx+628]` 自增 1；该私有 NAL 本身不送入解码器，需从输出 ES 中剥离。
- 后续视频 Slice（`typ in (1, 5)` 且 `len > 128`）到来时，先通过 `0x167c60` 剥离外层 `00 00 03` 转义，再根据 `ctx[1637]` (`b2`) 与 `ctx[1638]` (`mode`) 路由到对应解密路径，返回前同样递增 `u64[ctx+628]`。

### 5.2 VOD8 全路径分派树与 Slot 映射

```mermaid
flowchart TD
    In["视频 Slice (typ in 1/5, len > 128)"] --> Unesc["0x167c60: 剥离外层 00 00 03"]
    Unesc --> C1680{"ctx[1680]==2 && ctx[1681]!=0?"}
    C1680 -- "是" --> S0c8["0x0c8628 (外部上下文路径)"]
    C1680 -- "否" --> Cb2{"nal[2] == 1?"}
    Cb2 -- "否" --> Legacy["0x82e887fe -> 0x0dbd9c + 16B Caesar (透传载荷)"]
    Cb2 -- "是" --> Cmode{"mode = nal[3]"}
    Cmode -- "mode == 6" --> M6["0xbaf010e7 -> 0x0f3ea0 + 16B Caesar (透传载荷)"]
    Cmode -- "mode == 9" --> M9["0x1bd8c4e3 -> 0x04af8c (Slot 20 / 21)"]
    Cmode -- "mode == 10" --> M10["0x67c904b4 -> 0x04f6e8 (Slot 18 / 21 / 22)"]
    Cmode -- "其他 (<9, >10)" --> Legacy
```

### 5.3 `mode == 9` (`0x79 ?? 01 09`) 算法与边界修正

- **密钥位置**：`start = 5 if typ == 5 else 1`，取 16 字节密钥 `k = b[start : start + 16]`，`k0 = u32(k[:4])`。
- **6 元步长表**：`step = [k[j] | (160 + 32 * j) for j in range(6)][k0 % 6]`。
- **循环边界修正**：VM 在 `0x04afb8` 的循环终止条件为 `16 < len(b) - p`（即 `p < len(b) - 16`）。已将 [`decrypt_cctv_vod.py`](decrypt_cctv_vod.py#L57) 原先的 `len(b) - 15` 修正为 `len(b) - 16`。
- **算法选择**：
  - `typ == 1`：调用 **Slot 20**（`0x147270`），4 字节块 **16 轮 KeeLoq**。
  - `typ != 1`（如 `typ == 5`）：调用 **Slot 21**（`0x14f460`），8 字节块 **16 轮标准 TEA**。

### 5.4 `mode == 10` (`0x79 ?? 01 0a`) 自适应模式（528 轮 KeeLoq & 28 轮变体 TEA）

`mode == 10` 引入了按包计数动态切换密钥位置与更深轮数的保护策略：

1. **自适应密钥偏移与首字节扰动**（`0x04caf4` 判断 `u64[ctx + 628]`）：
   - 当 `pkt_idx <= 10`：与 `mode == 9` 相同，`start = 5 if typ == 5 else 1`，`k0_byte = k[0]`。
   - 当 `pkt_idx > 10`：密钥起点改为 **`start = len(b) // 10`**，且第 0 字节执行异或扰动 **`k0_byte = k[0] ^ 0x10`**（`0x05d858`）。
2. **9 元步长表**（按 `k0 % 9` 索引）：
   ```python
   step_table = [
       k0_byte | 0xa0, k[1] | 0xc0, k[2] | 0xe0,
       k[3] | 0x100, k[4] | 0x120, k[5] | 0x140,
       k[6] | 0x150, k[7] | 0x160, k[8] | 0x170,
   ]
   step = step_table[k0 % 9]
   ```
3. **块算法与轮数**：
   - `typ == 1`：调用 **Slot 18**（`0x15aae4`），轮数从常量表 `[16, 528, 16, 528]` 按 `k0 & 3` 读取——即 **`k0` 为奇数时执行 528 轮 KeeLoq，偶数时执行 16 轮**，密钥位索引按 `(rounds - 1 - r) & 63` 循环。
   - `typ != 1`：若上下文无自定义 64-bit seed（`ctx[1648..1655] == 0`），走 **Slot 21**（16 轮标准 TEA）；若存在自定义 `delta`（`bswap32(ctx[1300])`），则走 **Slot 22**（`0x1605c0`，**28 轮 `<< 3 / >> 6` 变体 TEA**）：
     ```python
     v1 = (v1 - (((v0 << 3) + kw[2]) ^ (v0 + s) ^ ((v0 >> 6) + kw[3]))) & 0xffffffff
     v0 = (v0 - (((v1 << 3) + kw[0]) ^ (v1 + s) ^ ((v1 >> 6) + kw[1]))) & 0xffffffff
     s  = (s - delta) & 0xffffffff
     ```

### 5.5 `mode == 6`、其他兼容分支与反调试陷阱

- **`mode == 6` (`0x0f3ea0`)** 与 **`mode < 9 / > 10 / b2 != 1` (`0x0dbd9c`)**：在 `VOD8` 中这两个分支仅对私有头部与 16 字节大写/小写字母 Caesar 校验位做运算，**不对 `64..len-16` 的视频 Slice 载荷做块循环加密**。[`decrypt_cctv_vod.py`](decrypt_cctv_vod.py#L47-L49) 对其执行防竞争字节剥离并安全透传，避免错误拦截。
- **依赖兼容性修复**：[`decrypt_cctv_vod.py`](decrypt_cctv_vod.py#L14-L19) 已修复原先强依赖 `decrypt_cctv_ts` 导致的 `ModuleNotFoundError`，现优先尝试导入 `decrypt_cctv_ts`，缺失时自动回退至同目录 [`tool.py`](tool.py)。

---

## 6. iOS 原生 HLS / Service Worker 链路对照

### 6.1 为什么原生 `<video src="*.m3u8">` 能播放加密 TS

在 iOS Safari 中，`<video>` 直接持有原始 `.m3u8` URL（不使用电脑端的 `blob:` MSE 管线），但 CDN 返回的仍是私有加密 TS 分片。其能够正常播放的核心原因在于 **Service Worker（SW）在网络层与媒体引擎之间拦截并改写了响应体**：

```text
Safari 原生 HLS 请求 (.m3u8 / .ts)
  -> 受控页面 fetch 事件 (ios.cdrm.sw.base.js)
  -> 判断 XP2P 路径 / CDN 源响应
  -> 命中普通 .ts -> 拷贝进 WASM 内存调用 _ts_cover(ptr, len, 1)
  -> 构造新 Response (更新 Content-Length) 返回 Safari 媒体引擎
```

### 6.2 Service Worker 拦截与 `_ts_cover` 调用链路

- `ios.cdrm.sw.base.js`：注册 `install`（`skipWaiting()`）、`activate`（`clients.claim()`）、`message` 与 `fetch` 事件，拦截 `.ts` 请求并读取响应字节流。
- `ios.cdrm.sw.xp2p.js`：负责 SW 侧与页面侧 XP2P 节点的分片协作。
- `ios.cdrm.sw.core.js`：Emscripten 胶水与内嵌 WASM（`CNTVSwModule`），向 `base.js` 暴露 `_ts_cover(ptr, inputLen, 1)`，直接以完整 TS 分片为粒度完成解复用、解密与回写，并返回输出字节长度。

### 6.3 iOS 与桌面端 WASM 二进制指纹对比

| 对比维度 | 桌面端 WASM（`version1.0.1`） | iOS SW 核心 WASM（`ios.cdrm.sw.core.js`） |
| :--- | ---: | ---: |
| **WASM 字节数** | 92,626 | 1,374,779 |
| **SHA-256** | `f94a1562f39764f8c538ec26e1259579f179d77dfc027010b64526a7a2157a69` | `173b07c573ea75935e89e690184749913bec5603086f9c955777f1ce1dfd5fb3` |
| **导出 / 导入数** | 39 导出 / 59 导入 | 47 导出 / 114 导入 |
| **核心接口粒度** | 单 NAL 与上下文（`_CNTV_jsdecLive8` / `VOD8`） | 整片 MPEG-TS（`_ts_cover` -> 导出符号 `ob`） |

---

## 7. MPEG-TS 容器原位写回与校验体系

### 7.1 为什么保留 TS 封装而非输出裸 H.264

直接抽取裸 H.264 ES 流会丢失 AAC 音频轨、PTS/DTS 时间戳、PCR 时钟基准与音频同步信息。两个还原脚本均采用**保留原 MPEG-TS 容器**的方案，确保：
- 非视频 PID（PAT、PMT、AAC 音频、PCR）的 188 字节 TS 包**逐字节原封不动**；
- 视频与音频轨道保持原始同步，可直接通过 `ffmpeg -c copy` 无损转封装为 MP4。

### 7.2 原位 PES 写回与 CC 连续性修复

由于剥离外层 `00 00 03` 防竞争字节（以及 VOD 中剔除 `typ == 25` 私有 NAL）后，PES 负载通常会变短，脚本通过以下两步保持 TS 合规：
1. **原位写回（`write_pes_to_original_slots`）**：若新 PES 字节数小于原 TS 包序列可容纳的负载总量，先用自适应字段填充（Adaptation Field Stuffing）精确补齐差额，其余视频包按序写满 184 字节负载；未用到的尾部视频包转为同 PID 的纯填充空包（`adaptation_field_control = 2`）。若 PES 包头声明了非零的 `PES_packet_length`（`pes[4:6]`），则同步重算更新。
2. **连续性计数器修复（`normalize_video_cc`）**：仅对包含负载的视频 TS 包按 `0..15` 循环重新编号 `continuity_counter`（纯自适应填充包不递增 CC），彻底消除容器级 CC 跳变告警。

### 7.3 验证层次与核心偏移速查表

1. **块级与单元测试**：
   - Live Mode 0 / 1 / 2 / 3（含 Mode 2 64-bit KeeLoq16、Mode 3 Speck-32 + 逆 S 盒 + 32-bit KeeLoq16）可逆加解密校验已通过（`ALL_MODES_OK`）。
   - VOD8 `mode == 9`、`mode == 10`（`pkt_idx <= 10` 与 `> 10`、528 轮 KeeLoq、16 轮 TEA 与 28 轮 `tea_v22_decrypt`）及 `mode == 6` / 历史模式透传可逆校验已通过（`VOD_ALL_MODES_OK`）。
2. **全片 FFmpeg 严格解码**：使用 `-v error -xerror -err_detect explode` 对输出 `.ts` 与转封装 `.mp4` 执行全片解码，错误输出必须为空。
3. **关键 VM 字节码偏移速查**：

| 符号 / 功能 | VM 字节码地址 / 偏移 |
| :--- | :--- |
| `_CNTV_jsdecLive8` (`na`) | `0x063a68` |
| `_CNTV_jsdecVOD8` (`wa`) | `0x0466d8`（主分发器 `0x046748`，共 716 个基本块） |
| VOD8 `nal[1..3]` 上下文存储 | `ctx + 1636 .. 1638`；帧计数 `u64[ctx + 628]` |
| VOD8 `mode == 9` 分派 & 循环 | `0x1bd8c4e3` -> `0x04af8c`（`CALL_NATIVE_8` Slot 20 / 21） |
| VOD8 `mode == 10` 分派 & 循环 | `0x67c904b4` -> `0x04f6e8`（`CALL_NATIVE_8` Slot 18 / 21 / 22） |
| VOD8 `mode == 6` / 其他模式 | `0xbaf010e7` -> `0x0f3ea0` / `0x82e887fe` -> `0x0dbd9c` |
| 外层去防竞争字节子程序 | `0x167c60` |
| 反调试环境校验（`len % 511 == 291`） | `0x0603ec` -> `0x7ef64`（15,921 条指令） |
