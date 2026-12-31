# Serial-MCP-Gateway 开发与验收流程

- 版本：v0.1
- 日期：2026-12-31
- 工程名称：Serial-MCP-Gateway
- 仓库名及项目根目录：`serial-mcp-gateway`
- 当前阶段：建项文档准备，未授权启动开发
- 需求基线：[Serial-MCP-Gateway-Requirements.md](Serial-MCP-Gateway-Requirements.md) v0.2

## 1. 建项提交（当前唯一任务）

GitHub 仓库名使用小写 `serial-mcp-gateway`，产品名使用 `Serial-MCP-Gateway`。仓库描述：Windows serial-port gateway for embedded development, virtual COM bridging, and AI MCP access.

首次提交建议仅包含以下三份文件：

```text
serial-mcp-gateway/
├── README.md
├── Serial-MCP-Gateway-Requirements.md
└── Serial-MCP-Gateway-Development-Plan.md
```

建议初始提交信息：`docs: establish project requirements and development plan`。

仓库公开或私有由用户决定；许可证须由用户确认，不因上游为 MIT 就自动给新项目选择 MIT。当前不创建 Rust 工程、不复制上游源码、不安装驱动、不部署服务、不运行 CI、不提交业务代码。后续明确授权后才进入第 3 节。

## 2. 开发环境与职责

| 环境 | 主要任务 | 注意事项 |
|---|---|---|
| Codex 云主机（Linux） | 审查上游、设计、Rust 核心、RingBuffer、MCP、UI、模拟测试、编写 CI 脚本 | 不能加载 Windows 内核驱动；交叉编译不等同实际运行 |
| GitHub Actions Linux Runner | 格式、lint、锁定依赖构建、单元/集成测试 | 每次 PR 自动检查 |
| GitHub Actions Windows 托管 Runner | Windows 构建、SCM/IPC、签名核验、尝试虚拟驱动安装、COM 枚举与模拟透传、安装程序测试 | 实际 OS、权限、安全状态与驱动能力须检测；不得假定是 Windows 11 或允许重启 |
| 专用 Windows 客户端 VM / 自托管 Runner | 托管环境无法执行的驱动、客户端兼容、重启和无人登录验收 | 独立隔离环境；受保护私有测试仓库/分支，禁止外部 PR 执行高权限任务 |
| Windows 物理测试机 | USB 转串口、不同芯片与波特率、物理信号、真实串口工具、拔插与长稳测试 | 只有云端无法验证的项目才安排人工；测试前用户确认设备及接线 |

云端通过 GitHub PR 与 Actions 日志形成闭环：提交测试 → 跑 CI → 收集日志与测试产物 → 分析失败 → 修复 → 重跑。不要把“任务执行失败”直接判为驱动不兼容。

## 3. 后续开发阶段（用户明确启动后）

| 阶段 | 工作内容 | 阶段输出/进入下一阶段门槛 |
|---|---|---|
| A0 上游审查 | SerialLoom、usbip-win2、qarnet/serial-mcp、serial-studio；必要时 com0com；PortWeave 公共模块参考 | 固定提交、许可与再分发核实、代码路径及接口证据、复用/自研矩阵 |
| A1 驱动技术验证 | 先在 GitHub Windows 托管 Runner 做软件 PoC，必要时切换适用 Windows 环境 | 有证据的 GO / NO-GO / BLOCKED_ENV；支持的虚拟 COM 接口及限制明确 |
| B 核心数据面 | 单一物理句柄、虚拟端点适配、独立 RingBuffer 游标、TX Queue、设备绑定与重连 | Linux 模拟测试、Windows 虚拟端点集成测试，数据一致性与故障隔离 |
| C MCP | Streamable HTTP、读写、等待、事务、权限及租约、安全拒绝 | MCP 工具 schema、端到端测试、越权测试 |
| D 产品化 | Windows Service、Named Pipe、Tauri/Svelte UI、一键安装升级卸载 | 自动 CI 构建及服务测试、安装回滚、GUI 退出不影响服务 |
| E 目标平台验收 | Windows 10/11 x64（分别记录版本）、普通用户、真实 USB 串口、实用串口工具、长时间运行 | 逐项验收记录；未验证能力不宣称支持；发布准备 |

