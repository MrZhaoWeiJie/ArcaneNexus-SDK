# ArcaneNexus 插件接口与调用示例

以下路径相对包含 `arcanenexusdev.py` 的 SDK 根目录。只读本次用到的部分。先看 `SDKInfo.json` 和 `python arcanenexusdev.py help new`，以实际提供的接口和模板为准。SDK 的构建平台、运行命令的电脑和插件的目标系统可以不同。

## 包、运行方式和 ID

| 实现 | 清单 runtime | 入口文件及声明来源 |
| --- | --- | --- |
| Python 后台 | `python` | `main.py` 的模块级 `plugin`，调用约定见 `Python/arcane/__init__.py` |
| TypeScript 后台 | `javascript` | `main.mts` 默认导出对象，编译后加载 `dist/main.mjs`，类型见 `JavaScript/worker.d.mts` |
| 普通 C++ | `native` 或 `native-process` | `ArcanePluginEntry`，接口表及错误码见 `include/ArcanePlugin.h`，C++ 包装见 `include/ArcanePlugin.hpp` |
| WinUI 或 ArkUI 页面 | `native` | 原生 SDK 的示例和目标平台头文件。模板只生成起点，按任务登记页面、工具或文件入口。 |

`plugin.arcanenexus` 是 UTF-8 JSON。保留生成的 `id`，`sdkVersion` 是基础接口版本，`version` 是插件发布版本。`platforms` 中用 `Windows` 和 `HarmonyOS`。脚本可声明两端，原生库每个目标单独打包。`module` 从包根计算，使用正斜杠。普通 C++ 修改 `plugin.arcanenexus.in`，最终清单由 CMake 写入产物目录。

工具、视图、命令和页面方法是不同入口。普通脚本视图、命令使用本地名，宿主按插件 ID 补齐前缀。清单中的文件页面写完整类型。新增工具要有稳定的本地名、用途、读写影响、参数和可读失败原因，模型侧工具别名由宿主生成。

## 批量创建工作标签

脚本视图可在 Python 的 `plugin.view_file` 或 TS 的 `views` 元素中声明 `launch`。Web 页读取 `(await arcane.view.info()).data.launch`。只接受插件声明支持的初始化数据，按业务规则校验。没有初始数据时按正常新建流程打开。示例见 `examples/ProjectPulse`。

```python
plugin.view_file("panel", "数据面板", "page.html", project_only=True,
                 launch={"description": "打开项目数据并定位到指定图层",
                         "path": "optional", "extensions": [".json"], "payload": "layer 为图层名"})
```

路径策略为 `none`、`optional`、`required`。需要文件关联和编辑草稿的页面依旧登记 `fileHandlers`。相关工具可在 Python 用 `page_entries=["panel"]`，TS 用 `pageEntries:["panel"]`，作用是让工具可按入口检索。工具要实际控制页面仍须接受 `page_instance_id` 并检查目标。原生 C++ 用 `ToolDeclaration.pageEntries`，可将已登记的强类型载入工具标记为 `launch` 初始化入口。

Agent 可通过 `list_workbench_pages` 查看精确的来源和入口，直接调用 `open_workbench_page`。例如下面一次打开两个独立实例。替换示例 ID 为目录值。无文件的新建项省略 `paths`，默认文件打开只传 `paths`。支持多个 `items` 分别指定初始参数，回执按输入顺序展开。宿主绑定当前项目、会话和启用代次，调用方不传 `generation`。

```json
{"items":[{"plugin_id":"sample.data","entry_id":"sample.data.panel","paths":["a.json","b.json"],"payload":{"layer":"base"}}]}
```

### 页面状态和批注

