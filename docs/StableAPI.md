# C 与 C++ 插件开发指南

基础 SDK 提供版本化 C 接口和可选的 C++ 包装器。它适合添加帮助菜单命令、提供进程内服务、调用可用的媒体服务。需要带界面的标签页时，可使用 [Python 与 Web](Python插件与SDK.md)。编译原生页面请用[统一 SDK](NativePages.md)中目标平台的接口和导入库。开发机可以与目标系统不同，具体命令见[插件开发 Skill](../skills/arcane-plugin-development/SKILL.md)。

## 从 Hello 开始

先按 [仓库首页](../README.md) 编译并运行 [Hello](../examples/Hello)。`new` 为新工程生成插件 ID 并写入清单和入口。新增命令时用这个 ID 作前缀。以 `example.sdk.hello` 为例，命令 ID 是 `example.sdk.hello.greet`，清单中的 `module` 指向实际生成的插件 DLL。升级时保留插件 ID。

在 CMake 项目中加入以下配置，使用 `-DCMAKE_PREFIX_PATH` 指向本开发包的根目录。目标名与源文件名请按工程调整。

```cmake
find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)
add_library(MyCommand MODULE MyCommand.cpp)
target_compile_features(MyCommand PRIVATE cxx_std_17)
target_link_libraries(MyCommand PRIVATE ArcaneNexus::PluginSDK)
```

该目标只负责提供头文件搜索路径。C 项目可以直接包含 [ArcanePlugin.h](../include/ArcanePlugin.h)。DLL 的目标架构必须与宿主一致。开发包的 CMake 版本、清单 `sdkVersion` 对应的 C ABI 版本和各个服务的版本分别检查。C ABI v1 通过函数表传递指针和固定宽度字段，不跨模块传递 STL 容器或 C++ 对象的所有权。

## 用新工程构建鸿蒙 C 接口插件

在公开 SDK 根目录打开 PowerShell，确保 `DEVECO_HOME` 指向本机 DevEco Studio。以下示例面向鸿蒙 arm64 设备。只开发鸿蒙版时选 `harmonyos`，要从同一工程另行构建 Windows 版时选 `both`。如果已经创建了工程，跳过第一行并将 `GreetingNative` 换成工程目录。两个目标使用单独的构建目录。

```powershell
python arcanenexusdev.py new GreetingNative --language cpp --platform harmonyos
$oh = "$env:DEVECO_HOME/sdk/default/openharmony/native"
$hm = "$env:DEVECO_HOME/sdk/default/hms/native"
$bin = "$oh/build-tools/cmake/bin"
& "$bin/cmake.exe" -S GreetingNative -B build/greeting-oh -G Ninja `
    "-DCMAKE_MAKE_PROGRAM=$bin/ninja.exe" `
    "-DCMAKE_TOOLCHAIN_FILE=$hm/build/cmake/hmos.toolchain.cmake" `
    "-DOHOS_SDK_NATIVE=$oh" "-DHMOS_SDK_NATIVE=$hm" `
    "-DCMAKE_PREFIX_PATH=$PWD" -DCMAKE_BUILD_TYPE=Release `
    -DOHOS_ARCH=arm64-v8a -DOHOS_COMPATIBLE_SDK_VERSION=22 "-DOHOS_STL=c++_static"
