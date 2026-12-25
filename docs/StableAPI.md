# C 与 C++ 插件开发指南

基础 SDK 提供版本化 C 接口和可选的 C++ 包装器。它适合添加帮助菜单命令、提供进程内服务、调用可用的媒体服务。需要带界面的标签页时，可使用 [Python 与 Web](Python插件与SDK.md)。本开发包不包含宿主的 WinUI C++ 接口。

## 从 Hello 开始

先按 [仓库首页](../README.md) 编译并运行 [Hello](../examples/Hello)。新建工程时，给清单中的 `id`、入口返回值和命令 ID 的前缀使用同一个稳定插件 ID。以 `example.sdk.hello` 为例，命令 ID 是 `example.sdk.hello.greet`，清单中的 `module` 指向实际生成的插件 DLL。升级时保留插件 ID。

在 CMake 项目中加入以下配置，使用 `-DCMAKE_PREFIX_PATH` 指向本开发包的根目录。目标名与源文件名请按工程调整。

```cmake
find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)
add_library(MyCommand MODULE MyCommand.cpp)
target_compile_features(MyCommand PRIVATE cxx_std_17)
target_link_libraries(MyCommand PRIVATE ArcaneNexus::PluginSDK)
```

该目标只负责提供头文件搜索路径。C 项目可以直接包含 [ArcanePlugin.h](../include/ArcanePlugin.h)。DLL 的目标架构必须与宿主一致。开发包的 CMake 版本、清单 `sdkVersion` 对应的 C ABI 版本和各个服务的版本分别检查。C ABI v1 通过函数表传递指针和固定宽度字段，不跨模块传递 STL 容器或 C++ 对象的所有权。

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

在 SDK 根目录用 `python Python/dev.py pack examples/ClangdLite ClangdLite.arcplugin` 打包，在插件管理中从本地安装，确认来源后启用。代码编辑器插件需同时启用。打开项目文件后查看底部的服务名称。未提供专用语法定义的新语言仍可使用 LSP，语法着色取决于编辑器已提供的语言定义。

- `id` 在包内唯一，宿主拼接插件 ID 作为命名空间。`languages` 和 `extensions` 都是非空列表，使用小写后缀并保留开头的点。语言 ID 或后缀匹配时可以接管该文件，已知后缀优先沿用列表中匹配的语言 ID，其他后缀取第一个 ID。
- 仅支持本机 stdio。`command` 填 PATH 中的程序名，可以带 `.exe`，不接受路径或批处理文件。`args` 按元素分隔，不拼接命令行。参数不得含控制字符。进程启动实际受操作系统命令行表示能力影响。
- 同一文件优先匹配已启用的第三方声明，按插件 ID、包内声明顺序尝试，然后尝试内置提供方。停用插件时撤回登记，服务切换后重新发送当前打开的文档。缺少可用工具时仍可编辑和保存。
- 语言服务拥有当前 Windows 账户权限，可读取工程，接收已打开文档及未保存的改动。只安装和启用可信插件及本机工具。第三方声明只登记服务，未授权下载或执行安装脚本。Windows 内置的 clangd、Pyright 和 tsgo 可在项目主会话通过 `/installlsp` 单独管理，应用受管目录不会添加到 PATH。

## Windows 独立进程与本地服务

以下命令在公开 SDK 根目录运行。示例工具都按需发现。用批次 `7319` 对照预期队列 `Orchid-7` 和回执 `RX-4PT9`。C++ 两种模式使用同一 ID，一次安装一种。

```powershell
$sdk = (Get-Location).Path
cmake -S examples/RenderRoutes -B build/routes -A x64 "-DCMAKE_PREFIX_PATH=$sdk" -DARCANE_ISOLATED=ON
cmake --build build/routes --config Release
python Python/dev.py pack build/routes/package/Release build/Routes.arcplugin
python Python/dev.py pack examples/RenderRoutesPython build/RoutesPython.arcplugin
tsc --target es2022 --module nodenext --strict --outDir build/routes-ts examples/RenderRoutesTS/main.mts
Copy-Item -LiteralPath examples/RenderRoutesTS/plugin.arcanenexus -Destination build/routes-ts
Copy-Item -LiteralPath examples/RenderRoutesTS/Locales -Destination build/routes-ts -Recurse
python Python/dev.py pack build/routes-ts build/RoutesTS.arcplugin
```

在插件管理中安装包并启用。C++ 设 `ARCANE_ISOLATED=OFF` 对应 `native`，由宿主加载 DLL。`native-process` 由 Windows 工作进程装载同一入口，采用工具、命令、对象和 Web 声明。进程内 WinUI 工厂、图形指针和本地 C 服务不能跨进程。Python 使用应用中选择的环境。TypeScript 编译为 `.mjs`，业务入口使用 `runtime: "javascript"`，在包内 `runtime/node.exe` 或本机 PATH 中查找 Node.js。运行时无需 tsc。页面脚本独立使用 `arcane.js`。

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

1. 在干净的 SDK 目录执行 `python Python/dev.py pack examples/FileNotes FileNotes.arcplugin --include page.html`。把包安装并启用，在项目中右键一份 UTF-8 的 `.md` 选择阅读器或工作室。两者都直接显示源文。
2. 每个入口声明本包内唯一的 `id`、`name`、含点后缀数组 `extensions` 和完整 `page`。可选 `sources` 包含 `project`、`attachment`、`asset`，省略时仅项目文件。页面声明还须适用于对应工作区。多个入口可指向同一页面类型。关联以插件 ID 和入口 ID 保存。文件页不在新建普通标签的菜单中列出。
3. 通过 `await arcane.file.read()` 取当前 UTF-8 内容和 `version`、`revision`、`dirty`、`writable`、`handler`。需要逐字节保留编码时用 `read("base64")`。`info()` 只查询状态。不要把用户内容拼到 HTML 里。
4. `onOperation` 先注册接收命令的函数，再用 `setOperations({"edit.find":true,"file.save":true})` 发布完整状态。只声明已实现的命令。页面用 `completed`、`failed`、`cancelled` 或 `unsupported` 回执。省略返回值表示操作完成。宿主处理保存和另存。`onOperation` 和 `onCommit` 的返回值是异步取得的撤订函数。
5. 工作室逐次等待 `submitDraft(data,revision)`，用返回的新修订号继续提交。第三参数可为 `"base64"`。修订冲突时保留本地文本并重新读取。`run("file.save")` 只表示派发。用 `onCommit` 的 `ok` 和 `dirty` 区分实际成功、失败和写入后已有新修改。`arcane.view.save` 只保存视图数据。临时编辑状态应尽早上报，独立进程崩溃时宿主无法恢复从未收到的内容。
6. 用 `arcane.view.submitSelection` 交付选区并通过 `onReveal` 定位。文件、入口、版本由宿主绑定。快速关页时忽略过期回复，释放自己持有的订阅。不要将文档内容、资源地址或进程内对象当作另一个实例的命令目标。