阶段 A1 是正式实施的技术门槛。托管 Runner 因环境限制而失败时，先记录原因，再在适用 Windows VM 或本地测试机补证据；不能因 CI 失败就直接否定驱动，也不能无证据跳过门槛。可并行进行与驱动无关的纯逻辑设计，但完整 UI 和发布实现须等待技术路线确认。

## 4. A1 自动化验证清单

| ID | 验证 | 主要执行环境 |
|---|---|---|
| D01 | 系统版本/架构、管理员权限、安全配置、现有设备和驱动基线 | Windows CI |
| D02 | 上游发行来源、SHA-256、驱动包目录及适用签名/证书链、安装退出码及 PnP 日志 | Windows CI |
| D03 | 创建两次或多个虚拟 COM、枚举、冲突检测、普通用户标准 API 打开/关闭 | Windows CI；普通用户测试前确认环境能力 |
| D04 | 软件模拟 CDC 端点与 COM 双向传输；随机二进制、NUL/0xFF、不同块大小、字节数和哈希对比 | Windows CI |
| D05 | 波特率及数据格式请求与实际模拟端点状态、DTR/RTS/BREAK 能力探测；如不支持记录限制 | Windows CI；真实物理行为另测 |
| D06 | 连续打开关闭、反复创建删除、慢读端、异常退出及进程/设备残留 | Windows CI |
| D07 | 无物理设备时，模拟后端联调 RingBuffer 与 MCP，共享读取及发送仲裁 | Linux/Windows CI |
| D08 | 驱动卸载、失败回滚、重复安装；只管理本次创建的设备和资源 | Windows CI |
| D09 | 目标 Windows 客户端在 Secure Boot/HVCI 开启时，签名驱动加载、系统重启、服务无人登录及普通用户打开 COM | 专用 Windows 客户端 VM/测试机 |
| D10 | 实际 FT232R/CH340/CP210x（按可用设备）、物理串口透传、自动重连、控制信号及传统串口工具 | 物理测试机 |

软件模拟端点不得向未知真实串口写数据。D07 只验证模拟链路，不替代 D10。每项记录 PASS、FAIL、BLOCKED_ENV、NOT_RUN 或 N/A（必须写理由），并注明测试环境、版本、提交、命令摘要、可复现日志、期望及实际结果。

GO：关键签名、设备创建、打开、双向透传和清理测试在适用 Windows 环境中有明确成功证据；仍需完成目标客户端及物理设备验收才能发布。NO-GO：在适用系统确认核心驱动能力不可用，或许可/再分发条件无法满足。BLOCKED_ENV：云端权限、安全状态、虚拟化或重启条件不满足；安排替代环境后复测，不能认定驱动失败。

## 5. CI 与本地测试实施规则

后续实施时加入以下候选文件（当前仅规划，不创建工作流）：

- `.github/workflows/ci.yml`：Linux/Windows 编译和普通测试；锁定工具链、依赖及 Actions 版本。
- `.github/workflows/windows-driver-validation.yml`：独立手动触发的 Windows 驱动验证；只允许受信任分支/提交，最小令牌权限，明确超时、串行执行隔离和总是执行的清理步骤。
- `scripts/validate-driver.ps1`：检测环境、核验签名/哈希、安装、设备创建/测试、记录结果；支持非破坏性预检。
- `scripts/cleanup-driver.ps1`：仅清理本次测试创建的对象；检测共享驱动使用者，未确认所有权时拒绝删除。
- `scripts/validate-local.ps1`：本地补充实测，支持重启前记录/重启后恢复和明确的设备白名单。