& "$bin/cmake.exe" --build build/greeting-oh
```

生成目录 `build/greeting-oh/package/Release` 内有 单平台清单和以自动生成的 ID 命名的 `lib<插件ID>.so`，以清单中的 `module` 为准。向设备分发前，按目标设备要求签名该库，确认目录中是签名后的文件，再执行以下命令。宿主还需具备加载外部库所需的权限。

```powershell
python arcanenexusdev.py pack build/greeting-oh/package/Release build/Greeting-HarmonyOS-arm64.arcplugin
```

## Windows 与鸿蒙的原生页面

从[原生插件快速开始](NativePages.md)下载统一 SDK。Windows 的 `--template winui` 生成 [ShotCards](../examples/ShotCards/ShotCards.cpp)，用 MSBuild 构建 x64 DLL，`ArcaneSdkDir` 指向 `Native/Windows/`。鸿蒙的 `--template arkui` 生成 [NativeCard](../examples/NativeCard/Card.cpp)，用正式版 Native SDK `26.0.1.130` 分别生成 ARM64 或 x86_64 的 SO。

鸿蒙页面插件通过 `find_package(ArcaneNexusHarmonySDK CONFIG REQUIRED)` 引用原生 SDK。把 `ArcaneNexusHarmonySDK_DIR` 指向 `Native/HarmonyOS/`，使用 `c++_shared`。上方普通 C 插件命令采用的静态运行库不能用于 ArkUI 页面。`libarcaneworkbench.so` 只用于链接。只打包插件的清单、模块和声明的资源。

随包插件与外部插件共用 `ArcanePluginEntry`。六个工作台插件查询 `arcane.arkui/6` 页面接口，媒体引擎只使用服务接口。只使用基础 C 接口的工具、服务和 Web 页面可继续使用本基础 SDK。启用原生页面时会核对工具链、运行库、构建配置和页面接口。外部动态库还须满足设备的签名和加载权限。

## 入口与命令

1. 通过 `ARCANE_PLUGIN_ENTRY` 导出 `ArcanePluginEntry`。宿主在启用插件时传入 `ArcaneHostApi` 和预填大小、版本的 `ArcanePluginApi`。先调用 `ArcanePluginCompatible`。不兼容时返回 `ARCANE_PLUGIN_INCOMPATIBLE`，其他初始化失败返回 `ARCANE_PLUGIN_FAILED` 并释放已分配的资源。
2. 入口成功时填入 ID、查询回调和可选实例。非空实例必须同时提供销毁回调。C++ 项目可以使用 [ArcanePlugin.hpp](../include/ArcanePlugin.hpp) 中的 `arcane::sdk::PublishInstance<T>`，由同一模块构造和销毁对象。
3. 查询 `ARCANE_PLUGIN_COMMANDS_V1` 时返回 `ArcanePluginCommands` 表，未知接口返回空指针。表、UTF-8 字符串和上下文由插件持有至实例销毁。命令在窗口线程调用，需要迅速返回，避免等待文件、网络或后台任务。异常不得跨过 C 接口。
4. 仅记录稳定的事件和结果代码。不要把凭据、文件内容或完整路径放进日志。插件卸载后，旧的查询结果与回调地址失效。

## 随插件提供界面语言

在 `plugin.arcanenexus` 的根对象中加入以下字段。每个路径从插件包根目录开始。对应文件是 UTF-8 JSON 对象，包含一层稳定键和字符串值。示例见 [中文](../examples/RenderRoutes/Locales/zh-CN.json)和[英文](../examples/RenderRoutes/Locales/en-US.json)。

```json
{
  "textKey": "example.render.routes",
  "localization": {
    "default": "en-US",
    "resources": {"en-US": "Locales/en-US.json", "zh-CN": "Locales/zh-CN.json"}
  }
}
```

`textKey` 可选。清单中的名称、分类、简介和用法分别对应此前缀加上 `.Name`、`.Category`、`.Description`、`.Usage`。插件自己的词条应使用私有键。以 `Workbench.` 开头的键用于宿主界面，同一键不能由两个来源同时登记。插件 ID、命令和工具名、文件内容、用户输入与业务结果均保持原值。

启用时，宿主按本次启用代次登记语言资源。收到的 `language` 为宿主界面语言，`supported` 是该插件声明的语言列表，`locale` 是按完整标签、基础语言、默认语言依次匹配到的资源。查词时缺失的键从默认语言补齐。登记一种语言不会翻译宿主的其他界面。切换语言后，宿主向本代发送新快照。停用时自动撤回。重新启用从当前语言开始。

- C 接口在 `query` 收到 `ARCANE_PLUGIN_LANGUAGE_V1` 时返回 `ArcanePluginLanguage`。表与上下文由插件持有至销毁。每次 `changed` 都接收完整的 `ArcaneLanguageView`，所有字段仅在这次回调期间可借用。成功返回 `ARCANE_PLUGIN_OK`，失败返回 `ARCANE_PLUGIN_FAILED`。禁止等待窗口、直接触碰控件或把异常带出 ABI。
- [C++ 示例](../examples/RenderRoutes/RenderRoutes.cpp)在实例中保存 `ArcanePluginLanguage language_ = arcane::sdk::Language(*this)`，由 `Query` 返回其地址。实现 `void LanguageChanged(arcane::sdk::LanguageSnapshot value)` 接收自有副本。每次工具调用读取一次快照，使用 `value.Text("example.render.routes.Lookup")` 取词，必要时传第二个参数指定缺词回退。语言切换不重放在途调用。进程内和本地独立进程共用这套接口。
- [Python 示例](../examples/RenderRoutesPython/main.py)使用 `@plugin.on_language_changed` 接收不可变的语言快照，调用 `plugin.language.text(key)` 查词。[TypeScript 示例](../examples/RenderRoutesTS/main.mts)通过 `onLanguageChanged(state)` 接收通知，调用 `ctx.language.text(key)` 查词。

按下方独立进程步骤安装任一示例。切换中英文后分别查询批次 `7319`，进度提示应为“正在核对渲染批次”或“Checking render batch”。两次的队列和回执应相同。停用插件，切到另一种语言再启用，首个查询应使用这时的语言。

## 按页面登记快捷键

只想为某类已存在的页面提供命令时，插件可以在 `query` 中按 `ARCANE_PLUGIN_SHORTCUTS_V1`（`arcane.page.shortcuts/1`）返回 `ArcanePageShortcuts`。宿主在启用时读取 `commands_json`，以插件 ID 为每个本地命令和分类加前缀。未登记快捷键的插件照常加载。下例中的 F8 是测试键位，省略 `key` 则由用户自行分配。

```json
[
  {"id":"next","page":"inspection.details","mode":"read","label":"下一处匹配","key":"F8"},
  {"id":"add","page":"inspection.details","mode":"annotate","label":"添加选区","key":"F8"}
]
```

- `page` 是目标宿主页面的完整类型 ID。省略 `mode` 表示该页通用。`key` 填基础键，组合键另填布尔值 `control`、`alt`、`shift`。可选 `description`、`category`、`categoryLabel`。同类命令的分类显示名须一致。按键冲突按页面和模式检查，停用即撤回，重启沿用用户覆盖。
- `invoke(context, id, target_json)` 在控制线程收到本地命令名和目标 JSON。`type`、`scope`、`source`、`generation`、`window`、`instance`、`mode` 标识按键来源。`generation` 是目标页面提供方的代次。跨线程只携带必要的值，操作原页面前再确认仍有效，不能重新查询当前标签。返回 `ARCANE_PLUGIN_OK` 或 `ARCANE_PLUGIN_FAILED`，不可同步等待 UI。两个字符串仅在回调期间有效，表、声明字符串和上下文由插件持有到销毁。
- 可用 `arcane::sdk::PageShortcuts(owner, declarations)` 构造表，提供 `bool InvokeShortcut(std::string_view id, std::string_view target)`。示例见 [PageKeys.cpp](../Tests/Host/PageKeys.cpp) 和用 C 调用函数表的 [Host.c](../Tests/Host/Host.c)。登记命令不会自动创建页面。页面作者通过宿主提供的页面适配器报告当前模式。

## Windows 插件设置

用户从插件卡片的齿轮进入设置。只提供设置也可启用。简单表单由宿主绘制，无需注册工作区标签、文件打开方式或工具。应用项使用 `global`，项目项固定到当前项目。没有项目时仍可编辑应用项。声明元数据不触发读取。

C 插件在 `query` 收到 `ARCANE_PLUGIN_SETTINGS_V1` 时返回 `ArcanePluginSettings`。C++ 可以用 `arcane::sdk::Settings(*this, declaration)`，并实现 `std::string Setting(std::string_view request, std::string_view context)`。此查询与菜单、工具、网页和快捷键独立。进程内和独立进程使用同一张表。参考 [PageKeys.cpp](../Tests/Host/PageKeys.cpp) 和 [C 调用方](../Tests/Host/Host.c)。

```json
{
  "sections": [{"id":"general","label":"常规","order":10}],
  "fields": [{"section":"general","id":"showPaths","label":"显示相对路径",
              "scope":"project","type":"bool","default":true}]
}
```

- `id` 是插件内稳定名称。`section` 必须指向已声明栏目。`scope` 为 `application` 或 `project`，默认应用级。`type` 可选 `bool`、`double`、`string`、`int64`。整数在 JSON 中用有符号十进制字符串。可选的 `choices` 为包含 `value` 和 `label` 的数组，值应与声明类型一致、互不重复并包含默认值。`description` 适合写明生效时间。
- 每个请求带本地 `key`、`op`、`scope`、字符串 `generation` 和 `requestId`。读为 `read`。`write` 另有 `value`。`reset` 带声明的 `default`，由插件删除覆盖或按业务重置。若上次回执有 `revision`，表单提交时以 `expectedRevision` 回传。冲突时拒绝并报告原因。成功返回实际生效值，例如 `{"value":false,"revision":"r2"}`。读取默认值不能自动落盘。
- `context_json` 的 `application_plugin_path` 是该插件的应用数据位置，`plugin_path` 是当前项目数据位置。写入时按需创建应用目录。文件、业务规则和版本检查归插件，宿主不写插件包。设置正文不应写入日志。
- 表、函数和声明字符串由插件持有至实例销毁。`call` 在后台执行，输入只在调用期间有效。请在返回前且仅一次调用 `reply(sink, result_json, NULL)` 或 `reply(sink, NULL, error)`。回调期间宿主复制内容。不可留存 `sink` 或将异常带出 ABI。宿主对同一代、同一有效作用域和同一字段的请求排队。外部进程直接修改文件时，插件仍需核对修订。
- 独立进程退出后未确认的写入先重读核实。停用期间禁止把请求重投到下一代。专用 Web 设置页可在 `pages` 声明 `{id,html}`，栏目用 `view` 指向它。页面接口和草稿见 [JavaScript SDK](JavaScript插件SDK.md)。只在选中时创建页面。
- Windows 独立 C++ 工作进程也支持 `ARCANE_PLUGIN_SHORTCUTS_V1`。工作进程在自己的执行线程调用登记的函数，宿主只传递 JSON。网页本地快捷键由 `views[].shortcuts` 交付页面，避免为同一命令同时登记两条执行路径。

## 服务与媒体

[ArcaneServices.h](../include/ArcaneServices.h) 定义服务的登记、获取和撤回契约。提供方通过 `ARCANE_PLUGIN_SERVICES_V1` 返回带版本的服务 ID、实际表大小和函数表。调用方先检查宿主是否支持查询，再请求 `ARCANE_HOST_SERVICES_V1`。

成功获取服务后，保留 `ArcaneServiceLease`，直到在途操作、回调、返回缓冲区和服务对象全部清理完毕。每份借用只释放一次。发现 `active` 为零时停止新工作，尽快清理并归还借用。持有缓存或后台任务的插件应实现 `ARCANE_PLUGIN_SERVICE_CLIENT_V1`，收到撤回通知后取消相关任务，并在仍有工作时报告未空闲。

可选的 [媒体接口](../include/ArcaneMediaApi.h) 使用 `ARCANE_MEDIA_V1`。先确认服务存在并检查表大小。同步解码在后台执行，同一解码器上的操作需串行。调用方在 `close` 后才能释放服务。接口声明本身不提供媒体实现。

## 为 Agent 提供可调用的 C++ 功能

[RenderRoutes](../examples/RenderRoutes/RenderRoutes.cpp) 只使用公开头文件。普通菜单和服务表保留各自的入口。用同一个查询函数响应 [ArcaneTools.h](../include/ArcaneTools.h) 的可选标识 `ARCANE_PLUGIN_TOOLS_V1`，无需修改基础 ABI 或创建 MCP 服务。

1. 在插件实例存活期间持有 `ArcanePluginTools`、`ArcanePluginTool` 数组、字符串和回调上下文。返回表前填写大小、数量和指针。宿主在启用时读取声明，停用后自动撤回。
2. `invoke` 在后台同步执行，多个会话可并发。先检查 `ArcaneToolCall.size`，再读已经校验过的 `argumentsJson`、作用域、会话与调用 ID。全局会话的 `projectPath` 为空指针。只可在当前回调线程、返回前使用这些借用值和函数指针。异常由插件内部处理。
3. 长任务轮询 `cancelled`，收到取消即清理并返回 `ARCANE_TOOL_CANCELLED`。用 `progress` 上报简短阶段。成功时通过 `reply` 送一次 UTF-8 JSON，检查接收状态，返回 `ARCANE_PLUGIN_OK`。业务输入无效时回复简短原因并返回 `ARCANE_TOOL_INVALID_ARGUMENTS`，执行失败返回 `ARCANE_PLUGIN_FAILED`。
4. 按[工具开发规范](AgentTools.md)构建、安装并检查会话权限和停用行为。需要单独运行跨客户端服务时，另见 [ShotDelivery](../examples/ShotDelivery)。

## 登记语言服务

[Clangd Lite](../examples/ClangdLite) 提供可打包的最小实例。Python 与原生插件都可在 `plugin.arcanenexus` 根节点声明 `languageServers`。仅提供语言服务的 Python 插件只需在入口导出 `plugin = arcane.Plugin()`，无需注册视图或菜单。以下示例把新后缀交给本机已有的语言服务器。将各字段与程序名换成实际值。

```json
{
  "languageServers": [{
    "id": "myLang",
    "languages": ["mylang"],
    "extensions": [".mylang"],
    "command": "mylang-server",
    "args": ["--stdio"],
    "transport": "stdio"
  }]
}
```

在 SDK 根目录用 `python arcanenexusdev.py pack examples/ClangdLite ClangdLite.arcplugin` 打包，在插件管理中从本地安装，确认来源后启用。代码编辑器插件需同时启用。打开项目文件后查看底部的服务名称。未提供专用语法定义的新语言仍可使用 LSP，语法着色取决于编辑器已提供的语言定义。

- `id` 在包内唯一，宿主拼接插件 ID 作为命名空间。`languages` 和 `extensions` 都是非空列表，使用小写后缀并保留开头的点。语言 ID 或后缀匹配时可以接管该文件，已知后缀优先沿用列表中匹配的语言 ID，其他后缀取第一个 ID。
- 仅支持本机 stdio。`command` 不接受路径或批处理文件。`args` 按元素分隔，参数不得含控制字符。Windows 通过 PATH 查找程序名，可以带 `.exe`。鸿蒙 PC 运行已安装的公共 CLI 工具需要系统执行授权和消息通道。下节说明如何使用应用内的 Python 环境。项目主会话在完全访问模式下可用 `/installlsp` 检查或验证。安装项目内的语言服务插件时，调用 `manage_language_server`，传入 `{"action":"install","server":"example.clangdlite.cpp","source":"ClangdLite.arcplugin"}`。用户确认安装后，服务仍需通过实际初始化与符号查询。插件包不包含 clangd。
- 同一文件优先匹配已启用的第三方声明，按插件 ID、包内声明顺序尝试，然后尝试内置提供方。停用插件时撤回登记，服务切换后重新发送当前打开的文档。缺少可用工具时仍可编辑和保存。
- 语言服务拥有当前 Windows 账户权限，可读取工程，接收已打开文档及未保存的改动。只安装和启用可信插件及本机工具。第三方声明只登记服务，未授权下载或执行安装脚本。Windows 内置的 clangd、Pyright 和 tsgo 可在项目主会话通过 `/installlsp` 单独管理，应用受管目录不会添加到 PATH。

### 鸿蒙插件首次安装与独立 Python 环境

如果插件在 `pythonRequirements` 声明的依赖只安装在特定环境中，首次从全局插件管理手动选择本地包后，关闭确认框的「安装后启用」。安装完成后在「Python 环境」为该插件选择目标环境，再回插件管理启用。默认开关保持开启，按已有绑定、插件自带环境和默认环境的规则选择。安装失败会回滚，不能靠切换其他插件的环境解决。带原生扩展的 wheel 需要匹配鸿蒙架构、CPython ABI 和设备的库加载条件。

### 鸿蒙应用内的 Python 标准流工具

在应用的 Python 设置中新建环境（例如 `pc-check`），将可信的纯 Python wheel 及依赖安装到该环境。假设这些包在 `console_scripts` 中声明了 `nx-mcp` 和 `nx-lsp`，请按实际入口名替换。命令统一填 `arcane-python-tool`，参数前两项依次为**环境名称**（内置环境用 `builtin`）和**入口名**，后续参数原样交给工具。不能用 `default`、目录、脚本路径、`-c` 或 `-m` 代替这两项。

- MCP 设置中选择 stdio，参数填 `["pc-check","nx-mcp"]`，工作目录留空，凭据放入环境变量。保存并启用后点「测试连接」。工具在应用目录中运行，标准输出只写单行 JSON 消息。
- LSP 在鸿蒙插件清单根节点加入以下字段，启用插件和代码编辑器。工具以当前已授权项目根目录为工作目录，标准输出使用 `Content-Length` 分帧。两种协议都把诊断写到标准错误。

```json
{
  "languageServers": [{
    "id": "python", "languages": ["python"], "extensions": [".py"],
    "command": "arcane-python-tool", "args": ["pc-check", "nx-lsp"], "transport": "stdio"
  }]
}
```

若插件 ID 为 `test.pc.language`，可在完全访问的项目主会话中用 `/installlsp` 请求验证 `test.pc.language.python`。`inspect` 仅检查声明和通道，`verify` 收到指定服务的有效符号响应才返回 `verified: true`。应用在独立 CPython 子进程中加载工具，无需公共 CLI 授权。仅查找所选环境内由应用安装的纯 Python 库，不搜索项目、自定义库目录或系统 PATH。环境缺失、入口缺失或重名、依赖导入失败时，该入口启动失败，不会改用其他环境或执行同名系统命令。

## 构建和打包三种语言的示例

以下命令在公开 SDK 根目录运行。示例工具都按需发现。用批次 `7319` 对照预期队列 `Orchid-7` 和回执 `RX-4PT9`。C++ 两种模式使用同一 ID，一次安装一种。

```powershell
$sdk = (Get-Location).Path
cmake -S examples/RenderRoutes -B build/routes -A x64 "-DCMAKE_PREFIX_PATH=$sdk" -DARCANE_ISOLATED=ON
cmake --build build/routes --config Release
python arcanenexusdev.py pack build/routes/package/Release build/Routes.arcplugin
python arcanenexusdev.py pack examples/RenderRoutesPython build/RoutesPython.arcplugin
tsc --target es2022 --module nodenext --strict --outDir build/routes-ts examples/RenderRoutesTS/main.mts
Copy-Item -LiteralPath examples/RenderRoutesTS/plugin.arcanenexus -Destination build/routes-ts
Copy-Item -LiteralPath examples/RenderRoutesTS/Locales -Destination build/routes-ts -Recurse
python arcanenexusdev.py pack build/routes-ts build/RoutesTS.arcplugin
```

针对鸿蒙 PC 的原生入口，先用鸿蒙 SDK 的 `hmos.toolchain.cmake` 为相应 ABI 构建 `RenderRoutes`，使用 `ARCANE_ISOLATED=OFF`。把按平台要求签名的 `libRenderRoutes.so`、生成的 `plugin.arcanenexus` 和 `Locales/` 放在同一个独立目录中。清单的 `runtime` 使用 `native`，`module` 为 `libRenderRoutes.so`，`platforms` 应包含 `HarmonyOS`。例如在目录 `build/routes-arm64` 准备好上述文件后执行以下命令。

```powershell
python -B arcanenexusdev.py pack build/routes-arm64 build/Routes-Harmony-arm64.arcplugin
```

## Windows 独立进程与本地服务

在插件管理中安装包并启用。C++ 设 `ARCANE_ISOLATED=OFF` 对应 `native`，由宿主加载目标平台的动态库。`native-process` 由 Windows 工作进程或鸿蒙 AbilityKit 子进程装载同一入口，采用工具、命令、对象和 Web 声明。进程内 WinUI 工厂、图形指针和本地 C 服务不能跨进程。Python 使用应用中选择的环境。TypeScript 编译为 `.mjs`，业务入口使用 `runtime: "javascript"`，Windows 在包内 `runtime/node.exe` 或本机 PATH 中查找 Node.js。运行时无需 tsc。页面脚本独立使用 `arcane.js`。

鸿蒙的 TypeScript 后台入口在 QuickJS-NG 子进程运行。常用 Node 模块提供部分 ESM 接口，支持裸名和 `node:` 前缀。`buffer` 处理字节、常见编码、整数、浮点和 BigInt 读写，`util` 提供 UTF-8 编解码和回调转换，`events` 用于事件通知，`path`、`path/posix` 处理 POSIX 路径字符串，`timers`、`timers/promises` 提供定时与取消。`assert`、`assert/strict`、`string_decoder` 和 `querystring` 提供常用断言、增量解码和查询串转换。`url` 提供 `URL`、`URLSearchParams`、`fileURLToPath` 和 `pathToFileURL`。可用 `new URL('./data.json', import.meta.url)` 定位随包交付的模块，导入仍受插件目录和导出范围约束。路径解析的虚拟根为 `/`，包内文件从 `file:///package/` 解析，不暴露宿主实际文件路径。URL 实现只覆盖常用地址，不能依赖完整的 WHATWG 解析行为。

