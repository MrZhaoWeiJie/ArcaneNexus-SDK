# ArcaneNexus 插件 SDK 变更记录

## Alpha 1.0 · 1.0.0-alpha.2

- **原生页面需要重编。** Windows 的 WinUI 原生页面从 ABI 3 升为 ABI 6，鸿蒙 ArkUI 原生页面使用 ABI 6。请按目标平台选用对应的原生 SDK、工具链和运行库。基础 C ABI 保持为 1。
- [工作标签页](docs/AgentTools.md)支持按插件、作用域和入口查询。打开请求接受 `items` 和每项的 `paths` 数组。请按逐项回执中的 `page_instance_id` 操作，文件名与标签标题只用于显示。
- 插件可以公开当前页的 `metadata`。批注保留来源标签、选区、内容版本和插件定义的 `payload`。工作台可在页面内展示审批和手动接管。
- 图形工作室的 `scene` 入口显示为「模型预览器」。2D 画布和模型预览器可将当前画面保存为 PNG。
- 补充鸿蒙 ArkUI 原生 SDK，提供正式版 Native SDK `26.0.1.130` 对应的 ARM64 和 x86_64 链接库。双端原生开发包只公开 Release。鸿蒙客户端继续内部测试。
- 仓库 main 分支新增 NativeCard 和 ShotCards 工程模板。详见[双端独立编译与打包](docs/NativePages.md)。原始标签和 Windows 发布附件保持不变。
- 基础 SDK 和两个原生 SDK 共用[插件开发 Skill](skills/arcane-plugin-development/SKILL.md)和[接口示例](skills/arcane-plugin-development/references/interfaces.md)。外部 Agent 可独立创建和打包插件。两个原生包均可创建 WinUI 和 ArkUI 工程，编译时使用目标平台的工具链和库。
- [创建和打包工具](arcanenexusdev.py) 的 `new` 命令改为 `new <新目录> [--name <显示名称>]`，创建时自动生成插件 ID，省略显示名称时采用目录名。`pack` 和升级保留清单中的 ID。必须指定 `--language python|ts|cpp` 和 `--platform windows|harmonyos|both`。取值不区分大小写，也可使用 `--lang`、`typescript` 和 `c++`。Python 模板提供 Web 标签页和帮助菜单，TypeScript 和 C++ 模板提供 Agent 可调用的 `hello` 问候工具。
- 选择 `both` 时，Python 或 TypeScript 插件可用一个包支持双端。C++ 工程按目标平台和架构分别构建和打包，CMake 自动生成单平台清单。鸿蒙原生库需按设备要求另行签名。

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

- [创建和打包工具](arcanenexusdev.py) 支持用 `new` 生成标签页与菜单示例，用 `pack` 生成可从本地安装的 `.arcplugin` 文件。纯 Python 示例需要 Python 3.10 或更高版本。
- 插件可以在标签栏的「＋」中添加 Web 页面，向帮助菜单、导航栏、项目操作区或会话输入工具区添加命令。页面通过工作台提供的 `window.arcane` 调用已登记的 Python 方法，订阅消息、查看任务进度和请求取消。编辑器可使用 [TypeScript 声明](JavaScript/arcane.d.ts)。
- Python 回调通过 `arcane.Context` 读取当前工作区的系统和子系统快照，查询已安装插件和项目路径。项目数据存放在 `.arcaneNexus/Plugins/<插件 ID>/`，停用、更新和卸载均保留该目录。
- [项目概览示例](examples/ProjectPulse) 展示如何读取文件和会话摘要、保存项目便笺、按扩展名统计文件并取消任务。插件清单可填写 `author` 和 `category` 供工作台筛选。

### C 与 C++

[基础 C 接口](include/ArcanePlugin.h) 使用 `ARCANE_PLUGIN_ABI = 1`。[Hello 示例](examples/Hello) 用 C++17 包装器发布命令，启用后可从「帮助 → SDK Hello」触发。此开发包仅提供基础原生接口，不含 WinUI 工作台扩展头文件和导入库。
