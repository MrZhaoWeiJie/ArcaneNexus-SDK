# ArcaneNexus 插件接口与调用示例

以下路径相对包含 `arcanenexusdev.py` 的 SDK 根目录。只读本次用到的部分。先看 `SDKInfo.json` 和 `python arcanenexusdev.py help new`，以实际提供的接口和模板为准。SDK 的构建平台、运行命令的电脑和插件的目标系统可以不同。

## 包、运行方式和 ID

| 实现 | 清单 runtime | 入口文件及声明来源 |
| --- | --- | --- |
| Python 后台 | `python` | `main.py` 的模块级 `plugin`，调用约定见 `Python/arcane/__init__.py` |
| TypeScript 后台 | `javascript` | `main.mts` 默认导出对象，编译后加载 `dist/main.mjs`，类型见 `JavaScript/worker.d.mts` |
| 普通 C++ | `native` 或 `native-process` | `ArcanePluginEntry`，接口表及错误码见 `include/ArcanePlugin.h`，C++ 包装见 `include/ArcanePlugin.hpp` |
| WinUI 或 ArkUI 页面 | `native` | 统一 SDK 内的 `examples/` 和 `Native/<平台>/include/`。模板只生成起点，按任务登记页面、工具或文件入口。 |

`plugin.arcanenexus` 是 UTF-8 JSON。保留生成的 `id`，`sdkVersion` 是基础接口版本，`version` 是插件发布版本。`platforms` 中用 `Windows` 和 `HarmonyOS`。脚本可声明两端，原生库每个目标单独打包。`module` 从包根计算，使用正斜杠。普通 C++ 修改 `plugin.arcanenexus.in`，最终清单由 CMake 写入产物目录。

Windows 进程内 DLL 如实现了独立窗口启动入口，须成对声明 `option`（如 `--example.view`）和 `dataDirectory`（单个目录名）。普通标签页无需这两项。鸿蒙、脚本和独立进程包不带这两项。打包有外部依赖的插件时，每个额外库和许可文件分别用 `--include` 指定包内相对路径。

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
- 原生页面在所属 UI 线程发布。V1 页面用 `host.post` 发 `{"op":"metadata","args":{"hex":"#3366FF"}}`，恢复数据另走 `restore`。以下是既有 C++ ABI 6 的做法。Windows 使用 `WorkbenchViewContext::PublishMetadata` 传 JSON 文本或通过 `WindowsPluginInstance::PageMetadata` 返回轻量快照，文件页可实现 `ResourceViewer::PageMetadata`。鸿蒙使用 `NativePageContext::PublishMetadata` 传 JSON 值。只发布当前实例，撤销后丢弃旧回调。禁止在状态查询中做磁盘读取、网络调用或等待渲染。
- 页面提交 `arcane.view.submitSelection({anchor,excerpt,payload})` 时由宿主固定来源和目标草稿。按 `annotation_id` 读取原始批注，匹配 `page_instance_id` 获取最新状态。每条批注保留自己的锚点和版本。修改前检查源版本和选区有效性。批注不能自动授予写入权或关闭权。


## 项目资源与功能页操作

- 需要列出或读取当前项目文件时，先确认宿主支持 `arcane.resources/1`（alpha.3）。Python 工具用 `context.resources`，TS 用 `await ctx.resources.search(".", {extensions:[".glb"]})`。C/C++ 检查 [arcane_tool_resources(call)](../../../include/ArcaneResources.h)，仅在工具线程借用。Web 或 V1 原生功能页在 `queries` 中登记 `resource.query`。统一 SDK 的 `docs/StableAPI.md` 提供完整用法。
- `list` 列直接子项，`search` 默认递归，按 `next` 和 `revision` 翻页。`stat`、`exists`、`read` 支持批量，按顺序逐项检查 `ok`。索引未就绪、拒绝访问和文件不存在要分别处理。读取二进制时使用原生字节回调或显式选择 base64。
- 正文搜索用 `searchText`，核对 `complete`。页面声明 `workspace.changed` 订阅树修订变化，Web 使用 `arcane.resources.watch`，原生接收 `resource.changed`。页面编辑走原草稿通道。
- 在获准的工具中按需调用 `write`、`createDirectory`、`copy`、`move`、`remove`、`importAttachment`、`exportAttachment`。Python 使用对应蛇形方法名。替换或删除文件用 `read` 返回的 `version` 填入 `expectedVersion`，删除空目录用 `stat` 返回的版本。附件导出仅可使用当前调用新导入的 ID。批次允许部分成功，核对每项回执，不自动重放写操作。
- 普通标签可按实例用 `arcane.page.onAgentOperation` 或原生 `page.agent` 登记 `inspect` 和业务动作，提供可用参数和结果，接管或关闭时停止。真实文件页继续用 `arcane.file.onAgentOperation`。参见 [Hello 的 Web 操作](../../../examples/HelloArcaneNexus/Web/main.js)、[原生授权与回执](../../../include/ArcanePageControl.h) 和统一 SDK 的 `docs/AgentTools.md`。不要把业务动作实现为任意脚本执行入口。