纯脚本依赖可随插件交付。在 `pack` 时用 `--include` 分别列出依赖的 `package.json`、脚本、JSON 数据和许可证，保留 `node_modules` 目录结构。解析从调用文件所在目录向插件根查找，支持作用域包、嵌套依赖、`main` 和 `exports` 的 `import`、`require`、`default` 条件。ESM 可默认导入 CommonJS 的 `module.exports`。CommonJS 支持同步 `require`、`require.resolve` 和模块缓存。应用不会联网安装 npm 依赖，也不提供完整的 Node.js、文件系统、进程、套接字或 `.node` 扩展。项目资源通过 SDK 对象接口访问。

鸿蒙的 Python 设置可按 PEP 508 逐行指定 PyPI 依赖，也可以选取离线 wheel。原生扩展使用 CPython 3.12 和设备匹配的 `ohos_aarch64` 或 `ohos_x86_64` 标签，扩展应使用解释器可识别的 `.so` 或 `.abi3.so` 后缀，需要 CPython API 时链接子进程库 `libarcanepython.so`。不会构建源码包、执行安装脚本或加载 `.pth`。原生库仍受设备签名与加载限制。

清单的 `services` 是可选对象。`provides`、`requires`、`optional` 各为数组，例如 `{"id":"example.routes/1","transport":"object"}`。`object` 通过已发布的根对象提供服务。`local` 仅用于进程内的 C 表，调用时用指定提供者的获取接口，或在唯一候选时直接获取。`arcane::sdk::ServiceLease` 接管一次归还，移动转移所有权。先检查激活状态，使用期间持有租约，在退出回调前归还，不缓存裸表。必需服务先启用，提供者撤回时消费者暂停。可选服务失效后由调用方选择其他提供者或继续工作。

