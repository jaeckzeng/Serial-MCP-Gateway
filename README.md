# Serial MCP Gateway

Windows 嵌入式串口网关。服务独占一个物理 USB 串口，向 Tabby、PuTTY 等工具提供虚拟 COM，向本机 AI 提供带独立游标的 MCP。关闭管理窗口后服务继续运行。

**0.1.0 工程预览 · 仅隔离测试**。Windows Server 托管机已完成软件验证。尚未通过 Windows 10/11 客户端、真实硬件和长稳验收。安装可能短暂重启 USB 集线器，并可能要求系统重启。未经发布签名，禁止在生产主机直接部署。

## 开始

1. 先阅读[客户端验收与卸载说明](docs/LOCAL-TEST.md)。下载[已验收的 Gateway-Windows-x64](https://github.com/jaeckzeng/Serial-MCP-Gateway/actions/runs/53006538622/artifacts/18347645396)（GitHub 登录，保留 30 天），解压并核对[安装文件 SHA-256](docs/PROGRESS.md)。
2. 用当前测试账户安装。安装程序联网下载固定的 usbip-win2 发行包，校验哈希与签名。不要关闭 Secure Boot、内存完整性或签名检查。
3. 从开始菜单打开 Serial MCP Gateway，新增映射，选择具有唯一序列号的 USB 转串口、设置别名。默认 115200 8N1，AI 只读。维护界面显示虚拟 COM 后，传统工具只打开虚拟端口。
4. 复制只读 MCP 配置并妥善保管凭据。端点为 http://127.0.0.1:8765/mcp 。先调用 serial_list，后用 serial_read 读取别名对应的 RX。令牌和串口内容不得提交到仓库。

## 设计与证据

- [MCP 配置](docs/MCP.md) · [测试矩阵](docs/TEST-MATRIX.md)

- [需求基线](Serial-MCP-Gateway-Requirements.md) · [阶段计划](Serial-MCP-Gateway-Development-Plan.md)
- [架构、数据语义与 11 个 MCP 工具](docs/ARCHITECTURE.md)
- [驱动验证矩阵](docs/DRIVER-VALIDATION.md) · [当前进度和已知限制](docs/PROGRESS.md)
- [上游审查](docs/UPSTREAM-AUDIT.md) · [第三方组件](docs/THIRD_PARTY_NOTICES.md)

## 开发

Python 3.12 虚拟环境中执行以下命令。测试绑定临时回环端口，不操作真实设备。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python tests/d07.py
```

Windows 构建见 [.github/workflows/gateway.yml](.github/workflows/gateway.yml)。使用固定 SerialLoom 版本和上游 Cargo.lock，Rust 示例编译为虚拟端点子进程。普通构建不安装 USB 驱动。安装测试只在单独授权的一次性主机上执行。项目许可尚未指定，当前产物只用于工程验证。