## 给 Agent 提供工具

**Python**　纯工具插件可将生成的 `main.py` 换成下面的代码，并移除未使用的模板页面。需要同时提供页面时复用已有的 `plugin` 实例。

```python
import arcane as anx

plugin = anx.Plugin()
@plugin.tool("color_hex", description="把 24 位 RGB 整数转换为 #RRGGBB。",
             parameters={"rgb": {"type": "integer", "minimum": 0, "maximum": 0xFFFFFF}})
def convert(context: anx.ToolContext, args: dict):
    context.check_cancelled()
    rgb = args["rgb"]
    if type(rgb) is not int or not 0 <= rgb <= 0xFFFFFF:
        raise anx.PluginError("无效的颜色")
    return {"rgb": rgb, "hex": f"#{rgb:06X}"}
```

传入 `{"rgb":255}` 应返回 `{"rgb":255,"hex":"#0000FF"}`。字段默认必填，选填时用 `required=[...]` 指定必填字段。工具默认限项目会话。用 `context.report(比例, 说明)` 报告进度，写入实际完成后可用 `context.committed(回执)` 记录副作用。示例见 `examples/HelloArcaneNexus/main.py`。项目数据用 `get_plugin_path()`，包资源用 `get_package_path()`。无项目时不要假定存在项目目录。

**TypeScript**　在生成的 `main.mts` 中保留 `id` 和 `export default plugin`，把 `tools` 的值替换为下列对象。返回普通 JSON 值，拒绝时抛出错误。

```ts
{
  color_hex: {
    description: "把 24 位 RGB 整数转换为 #RRGGBB。",
    schema: {
      type: "object",
      properties: {rgb: {type: "integer", minimum: 0, maximum: 16777215}},
      required: ["rgb"], additionalProperties: false
    },
    async run(ctx, {rgb}) {
      ctx.signal.throwIfAborted();
      if (typeof rgb !== "number" || !Number.isInteger(rgb) || rgb < 0 || rgb > 0xffffff)
        throw new Error("无效的颜色");
      return {rgb, hex: "#" + rgb.toString(16).padStart(6, "0").toUpperCase()};
    }
  }
}
```

`ctx.report(progress, message)`、`ctx.committed(receipt)` 返回 Promise。耗时循环检查 `ctx.signal`。仅在独立执行端使用后台 API。鸿蒙运行环境无法假定具备完整 Node.js 能力，跨端代码优先用标准 ECMAScript。示例见 `examples/HelloArcaneNexus/TypeScript/main.mts`。

**C++**　沿生成的 `main.cpp` 替换 `hello` 的名字、说明、参数模式及回调。插件类持有 `ArcanePluginTool` 和 `ArcanePluginTools`，在 `Query` 响应 `ARCANE_PLUGIN_TOOLS_V1`。入口通过 `arcane::sdk::PublishInstance` 发布实例。按 `include/ArcaneTools.h` 检查结构大小和回调，解析 `argumentsJson`，轮询 `cancelled(context)`。取消返回 `ARCANE_TOOL_CANCELLED`，成功对 `reply(context, json)` 调用一次并传回其状态。失败给出公开错误并返回 `ARCANE_PLUGIN_FAILED`。捕获异常，禁止跨 C 接口传播。见 `examples/HelloArcaneNexus/Cpp/HelloColor.cpp`。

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

先查实际 SDK 的 `include/` 和 `docs/NativePages.md`。alpha.3 SDK 新增了以下进程内可选表，不能假定 alpha.2 客户端支持。普通控件和绘制优先使用 `arcane.page.native/1`。固定文件入口留在清单，依赖运行环境才改用 `arcane.file.handlers/1`，同一工厂的多个初始状态可用 `arcane.page.presets/1`。入口 ID、页面类型和文件身份各自稳定。不要借新建入口传入宿主授权或覆盖调用方。

会话效果、预览、文档编解码和代码编辑分别参考 `ArcaneSessionEffects.h`、`ArcaneAssetPreview.h`、`ArcaneDocumentCodec.h`、`ArcaneEditor.h`。项目工具见 `ArcaneEditorTools.h`，鸿蒙语言客户端使用 `ArcaneEditorProcess.h` 已绑定的服务。浏览器脚本只消费 `ArcaneBrowserTabs.h` 规定的当次调用。需要 C++ 高级适配时单独注明平台依赖和重新编译条件。验收旧版兼容时保留原始插件二进制。

需要生命周期通知或异步页面命令时，沿用 `arcane.page.native/1` 并按需实现 `arcane.page.control/1`，参考 `examples/HelloArcaneNexus/Cpp/Palette.h`。核对当前挂载和读写授权，在首次副作用前调用 `dispatch`。异步工作在入口返回前保留授权，完成后交付一次 JSON 回执并释放。撤权后严禁重放。工作线程以 `begin/end` 配对，不能把页面指针或项目访问表保存到下次调用。

专用图形与浏览器接口见 `ArcaneGraphics.h`、`ArcaneGraphicsTools.h`、`ArcaneBrowserProvider.h`、`ArcaneBrowserPage.h`。普通插件只需采用匹配场景的接口。自带 Web 页应使用本页的自愿操作通道。不得借用其他标签的浏览器会话。