管理页的重新加载保留能导出的页面状态，进程退出后旧代对象引用失效。请先保存不能导出的草稿。若在原目录直接覆盖了文件，重新加载不能恢复旧文件。使用更新安装包可走备份与恢复流程。只有管理页的强制结束会主动中断整个独立工作进程，用户需核对已提交效果。插件不能接管全局会话调度。

在 Windows 的 `Settings/workbench-management.json` 中，`pluginServices` 是可选的服务偏好。下例的 `project-id` 需替换为宿主提供的项目作用域 ID。编辑时保留其他键，下次启动读取。

```json
{
  "pluginServices": {
    "defaults": [{"id":"example.routes/1","transport":"object","provider":"example.routes.ts"}],
    "projects": {"project-id":[{"id":"example.routes/1","transport":"object","provider":"studio.routes"}]}
  }
}
```

宿主级必需依赖按全局选择启动。项目调用依次采用显式提供者、项目偏好、默认偏好、唯一候选。未启用或有歧义时请先检查提供者列表。C 表可通过 `enumerate`、`acquireFrom` 和 `acquireIn` 选择。对象脚本可通过 `app.plugins.service(id, provider)` 指名调用。旧代引用不能随服务重启自动改投。

Python 同一进程的公开对象回调按序执行，普通方法、对象和工具使用独立的执行队列。不要在对象回调里同步等待同一对象队列。长工具应在安全点检查取消。写入完成后可调用 `ctx.committed(receipt)`，让宿主在收到确认后区分已经发生的写入和待核对的余下工作。回执不要包含凭据。

