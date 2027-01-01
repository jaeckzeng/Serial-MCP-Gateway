# Windows x64 客户端验收

仅在隔离测试机或有快照的 VM 上测试。安装 usbip-win2 可能短暂重启 USB 集线器。先停止刷机和存储写入，断开敏感 USB 设备。不要关闭 Secure Boot、内存完整性或驱动签名验证。测试版安装器未经发布者签名，如策略不允许请停止。

1. 下载 Actions 中的 Gateway-Windows-x64，解压后比对 Get-FileHash 的 SHA-256 与运行日志。运行安装器，允许其联网获取固定的 USBip 0.9.8.1。若提示重启，保存工作并重启。已有其他版本驱动时不要强制卸载。
2. 记录 winver、Windows 安全中心的内存完整性状态和 msinfo32 的安全启动状态。检查设备管理器的 USBip 3.X Emulated Host Controller 与服务 SerialMCPGateway。首次不要接生产设备。
3. 接入带唯一序列号的空闲 USB 转串口。仅在确认电平和针脚后对未接目标板的适配器做 TX/RX 自环。新增映射，核对物理 COM 和 VID、PID、序列号，设置 115200 8N1、AI 只读。记下新生成的虚拟 COM。关闭管理界面，用普通用户的 Tabby、PuTTY、SSCOM 依次打开虚拟 COM，发送已知字节，检查回环与状态。
4. 在界面复制只读 MCP 配置，按客户端要求保存到本机私有配置，避免提交带凭据的文件。通过 serial_list 和 serial_read 验证两个独立客户端。只读写入应被拒。仅对自环板切换共享或租约测试。结束后恢复只读，清空剪贴板。
5. 以 115200 和 921600 各双向测试 30 分钟，记录哈希、阻断与丢失。再测试并行映射、拔插 20 次、服务重启、系统重启前后及无人登录状态、24 小时运行与延迟。分别记录 FT232R、CH340、CP210x 的唯一标识情况。无序列号设备按[位置绑定与改号清单](PORTS.md)另测。
6. 卸载前先停用并删除实验映射。当前保留 ProgramData 中的配置及密钥、可能共享的 USBip 驱动和 Windows 记忆的 COM 编号。确定没有其他用户后才可从系统已安装应用中单独卸载 USBip。不要上传 access.json、原始串口业务数据或包含令牌的截图。

反馈请包含系统版本、适配器类型、步骤、期望、实际、错误码及脱敏日志。不要把未执行项目标为通过。

### 只读诊断脚本

仓库 scripts/validate-local.ps1 不安装驱动、不打开 COM、不请求访问令牌、不触发重启。检查使用默认端口 8765。在 PowerShell 中从仓库根目录运行，若组织策略阻止脚本，请保留现有策略并使用上面的手动检查。

```powershell
.\scripts\validate-local.ps1 -Phase BeforeRestart
```

自行安全重启后，再执行以下命令。

```powershell
.\scripts\validate-local.ps1 -Phase AfterRestart
```

报告写入“文档”下的 SerialGatewayChecks 目录。预期重启时间变化、服务 Running / Auto、控制器状态正常、匿名访问 HTTP 403。非管理员可能无法读取安全启动状态，此时报告 unknown。此脚本不能验证无人登录期间的真实数据传输。
