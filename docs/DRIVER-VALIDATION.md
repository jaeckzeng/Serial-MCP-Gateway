# 驱动验证 · 2027-01-01

**云端软件链路 GO。Windows 客户端、重启与物理串口验收待补。** 上游见 [审查记录](UPSTREAM-AUDIT.md)。

| ID | 状态 | 证据与边界 |
|---|---|---|
| D01 | PASS | [预检](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/52974781220) Windows Server 2022 Datacenter 20348 AMD64，管理员，Secure Boot false，SecurityServicesRunning [0]，已有 USBip 包 0 |
| D02 | PASS，重启待测 | 安装程序、驱动 SYS 和 CAT 签名通过。USBip-0.9.8.1-x64.exe SHA-256 为 38cad6d4432b52d5bb9409d9ad03b72fdffc4ada4cd3a48fbeca1a2752a8518a。安装返回 3010，设备状态 OK，VHCI 可访问 |
| D03 | PASS，限管理员 | 两次创建并打开 COM3，设备先后存在。双映射在 E 阶段通过（见进度），普通用户仍待测 |
| D04 | PASS | 两个生命周期，每轮四次打开、七种长度，合计 56 组双向逐字节及 SHA-256 比对 |
| D05 | FAIL，部分能力 | 9600、115200、57600，8N1 与请求一致。控制线请求 DTR + RTS，但采样值含 1，两位未全部置位。BREAK 仅 API 返回正常。不得宣称硬件信号同步 |
| D06 | PASS，部分覆盖 | 反复打开、延迟读、移除通过。进程强杀及长稳未执行 |
| D07 | PASS，模拟 | [服务与 SDK 构建](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53005000300)，独立游标、缓冲溢出、发送仲裁、令牌与权限 |
| D08 | PASS，部分覆盖 | 两轮安装、卸载和清理成功。安装中断、系统重启和全部失败回滚未覆盖 |
| D09 | BLOCKED_ENV | 托管 Server 缺少启用安全启动和 HVCI 的 Windows 10/11 客户端环境 |
| D10 | NOT_RUN | 未接入用户设备，见[客户端清单](LOCAL-TEST.md) |

[第一次安装](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/52975964176) 遇 3010 后按旧脚本中止，成功清理。[第二次安装](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53003836604) 使用 f42a0c258a9e393dc8fae6984e12765b03a7a374 的 scripts/validate-driver.ps1 -Install true，在隔离机上独立检查正在运行的控制器状态，未重启或修改安全设置。重测可在默认分支手动运行 Windows driver validation 并选择 install。仅限一次性云端主机，禁止将 CI 安装脚本直接用于个人系统。
