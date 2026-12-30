---
name: arcane-plugin-development
description: 为 ArcaneNexus 新建、修改、排查和打包 Python、TypeScript、C++ 插件，支持 Windows 和 HarmonyOS。适用于 /createplugin、/installplugin 及后续自然语言修改。外部编程 Agent 可直接使用独立 SDK。
---

# 开发 ArcaneNexus 插件

先确认交付目标、目标系统和已有工程。外部 Agent 可以仅凭 SDK 和对应语言工具链交付源码及 `.arcplugin`，无需安装客户端、连接模型或登录。仅当任务涉及宿主安装、更新或实际交互时才需要客户端。

## 定位工程和 SDK

在 SDK 包内，路径为 `skills/arcane-plugin-development/SKILL.md`，从所在目录向上两级即 SDK 根。通过内置 Skill 读取时，先在项目、用户提供的 SDK 目录或可访问的工作台 SDK 中定位 `arcanenexusdev.py` 和 `SDKInfo.json`。下文命令从 SDK 根目录运行，工程和产物写到用户项目，可将路径替换为绝对路径。直接使用已有工具链，按需查看 `python arcanenexusdev.py help new` 或 `help pack`。不要修改 SDK 自身或已安装副本。

- 迭代已有插件先读工程清单、构建入口与代码。保留插件 ID、入口 ID 和用户数据，按本次交付更新版本。无须重新执行 `new`。已安装但缺源码时先确定对应工程。
- 新插件用 Python 3.10+ 运行 `new`，显式选择语言和平台。目录须尚不存在。`--name` 只指定显示名，默认取目录名。SDK 自动生成并写入 ID，复制示例业务时保留新工程的 ID。换机、跨架构、改名和更新共用原工程。同一插件的两套原生界面应复用首个工程 ID，同步清单、入口和关联前缀，避免当成两个独立插件发布。不要把用户名、机器名、路径或内容散列当作身份。
- 仅有工作台运行环境、缺少创建工具时，可按现有接口手写简单 Python 包。新建时用 Python 表达式 `"plugin." + uuid.uuid4().hex` 生成一次 ID 并写入清单。缺少原生 SDK 或工具链时说明具体缺项，仍可交付已实现的源码。不要猜测原生 ABI。
- 完整开发包为 `ArcaneNexus-<版本>-SDK.zip`，来自 GitHub 的 `MrZhaoWeiJie/ArcaneNexus-SDK` 对应 Release。解压一次即可。根目录有 `arcanenexusdev.py`、`SDKInfo.json`、`docs/NativePages.md` 和 `Native/`。GitHub 自动生成的 Source code 归档只有仓库源码。缺少 `Native/` 时可开发普通工具，编译原生页面前先获取完整 SDK。

## 先看一个完整示例

从 `examples/HelloArcaneNexus/` 入手。`main.py` 注册页面和工具，`Web/main.js` 绘制、提交批注并校验回跳，`Windows/` 与 `HarmonyOS/` 共用 `Cpp/Palette.h` 和 `arcane.page.native/1`，`Cpp/` 与 `TypeScript/` 展示同一转换工具。只复制需要的实现，保持工程新 ID。已有插件升级优先按接口、运行库和所需能力核对，客户端版本号变化本身不要求重新编译。

## 选择实现

开发机、目标平台与编译工具链分开判断。按用户要求选目标，不根据正在运行的工作台或电脑系统推断。Windows 可以编写鸿蒙插件，鸿蒙也可以编写 Windows 插件。开发机缺少目标编译器时，先完成工程、业务实现、资源和可在本机进行的检查，交付目标构建命令。不要改目标或拿另一平台的库冒充产物。

以下为独立的创建示例，按需求选择其一。`--platform` 取 `windows`、`harmonyos` 或 `both`。可跨端的脚本使用同一份包，C++ 逐平台、架构构建。

```sh
python arcanenexusdev.py new ../Panel --name "项目面板" --language python --platform both
python arcanenexusdev.py new ../ColorTool --language ts --platform both
python arcanenexusdev.py new ../Tools --language cpp --platform both
python arcanenexusdev.py new ../MyPalette --language cpp --platform windows --template winui
python arcanenexusdev.py new ../MyArkPalette --language cpp --platform harmonyos --template arkui
```

根据任务查阅[接口与调用示例](references/interfaces.md)。如果读取的是内置正文，文件在 `skills/arcane-plugin-development/references/interfaces.md`。优先查这份 SDK 的声明和例子。

