# A0 上游审查 · 2026-12-31

仅审查所列源码、许可证和安装脚本。无上游代码或驱动随仓库分发。

- [RahulP5/SerialLoom](https://github.com/RahulP5/SerialLoom/tree/4dc8fa3b93f8a1d305fc51bd9e1a21b8e058c457) @ 4dc8fa3b93f8a1d305fc51bd9e1a21b8e058c457 — MIT (LICENSE)。crates/serialloom-core/src/usbip/server.rs 的 UsbipServer、VirtualDevice 与 driver/usb/{vhci,system}.rs 的 attach、detach、com_port_for_serial 可供测试。只在临时 checkout 中构建 example，避开 UMDF、端口改名和自动安装。服务生命周期及物理串口同步自行实现。
- [vadimgrn/usbip-win2](https://github.com/vadimgrn/usbip-win2/tree/77a781eaedc7f6b6cb171a92d378dee408ad7408) @ 77a781eaedc7f6b6cb171a92d378dee408ad7408 — 开发快照仅作索引。测试固定下述发行标签。使用 UDE 和 filter，不修改二进制。
- [qarnet/serial-mcp](https://github.com/qarnet/serial-mcp/tree/f40d3af229dea28b22e36541c6de4a6135f9cd3b) @ f40d3af229dea28b22e36541c6de4a6135f9cd3b — MIT (LICENSE)。src/main.rs 使用 rmcp Streamable HTTP 和 CaptureStore。仅参考会话设计，不启动第二个串口读者。
- [wuyan19/serial-studio](https://github.com/wuyan19/serial-studio/tree/fcd1f3be1e885ab833948d3ddc1a80e46e5be035) @ fcd1f3be1e885ab833948d3ddc1a80e46e5be035 — MIT (LICENSE)。crates/server/src/lib.rs 共用 axum 路由及状态，参考无界面宿主分离，排除脚本和 UI。
- [jaeckzeng/PortWeave](https://github.com/jaeckzeng/PortWeave/tree/54733ab619b728eae76dd9fdeb7bff3bf9a17ab9) @ 54733ab619b728eae76dd9fdeb7bff3bf9a17ab9 — 未确认许可。.github/workflows/ci.yml 有双平台矩阵，未确认稳定服务模块。仅借鉴流程。
 
## A1 输入

[usbip-win2 v.0.9.8.1](https://github.com/vadimgrn/usbip-win2/tree/55e1fa7f0c2157017b02dc1f3236e98169a535e4) @ 55e1fa7f0c2157017b02dc1f3236e98169a535e4。该标签 LICENSE.txt 为 BSD-2-Clause。源码须保留版权、条件和免责声明，二进制再分发须在文档或随附材料中复制以上内容。MIT 组件分发须保留版权和许可声明。完整安装包内第三方组件、传递依赖及 SBOM 尚未审完，禁止据此认定可打包发布。com0com 暂不选用。

SerialLoom scripts/fetch-usbip-win2.ps1 固定 USBip-0.9.8.1-x64.exe SHA256 38cad6d4432b52d5bb9409d9ad03b72fdffc4ada4cd3a48fbeca1a2752a8518a。此值来自参考脚本，非实测。上游提示安装会重启 USB Hub，限一次性托管机。独立比对 GitHub release digest、验证驱动签名及实际加载，不能用 README 代替。无测试签名模式或安全降级。