普通 C++ 业务源码可共用。原生控件工程选 `--language cpp` 和单一目标。使用 GitHub 对应版本的 `ArcaneNexus-<版本>-SDK.zip`。一个 ZIP 同时提供两个平台的模板、接口与 Release 导入库。以下命令从统一 SDK 根目录运行。完整步骤见 `docs/NativePages.md`。

| 目标 | 在各自的 `SDKInfo.json` 核对 | 链接入口 |
| --- | --- | --- |
| WinUI | `windows-native`、Release、x64、`/MD`、`iteratorDebugLevel=0` | `ArcaneSdkDir` 指向 `Native/Windows/`，保留末尾分隔符 |
| ArkUI | `harmony-native`、Release、`nativeSdk=26.0.1.130`、`c++_shared` | `ArcaneNexusHarmonySDK_DIR` 指向 `Native/HarmonyOS/` |

先确认目标客户端支持页面 V1。`ArcaneNativePages.h` 定义 `ARCANE_PLUGIN_NATIVE_PAGES_V1` 的 C 表，`ArcaneNativePages.hpp` 仅在插件内部包装对象。页面 `open` 接收临时输入，保活独立根控件至 `destroy`。首次 `state` 后投递请求，`locate` 校验原始 `selection.payload` 再重绘。客户端普通更新保留原包。原版 alpha.2 使用原版 SDK 的 C++ 页面 ABI 6，需精确匹配目标指纹。收到编译器或运行库不匹配提示时检查实际 SDK 目录，尤其是 `DEVECO_HOME` 是否仍指向 Beta。两端的导入库只供链接，`pack` 的输入是本次生成的插件目录。

**Windows 目标**　在配套的 Visual Studio 开发者 PowerShell 中使用匹配的 MSVC 和 Windows SDK。普通 C++ 的双平台工程可用下列命令生成 Windows 包。

```powershell
cmake -S ../Tools -B ../out/tools-win -A x64 "-DCMAKE_PREFIX_PATH=$PWD"
cmake --build ../out/tools-win --config Release
python arcanenexusdev.py pack ../out/tools-win/package/Release ../out/Tools-Windows.arcplugin
```

WinUI 模板见 `examples/HelloArcaneNexus/Windows`。从 `HelloWinUI.cpp` 的 `Query` 和 `ColorPage` 入手，保持命令前缀、清单和语言资源一致。见统一 SDK 的 `docs/PluginGuide.md` 和 `Native/Windows/README.md`。

```powershell
$info = Get-Content ./Native/Windows/SDKInfo.json -Raw | ConvertFrom-Json
MSBuild.exe ../MyPalette/HelloWinUI.vcxproj /restore /p:Platform=x64 /p:Configuration=Release "/p:VCToolsVersion=$($info.vcToolsVersion)" "/p:ArcaneSdkDir=$PWD/Native/Windows/"
if ($LASTEXITCODE) { throw 'HelloWinUI build failed' }
python arcanenexusdev.py pack ../MyPalette/x64/Release/package ../out/MyPalette-Windows.arcplugin
```

Windows 色板通过 `ArcaneNativePages` 登记标签与只读文件页。`open` 创建并保活 WinUI 根控件，`event` 在原实例上处理选色和批注定位。宿主移除控件后才调用 `destroy`。以上操作都在控件所属的 UI 线程进行。

**HarmonyOS 目标**　普通 C++ 使用 DevEco Native SDK 的目标工具链和 `CMAKE_PREFIX_PATH`。如果目标要求对库签名，在编译后、打包前签名。ArkUI 模板见 `examples/HelloArcaneNexus/HarmonyOS`，从 `Query` 和 `ColorPage` 入手。在 `Palette.h` 声明类型，页面工厂创建独立节点，所有者负责在 UI 线程释放。首次收到 `state` 后用 `post` 提交请求，以同一 `id` 的 `reply` 取得结果。文件读写走 `file.document`，例如 `{"op":"file.document","id":"source","args":{"op":"read","encoding":"utf8"}}`。批注走 `selection`，参数含 `anchor`、`excerpt`、`payload`。页面关闭或撤回后丢弃迟到结果。按 `docs/NativePages.md` 将 `ArcaneNexusHarmonySDK_DIR` 指向 `Native/HarmonyOS/`，`-S` 指向已有工程，跳过新建命令。PC 与平板按实际架构选择 `arm64-v8a` 或 `x86_64`，分别使用构建目录，保持同一插件 ID。

**ArkUI 工程**使用统一 SDK 内 `docs/NativePages.md` 的命令。将 `-S` 指向前面创建的 `../MyArkPalette`，`-B` 指向每个架构的输出目录。使用 `SDKInfo.json` 里的 `configuration`、`compatibleSdkVersion` 和 `runtime`。模板产物位于 `package/HelloArkUI`。打包前确认清单的 `module` 是 `libHelloArkUI.so`，包内没有 `libarcaneworkbench.so`。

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