- 打开时给 `plugin_id` 和 `entry_id`，后续用回执里的 `page_instance_id`。每个实例的 ID 都不同，包括同一路径打开的两个场景。工作台提供当前会话可见的页面摘要。按需用 `list_workbench_pages` 查看更多。通过 `search_tools` 查操作时使用 `source_type`、`source_id` 和 `entry_id`，插件的 `source_id` 等于其 `plugin_id`。
- 请求 `operate_workbench_page({"page_instance_id":"view-001","operation":"activate"})` 激活原页面。关闭使用 `close_workbench_page({"page_instance_id":"view-001"})`。实际 ID 取自当前会话。对比切换前后页面时，用回执里的 `previous_page_instance_ids` 关联最新快照，别把切换前的画布状态算到新页面上。用户接管或已失效时停止操作。不要用同路径、同标题或当前焦点替代目标。
- Python 和 TypeScript 插件的 Web 页都用 `await arcane.view.publishMetadata({mode:"overview", selectedLayer:3})` 发布本页可供 Agent 阅读的 JSON，传 `null` 撤回。页面业务状态变化后替换当前值。禁止包含密钥、访问令牌和不必要的原文。恢复数据用 `view.save` 单独保存。示例见 `examples/ProjectPulse/Web/main.js`。
- 原生页面在所属 UI 线程发布。Windows 使用 `WorkbenchViewContext::PublishMetadata` 传 JSON 文本或通过 `WindowsPluginInstance::PageMetadata` 返回轻量快照，文件页可实现 `ResourceViewer::PageMetadata`。鸿蒙使用 `NativePageContext::PublishMetadata` 传 JSON 值。只发布当前实例，撤销后丢弃旧回调。禁止在状态查询中做磁盘读取、网络调用或等待渲染。
- 页面提交 `arcane.view.submitSelection({anchor,excerpt,payload})` 时由宿主固定来源和目标草稿。按 `annotation_id` 读取原始批注，匹配 `page_instance_id` 获取最新状态。每条批注保留自己的锚点和版本。修改前检查源版本和选区有效性。批注不能自动授予写入权或关闭权。


## 给 Agent 提供工具

**Python**　纯工具插件可将生成的 `main.py` 换成下面的代码，并移除未使用的模板页面。需要同时提供页面时复用已有的 `plugin` 实例。

```python
import arcane as anx

plugin = anx.Plugin()

@plugin.tool("frame_span",
    description="根据首帧和尾帧返回总帧数，包含首尾两帧，只读。",
    parameters={"first": {"type": "integer", "description": "首帧"},
                "last": {"type": "integer", "description": "尾帧"}})
def frame_span(context: anx.ToolContext, args: dict):
    context.check_cancelled()
    if args["last"] < args["first"]:
        raise anx.PluginError("尾帧早于首帧")
    return {"frames": args["last"] - args["first"] + 1}
```

传入 `{"first":1001,"last":1024}` 应返回 `{"frames":24}`。字段默认必填，选填时用 `required=[...]` 指定必填字段。工具默认限项目会话。用 `context.report(比例, 说明)` 报告进度，写入实际完成后可用 `context.committed(回执)` 记录副作用。示例见 `examples/ShotLedger/main.py`。项目数据用 `get_plugin_path()`，包资源用 `get_package_path()`。无项目时不要假定存在项目目录。

**TypeScript**　在生成的 `main.mts` 中保留 `id` 和 `export default plugin`，把 `tools` 的值替换为下列对象。返回普通 JSON 值，拒绝时抛出错误。

```ts
{
  frame_span: {
    description: "根据首尾帧号返回包含两端的帧数，只读。",
    schema: {
      type: "object",
      properties: {first: {type: "integer"}, last: {type: "integer"}},
      required: ["first", "last"], additionalProperties: false
    },
    async run(ctx, {first, last}) {
      ctx.signal.throwIfAborted()
      if (typeof first !== "number" || typeof last !== "number" || last < first)
        throw new Error("帧号无效")
      return {frames: last - first + 1}
    }
  }
}
```

`ctx.report(progress, message)`、`ctx.committed(receipt)` 返回 Promise。耗时循环检查 `ctx.signal`。仅在独立执行端使用后台 API。鸿蒙运行环境无法假定具备完整 Node.js 能力，跨端代码优先用标准 ECMAScript。示例见 `examples/RenderRoutesTS/main.mts`。