Windows Runner 标签、系统镜像版本、管理员权限及驱动安装行为在实际执行时查证，不将候选配置视为已验证。跟踪 Actions 额度及运行时限；不在默认 PR 检查中安装驱动。测试日志、JUnit/JSON 结果、驱动安装诊断作为 Actions artifacts 保存，过滤令牌、私钥、个人路径及实际设备敏感日志。不把驱动发行二进制直接提交 Git；核实来源、再分发条款后确定获取或打包方式。

需高权限时只对受信任脚本和批准的测试项提权，不要求关闭 Secure Boot、HVCI、签名验证，不启用测试模式。不在个人主力机上通过公开仓库运行任意管理员工作流。

## 6. 人工介入原则

仅在以下情况请求用户操作：云端无法获得目标 Windows 测试环境；需要管理员审批或重启；真实 USB 硬件接线、插拔、选择目标串口；验证真实传统工具和物理信号；确定安装包签名或许可。提供单次可复制脚本或清晰操作步骤，尽量自动回收日志。

如用户已有 USB-Power-MCP，可在确认测试端口与设备绑定且断电不会影响其它设备后，用于反复断电恢复测试。不能假定每个 USB Hub 都能独立切电。

## 7. 项目治理与交付

用户原有 PortWeave 可作为公共 Windows Service、IPC、鉴权、配置、日志和 CI 的参考；先审查其已稳定实现及许可，不能假定当前已存在可复用成品。两个工程独立安装、独立发布；不强制捆绑，也不提前抽象大型共享框架。

后续目标目录：`crates/gateway-core`、`crates/virtual-port`、`crates/mcp-server`、`crates/windows-service`、`crates/gateway-cli`、`src-tauri`、`ui`、`installer`、`scripts`、`tests`、`docs`、`skills`、`third_party`。

阶段实施后维护 `docs/ARCHITECTURE.md`、`docs/UPSTREAM-AUDIT.md`、`docs/DRIVER-VALIDATION.md`、`docs/TEST-MATRIX.md`、`docs/PROGRESS.md`、`docs/HANDOFF.md`、`docs/KNOWN-ISSUES.md`、`docs/LOCAL-TEST.md`。每个阶段独立分支、PR 和测试证据；继续更新需求版本及变更记录；不把未执行、模拟测试或仅编译成功标记为真机验收通过。

## 8. 当前建项提示词（可直接交给云端 Codex）

> 创建或整理名为 Serial-MCP-Gateway 的项目文档，GitHub 仓库名及根目录统一为 serial-mcp-gateway。读取 Serial-MCP-Gateway-Requirements.md 和 Serial-MCP-Gateway-Development-Plan.md，保留文件名和内容，补齐 README 中的工程定位、当前阶段及文件索引。当前仅建立文档基线，不启动开发，不创建业务源码、CI 工作流或测试脚本，不安装任何驱动，不运行验证，不创建或推送远程仓库（除非用户另行明确授权）。工作结束后检查三个 Markdown 文件互相引用有效，给出建议 GitHub 仓库描述、初始提交信息、现有待验证事项。等待用户下达启动阶段 A 的指令。

## 9. 未来启动开发提示词（当前不要执行）

> 以需求 v0.2 和本流程为约束，启动 Serial-MCP-Gateway 阶段 A。云端优先，先审查上游固定版本和许可、签名驱动发行包，并形成上游复用矩阵；再编写最小测试 PoC 和手动触发 Windows Actions 验证脚本。自动完成可执行的驱动签名、虚拟 COM 创建、标准 API 打开、软件模拟双向透传、异常恢复和清理测试，形成证据及 GO/NO-GO/BLOCKED_ENV 结论。环境受限时先定位原因，不改变 Windows 安全配置；只在确实需要时请求用户进行本地补充验证。阶段 A 完成后停下并汇报，不擅自开发完整 UI、安装程序或进入后续阶段。所有 PR、日志和测试矩阵须准确区分通过、失败、环境阻塞及未执行项。
