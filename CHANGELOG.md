# ArcaneNexus 插件 SDK 变更记录

## Alpha 1.0 · 1.0.0-alpha.1

- Windows 工作台新增「帮助 → 检查更新」。独立安装版在官网检查版本，下载对应的 GitHub 安装程序即可原位更新。商店版在 Microsoft Store 中更新。用户单独安装的插件仍由插件管理器维护。
- 首次确认安装后，工作台自动启用新插件。继续开发时保留清单的 `id`，可通过 Agent 或插件管理器更新同一插件，保留之前的启停选择。
- 「帮助 → 关于 ArcaneNexus → 查看第三方组件与许可」可直接阅读本地许可正文。
- 示例、开发包和宿主的发行版本同步为 `1.0.0-alpha.1`。本次更新检查功能不增加插件 API。用 [SDKInfo.json](SDKInfo.json) 核对配套版本。

## Alpha 1.0 · 1.0.0-alpha

目标工作台为 Windows x64 版 ArcaneNexus `1.0.0-alpha`。开发前请用 [SDKInfo.json](SDKInfo.json) 核对工作台版本和接口版本。安装与构建步骤见 [开发包说明](README.md)。

### 工具发现与语言服务

- Python 的 `@plugin.tool` 和 C/C++ 的 [ArcaneTools.h](include/ArcaneTools.h) 支持直接登记 Agent 工具，沿用会话审批，停用自动撤销。新增 [灯光台账](examples/ShotLedger) 和 [渲染队列](examples/RenderRoutes) 两个纯工具示例。
- 新增 [Agent 工具开发规范](docs/AgentTools.md) 与 [镜头交付示例](examples/ShotDelivery)。独立的 Python MCP 服务可选用 C++ 计算库，附带本地发现、参数、确认和失败检查。菜单和页面方法的可见范围保持不变。
- [Clangd Lite](examples/ClangdLite) 展示如何通过清单登记本地语言服务。内置语言服务可通过项目会话 `/installlsp` 管理。
- [ProjectPulse](examples/ProjectPulse) 示范工作台页面、快捷键、设置与可取消任务。所有示例插件使用 1.0.0-alpha。

### Python 与 Web

- [创建和打包工具](Python/dev.py) 支持用 `new` 生成标签页与菜单示例，用 `pack` 生成可从本地安装的 `.arcplugin` 文件。纯 Python 示例需要 Python 3.10 或更高版本。
- 插件可以在标签栏的「＋」中添加 Web 页面，向帮助菜单、导航栏、项目操作区或会话输入工具区添加命令。页面通过工作台提供的 `window.arcane` 调用已登记的 Python 方法，订阅消息、查看任务进度和请求取消。编辑器可使用 [TypeScript 声明](JavaScript/arcane.d.ts)。
- Python 回调通过 `arcane.Context` 读取当前工作区的系统和子系统快照，查询已安装插件和项目路径。项目数据存放在 `.arcaneNexus/Plugins/<插件 ID>/`，停用、更新和卸载均保留该目录。
- [项目概览示例](examples/ProjectPulse) 展示如何读取文件和会话摘要、保存项目便笺、按扩展名统计文件并取消任务。插件清单可填写 `author` 和 `category` 供工作台筛选。

### C 与 C++

[基础 C 接口](include/ArcanePlugin.h) 使用 `ARCANE_PLUGIN_ABI = 1`。[Hello 示例](examples/Hello) 用 C++17 包装器发布命令，启用后可从「帮助 → SDK Hello」触发。此开发包仅提供基础原生接口，不含 WinUI 工作台扩展头文件和导入库。
