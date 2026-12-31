# 玄枢 ArcaneNexus · 桌面 AI 工作台与 Windows、鸿蒙插件 SDK

**简体中文** · [English](README.en.md)

**[Microsoft Store 免费安装](https://apps.microsoft.com/detail/9N6RLVV6TJZV?hl=zh-CN)　·　[版本更新与兼容说明](CHANGELOG.md)　·　[下载 Windows 预发布版和 SDK](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases)　·　[原生插件快速开始](docs/NativePages.md)　·　[官网](https://arcanenexus.cn/)　·　[插件示例](examples/README.md)　·　[开发指南](docs/StableAPI.md)　·　[MITNC-1.0](LICENSE)**

**玄枢是免费的桌面 AI 工作台。** 你可以把一个函数注册给 Agent，也可以把整套工作界面接进来，让用户在原处查看结果、继续提要求或随时接手。

**[▶ 在 B 站观看 alpha.3 演示 · 1 分 12 秒](https://www.bilibili.com/video/BV1QR2DzhEzi/)**　GPT 自己找到了极光着色器，在 2D 画布里把极光调成冰蓝色，流速提高到原来的三倍。新版工作台还直接加载了 alpha.2 的图形工作室和浏览器插件，两款都无需重新编译。

[![玄枢免费 AI 工作台已上架微软商店，点击在 B 站观看 alpha.3 演示](docs/screenshots/tour-zh.jpg)](https://www.bilibili.com/video/BV1QR2DzhEzi/)

**1.0.0-alpha.3**　Windows x64 客户端可下载。Windows WinUI 和鸿蒙 ArkUI 插件均可独立开发、编译和打包。鸿蒙客户端仍在内部测试。

**从示例开始**　[Hello ArcaneNexus](examples/README.md) 展示原生页面、Web 绘制和批注回跳。原生示例使用 alpha.3 新增的 [页面 C 接口 V1](docs/NativePages.md)，原版 alpha.2 客户端和 SDK 不含此入口。面向 alpha.2 发布插件请用其原版 SDK。

## 同一个文件开了两次，Agent 怎么知道要改哪一页？

用户说“第一个视口留着对照，只调整第二个的光照”。两个视口的文件路径完全相同，用户还可能在操作途中切换标签。

玄枢为每个工作标签分配独立的 `page_instance_id`。插件用它定位目标，向会话发布这个视口的相关状态。用户提交批注时，工作台保留来源页面、选区和版本。你可以在批注的 `payload` 里用自己的 JSON 结构描述专业对象，并定义如何定位、读取或修改它。切换标签不会改变批注的指向。

| 你想做什么 | 从哪里开始 |
| --- | --- |
| 把已有函数交给 Agent | 用 Python、TypeScript 或 C++ 声明参数和工具回调。参考[同一项查询的三种实现](examples/README.md) |
| 让用户在页面上选择，再交给 Agent | 看 [ProjectPulse](examples/ProjectPulse/Web/main.js) 如何发布页面状态，再看 [FileNotes](examples/FileNotes/page.html) 如何提交选区、回跳和响应页面操作 |
| 嵌入原生界面 | 按照[原生指南](docs/NativePages.md)构建 [WinUI 合成图形](examples/HelloArcaneNexus/Windows/HelloWinUI.cpp) 或 [ArkUI 工作标签](examples/HelloArcaneNexus/HarmonyOS/Card.cpp) |

进程内 C++ 插件可以通过函数调用与宿主交互。独立进程插件和 Web 页面使用 SDK 提供的通信通道。只为接入 Agent，无需另起本地服务。连接外部软件时，仍可沿用它已有的接口。

**使用独立 SDK 和对应工具链即可开发、打包。** 运行 `python arcanenexusdev.py help new` 查看可选语言、平台和模板，或把 SDK 目录和[插件开发 Skill](skills/arcane-plugin-development/SKILL.md)交给编程 Agent。安装和实际交互需要相应版本的客户端。

从 alpha.1 升级时，使用 ABI 3 的 WinUI 页面插件需要重新编译。基础 C ABI 保持为 1。

**第一次使用**　用 `/createplugin` 描述你要的工具。下方有一条可直接发给 Agent 的需求、安装方法、7 个随附插件和 16 类扩展入口。中英文图文介绍见[官网](https://arcanenexus.cn/)的「功能」和「开发者」。

## 平台与下载

**Windows 用户可以从 Microsoft Store 免费安装玄枢。** 请核对发布者为 MrZhaoWeiJie。商店版由微软签名并通过商店更新。GitHub 预发布版单独发布，两个渠道的版本可能不同。

| 选择下载 | 用途 |
| --- | --- |
| [Microsoft Store 商店版](https://apps.microsoft.com/detail/9N6RLVV6TJZV?hl=zh-CN) | 由商店安装和更新，适合日常使用 |
| [Windows x64 安装版](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.3/ArcaneNexus-1.0.0-alpha.3-Windows-x64-Setup.exe) | 常规安装、创建快捷方式和原位升级 |
| [Windows x64 免安装 ZIP](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.3/ArcaneNexus-1.0.0-alpha.3-Windows-x64-Portable.zip) | 解压到新的可写文件夹后运行 `ArcaneNexus.exe`，数据仍保存在用户和项目目录 |
| [跨平台插件 SDK](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.3/ArcaneNexus-1.0.0-alpha.3-SDK.zip) | Windows 和鸿蒙共用一个开发包，含两端 Release 接口、示例、Skill 和打包工具 |

**只需要运行工作台时**，可选商店版、GitHub 安装版或免安装 ZIP。需要测试 alpha.3 新接口时，请核对宿主版本，或直接下载上表中的 GitHub 预发布版。升级免安装版请先退出工作台，把新版解压到新的文件夹。免安装版不会把个人设置、凭据和历史会话随程序目录迁移。鸿蒙客户端仍在内部测试。

**开发插件时**，把统一 SDK 解压到 `SDK/`。在根目录运行 `python arcanenexusdev.py help new`。WinUI 的配套构建文件在 `Native/Windows/`，ArkUI 的在 `Native/HarmonyOS/`。脚本、Web 页面和普通 C 接口继续使用根目录。运行原生页面需要对应的客户端和设备权限。

可用 `Get-FileHash -Algorithm SHA256 -LiteralPath .\文件名` 和 GitHub 发布页上同名文件的摘要核对下载。SDK 内含逐文件校验清单 `MANIFEST.sha256`。

GitHub 上的 Windows 安装程序尚未进行代码签名，系统可能提示未知发布者或阻止运行。GitHub 自动生成的 Source code 只包含标签对应的仓库源码，开发原生插件请下载上表中的完整 SDK。

**更新工作台**　从 `1.0.0-alpha.1` 开始，独立安装版每天自动检查一次，也可在「帮助 → 检查更新」手动查询或关闭自动检查。找到新版后，前往 GitHub 下载对应版本，保存工作、退出玄枢并断开浏览器连接，直接运行新版安装程序。无需先卸载。`1.0.0-alpha` 用户第一次升级需手动下载。Microsoft Store 安装版通过商店更新。

**升级兼容**　新页面可查询 `arcane.page.native/1`，插件和宿主只交换 C 函数表、原生控件句柄与 JSON。常规客户端更新保留这份契约。alpha.2 的 C++ 页面仍按各自的 ABI 6 和完整指纹加载。依赖、架构、系统签名要求或接口发生重大变化时，可能需要升级插件。

## 连接模型

- **ChatGPT 订阅登录**　打开「设置 → 订阅授权 → ChatGPT」，按提示在系统浏览器中登录并授权连接 Codex。可用模型和额度取决于你的账号权益。
- **自定义 API**　打开「设置 → API 连接 → ＋ 添加连接」，选择「自定义连接」，按服务商要求填写请求地址、协议和模型，按需填写 API 密钥，然后保存连接。

本地工作区可以离线使用。工作台不附带模型账号或调用额度，API 费用由你选择的服务商另行计算。

## 让 Agent 开发插件

以下步骤对应本目录的 SDK。安装插件前，请用 [SDKInfo.json](SDKInfo.json) 中的 `hostVersion` 核对工作台版本。

把 [插件开发 Skill](skills/arcane-plugin-development/SKILL.md) 和 SDK 根目录交给外部编程 Agent 即可开始。也可直接要求它读取该文件和[接口调用示例](skills/arcane-plugin-development/references/interfaces.md)。开发机和目标系统可以不同，创建工程时按交付目标选择平台。编写与打包不要求安装工作台。

例如，可以直接把下面的需求交给外部 Agent。

> 请先读 `skills/arcane-plugin-development/SKILL.md`，参考 Hello ArcaneNexus，为 Windows 和鸿蒙开发 Python 颜色转换工具。检查 RGB 整数 255 能否转换为 `#0000FF`。交付工程和 `.arcplugin`，不用安装。

解压统一 SDK 后，也可以把下面的鸿蒙开发任务交给 Agent。

> 参考 Hello ArcaneNexus 做一个鸿蒙原生工作标签，显示当前颜色，支持切换和批注。给我工程和 ARM64 插件包，先不安装。

在 Windows 或鸿蒙工作台的项目主会话里，输入 **`/createplugin`**，空一格后写需求。也可以先输入 `/`，选择「开发并安装或更新插件」。选中命令只会填入草稿，发送后才开始。

**准备工作**　把统一 SDK 解压到可信项目中的 `SDK/`，确认能打开 [ProjectPulse](examples/ProjectPulse/) 示例。准备 Python 3.10 或更新版本，连接可用模型，启用内置工具。该命令需要「完全访问」工具权限，具体操作仍按审批设置执行。

默认情况下，Agent 在验证通过后会发起安装或更新请求。确认来源和权限后，新插件会自动启用。下面的例子特意要求先不安装，方便你检查代码。想一步完成，可以去掉最后的「先不安装」。

**第一条消息，开发和检查**

```text
/createplugin 参考 SDK/examples/ProjectPulse，用 Python 和 Web 做一个中英文文件统计页。从导航栏打开，按扩展名统计当前项目的文件，按 F8 刷新。只读项目文件，验证后打包到 build/FileStats.arcplugin，先不安装。
```

工作台会提示 Agent 阅读内置的 `arcane-plugin-development` 指南。Agent 在项目内使用配套 SDK 和本机工具编写、构建、检查插件。先看源代码、实际工具回执和输出文件。若缺少依赖，请先按报告补齐。仅装工作台并不包含完整的开发示例。

**第二条消息，确认包已生成后再安装**

```text
/installplugin build/FileStats.arcplugin
```

这里用项目相对路径。从 `1.0.0-alpha.1` 开始，确认安装后新插件会自动启用。`1.0.0-alpha` 用户需在「设置 → 插件管理」手动启用。打开统计页，新增一个测试文件再按 F8，核对计数和两种语言。停用后检查导航和快捷键是否撤回。

**更新同一个插件**　让 Agent 保留清单里的 `id`，修改后重新打包并申请更新。也可以在「设置 → 插件管理」找到原插件，选择「⋯ → 从本地更新」并选中新包。版本号和包名都可以改变，无需先卸载。更新会保留启用或停用状态。「重新加载」只会重新读取已经安装的副本。

已有脚本只需要给 Agent 调用时，先看 [HelloArcaneNexus](examples/HelloArcaneNexus/main.py)。只需要独立服务时，参考 [MCP 接入说明](docs/AgentTools.md) 和 `/createmcp`。上述斜杠命令属于 ArcaneNexus 工作台，在别的编程助手里可以直接提供 SDK 目录、示例和自然语言需求。

## 工作台功能一览

下面逐项介绍 Windows x64 Alpha 1.0 的入口与使用条件。点击分组展开。模型能力和费用按所选服务商的实际配置确定。

<details>
<summary><strong>项目、文件与会话</strong></summary>

| 功能 | 用法和条件 |
| --- | --- |
| 项目与文件 | 从本地文件夹建立项目，在资源浏览器里查看项目文件和共享资源。右键选择本次打开方式，也能设为默认或把文件加入会话。 |
| 标签页与多窗口 | 在同一工作区并排查看会话和文件。可以分离标签页、停靠面板，按页面调整界面和内容缩放。 |
| 会话管理 | 区分全局和项目会话，搜索、置顶、分组、归档与恢复。可从已完成的对话轮次创建分支，保留原有讨论。也能编辑重发，或通过 Windows 分享对话文本。 |
| 上下文与批注 | 用附件、@ 引用和批注指出具体内容。选区、来源及版本进入选定的草稿，发送前可以检查。支持回跳的插件可以带你回到原处。 |
| 语音输入与引用 | 用麦克风听写草稿，或输入 @ 引用文件、文件夹、资产、会话和已连接的标签页。识别方式取决于语言和系统配置。 |

</details>

<details>
<summary><strong>模型、Agent 与自动化</strong></summary>

| 功能 | 用法和条件 |
| --- | --- |
| 模型连接 | 在设置中通过 ChatGPT 订阅授权连接 Codex，或填写自定义 API 的地址、协议和模型。可用模型、用量查询、推理等级、快速模式和持久模式取决于模型和服务商。 |
| Agent 模板与工作规范 | 在设置中保存角色指令、工作规范、工具选择和权限上限。可用 `/createagent` 创建模板，用 `/createworkspec` 整理可复用的工作规范。 |
| 任务委派与进度 | 让主会话把多项任务并行交给工作会话，按需指定模板、模型和可读文件。可查询进度、收取结果或请求停止。项目设置可控制会话间的请求方式。 |
| 调用记录与文件差异 | 查看会话轨迹、模型请求、工具回执和上下文用量。会话详情列出本轮文件变化，有完整恢复记录且没有冲突时可以撤销。 |
| 会话权限与执行 | 在输入区选择权限范围。Agent 可在许可范围内检索、读取或编辑项目文件、执行命令。任务运行时可以补充引导或打断。 |
| 脚本和终端 | 右键运行项目里的 Python 脚本，传入 JSON 参数，查看输出或停止。在项目会话中可按权限使用本机 Shell，配置 SSH 后也能运行非交互式远程命令。 |
| 图像生成与编辑 | 在项目中配置受支持的 OpenAI 官方图像 API，开启「作为工具」，Agent 可按描述生成图片或用授权的 PNG 参考图编辑。需要单独的 API 配置和额度。 |
| Skills 与 MCP | 用 `/createskill` 保存常用步骤，用 `/installskill` 安装已有 Skill。用 `/createmcp` 开发工具服务，用 `/installmcp` 登记已有服务。在 MCP 管理里验证连接，查看工具、资源和提示模板。外部服务可能需要另行授权。 |

</details>

<details>
<summary><strong>插件、设置与权限</strong></summary>

| 功能 | 用法和条件 |
| --- | --- |
| 让 Agent 开发插件 | 在项目主会话发送 `/createplugin` 和需求，让 Agent 参考配套 SDK 开发、验证并申请安装或更新。已有插件包可用 `/installplugin` 申请安装。 |
| 插件和 Python 环境 | 在「插件管理」安装、启用、停用或卸载插件。可选用随附的基础 Python，或在「Python 环境」创建虚拟环境、安装依赖并按插件绑定。 |
| 语言、外观和快捷键 | 在用户偏好中切换中英文、外观和会话阅读方式。可为工作台和插件改键、清除或恢复默认快捷键。 |
| 隐私和内容反馈 | 本地项目可以离线使用。使用统计默认关闭。联机请求会发送到你选择的服务。可通过「帮助 → 报告 AI 生成内容」检查邮件草稿后自行发送。 |

</details>

<details>
<summary><strong>随 Windows 版安装的 7 个插件</strong></summary>

| 功能 | 用法和条件 |
| --- | --- |
| 资产预览 | 放大图片，框选区域并添加到讨论。也可预览 Markdown 和 HTML，播放音视频需启用媒体引擎。 |
| 文档工作室 | 查看并批注 DOCX、XLSX、PPTX、ODT、ODS、ODP 和 PDF。在「内容」中编辑支持的 Office 或 ODF 字段。PDF 只读，支持选文和框选，不含自动 OCR。 |
| 代码编辑器 | 用 Monaco 编辑和保存源码。配置本地语言服务后可补全、查看诊断、跳到定义和查找引用。可用 `/installlsp` 配置受支持的语言服务。 |
| 图形工作室 | 在 2D 画布中调试着色器，暂停后点「保存 PNG」导出当前画面。用模型预览器查看 GLB 和静态 FBX，调整视角与光照，保留原始文件。 |
| 媒体引擎 | 在回复或资源页播放音视频，提取视频帧和音频片段，导出 PNG 或压缩为 MP4。格式支持取决于系统和本机编解码器。 |
| 浏览器 | 可直接让 Agent 在新的内置标签访问网址，也可用 @ 引用已有页面。操作时点击「我来接管」可暂停该页的 Agent 操作。连接外部 Chrome 或 Edge 需另装扩展。 |
| 会话特效 | 在「用户偏好 → 外观」调整流式文字出现方式和动态背景。停用此插件后，工作台使用原生显示方式。 |

</details>

**1.0.0-alpha.3 新增**　工具和已声明查询的功能页可以通过[资源服务](docs/StableAPI.md)查目录、筛选文件和按版本读取内容。Web 与原生功能页可以[登记自己的页面操作](docs/AgentTools.md)，让 Agent 在已经打开的实例上工作。仍需支持 alpha.2 时，请在调用前查询目标宿主的能力。

## 插件能注册什么

先让一项业务操作返回可验证的结果，再按需提供页面、选区和其他服务。已经有自己的渲染器或计算库时，可以直接从对应的原生示例入手。

| 想提供的能力 | 注册与调用入口 | 参考实现 |
| --- | --- | --- |
| **Agent 工具**　注册一个颜色转换函数，让工作页与会话调用同一逻辑。 | `@plugin.tool` · `ARCANE_PLUGIN_TOOLS_V1` | [Hello ArcaneNexus](examples/HelloArcaneNexus/main.py) |
| **工作台入口**　用 slot 选择帮助菜单、导航栏、项目操作区或会话输入工具区。让多个入口调用同一个方法。 | `@plugin.command` · `menu / navigation / project / composer` | [ProjectPulse](examples/ProjectPulse/) |
| **Web 标签页**　把 HTML、CSS 和 JavaScript 随包提供，按需打开项目面板。页面通过宿主调用插件后台。 | `plugin.view_file` · `anx.OpenView` · `arcane.invoke` | [ProjectPulse](examples/ProjectPulse/) |
| **文件打开方式**　在清单中把后缀和入口 ID 绑定到已注册页面。同一份 Markdown 可以由阅读器或编辑器打开。 | `fileHandlers` · `arcane.file.read` · `submitDraft` · `onCommit` | [FileNotes](examples/FileNotes/) |
| **选区、批注与回跳**　把选区和版本交给指定会话。插件定义 JSON 内容，并在回跳时检查源文件版本。 | `arcane.view.submitSelection` · `onReveal` · `read_annotation` | [FileNotes](examples/FileNotes/) |
| **页面快捷键**　给页面和编辑模式登记命令，让 F8 在不同页面执行不同操作，用户可以改键。 | `plugin.shortcut` · `arcane.view.setMode` · `onShortcut` | [ProjectPulse](examples/ProjectPulse/) |
| **应用与项目设置**　默认页可以对所有项目生效，文件路径的显示偏好可以按项目保存。 | `plugin.settings` · `settings` | [ProjectPulse](examples/ProjectPulse/) |
| **多语言资源**　随包提供词条，声明默认语言和支持的语言。宿主在切换时通知插件，停用后撤回登记。 | `textKey` · `localization.default` · `localization.resources` | [ProjectPulse](examples/ProjectPulse/) · [HelloArcaneNexus/TypeScript](examples/HelloArcaneNexus/TypeScript/) |
| **后台任务与页面事件**　把长任务移到后台，向发起页报告进度并支持取消。页面按声明订阅工作区变更。 | `@plugin.method` · `@plugin.task` · `arcane.startTask` · `arcane.on` | [ProjectPulse](examples/ProjectPulse/) |
| **对象、属性与事件**　把调色板等业务对象开放给脚本或其他工具，提供像素采样、修改和变化通知。 | `plugin.publish` · `Event.emit` | [StudioPalette](examples/StudioPalette/) |
| **跨插件服务**　声明提供、必需和可选的服务。 | `services.provides / requires / optional` | [服务契约](docs/StableAPI.md) |
| **代码语言服务**　把文件类型关联到本地 stdio 语言服务器。以 C++ 为例，需要启用代码编辑器并安装 clangd。 | `languageServers` | [ClangdLite](examples/ClangdLite/) |
| **独立 MCP 服务**　将已有脚本或团队查询工具交给多个客户端复用。也可以在会话里请 Agent 创建或配置 MCP 服务。 | `/createmcp` · `/installmcp` · `stdio` | [MCP 接入说明](docs/AgentTools.md) |
| **会话斜杠命令**　原生插件可同时登记 MCP 服务和命令。配置好 ShotQC 后，选择 /shotqc 会展开可编辑的质检草稿，用户发送后才执行。 | `SessionCommandSystem::Register` · `McpSystem::Register` | Windows Native SDK · ShotQC |
| **原生页面与绘制**　由插件管理 WinUI 或 ArkUI 控件、渲染器和 GPU 资源。宿主承载页面，控件和设备指针留在所属进程。 | `WorkbenchSystem::RegisterViews` · `WorkbenchExtensions::RegisterViews` | ArkUI · WinUI · GraphicsStudio |
| **附件图标与查看器**　为特定附件绘制图标，或提供独立的原生查看器。图标与打开文件的操作分别注册。 | `RegisterAttachmentPreviews` · `AddViewers` | Windows · ShotQC |

**怎么把一个页面放进导航栏**　以下是 Python 入口片段。完整项目还要提供 `plugin.arcanenexus`、`Web/index.html` 和刷新逻辑，见 [ProjectPulse 后台](examples/ProjectPulse/main.py) 与[页面脚本](examples/ProjectPulse/Web/main.js)。

```python
from pathlib import Path
import arcane as anx

plugin = anx.Plugin()
plugin.view_file("overview", "File stats",
    Path(__file__).parent / "Web" / "index.html",
    project_only=True, queries=["resource.files"])
plugin.shortcut("overview", "refresh", "Refresh",
    key="F8", category_label="File stats")

@plugin.command("open", "File stats",
                slot="navigation", project_only=True)
def show(context, args):
    return anx.OpenView("overview")
```

两个地方用同一个页面 ID `overview`。页面用 `arcane.view.onShortcut("refresh", refreshFiles)` 把 F8 接到刷新函数。用户点击导航项时，工作台打开这个插件的页面。

**选择接入深度**

- 用 Python 或 TypeScript 做后台工具、Web 面板和任务。需要 C/C++ 动态库时，先看 [Hello](examples/Hello/) 和 [HelloColor](examples/HelloArcaneNexus/Cpp/)。同类工具的三种实现见[示例目录](examples/README.md)。
- 输入区的 `composer` 按钮、Agent 能调用的工具、会展开成草稿的 `/shotqc` 是三个独立入口。自定义斜杠命令不能覆盖内置命令，也不会自动发送或授予额外权限。ShotQC 需要先配置配套的质检服务。
- 统一 SDK 提供 Hello ArcaneNexus、ShotQC 和 GraphicsStudio。入门示例从 Web 到 WinUI 和 ArkUI，预打包的 Web 示例在 `examples/Packages/`。
- 用户在设置中管理模型连接。第三方业务系统可以通过工具、对象或 MCP 服务接入。当前公开 SDK 没有专门登记新模型协议或即时通讯平台的入口。

## 统一批注协议 · 让 Agent 知道你指的是哪里

| 1　框出发光层 | 2　在会话草稿中查看批注 |
| --- | --- |
| ![图片里的选区](docs/screenshots/desktop-image.webp) | ![同一条批注出现在输入框里](docs/screenshots/desktop-note.webp) |

> 保留这层暖色的高光，把右侧的溢光收窄一点。

工作台在提交时记录来源、选区、版本与接收草稿。插件通过 JSON `payload` 描述所选对象，负责解释数据和定位。图片里的区域可以是矩形，[FileNotes](examples/FileNotes/page.html) 则用文本偏移量。下面是它的选区提交片段，`revision` 来自读取文件时返回的版本。

```js
const a = area.selectionStart, b = area.selectionEnd;
if (a !== b) {
  await arcane.view.submitSelection({
    anchor: a + "-" + b,
    excerpt: area.value.slice(a, b),
    payload: { range: [a, b], unit: "utf16-lf", revision }
  });
}
```

发送后，Agent 可以通过 `read_annotation` 按需读取选区。FileNotes 用 `onReveal` 接收回跳请求。如果你开发的是性能分析器，可以在 `payload` 中保存采样记录 ID、版本和时间区间，再提供按区间查询调用耗时的工具。原始数据可以留在插件里。

## 原生绘制示例 · 图形工作室

图形工作室是随工作台提供的原生插件示例。2D 画布和模型预览器共用一个插件，渲染器和 GPU 资源由插件管理。你可以让 Agent 调整着色器参数，在相同时间取帧，对照修改前后的画面。

| 在相同条件下复查一帧 | 在项目里打开模型 |
| --- | --- |
| ![Vulkan 画布中的星环](docs/screenshots/desktop-shader.webp) | ![资源浏览器中的 GLB 模型](docs/screenshots/desktop-model.webp) |

**编译图形工作室示例**　进入统一 SDK 的 `examples/GraphicsStudio/`，按该目录的 README 准备 Windows 渲染依赖并运行 `Build.ps1`。自己的原生插件可从[两个轻量模板](docs/NativePages.md)起步。

## 开发包内容

这个仓库包含插件开发工具、6 个公共头文件、Hello ArcaneNexus 入门示例、文件页示例和独立 MCP 服务。无需桌面应用就能打包插件、运行离线测试。使用工作台交互时，请另行安装与 [SDKInfo.json](SDKInfo.json) 中 `hostVersion` 匹配的版本。接口协议为 1.0，清单的 `sdkVersion` 写整数 `1`。

## 从一个能运行的例子开始

先尝试 Web 示例。在统一 SDK 根目录打开 PowerShell，准备 Python 3.10 或更新版本。

```powershell
python -B arcanenexusdev.py pack examples/HelloArcaneNexus build/HelloArcaneNexus.arcplugin
python -B -m unittest discover -s Tests -p "PythonWorker.py" -k palette_tool -v
```

安装后进入项目会话，从「＋」打开 Hello ArcaneNexus。点选色块，提交批注，再切换到另一格。从批注回跳，核对原来的色块。可从页面注册、Canvas 2D 绘制、选区传递一直看到 Agent 工具的实现。原生界面见 [WinUI Composition 与 ArkUI](docs/NativePages.md)。

### 新建插件项目

运行 `python arcanenexusdev.py help` 查看命令总览。用 `python arcanenexusdev.py help new` 或 `python arcanenexusdev.py help pack` 查看参数和示例。各命令也支持 `-h` 和 `--help`。

在 SDK 根目录打开 PowerShell，用 Python 3.10 或更高版本运行 `arcanenexusdev.py`。请选择尚未创建的目录。`--name` 可指定显示名称，省略时使用目录名。

```text
python arcanenexusdev.py new <新目录> [--name <显示名称>] --language python|ts|cpp --platform windows|harmonyos|both [--template winui|arkui]
```

`new` 为每个新工程生成一次 `plugin.` 加 UUID v4 的 32 位小写十六进制 ID，写入清单及需要它的入口。同名工程有各自的 ID。把生成的工程纳入版本管理，更新、换机和跨平台构建都沿用它。`pack` 读取清单并保留 ID。独立发布新插件时先用 `new` 建工程，再移入需要的实现，避免复用示例或原插件的身份。

语言和平台都必填，各选一个值，取值不区分大小写。`--language` 可简写为 `--lang`，`ts` 和 `cpp` 也可写作 `typescript` 和 `c++`。

```powershell
python arcanenexusdev.py new build/MyPanel --name "工作区面板" --language python --platform both
python arcanenexusdev.py pack build/MyPanel build/MyPanel.arcplugin

python arcanenexusdev.py new HelloTS --language ts --platform both
tsc -p HelloTS
python arcanenexusdev.py pack HelloTS build/HelloTS.arcplugin

python arcanenexusdev.py new HelloCpp --language cpp --platform both
cmake -S HelloCpp -B build/hello -DCMAKE_PREFIX_PATH="$PWD"
cmake --build build/hello --config Release
python arcanenexusdev.py pack build/hello/package/Release build/HelloCpp-Windows.arcplugin
```

- **Python** 生成 Web 标签页和帮助菜单，可直接从项目根目录打包。
- **TypeScript** 生成 `main.mts`、`tsconfig.json` 和 SDK 类型声明 `worker.d.mts`。用 `tsc` 编译出 `dist/main.mjs` 后，从含清单的项目根目录打包。
- **C++** 生成 `main.cpp`、`plugin.arcanenexus.in` 和 `CMakeLists.txt`。上例用 Windows x64 的 Visual Studio 工具链构建，从 `build/hello/package/Release` 打包。

TypeScript 和 C++ 示例都向 Agent 提供 `hello` 问候工具。选择 `both` 时，Python 和 TypeScript 各自只需一个双平台包。C++ 共用一份工程，按平台和架构分别构建，CMake 根据实际目标生成单平台清单。[鸿蒙构建](docs/StableAPI.md)需另用构建目录，指定 Native SDK 工具链和 `-DCMAKE_BUILD_TYPE=Release`，按设备要求签名 `.so` 后再打包。

### 直接生成插件安装包

开发和打包只需 SDK 及相应的语言工具链。安装、启用、页面交互和会话工具联调需要客户端。

源码和工程文件可自行组织。交给 `pack` 的目录根部放 `plugin.arcanenexus`，`module` 和其他文件路径从这里起算，子目录使用 `/` 分隔。入口名称可自行决定。每份清单只指定一个入口，原生插件按目标平台和架构分别打包。

| 开发语言 | `runtime` | `module` 示例 | 打包前准备 |
| --- | --- | --- | --- |
| Python | `python` | `main.py` | 准备脚本和实际需要的文件 |
| TypeScript | `javascript` | `main.mjs` | 先将 `.mts` 编译成 `.mjs`。也支持 `.js` 和 `.cjs` 入口 |
| C++ · Windows | `native` 或 `native-process` | `HelloColor.dll` | 用匹配目标架构的编译器生成 DLL |
| C++ · 鸿蒙 | `native` 或 `native-process` | `libHelloColor.so` | 用目标 ABI 的鸿蒙工具链编译，按设备要求签名 |

创建 C++ 工程时加 `--runtime native-process` 可选用独立进程，省略则为 `native`。两种方式都需要目标系统允许加载该库。

完整示例见 [HelloColor 构建步骤](docs/StableAPI.md)。

`pack` 会校验清单并直接写出 ZIP 格式的 `.arcplugin`，无需手动压缩或改后缀。输入目录根部须有 `plugin.arcanenexus`，输出文件须尚不存在。打包器自动收录清单、入口、清单声明的语言资源及 `Web/` 下支持的静态资源。其他文件用 `--include` 指定相对于输入目录的路径，每个文件写一次。例如 FileNotes 的页面位于插件根目录。

```powershell
python -B arcanenexusdev.py pack examples/FileNotes build/FileNotes.arcplugin --include page.html
```

在插件管理页选择「从本地安装或更新」，选中生成的文件。原生插件应先为目标平台编译并按平台要求签名，再打包。Windows 的 `native` 和 `native-process` 入口使用 `.dll`，鸿蒙的两种原生入口使用 `.so` 并在 `platforms` 中声明 `HarmonyOS`。打包器保留库文件的原始字节，不代办签名或申请宿主权限。

## 按任务选择入口

| 想实现的功能 | 示例 | 开发环境 |
| --- | --- | --- |
| 用 HTML、CSS、JavaScript 做界面，Python 读写项目数据、执行可取消任务 | [ProjectPulse 项目概览](examples/ProjectPulse) | Python 3.10 或更新版本，自带标准库即可 |
| 注册一个色板工作页，提交批注并回到选区 | [Hello ArcaneNexus](examples/HelloArcaneNexus) | Python 3.10+ 和 Web |
| 比较不同语言下的同一工具 | [C++](examples/HelloArcaneNexus/Cpp)、[Python](examples/HelloArcaneNexus) 与 [TypeScript](examples/HelloArcaneNexus/TypeScript) | C++ 工具链、Python 或 TypeScript 编译器与 Node.js |
| 在标签页中打开文件、交付选区 | [FileNotes](examples/FileNotes) | Python 3.10+ 和 Web 页面 |
| 公开一个带属性、事件和像素操作的对象 | [StudioPalette](examples/StudioPalette) | Python 3.10+ 标准库 |
| 为多个客户端提供独立服务 | [MCP 接入说明](docs/AgentTools.md) | 按所选服务准备运行环境和访问凭据 |
| 为文件后缀接入本机语言服务 | [Clangd Lite](examples/ClangdLite) 和 [清单说明](docs/StableAPI.md) | Python 3.10+ 和已安装到 PATH 的 clangd |
| 通过稳定的 C 入口添加帮助菜单命令 | [Hello](examples/Hello) | CMake 3.21 或更新版本、支持 C++17 的 x64 编译器 |

下文命令均在解压后的可写根目录中使用 PowerShell 执行。示例生成目录和安装文件请使用未被占用的路径。

## 先打开一个 Python 标签页

1. Windows 工作台已提供基础 Python。需要另一个版本时，在「设置 → Python 环境」添加、创建或绑定。独立开发命令使用 Python 3.10 或更高版本。详见 [Python SDK 指南](docs/Python插件与SDK.md)的「环境和依赖」。
2. 在工作台「设置 → 插件管理 → 从本地安装或更新」选择 [examples/ProjectPulse/plugin.arcanenexus](examples/ProjectPulse/plugin.arcanenexus)，核实来源并确认「安装并启用」。
3. 打开一个项目，点标签栏「＋ → 项目概览」。试着保存便笺、关闭标签再打开，或点击「统计文件类型」。示例只把便笺留在当前项目的插件目录中。

使用上面的 Python 模板时，安装 `build/MyPanel.arcplugin` 后从新标签菜单打开。修改源文件后重新打包，使用插件管理页的本地更新。插件在入口脚本中使用 `import arcane as anx`，页面可直接调用 `window.arcane`。工作台负责加载运行时，发布插件时只提供自己的代码和资源。

进一步阅读 [创建和打包](docs/Python插件快速开发.md)、[Python API](docs/Python插件与SDK.md)、[JavaScript API](docs/JavaScript插件SDK.md)、[类型声明](JavaScript/arcane.d.ts)、[本地静态资源](docs/Python插件静态资源.md) 及 [项目数据路径](docs/Python插件运行时与路径.md)。

## 让 Agent 找到工具

需要把一组对象、属性和方法提供给脚本时，可参考 [StudioPalette](examples/StudioPalette/main.py)。脚本可在本地循环调用它们，也可和工具配合使用。

在 [Web 后端](examples/HelloArcaneNexus/main.py) 对照页面方法和 Agent 工具如何共用颜色转换函数，再比较 [C++ 与 TypeScript 的实现](docs/StableAPI.md)。

## 用 CMake 构建 Hello

打开 Visual Studio 的 x64 开发者 PowerShell。这个例子使用基础 C ABI，C++ 包装器和 CMake 配置均随开发包提供。

```powershell
$sdk = (Get-Location).Path
cmake -S examples/Hello -B build/HelloMenu -A x64 "-DCMAKE_PREFIX_PATH=$sdk"
cmake --build build/HelloMenu --config Release
```

安装 `build/HelloMenu/package/Release/plugin.arcanenexus` 后启用并点击「帮助 → SDK Hello」。宿主日志会出现 `example.greet`。其他 CMake 工程可使用 `find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)` 和 `ArcaneNexus::PluginSDK`。详见 [C 和 C++ 开发指南](docs/StableAPI.md)。

Hello 在工作台内加载。需要独立进程时请参考 [HelloColor 的构建选项](examples/HelloArcaneNexus/Cpp/CMakeLists.txt)。只安装可信插件。发布时确保 `plugin.arcanenexus` 位于归档根目录，带上适用的许可声明。请勿打包密钥、账号信息或个人项目数据。

## 在本地检查 SDK

各组可单独运行。JavaScript 测试使用带有内置测试运行器的 Node.js。CMake 的 C 测试程序会实际加载 Hello 和 HelloColor 动态库，检查命令、工具、回执和取消。工作台菜单、窗口和授权流程需要在实际应用中验收。

```powershell
python -B -m unittest discover -s Tests -p "*.py" -v
node --test Tests/JavaScriptSDK.cjs
cmake -S Tests/Host -B build/Host -A x64 "-Dsdk=$((Get-Location).Path)"
cmake --build build/Host --config Release
ctest --test-dir build/Host -C Release --output-on-failure
```

## 版本、反馈与授权

欢迎在 [GitHub Discussions](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/discussions) 提问、分享插件或提出功能建议。发帖时请勿附上真实项目文件、密钥或账号信息。

本仓库自有内容使用 [MIT + NO CLAUDE 1.0](LICENSE)（`LicenseRef-MITNC-1.0`）。这是一份有排除条款的源码可用许可。第 2 节说明 Anthropic、相关主体及系统的排除范围，以及独立使用者的适用条件。桌面应用另行分发，未在此授权。

CMake 等第三方材料保留各自许可，见[第三方声明](THIRD-PARTY-NOTICES.txt)。Windows 安装版和免安装版均附有 `Notices/index.html`，可离线查阅组件许可和对应源码。也可在「帮助 → 关于 ArcaneNexus」中打开。

请阅读[发布者与品牌说明](BRANDING.md)、[版本记录](CHANGELOG.md)和[贡献指南](CONTRIBUTING.md)。涉及敏感信息或疑似冒名发布时请按[安全说明](SECURITY.md)私下联系。