**C++**　沿生成的 `main.cpp` 替换 `hello` 的名字、说明、参数模式及回调。插件类持有 `ArcanePluginTool` 和 `ArcanePluginTools`，在 `Query` 响应 `ARCANE_PLUGIN_TOOLS_V1`。入口通过 `arcane::sdk::PublishInstance` 发布实例。按 `include/ArcaneTools.h` 检查结构大小和回调，解析 `argumentsJson`，轮询 `cancelled(context)`。取消返回 `ARCANE_TOOL_CANCELLED`，成功对 `reply(context, json)` 调用一次并传回其状态。失败给出公开错误并返回 `ARCANE_PLUGIN_FAILED`。捕获异常，禁止跨 C 接口传播。见 `examples/RenderRoutes/RenderRoutes.cpp`。

## 连接 Web 页面和后台

沿用 Python 模板的 `plugin.view_file("home", 标题, 路径)` 与菜单命令返回的 `anx.OpenView("home")`。页面由宿主注入 `arcane`，类型见 `JavaScript/arcane.d.ts`。不要另开本地 HTTP 服务。

```python
@plugin.method("summary")
def summary(context: anx.Context, args: dict):
    return {"project": context.project["name"] if context.project else None}

@plugin.task("count")
def count(context: anx.Context, args: dict, task: anx.Task):
    items = args["items"]
    for index, item in enumerate(items, 1):
        task.check_cancelled()
        task.report(index / len(items), str(item))
    return {"count": len(items)}
```

在页面脚本的异步函数内调用。TS 后台相应登记 `methods` 和 `tasks`。用 `textContent` 展示插件或项目文本。

```js
const summary = await arcane.invoke("summary", {})
const handle = await arcane.startTask("count", {items}, {
  onProgress: ({progress, message}) => showProgress(progress, message)
})
cancelButton.onclick = () => handle.cancel()
try {
  showResult(await handle.result)
} catch (error) {
  showStatus(error.name === "AbortError" ? "已取消" : error.message)
} finally {
  cancelButton.onclick = null
}
```

`items`、按钮及显示函数由页面提供。取消请求的确认与任务最终结果分开。需要查询时在视图声明 `queries=["resource.files", "plugin.workspace"]` 等实际所需项，再调用 `arcane.query("resource.files", {paged:true})` 或 `arcane.workspace.getProject()`。分页沿用 `revision` 和 `next`，变更后重新读取。订阅 `arcane.workspace.onChanged` 需声明 `events=["workspace.changed"]`，关闭页面时调用返回的取消订阅函数。

设置通过 `plugin.settings` 和 `arcane.settings.read/stage/write/reset` 处理作用域、类型和期望修订。快捷键使用 `plugin.shortcut`、`arcane.view.onShortcut` 和 `setMode`，跟随当前焦点页。界面缩放与正文缩放分别响应 `onZoom`。语言切换只更新文案。见 `examples/ProjectPulse/main.py` 和 `examples/ProjectPulse/Web/main.js`。

## 文件页、草稿和批注

需要 Agent 操作真实文件页时，用 `fileHandlers` 声明入口，在文件控件就绪后调用 `await arcane.file.onAgentOperation((operation, payload) => ...)`，为 `inspect` 返回 `{ok:true,operations:{...}}` 和当前状态。参数与专业动作由插件定义。通过草稿通道交付修改，切换文件或接管后不重放。参考 `examples/FileNotes/page.html` 和 `AgentTools.md` 的文件页协议。Windows 原生查看器使用 `ResourceViewer::Agent`，鸿蒙原生控件从 `file.document` 登记并回复同一事件。

参考 `examples/FileNotes/plugin.arcanenexus`、`main.py` 和 `page.html`。例如在清单加入下列字段，将占位符替换为实际 ID，并以 `plugin.view_file("studio", ...)` 注册同名本地视图。根目录的 `page.html` 在打包时加 `--include page.html`。

```json
{"fileHandlers":[{"id":"studio","name":"文本编辑","extensions":[".md"],"page":"<插件ID>.studio"}]}
```

