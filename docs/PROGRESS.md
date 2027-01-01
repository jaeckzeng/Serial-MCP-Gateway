# 工程预览版进度 · 2027-01-01

## 已完成的云端验证

- [A0 上游审查](https://github.com/jaeckzeng/Serial-MCP-Gateway/pull/1) 与 [A1 Windows 验证](DRIVER-VALIDATION.md) 已合入，软件链路允许进入实现。
- [B 核心](https://github.com/jaeckzeng/Serial-MCP-Gateway/pull/4) 和 [C MCP](https://github.com/jaeckzeng/Serial-MCP-Gateway/pull/5) 已合入。Linux 本地运行 7 项单测与 SDK 集成，另运行 tests/d07.py。独立 Python 客户端并发读取、预算回绕、写权限、租约、CRLF 事务、配置冲突拒绝、重复设备绑定拒绝均通过。
- [D 服务、UI 和安装](https://github.com/jaeckzeng/Serial-MCP-Gateway/pull/6) 已合入。Windows 构建中实际创建、启动、重启、停止和删除服务，检查命名管道及未授权 HTTP 403。
- [E 集成](https://github.com/jaeckzeng/Serial-MCP-Gateway/pull/7) 针对打包后生命周期和虚拟 COM。首轮安装器退出码不能反映服务是否就绪，禁止使用旧产物 53005000300。[修复安装后的排查](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53005989617) 证明管理程序可启动，关闭不影响服务；真实 COM3 和 COM4 先后通过适配器双向收发、租约阻断和清理，每轮 4817 字节 RX、4820 字节 TX，另 2 字节按预期阻断。该测试以模拟物理后端调用生产 pump，不代表已接入 USB 转串口。

## 发布前事项

[功能验收矩阵](TEST-MATRIX.md) 记录未完成项。[客户端操作](LOCAL-TEST.md) 与 [MCP 用法](MCP.md) 单独维护。需要真实硬件、启用安全功能的 Windows 客户端、无人登录和长稳验证。工程包未经发布签名，仍须完善升级和失败回滚、最小权限以及传递依赖许可。禁止将本版本描述为生产就绪。

## 已核验的工程包

[Windows 构建 53006538622](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53006538622) 对应提交 8084540a5a51442118ebb137a650a9d8f7bfe3ba，7 项测试、D07、服务重启与安装包构建通过。[下载该产物](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53006538622/artifacts/18347645396)，需登录 GitHub，Actions 保留期 30 天。解压后的 SerialMCPGateway-0.1.0-x64.exe SHA-256 如下。

```text
E01FF1F1080A51AB14A2DB8398E889B44A4D6B66ADE2EC4D8E8678854EA2B3FC
```

[干净环境验收 53006957667](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53006957667) 使用上述哈希，安装退出码 0，未触发修复。IPC、界面启动和关闭、服务存活、COM3 和 COM4 两轮独立生命周期、双向字节比对、独占阻断、程序卸载及隔离机驱动清理通过。两轮各 RX 4817、TX 4820、dropped 0、blocked 2。完整服务使用物理设备的场景未测。旧运行 53005000300、53005947371 仅用于故障定位，不要安装。

## 双映射端到端

[已安装服务双映射验收 53007406075](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53007406075) 使用同一已核验安装包和测试提交 4241ef85fe0faa4337376dd6d6a4acba1775d445，Windows Server 2022 上再次全新安装成功。测试进程通过专用 PID 模拟两台外接 USB 转串口设备，仅测试用软件设备改变 PID，不改动驱动文件或已安装产品。通过命名管道同时启用两条映射，SCM 服务实际创建 board0 → COM7、board1 → COM8。每条映射均验证外设发送的随机数据、NUL 和 FF 字节在虚拟串口与两个独立 MCP 客户端一致，验证人工串口写入和 AI 写入抵达相应模拟设备、只读令牌写入被拒。随后清空映射、关闭适配器并卸载。未接入物理硬件。

## 0.2.0 · 2027-01-01

- [Windows 安装包构建](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53059029332) · 478569366a5e232820708b51c1bfeaebe544a84b，10 项测试通过。解压后的 SerialMCPGateway-0.2.0-x64.exe SHA-256 为 3E029C91881BFAD7DD08DE3809546959C372129E7094A5042083E5C6771D967F。
- [隔离机安装验收](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53059293774) 使用上述哈希。测试用 USB/IP CDC 模拟外设经 Windows 设备管理接口完成 COM5 → COM85 → COM5，模拟缺失序列号后使用实际枚举的 Windows 实例及位置，改号前后标识一致。并行映射指定 COM81 与自动 COM8，均通过已安装服务、虚拟口和 MCP 双向验证。未操作任何用户硬件。
- [界面测试](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53059029337) 使用 Linux 虚拟显示运行实际 Tk 控件，验证编号冲突和模拟保存。[独立演示程序](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53059029311) 已在 Windows 启动。具体交互及实测注意事项见 [PORTS.md](PORTS.md)。
- 客户端尚需确认厂商驱动行为、普通用户和拔插恢复。无序列号设备无法区分同一插口上的同型号替换件。
