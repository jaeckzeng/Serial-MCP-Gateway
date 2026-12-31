# Serial-MCP-Gateway

面向 Windows 嵌入式开发的串口 MCP 网关：独占真实物理串口、向传统串口助手提供标准虚拟 COM、向 AI 工具提供 MCP 接口及独立 RingBuffer 历史读取。

**当前阶段：仅建项和需求整理，尚未开始开发。** 驱动方案、上游复用许可和 Windows 兼容性均待验证。

## 项目文档

- [项目需求规格](Serial-MCP-Gateway-Requirements.md) — 功能、架构、MCP、安全、安装及验收要求。
- [开发与验收流程](Serial-MCP-Gateway-Development-Plan.md) — 云端开发、Windows CI、驱动 PoC、本地补充测试及 Codex 提示词。

## 开发原则

采用云端开发及 GitHub Actions Windows 自动验证优先的流程；目标 Windows 客户端和真实硬件无法云端验证的部分再补充测试。首版不自行开发内核驱动，不要求关闭 Windows 安全功能。技术门槛通过后再启动完整实现。

项目许可证及实际支持列表待确认。本仓库目前仅包含建项文档，无可部署程序。
