# Windows 工程预览版 0.2.0

服务由 SCM 管理。当前以 LocalSystem 运行，Windows 最小权限账户尚待验证。管理界面通过仅本机的命名管道传输 JSON，按安装身份和管理员组设置 ACL，双向挑战应答使用独立 IPC 密钥。配置与凭据保存在 ProgramData 下的 SerialMCPGateway。以其他管理员身份代为安装时，普通用户未自动获得访问权。

## 数据路径

每个启用映射有独立 Python 工作线程，pySerial 独占一个 USB 串口。根据 VID、PID 和序列号或 Windows 设备实例及位置重新枚举，找不到或出现多个相同标识时停止打开，每两秒重试。无序列号设备随插口绑定，同款替换件无法辨认。不要在已接入同标识克隆设备时绑定。

每个映射启动一个 Rust 子进程 gateway_bridge.exe。它使用固定版本的 SerialLoom core 开启 127.0.0.1 USB/IP 服务，通过 usbip-win2 的 VHCI 控制器挂载 CDC，Windows usbser 先自动分配 COM，指定编号时通过非强制 ComDB 申请并回读核验。稳定序列号保存在配置中。虚拟端口格式不会自动改变真实串口的设置。首次打开之前没有历史回放。

物理 RX 先进入每映射 16 MiB 的字节环，再经 64 块有界队列转至虚拟端点。队列满时计数并断开映射。进程间断开或虚拟客户端未读时不能给出所有丢字节的精确数目。TX 在写调用期间互斥，繁忙时最多等待 500 ms，部分写入或异常不自动重发。只承诺单次提交互斥，尚未实现严格 FIFO。每个映射最多缓存 1024 条 TX 审计元数据，未持久化原始内容。

## 接口

- MCP 使用 Python 官方 SDK、Uvicorn 和 Streamable HTTP，默认仅 http://127.0.0.1:8765/mcp 。Host 必须匹配，拒绝带 Origin 的浏览器请求。工具通过 alias 指定映射。管理操作仅在桌面界面开放。
- serial_list、serial_status、serial_bridge_status 提供连接代次、实际配置、阻断和丢失计数。
- serial_read 返回 epoch、oldest_seq、next_seq、lost_bytes、truncated。增量读取回传 epoch、cursor=next_seq。原始载荷建议 base64 或 hex。单页上限 16384 字节。serial_tail 支持限字节后截取行。
- serial_search、serial_wait_for 只支持字面串。默认从当前最旧位置搜索，最长等待 30 秒。字面量上限 4096 字节。精确二进制匹配用 hex。
- serial_acquire / serial_release 控制临时独占，默认 30 秒，单次最长 120 秒。serial_write 支持 utf-8、gbk、hex、base64。serial_execute 需有效租约，默认在命令后加 CRLF，使用发送前水位搜索响应，异步日志也可能命中。部分发送和超时必须人工核对，禁止盲目重试。写令牌是共享能力，租约 ID 是持有者凭证，请勿转发。
- 默认 AI 只读。共享模式允许一次一笔发送，人工独占阻断 AI 写入，租约模式要求 AI 每次写入携带有效租约。重要传输前停止第三方串口工具，并核对阻断计数。尚未验证固件烧录、硬件流控和控制线，勿用于生产设备升级。

## 工程取舍

为尽快在 Windows 做端到端实测，使用 Rust CDC 适配器、Python 服务和 Tk 管理程序、Inno Setup。与最初建议的全 Rust/Tauri/Svelte 技术栈不同。项目许可证和完整依赖再分发仍待确认。