## Windows 文件页面

用 `examples/FileNotes` 创建两个可以独立设为默认的 Markdown 入口。将 `plugin.arcanenexus` 的 `fileHandlers` 与页面工厂一起放进包。Python 的 `plugin.view_file("reader", ...)` 发布为 `example.markdown.reader`。独立 C++ 执行端用 `ARCANE_PLUGIN_WEB_V1` 的视图表，TypeScript 使用 `worker.mjs` 的视图登记。三者在页面内共用 `JavaScript/arcane.d.ts`。这里的命令只作用于打开该文件的实例。没有文件的普通标签仍用 `arcane.view`。

1. 在干净的 SDK 目录执行 `python arcanenexusdev.py pack examples/FileNotes FileNotes.arcplugin --include page.html`。把包安装并启用，在项目中右键一份 UTF-8 的 `.md` 选择阅读器或工作室。两者都直接显示源文。
2. 每个入口声明本包内唯一的 `id`、`name`、含点后缀数组 `extensions` 和完整 `page`。可选 `sources` 包含 `project`、`attachment`、`asset`，省略时仅项目文件。页面声明还须适用于对应工作区。多个入口可指向同一页面类型。关联以插件 ID 和入口 ID 保存。文件页不在新建普通标签的菜单中列出。
3. 通过 `await arcane.file.read()` 取当前 UTF-8 内容和 `version`、`revision`、`dirty`、`writable`、`handler`。需要逐字节保留编码时用 `read("base64")`。`info()` 只查询状态。不要把用户内容拼到 HTML 里。
4. `onOperation` 先注册接收命令的函数，再用 `setOperations({"edit.find":true,"file.save":true})` 发布完整状态。只声明已实现的命令。页面用 `completed`、`failed`、`cancelled` 或 `unsupported` 回执。省略返回值表示操作完成。宿主处理保存和另存。`onOperation` 和 `onCommit` 的返回值是异步取得的撤订函数。
5. 工作室逐次等待 `submitDraft(data,revision)`，用返回的新修订号继续提交。第三参数可为 `"base64"`。修订冲突时保留本地文本并重新读取。`run("file.save")` 只表示派发。用 `onCommit` 的 `ok` 和 `dirty` 区分实际成功、失败和写入后已有新修改。`arcane.view.save` 只保存视图数据。临时编辑状态应尽早上报，独立进程崩溃时宿主无法恢复从未收到的内容。
6. 用 `arcane.view.submitSelection` 交付选区并通过 `onReveal` 定位。文件、入口、版本由宿主绑定。快速关页时忽略过期回复，释放自己持有的订阅。不要将文档内容、资源地址或进程内对象当作另一个实例的命令目标。
