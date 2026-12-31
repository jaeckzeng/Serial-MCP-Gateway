# A1 驱动验证记录 · 2026-12-31

**BLOCKED_ENV（执行入口受限）**。当前工具能提交分支、读运行日志，不能发起 workflow_dispatch。手动工作流尚未进入默认分支。无驱动加载失败证据，暂不进入 B。

## 证据与复现

- [Windows 编译 #4](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/52974654630) · c8b7436。PowerShell 解析脚本并执行 scripts/build-probe.ps1，Rust 1.95.0、锁定 Cargo.lock，构建 serialloom-core 0.5.2 的 gateway_probe 示例成功。构建提示缺少 SerialLoom 自有 UMDF 驱动包，本例走 usbip-win2，不调用该安装入口。
- [只读预检 #1](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/52974781220) · 7eac609。执行 ./scripts/validate-driver.ps1 -Install false。driver-evidence 保留 14 天。Windows Server 2022 Datacenter 20348 AMD64，管理员，Secure Boot false，SecurityServicesRunning [0]，已有 USBip 驱动包 0。未修改安全设置。
- USBip-0.9.8.1-x64.exe 实测 SHA-256 为 38cad6d4432b52d5bb9409d9ad03b72fdffc4ada4cd3a48fbeca1a2752a8518a，与 [A0 固定值](UPSTREAM-AUDIT.md) 及 GitHub release digest 一致。安装程序 Authenticode 为 Valid。未执行 EXE。

| ID | 状态 | 证据或待验证事项 |
|---|---|---|
| D01 | PASS | 只读预检记录主机、权限、设备数量及安全基线 |
| D02 | NOT_RUN（安装部分） | 来源、安装包哈希和安装程序签名 PASS。待查 UDE/filter 的 SYS、CAT 签名和 PnP 加载 |
| D03 | NOT_RUN | 两次创建、按序列号枚举、打开。普通用户另测 |
| D04 | NOT_RUN | 双向 1/2/63/64/65/511/4096 字节，逐字节比较与哈希 |
| D05 | NOT_RUN | 对照 8N1、三档速率及 DTR/RTS。BREAK 仅记录 API，端点行为另测 |
| D06 | NOT_RUN | 重复开关和延迟读已编写。异常杀进程恢复未覆盖 |
| D07 | NOT_RUN | RingBuffer 和 MCP 尚未实现 |
| D08 | NOT_RUN | 等待安装、卸载和重装，失败注入另测 |
| D09 | BLOCKED_ENV | 需启用 Secure Boot 和 HVCI 的 Windows 客户端，含重启和无人登录 |
| D10 | NOT_RUN | 未接入或操作物理设备 |

## 下一轮

审查并按顺序合入 A0、A1，确保 A1 最终面向 main。Actions → Windows driver validation → Run workflow，选 main 并勾选 install。只用一次性托管机，不在个人设备运行。先核对环境和安装包，安装后核对签名，测试两轮设备生命周期，最后卸载、重装及复查。若遇重启、共享设备或状态不明则保留诊断，丢弃虚拟机，不强删驱动。下载 driver-evidence 后按项目流程逐项更新。流水线成功仍需复核 D05 和未覆盖项。
