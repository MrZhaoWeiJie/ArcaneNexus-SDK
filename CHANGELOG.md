# ArcaneNexus 工作台与插件 SDK 更新记录

[简体中文](README.md) · [English](README.en.md)

| 版本 · Version | 主要变化 · Highlights | 插件升级 · Compatibility |
| --- | --- | --- |
| 1.0.0-alpha.3 · 2026-12-30 | 项目文件与标签页操作 · Project resources and tab actions | 新能力按需使用，原生页面 C 接口 V1 · Optional APIs |
| 1.0.0-alpha.2 · 2026-12-29 | 多页批注、悬浮审批和统一 SDK · Tab-aware annotations and a unified SDK | WinUI ABI 3 → 6，基础 C ABI 1 · Rebuild older WinUI page plugins |
| 1.0.0-alpha.1 · 2026-12-25 | 检查更新、插件安装与启停 · Update checks and plugin activation | 沿用插件 ID · Keep the plugin ID |
| 1.0.0-alpha · 2026-12-25 | 首个 Windows 测试版 · First Windows preview | 初始 SDK · Initial SDK |

## 1.0.0-alpha.3 · 2026-12-30

**新增**　获准的插件工具通过同一[资源服务](docs/StableAPI.md)搜索正文、按多个后缀查找文件、批量读写并交接附件。功能页可订阅文件树变更。Web 和原生功能页可以[声明业务操作](docs/AgentTools.md)，让 Agent 读取页面状态并操作指定实例。

**解决的问题**　普通功能页可以按页面实例提供操作回调，接管或重新挂载后旧回执失效。两个会话编辑同一文件时，后保存的一方若仍使用旧版本号会得到冲突提示。Windows 高 DPI 下的画布偏移和模型裁切已修正，画布和模型预览支持 GPU 直接呈现。

**隐私**　Windows 客户端与鸿蒙内部版已取消使用时长统计。

**插件开发**　随附的七个原生插件都通过[公开 C 接口](docs/NativePages.md)与工作台通信。原生页面可选接收挂载、状态、接管和关闭通知。耗时操作可以异步回复，页面重建后旧回执失效。

**Plugin development**　All seven bundled native plugins use public C interfaces with the workbench. Native tabs can opt in to lifecycle notifications and asynchronous replies. An operation cannot target a replacement mount.

**兼容性**　基础 C ABI 1、已有工作台 C++ ABI 6 保留。新原生页面使用可选的 C 接口 V1。旧宿主可能不提供新能力，请在调用前查询。应用、插件、SDK 的发行号可分别变化。Windows x64 提供安装版和免安装版，鸿蒙客户端暂不公开。

**English** · Authorized plugin tools can search project files, update them with version checks and exchange attachments. Views can watch the file tree and declare their own actions. A stale save cannot silently overwrite a newer edit. A reply from a retired page cannot target a replacement tab. Check for the optional resource and native-page interfaces before use. The base C ABI stays at 1 and the existing workbench C++ ABI stays at 6.

Windows now supports GPU presentation for canvases and model previews and fixes misaligned or cropped previews at high display scaling. Usage duration tracking has been removed. The Windows x64 installer and portable ZIP are public. The HarmonyOS client remains internal.

### 开发示例 · Examples

Windows 进程内插件可用公开打包工具保留独立启动参数。统一 SDK 随附图形工作室的源码和打包命令。

The packer accepts standalone launch settings for in-process Windows plugins. The unified SDK includes the Graphics Studio sources and packaging instructions.

- 以 [Hello ArcaneNexus](examples/README.md) 取代模拟交付和队列示例。用一个色板了解页面注册、原生图形、批注回跳与三种语言的工具调用。历史发布附件保持原样。
- Windows 原生模板生成 HelloWinUI 工程，已有工程继续使用自己的入口文件和 ID。

## Alpha 1.0 · 1.0.0-alpha.2

**解决的问题**　同一文件打开多个视图后，批注可按原实例、选区和版本定位。工作页内即可审批，减少在主会话和当前视图之间切换。

**English** · Open several files in one request. Each annotation retains its original tab, selection and content version. Approve actions in the floating conversation. The Windows installer, portable ZIP and cross-platform SDK are available. WinUI page plugins built against ABI 3 need a rebuild for ABI 6. The base C ABI remains at 1.