| 目标 | 从哪里开始 |
| --- | --- |
| 暴露 Agent 可调用的业务工具 | Python 的 `@plugin.tool`、TS 的 `tools`、C++ 的 `ARCANE_PLUGIN_TOOLS_V1`。描述写清用途、参数、返回值和写入影响。 |
| 创建工作标签并批量载入 | 复用页面注册，声明稳定入口、用途和可选的 `launch`。宿主通过 `open_workbench_page` 逐项创建，`paths` 为项目相对路径数组。宿主固定来源和代次。详见接口参考的「批量创建工作标签」。 |
| 查询、批量读写与附件交接 | alpha.3 使用 `arcane.resources/1`。项目工具用 `context.resources`、`ctx.resources` 或 `arcane_tool_resources`。页面声明 `resource.query` 只读。修改依赖原内容版本，批量逐项检查。见[项目资源与功能页操作](references/interfaces.md)。 |
| 让 Agent 知道页面当前状态 | 用 `arcane.view.publishMetadata` 或原生 SDK 发布本页简要 JSON。宿主按 `page_instance_id` 关联批注。见接口参考的「页面状态和批注」。 |
| 让 Agent 操作已经打开的页面 | 功能页可用 `arcane.page.onAgentOperation` 或原生 `page.agent` 提供 `inspect` 和业务动作，独立专业工具仍声明 `page_instance_id`。文件页通过 `arcane.file.onAgentOperation` 或同一原生事件实现 `inspect` 和业务动作。复用宿主授权、接管和草稿通道。 |
| 标签、菜单、设置、进度和取消 | Python 或 TS 后台加 Web 页面。Python 用 `plugin.view_file`、`@plugin.command`、`@plugin.method` 和 `@plugin.task`。页面调用宿主注入的 `arcane.invoke` 或 `arcane.startTask`。 |
| 文件、编辑、批注、回跳 | 参考 `examples/FileNotes` 与 `JavaScript/arcane.d.ts`。声明 `fileHandlers`，通过当前页面的文件通道读写，用 `arcane.view.submitSelection` 交付选区和 `onReveal` 定位。 |
| 原生工具、对象和服务 | 使用 `include/ArcanePlugin.h` 与相应的 `Arcane*.h`。普通 C++ 默认进程内，独立执行端可选 `--runtime native-process`。 |
| 平台原生控件或绘制表面 | 统一 SDK 的 `Native/Windows/` 提供 WinUI 接口，`Native/HarmonyOS/` 提供 ArkUI 接口。按目标目录内的 `SDKInfo.json` 选工具链，控件仅在宿主进程使用。 |

先移除模板中无关的示例贡献，补齐名称、作者、说明、用法和版本。只开放所需能力。在启用时登记，撤回时停止新调用、取消或结算在途工作并释放资源。页面、Agent 工具和普通后台方法分别声明。服务依赖、文件版本和会话身份沿用宿主契约。

## 构建与打包

```sh
python arcanenexusdev.py pack ../Panel ../out/Panel.arcplugin
tsc -p ../ColorTool
python arcanenexusdev.py pack ../ColorTool ../out/ColorTool.arcplugin
```

- Python 直接从工程根打包。TS 保留生成的 `main.mts` 和类型声明，编译出 `dist/main.mjs` 后从含清单的工程根打包。页面脚本与后台入口分开。
- 普通 C++ 把 `CMAKE_PREFIX_PATH` 指向 SDK 根，使用目标工具链，从 `package/<配置>` 打包。原生控件先看 `help new` 和[原生开发命令](references/interfaces.md)。公开包只交付 Release。WinUI 用匹配的 MSBuild，从 `x64/Release/package` 打包。ArkUI 用匹配的正式版 Native SDK、CMake 和 Ninja，按架构分别从 `package/HelloArkUI` 打包。需要签名时先按目标设备要求签名插件库。
- 新原生页先核对目标宿主支持 `arcane.page.native/1`，检查 `nativePageAbi`、平台和架构。面向原版 alpha.2 使用其原版 SDK。已有 C++ ABI 6 插件才要求精确匹配 `workbenchInterface`。鸿蒙客户端尚未公开，独立任务可以交付源码和 `.arcplugin`，不要声称已在设备加载，不要打入工作台的导入库、安装包或签名材料。
- `pack` 的输入目录应含 `plugin.arcanenexus` 和 `module` 指向的真实文件。它收集入口、声明的语言资源和 `Web/` 下支持的静态文件。其他依赖用可重复的 `--include 相对文件路径`，例如 `--include page.html`。输出使用新文件名。不要带入宿主库、密钥、缓存或虚拟环境。
- 核对产物内清单、入口、资源及实际功能。按改动选一个有代表性的正常输入和必要的失败或取消分支，复用已生成的包。交付工程位置、包位置、ID、版本、适用平台及实际验证范围。外部 Agent 或只要求开发、测试、打包的任务到此结束。

## 仅在 ArcaneNexus 内安装或更新

在有相应工具权限的项目主会话中，先用 `list_extensions` 查 `kind=plugin` 的原 ID、版本和启停状态。开发验证通过后按用户范围申请安装或更新。用户限定暂不安装时停在交付环节。`/installplugin` 直接核对现有包。工具未展示时可用 `select_tools` 按名称加载。

- 首次安装用 `install_extension`，更新用 `manage_extension` 加 `action=update`。两者均传 `kind=plugin`、`name` 为清单 ID、`source` 为项目内本次包或独立目录中清单的相对路径。确认后由宿主管理，更新保留原启停状态。不要卸载重装、直接覆盖或替用户确认。
- 拒绝或取消时停止。收到 `pending` 或 `draining` 时用 `inspect_extension` 查进度，避免重复提交。完成后用 `verify_extension` 核对清单和状态。启用的普通标签查本项目 `newTabViews`，文件页核对打开方式，工具插件用真实调用确认。区分安装成功、入口可见与业务运行结果。
