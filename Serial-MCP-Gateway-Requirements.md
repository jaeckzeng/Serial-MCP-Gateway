# Serial-MCP-Gateway 项目需求规格书

- 版本：v0.2（建项需求基线）
- 日期：2026-12-31
- 平台：Windows 10 22H2 / Windows 11 x64（拟定测试范围）
- 状态：仅建项及需求整理，暂不启动开发；驱动方案尚未实测
- 工程显示名称：Serial-MCP-Gateway
- GitHub 仓库及项目根目录：`serial-mcp-gateway`
- GitHub 仓库描述：Windows serial-port gateway for embedded development, virtual COM bridging, and AI MCP access.
- 配套文档：[开发与验收流程](Serial-MCP-Gateway-Development-Plan.md)

## 1. 项目目标

为嵌入式开发提供独立串口网关。后台独占物理串口，向传统工具提供标准虚拟 COM，向 AI 提供 Streamable HTTP MCP。人和 AI 共享接收历史，不必切换串口占用。用户可继续使用 SSCOM、Tabby、PuTTY、MobaXterm 等工具。软件不是完整终端替代品。

## 2. 上游复用策略

| 工程 | 许可（公开说明） | 复用范围 | 限制及决策 |
|---|---|---|---|
| [SerialLoom](https://github.com/RahulP5/SerialLoom) | MIT | serialloom-core 中虚拟 USB、路由及安装管理；测试参考 | Windows Service、波特率同步仍在路线图；自研 UMDF 驱动尚待签名，不作为首版依赖 |
| [usbip-win2](https://github.com/vadimgrn/usbip-win2) | 新版 BSD-2-Clause | 已签名发行包及公开接口 | 不修改签名二进制；核验版本、签名、哈希、再分发条款及 HVCI 兼容性 |
| [qarnet/serial-mcp](https://github.com/qarnet/serial-mcp) | MIT | MCP schema、事务、协议解析、重连及测试候选 | 不运行第二个物理串口所有者；统一缓冲和权限 |
| [serial-studio](https://github.com/wuyan19/serial-studio) | MIT | ss-core / ss-server 架构、事件总线、别名及 HTTP MCP 参考 | 不直接采用终端 UI 或脚本执行环境 |
| [com0com/hub4com](https://com0com.sourceforge.net/) | GPL，具体版本核验 | 可选外部适配器 | 不默认打包；签名和许可审查后决定 |

以上为 README 及公开目录级调研，不代表源码已审计或可直接编译。开发阶段须固定 commit/tag，建立 THIRD_PARTY_NOTICES、SBOM、依赖哈希及修改记录；检查传递依赖和驱动再分发许可。未确认许可的代码不得复制。

## 3. 架构与技术栈

建议 Rust + Tokio + Tauri 2 + Svelte；serialport/tokio-serial、rmcp、Axum、windows-service、Windows API 为候选依赖，版本由开发阶段锁定。UI 与服务通过带 ACL 的 Named Pipe 通信。安装器 NSIS 或 MSI 二选一。所有配置和日志置于 ProgramData 下受 ACL 保护的应用目录，不依赖当前工作目录。

```mermaid
flowchart TD
  AI[AI Agent] <--> MCP[HTTP MCP]
  APP[传统串口工具] <--> VCOM[虚拟 COM / usbser.sys]
  VCOM <--> USB[签名 USB/IP 控制器 + 用户态 CDC ACM]
  MCP <--> CORE[统一串口管理服务]
  USB <--> CORE
  UI[Tauri UI] <--> CORE
  CORE <--> PHY[物理 COM]
  CORE --> RING[RX/TX 历史与独立游标]
```

每个映射独立 actor，单一物理句柄、独立 RX 采集、TX 仲裁、虚拟端点队列。虚拟串口实时透传与历史缓冲解耦；第三方工具打开时默认仅收到新数据，不自动回放旧日志。USB/IP 模拟服务仅本机可达。服务不依赖 UI 进程；崩溃由 SCM 恢复，虚拟设备重建尽量保持 COM 编号。

## 4. 功能需求

优先级：P0 首版必需；P1 稳定版；P2 可选扩展。

| ID | 优先级 | 需求 |
|---|---|---|
| F01 | P0 | 枚举物理及虚拟 COM，显示 VID/PID、序列号、设备实例 ID、友好名称及占用状态；排除自身虚拟端口防止环路 |
| F02 | P0 | 创建、编辑、启停、删除映射；自动分配或指定空闲 COM；支持多个映射及唯一别名 |
| F03 | P0 | 配置波特率、数据位、停止位、校验、流控；显示请求值、实际值、失败原因；默认 115200 8N1 |
| F04 | P0 | 原始二进制双向透传；无换行转换、编码转换或过滤；MCP 写入的响应也可由传统工具接收 |
| F05 | P0 | USB 拔插自动重连；优先稳定设备标识；无序列号时结合实例/位置，歧义时等待用户确认，禁止误连 |
| F06 | P0 | 后台 Windows Service 开机启动；关闭 UI 不影响连接；重启后恢复启用映射 |
| F07 | P0 | 自研统一 RingBuffer 与游标；支持历史、增量、搜索、等待及溢出报告 |
| F08 | P0 | MCP 只读、共享、人工独占、AI 临时独占；发送仲裁、权限检查和审计 |
| F09 | P0 | UI 与 MCP 同时显示真实运行状态、配置偏差、缓冲区、流量、驱动及连接错误 |
| F10 | P0 | 一键安装、修复、升级、卸载；自动处理驱动和服务；不要求关闭安全功能 |
| F11 | P1 | DTR/RTS/BREAK、CTS/DSR/DCD、波特率同步；按驱动能力报告支持情况，不伪造成功 |
| F12 | P1 | 持久化原始日志、轮转、导出、文本预览；日志默认关闭，可配置保留期及大小 |
| F13 | P1 | 人工独占下验证 XMODEM/YMODEM 等二进制传输；不承诺未验证的烧录工具兼容性 |
| F14 | P1 | Codex、Cursor、Claude Code 配置模板及 Skill/使用说明；用户确认后写入配置并备份，保留其他条目 |
| F15 | P2 | 多虚拟端口分流、协议解析扩展、录制回放、远程访问 |

## 5. RingBuffer 规格

- 每个映射默认 RX 16 MiB，配置 1–256 MiB；全局内存预算默认 256 MiB（建议值）。TX 审计单独有界存储。
- 原始字节为权威数据；时间戳按块记录；记录 epoch、64 位字节序号、方向、TX 来源。重启更换 epoch，重连产生事件并标记连接代次。
- 独立游标不消费其他客户端数据；返回 oldest_seq、next_seq、lost_bytes、epoch、truncated。游标过期明确报告，不静默跳过。
- 支持按序号、最近 N 字节/行、时间、正则、等待匹配；跨块匹配、UTF-8/GBK 分片解码；HEX/Base64 支持二进制。
- 日志搜索、磁盘写入及慢客户端不得阻塞物理 RX；有界队列、明确溢出计数。虚拟透传队列溢出须标记链路故障，不静默宣称无损；无法反压时明确报告丢失。
- MCP 默认每次返回最多 16 KiB 原始数据，可分页；最大请求、等待超时、正则复杂度及并发均设上限。

## 6. MCP 接口需求

默认 http://127.0.0.1:8765/mcp（端口可配置），Streamable HTTP。所有工具使用稳定 mapping_id 或唯一别名。错误结构化，包含 error_code、message、retryable。读取接口不得隐式打开设备或改变配置。

| Tool | 参数及行为 |
|---|---|
| serial_list / serial_status | 列出映射、别名、实际配置、连接状态、权限、能力及错误 |
| serial_read | cursor/epoch、max_bytes、encoding、timeout_ms；返回数据和新游标 |
| serial_tail / serial_search | lines/bytes 或 pattern、范围、限制；非消费式 |
| serial_wait_for | 起始游标、pattern、timeout_ms；支持取消 |
| serial_write | data、encoding、lease_id（需要时）；返回实际写入量，禁止自动重试不确定写入 |
| serial_execute | 命令、终止符、匹配规则、超时；发送前获取 RX 水位；明确响应可能混有异步日志 |
| serial_acquire / serial_release | 租约申请、续期、释放；所有者、有效期、冲突原因 |
| serial_get_signals / serial_set_signals / serial_send_break | 能力检查及授权；不支持返回明确错误 |
| serial_open / serial_close / serial_configure | 管理权限；变更前检查租约及传输状态 |
| serial_bridge_status / serial_export_log | 查看透传队列、丢失、驱动状态；导出到受控目录 |

首版可将信号控制及导出标为 P1。提供 MCP initialize、tools/list、tools/call 兼容测试；使用标准 SDK 而非自行实现协议。默认禁止任意脚本执行。

## 7. 人机协同与安全

默认 AI 只读；用户可切换共享、人工独占或授予 AI 临时独占。共享模式仅保证单次 TX 队列提交不交叉，不保证多次键盘输入构成的完整命令原子性。AI 事务使用租约，默认 30 秒，可续期，有最大时长；人工可撤销。租约期间来自其他来源的发送不得在释放后偷偷补发。由于传统 COM 写入成功不等于物理设备收到，UI 必须醒目显示阻断、丢弃或背压状态；必要时要求关闭传统工具后再授予 AI 独占。人工独占禁止 AI 写入、参数变更和控制信号。固件传输禁止自动重放及自动重试 TX。

MCP 默认 loopback、随机令牌、Origin/Host 检查；权限按只读、写入、管理分离。局域网开放为显式选项，要求认证、TLS 或受信 VPN、防火墙范围限制。服务使用满足驱动需求的最低权限账号；安装提权与日常运行分离。配置及令牌不写入普通日志。高风险命令提示只能作为辅助，不能替代权限控制。

## 8. UI 与安装体验

主界面：映射列表（别名、真实 COM、虚拟 COM、实际波特率、运行状态、RX/TX、AI 权限）；新增映射向导；设备详情；MCP 配置复制；诊断页；服务状态和修复按钮。默认只需选择物理口、别名、波特率，虚拟口自动分配。高级选项折叠。

首次安装一次 UAC 提权，自动检查系统、签名和哈希、安装驱动、注册服务、启动 UI。正常运行不需管理员；允许管理员启动维护模式。若驱动需要重启，明确提示并恢复安装。失败回滚本次创建的资源，提供可复制诊断，不修改 Secure Boot、HVCI、测试签名设置。升级保留配置及 COM 映射；卸载先停服务和删除自身虚拟设备，共享驱动仅在确认无其他使用者后删除。配置及日志保留由用户选择。应用安装包签名与驱动签名是独立事项；未签名安装包可能触发 SmartScreen，正式发布应解决。

## 9. 自研边界

必须自研：统一物理串口所有权、映射生命周期、独立游标及溢出语义、TX 仲裁、权限/租约、实际状态模型、Windows Service 集成、简化 UI、安装升级回滚、稳定设备绑定、MCP 与虚拟端点适配、端到端测试。优先复用：已签名驱动、用户态 USB CDC 实现候选、串口 I/O 库、MCP SDK、协议解析器。禁止首版自研内核驱动，除非另行立项。

## 10. 验收与技术门槛

阶段 A（启动开发后的优先技术门槛）：先在云端审查上游源码、锁定版本及签名驱动发行包，再通过 GitHub Actions Windows 托管 Runner 尝试管理员环境安装、创建虚拟 COM、标准 COM API 打开及软件模拟端点双向透传、数据完整性、MCP 并发读取、卸载清理。记录实际 OS、管理员权限、Secure Boot、HVCI、签名及驱动加载状态；不将虚拟机内的结果等同于 Windows 11 客户端兼容性。若 Runner 限制安装、驱动加载或需要重启，标记 BLOCKED_ENV，优先改用专用 Windows 测试 VM 或受保护的自托管 Runner；确需物理硬件或本机操作时再请求用户。若在适用目标 Windows 环境确认驱动本身不可用，暂停完整产品开发，评估其他已签名方案或明确降级为仅 MCP 模式；不得关闭系统安全功能。只有目标客户端 Windows 11 x64（Secure Boot、内存完整性开启）完成实际验证后，才可宣称该环境的驱动兼容。

阶段 A 云端技术门槛通过或获得等效 Windows 环境证据后方可进入完整开发；物理串口、真实 USB 插拔及目标系统重启恢复留待阶段 B / E 实机补充验收。仅软件模拟测试不得标记真实物理链路已通过。

阶段 B：FT232R、CH340、CP210x（实际硬件可用性待确认）；115200/921600 波特率，8N1；至少两个并行映射；随机二进制、NUL、0xFF、跨块匹配；人工/AI 并发、租约超时、拔插 20 次、服务崩溃恢复、UI 关闭、系统重启、慢客户端、RingBuffer 回绕、权限拒绝。测试 SSCOM、Tabby、PuTTY、MobaXterm 等至少三种工具。

建议性能验收：115200/921600 满速双向各 30 分钟，健康链路零字节差异；24 小时持续运行无崩溃、无持续内存增长；正常负载下网关额外延迟 p95 小于 20 ms（测量方法和硬件记录）；过载必须有明确计数及告警。3 Mbps、硬件流控、BREAK 和固件传输作为 P1 实测项。指标为拟定目标，不代表已经达到。

## 11. 里程碑与工作量

| 阶段 | 交付 | 单人工作日估算 |
|---|---|---|
| A | 上游源码审查、许可证及驱动 PoC（云端 Windows CI 优先） | 2–4 |
| B | 统一串口核心、RingBuffer、双向透传 | 4–7 |
| C | MCP、权限及发送仲裁 | 3–5 |
| D | Windows Service、UI、安装器 | 5–8 |
| E | 目标客户端 Windows 与物理硬件兼容、故障注入、文档及发布 | 5–10 |

合计约 19–34 人日（约 4–7 周），假设现成签名驱动可用，不含自研驱动或签名周期。原型可在 2–4 天验证；AI 辅助不能替代真机测试。

## 12. 交付物与工程约束

建议仓库：crates/gateway-core、virtual-port、mcp-server、windows-service、gateway-cli；src-tauri、ui、installer、tests、docs、skills、third_party。提供 README、ARCHITECTURE、MCP API、Windows 安装说明、故障诊断、验收记录、第三方许可、锁定依赖、可复现构建脚本、Windows CI 和发行安装包。每阶段独立提交 Git；不把私钥、令牌、设备日志提交仓库。云端负责源码开发、模拟测试及 CI；Windows 托管 Runner 负责可自动完成的 Windows 验证；专用 Windows 测试机负责剩余真机验收。具体门槛、脚本、CI、人工介入条件及交接规则见配套开发流程。当前建项提交仅包含文档，不生成业务代码、驱动脚本、CI 实施文件或安装包，不创建自动运行的工作流。

## 13. 待确认事项

- 首版仅 Windows x64，ARM64 后续评估；是否需要 Windows 10 更早版本。
- 虚拟串口波特率策略：首版固定物理参数，UI 明示虚拟工具设置不一定同步；自动同步为 P1，未实现前不得宣称透明控制信号。
- 是否需要默认开放局域网 MCP（建议否）；是否需要多虚拟 COM 分流（建议 P2）。
- 上游精确 commit、源码可提取性、驱动包签名及再分发、真机兼容性均未完成验证。

## 14. 版本与建项约束

- v0.1：初始需求、上游复用候选及产品架构。
- v0.2：确定工程显示名称和仓库名称；增加云端优先、Windows CI 验证及本地补充验收流程；明确建项与实施分离。产品功能范围和工作量估算不变。

本文为后续 AI 开发的需求入口。当前只提交需求、开发流程和 README，暂不发起开发。需要用户明确下达实施指令后，才开始阶段 A；任何未验证能力不得标记为已实现。