- **原生页面需要重编。** Windows 的 WinUI 原生页面从 ABI 3 升为 ABI 6，鸿蒙 ArkUI 原生页面使用 ABI 6。请按目标平台选用对应的原生 SDK、工具链和运行库。基础 C ABI 保持为 1。
- [工作标签页](docs/AgentTools.md)支持按插件、作用域和入口查询。打开请求接受 `items` 和每项的 `paths` 数组。请按逐项回执中的 `page_instance_id` 操作，文件名与标签标题只用于显示。
- 插件可以公开当前页的 `metadata`。批注保留来源标签、选区、内容版本和插件定义的 `payload`。工作台可在页面内展示审批和手动接管。
- 图形工作室的 `scene` 入口显示为「模型预览器」。2D 画布和模型预览器可将当前画面保存为 PNG。
- Windows x64 提供安装版和免安装 ZIP。后者解压到可写目录运行，个人数据沿用原位置。鸿蒙客户端继续内部测试。
- [统一跨平台 SDK](docs/NativePages.md) 合并了通用接口、WinUI 和 ArkUI 的 Release 链接库、开发 Skill、图形工作室源码与三个示例包。原标签和 Windows 安装程序保持不变。
- Windows、鸿蒙和外部 Agent 共用[插件开发 Skill](skills/arcane-plugin-development/SKILL.md)和[接口示例](skills/arcane-plugin-development/references/interfaces.md)。在统一 SDK 根目录创建 WinUI 或 ArkUI 工程，分别使用 `Native/Windows` 或 `Native/HarmonyOS` 下的接口和目标工具链。
- [创建和打包工具](arcanenexusdev.py) 的 `new` 命令改为 `new <新目录> [--name <显示名称>]`，创建时自动生成插件 ID，省略显示名称时采用目录名。`pack` 和升级保留清单中的 ID。必须指定 `--language python|ts|cpp` 和 `--platform windows|harmonyos|both`。取值不区分大小写，也可使用 `--lang`、`typescript` 和 `c++`。Python 模板提供 Web 标签页和帮助菜单，TypeScript 和 C++ 模板提供 Agent 可调用的 `hello` 问候工具。
- 选择 `both` 时，Python 或 TypeScript 插件可用一个包支持双端。C++ 工程按目标平台和架构分别构建和打包，CMake 自动生成单平台清单。鸿蒙原生库需按设备要求另行签名。

## Alpha 1.0 · 1.0.0-alpha.1

**解决的问题**　用户可以在工作台内检查新版本。更新已停用的插件时会保留原先的选择。

**English** · Check for updates from the Help menu. Updating a plugin keeps its existing activation choice and identity. The update checker requires no new plugin interface.

- Windows 工作台新增「帮助 → 检查更新」。独立安装版在官网检查版本，下载对应的 GitHub 安装程序即可原位更新。商店版在 Microsoft Store 中更新。用户单独安装的插件仍由插件管理器维护。
- 首次确认安装后，工作台自动启用新插件。继续开发时保留清单的 `id`，可通过 Agent 或插件管理器更新同一插件，保留之前的启停选择。
- 「帮助 → 关于 ArcaneNexus → 查看第三方组件与许可」可直接阅读本地许可正文。
- 示例、开发包和宿主的发行版本同步为 `1.0.0-alpha.1`。本次更新检查功能不增加插件 API。用 [SDKInfo.json](SDKInfo.json) 核对配套版本。

## Alpha 1.0 · 1.0.0-alpha

**English** · The first Windows preview introduced a project workspace, file handlers and plugin tools for agents.

目标工作台为 Windows x64 版 ArcaneNexus `1.0.0-alpha`。开发前请用 [SDKInfo.json](SDKInfo.json) 核对工作台版本和接口版本。安装与构建步骤见 [开发包说明](README.md)。

### 工具发现与语言服务

- Python 的 `@plugin.tool` 和 C/C++ 的 [ArcaneTools.h](include/ArcaneTools.h) 支持直接登记 Agent 工具，沿用会话审批，停用自动撤销。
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