- `await arcane.file.read("utf8")` 返回内容、版本、修订和可写状态。二进制用 `"base64"`。只读来源不写入。编辑时串行执行 `await arcane.file.submitDraft(data, revision, encoding)`，下一次使用回执中的新修订。拒绝时保留本地未提交内容。
- 用 `file.setOperations` 和 `file.onOperation` 登记支持的操作，返回 `completed`、`cancelled`、`failed` 或 `unsupported`。先订阅 `arcane.file.onCommit`，草稿提交完成后调用 `arcane.file.run("file.save")`。派发回执只表示已接收操作。按提交回执的 `ok`、`dirty`、`revision` 判断实际保存结果。`arcane.view.save(data, version)` 仅保存页面恢复状态。
- 选择时固定原文、锚点和定位数据。例如 `await arcane.view.submitSelection({anchor, excerpt, payload:{range:[start,end],unit:"utf16-lf",revision}})`。宿主管理文件身份、源版本和接收草稿。通过 `arcane.view.onReveal` 校验位置、版本和坐标单位后回跳。位置过期时说明原因并保留当前编辑，不覆盖文件。业务数据使用 JSON，二进制使用字节通道或资源引用。

## 对象、服务与撤回

需要公开有状态对象时参考 `examples/StudioPalette/main.py` 的 `plugin.publish`、TS 的 `objects` 与 `object(ctx, request, bytes)`、C++ 的 `include/ArcaneObjects.h`。返回可序列化值和可选字节，按接口定义释放对象。工具与对象各自登记。

原生服务使用 `include/ArcaneServices.h`，清单 `services.provides/requires/optional` 与实际契约 ID、版本、传输方式一致。通过宿主按提供者、项目和代次获取租约。先检查 `active`，在最后一个调用、对象和回调结束后由所有者执行一次 `release`。停用时停止接收、排空并撤回，旧句柄不能用于新代次。媒体接口见 `include/ArcaneMediaApi.h`。

## 跨平台开发与原生交付

普通 C++ 的业务源码可共用。原生控件工程选 `--language cpp` 和单一目标。仓库 main 和两个原生包均提供双端模板源码。原标签中的基础 ZIP 只带普通模板。运行 `help new` 查看当前目录的模板。可直接用一个匹配的原生包从创建走到打包，不用混合解压。下载与完整命令见 SDK 仓库 `docs/NativePages.md`。

| 目标 | 在 `SDKInfo.json` 核对 | 链接入口 |
| --- | --- | --- |
| WinUI | `distribution=windows-native`、`configuration=Release`、x64、`/MD`、`iteratorDebugLevel=0` | `ArcaneSdkDir` 指向含 `ArcaneWorkbenchSDK.props` 的目录 |
| ArkUI | `distribution=harmony-native`、`configuration=Release`、`nativeSdk=26.0.1.130`、`c++_shared` | `ArcaneNexusHarmonySDK_DIR` 指向含 `ArcaneNexusHarmonySDKConfig.cmake` 的目录 |

页面 ABI 6 之外还要核对目标工具链。收到编译器或运行库不匹配提示时检查实际 SDK 目录，尤其是 `DEVECO_HOME` 是否仍指向 Beta。两端的导入库只供链接，`pack` 的输入是本次生成的插件目录。

**Windows 目标**　在配套的 Visual Studio 开发者 PowerShell 中使用匹配的 MSVC 和 Windows SDK。普通 C++ 的双平台工程可用下列命令生成 Windows 包。

```powershell
cmake -S ../Tools -B ../out/tools-win -A x64 "-DCMAKE_PREFIX_PATH=$PWD"
cmake --build ../out/tools-win --config Release
python arcanenexusdev.py pack ../out/tools-win/package/Release ../out/Tools-Windows.arcplugin
```

WinUI 模板见 `examples/ShotCards`，从 `ShotCards.cpp` 的 `Initialize` 和 `Bind` 入手。定义、适配器、命令前缀和清单身份要一致。原生页面按当前代次登记并撤回。使用目标 SDK 的 `docs/PluginGuide.md`，按其说明接入文件、选区、菜单及界面线程。工程可以在另一台电脑生成，构建时把 `ArcaneSdkDir` 指向 Windows 原生 SDK 根目录，保留末尾路径分隔符。

```powershell
$info = Get-Content ./SDKInfo.json -Raw | ConvertFrom-Json
MSBuild.exe ../Cards/ShotCards.vcxproj /restore /p:Platform=x64 /p:Configuration=Release "/p:VCToolsVersion=$($info.vcToolsVersion)" "/p:ArcaneSdkDir=$PWD/"
if ($LASTEXITCODE) { throw 'ShotCards build failed' }
python arcanenexusdev.py pack ../Cards/x64/Release/package ../out/Cards-Windows.arcplugin
```

Windows 原生控件在界面线程上创建、更新和撤销。准备阶段声明视图类型，`Bind` 内根据当前启用来源调用 `RegisterViews`。将宿主传入的实例、作用域和代次保留在对应页面。文件查看器通过 `ResourceViewerContext` 交接选区，按当前宿主提供的 `EditAnnotation` 接口发往会话。模板中的附件预览、工具和菜单各自独立，按需替换。

**HarmonyOS 目标**　普通 C++ 使用 DevEco Native SDK 的目标工具链和 `CMAKE_PREFIX_PATH`。如果目标要求对库签名，在编译后、打包前签名。ArkUI 模板见 `examples/NativeCard`，从 `CardModule` 和 `OpenCard` 入手。用 `RegisterViews` 登记类型，页面工厂创建独立节点，所有者负责在 UI 线程释放。首次收到 `state` 后用 `post` 提交请求，以同一 `id` 的 `reply` 取得结果。文件读写走 `file.document`，例如 `{"op":"file.document","id":"source","args":{"op":"read","encoding":"utf8"}}`。批注走 `selection`，参数含 `anchor`、`excerpt`、`payload`。页面关闭或撤回后丢弃迟到结果。按鸿蒙原生 SDK 根目录的 `README.md` 配置 `ArcaneNexusHarmonySDK_DIR`，`-S` 指向已有工程，跳过新建命令。PC 与平板按实际架构选择 `arm64-v8a` 或 `x86_64`，分别使用构建目录，保持同一插件 ID。

**ArkUI 工程**使用原生 SDK 内 `docs/NativePages.md` 的命令。将 `-S` 指向前面创建的 `../Card`，`-B` 指向每个架构的输出目录。使用 `SDKInfo.json` 里的 `configuration`、`compatibleSdkVersion` 和 `runtime`。首次构建后检查清单的 `module` 是 `libNativeCard.so`，确认包内没有 `libarcaneworkbench.so`。

**仅适用于普通 C 接口的示例**　在 Windows 开发机上将 `DEVECO_HOME` 指向 DevEco Studio，`-S` 指向用 `--platform both` 或 `harmonyos` 创建的普通 C++ 工程。下面的 `c++_static` 用于这个独立命令示例。ArkUI 页面需要上面的共享运行库配置。

```powershell
$oh = "$env:DEVECO_HOME/sdk/default/openharmony/native"
$hm = "$env:DEVECO_HOME/sdk/default/hms/native"
$tools = "$oh/build-tools/cmake/bin"
& "$tools/cmake.exe" -S ../Tools -B ../out/tools-oh -G Ninja `
    "-DCMAKE_MAKE_PROGRAM=$tools/ninja.exe" `
    "-DCMAKE_TOOLCHAIN_FILE=$hm/build/cmake/hmos.toolchain.cmake" `
    "-DOHOS_SDK_NATIVE=$oh" "-DHMOS_SDK_NATIVE=$hm" `
    "-DCMAKE_PREFIX_PATH=$PWD" -DCMAKE_BUILD_TYPE=Release `
    -DOHOS_ARCH=arm64-v8a -DOHOS_COMPATIBLE_SDK_VERSION=22 "-DOHOS_STL=c++_static"
& "$tools/cmake.exe" --build ../out/tools-oh
python arcanenexusdev.py pack ../out/tools-oh/package/Release ../out/Tools-HarmonyOS-arm64.arcplugin
```

两个平台都从构建输出的包目录打包，只带本插件的库及其声明的资源。开发机具备编译条件不等于目标设备允许加载。交付时分别说明构建、签名、宿主安装和实际运行的结果。
