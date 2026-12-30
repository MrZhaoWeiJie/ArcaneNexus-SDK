# 怎样让 Agent 找到并用对你的工具

比如用户想知道 RGB 整数 255 对应什么颜色。用 [Hello ArcaneNexus](../examples/HelloArcaneNexus/main.py) 把颜色转换函数注册给 Agent。按钮与工具调用共用这个函数，不用另外启动服务。

## 先选对入口

| 目标 | 开发入口 | 生命周期 |
| --- | --- | --- |
| Web 页面与工具共用一个函数 | [Python](../examples/HelloArcaneNexus/main.py) 的 `@plugin.tool` | 由插件管理器启停 |
| 原生 C++ 工具 | [HelloColor](../examples/HelloArcaneNexus/Cpp/HelloColor.cpp) 的 `ARCANE_PLUGIN_TOOLS_V1` | 由宿主查询函数表 |
| 供其他客户端共用独立服务 | [ShotDelivery](../examples/ShotDelivery/shot_service.py) 的 stdio MCP 服务 | 在「MCP 管理」单独配置和启停 |
| 点击菜单或操作网页 | 命令、页面方法和页面任务 | 只有显式声明为工具的功能才可由 Agent 调用 |
| 说明何时、按什么步骤操作 | Skill 的说明和正文 | 步骤涉及工具时仍需有调用权限 |

## 操作插件功能页

在 Windows 或鸿蒙工作台的会话中输入 `@`，可按已启用插件的名字、ID 或简介查找当前作用域有可独立调用工具的来源。选择后插入与文件、标签同样的行内引用块，例如 `@图形工作室`。草稿和历史用 `plugin_ref` 保存稳定插件 ID，用 `title` 保存选中时的名称。引用可整块复制、粘贴和删除，粘贴时来源不可用则保留为文字。手输或历史中的普通 `@插件ID` 文本不会被解析为插件引用。结构化引用只提示本轮优先发现这个来源的工具。只有当前会话获准使用、未被排除且装得下的工具才会进入模型请求。提及插件不会打开页面、自动执行工具、代替授权或取得某个标签的控制权。插件停用时撤回相应来源。要操作某个已打开的标签，仍须提供它的真实引用或使用已获准的页面实例。

描述应包含用户会说的业务词、支持的文件类型和可直接使用的参数。搜索会匹配工具名、说明、来源 ID 和简介。图形工作室可以只接收一个项目模型路径，自行新建页面并载入。提供类似能力时，插件应先验证输入，区分新建和复用已有实例，对外返回实际结果。

Windows 与鸿蒙使用同一套命令。插件在工作台登记可从「＋」独立新建的页面后，主会话可按当前权限发现和打开它。只提供文件处理器、菜单或后台工具的插件无需声明额外页面。

| 命令 | 参数和结果 |
| --- | --- |
| `list_workbench_pages` | 当前工作台可开的 `entries` 和本会话可定位的工作页面 `instances`。可按 `plugin_id`（插件名或 ID）、`scope`（global / project）、`entry_id` 和项目相对路径 `path` 过滤。只读已发布声明。 |
| `open_workbench_page` | 传 `items` 数组。每项可给 `plugin_id`、`entry_id`、`paths` 和插件定义的 `payload`。只有 `paths` 时按默认关联打开。宿主绑定当前代次。 |
| `operate_workbench_page` | 传 `page_instance_id`、`operation` 和可选 `payload_json`。`activate` 激活原实例，回执中的 `previous_page_instance_ids` 列出切换前活动窗口内其他可见页的 ID，无此类页面时省略。看实例的 `actions` 决定能否 `inspect`、调用插件提供的操作。`capture`、`save`、`save_as` 仅用于文件页。另存只创建新文件。 |
| `close_workbench_page` | 只传 `page_instance_id`。只关闭本会话创建的有效功能页或干净文件页。接管、操作中、未保存或已失效时拒绝。网页沿用浏览器关闭权限。 |

```json
{
  "items": [
    {"plugin_id":"arcane.workbench.graphics","entry_id":"scene","paths":["models/a.glb","models/b.glb"]},
    {"plugin_id":"arcane.workbench.graphics","entry_id":"canvas","paths":["sky.frag"],"payload":{"animate":true}},
    {"paths":["notes.md","report.pdf"]}
  ]
}
```

每个路径对应一次打开，按组序和路径顺序展开。新建空页时省略 `paths`，重复新建可重复传入同一入口。显式空数组无效。同一文件的独立场景可打开多次。已打开的文档按原有文件规则复用草稿，不改变默认打开方式或转移关闭权。多选不隐含并发。逐项看 `ok`、`state`、`created`、`page_instance_id`、`result` 或 `error`，部分成功时只处理失败项，取消时保留已完成的结果。`mounted` 表示宿主已挂载，`loading` 表示仍在加载，`ready` 表示插件已确认载入。代次是校验信息，不作为调用参数。

工具目录可用 `search_tools({"view":"sources","query":"图形工作室"})` 查来源，再用 `view:"browse"` 配合 `source_type`、`source_id`、`entry_id` 或 `scope` 筛选。也可以直接按业务词搜索。网页插件的页面声明可增加 `launch`，通过 `(await arcane.view.info()).data.launch` 读取初始的 `path` 和 `payload`。Python 工具使用 `page_entries`，TS 工具使用 `pageEntries` 关联本地页面名。详见插件开发 Skill 的接口参考。

### 当前页面与历史批注

工作台向会话按需附带最新页面快照。每个 `page_instance_id` 只描述一次，包含 `selected`、`visible`、`window_active`、`control`、`actions` 和状态修订 `revision`。插件在 `metadata` 中发布业务状态。渲染表面的 `presented` 独立于标签选中状态。使用 `read_annotation({"annotation_id":"实际批注 ID"})` 读取选取时的快照。按原实例关联页面，不要将过期批注改投新开的同路径文件。

输入中明确引用了标签时，快照中的 `tab_ref_id` 可用于匹配该条 `tab_ref`。操作页面始终传 `page_instance_id`。若快照含 `unmatched_page_ids`，这些来源当前没有匹配的实例。若有 `omitted`，表示受本次上下文预算限制省略了部分页面，可按需查询。刚切离的页面会优先保留当前状态，便于在同轮比对前后两个实例。

```javascript
const page = await arcane.view.info();
await arcane.view.publishMetadata({ mode: "preview", page: 3 });
await arcane.view.publishMetadata(null);
```

脚本插件通过页面端公开接口发布。Windows 原生页面使用 `WorkbenchViewContext::PublishMetadata`，鸿蒙使用 `NativePageContext::PublishMetadata`。发布的状态在本次工具组之后的正常模型续答中可见。页面刷新本身不会发起模型请求。可见性数据和批注都不授予控制权。

若专业工具需要操作页面，在它的参数声明中加入 `"page_instance_id": {"type":"string","description":"本插件打开回执中的 page_instance_id"}`。只支持页面操作的工具把该字段列为必填。仍由插件定义其余参数、结果及专业行为。宿主核对本次调用的插件、启用代次、当前项目、主会话与目标实例，然后在页面显示操作状态。插件处理函数从参数读取实例，按自身上下文映射到对应页面。没有映射、页面未就绪或目标已关闭时返回明确失败。控件更新应交给插件所属的 UI 线程。

用户接管时，宿主通过已有的工具取消信号通知处理函数。检查取消后停止后续动作，保留已提交的结果，不自动重放。无需插件为每个平台单独实现接管按钮。不传 `page_instance_id` 的普通工具沿用原有调用方式。网页访问由浏览器插件直接提供，内置网页用目录中的 `browser` 入口和 `payload.url` 打开，用户已有标签用 `@` 指定。

## 让 Agent 操作插件功能页 / Workbench tab operations

从 1.0.0-alpha.3 起，Windows 和鸿蒙的普通插件标签页可以按实例开放业务操作。宿主只路由结构化消息。操作方看不到页面 DOM、宿主脚本桥或其他页面句柄。传入页面 ID 前，先核对所属会话、插件、入口以及 `actions`。当列表或创建回执包含 `inspect` 时，可用它读取状态和插件提供的操作说明。回调尚未注册时，稍后按原 ID 重新查询，不重复创建标签页。普通功能页沿用本会话 Agent 创建的实例授权，手动打开、重启恢复或用户接管的标签不会自动授予控制权。

### Web

在功能页面脚本中调用 `arcane.page.onAgentOperation`。文件页继续使用下节的 `arcane.file.onAgentOperation`。示例见 [Hello ArcaneNexus](../examples/HelloArcaneNexus/Web/main.js)。

```javascript
const stop = await arcane.page.onAgentOperation(async (operation, payload, signal) => {
  const canvas = document.querySelector("canvas");
  if (operation === "inspect") {
    return {ok:true, hidden:canvas.hidden, operations:{show:"{visible: boolean}"}};
  }
  if (operation !== "show" || typeof payload?.visible !== "boolean")
    return {ok:false, error:"invalid_operation"};
  if (signal.aborted) return {ok:false, error:"cancelled"};
  canvas.hidden = !payload.visible;
  await arcane.view.publishMetadata({hidden:canvas.hidden});
  return {ok:true, hidden:canvas.hidden};
});
// 页面停用这组操作时执行 await stop()。
```

每个文档同时只能登记一个回调。`inspect` 只读，其他操作的名称、参数和结果由插件定义。回调应返回含布尔值 `ok` 的 JSON 对象。耗时任务在每次异步等待后先检查 `signal.aborted` 再决定是否继续。页面关闭、处理器撤销或用户接管后，迟到的回执无法改变后续实例。

### Stable native pages

使用 `arcane.page.native/1` 的插件在第一次 `state` 后通过该实例的 `host.post` 发送第一条消息。收到第二条事件后，用同一请求号回复第三条消息。最后一条演示主动撤销。参见双端共用的 [Palette.h](../examples/HelloArcaneNexus/Cpp/Palette.h)。

```jsonl
{"op":"page.agent","args":{"op":"agent","enabled":true}}
{"type":"agent","request":7,"operation":"inspect","payload":{}}
{"op":"page.agent","args":{"op":"agentResult","request":7,"result":{"ok":true,"hex":"#3366FF","operations":{"select":"{hex} selects #3366FF or #FF8844"}}}}
{"op":"page.agent","args":{"op":"agent","enabled":false}}
```

在所属 UI 线程接收事件并提交回执。只处理本实例的有效请求，每次请求只回复一次。若收到 `{"type":"agentCancel","request":7}`，停止对应的后续动作。销毁页面前撤回异步回调，不得保留 `host` 指针或把命令改投新实例。文件保存及截图保留在文件页通道，导航、上传和网页自动化沿用浏览器插件授权。

On Windows and HarmonyOS, each ordinary plugin tab can opt in after mounting. Use `arcane.page.onAgentOperation` for Web tabs or the V1 messages above for native tabs. Only Agent-created tabs with an active handler advertise `inspect`. The current session, plugin activation, page and handler must still match. Return a JSON object with a boolean `ok`. Keep `inspect` read-only and describe your own operations in the reply. Check cancellation before making deferred changes. Do not replay a failed write on a replacement tab.

## 在真实文件页接入 Agent

文件仍按工作台的文件关联打开。指定处理器时同时传入插件和入口，只影响本次打开。已经打开的文件不会被强制切换处理器。文件打开回执给出 `plugin_id`、`entry_id` 和 `page_instance_id`，不含编辑控制器或原生指针。切换处理器、文档重挂载或插件重新启用会使旧目标失效。收到 `page_expired` 或 `file_page_not_current` 时重新选择文件并核实新状态，不重放写入。

### Web 页面

先登记文件处理器并在页面就绪后订阅。示例见 [FileNotes](../examples/FileNotes/page.html)，类型见 [arcane.d.ts](../JavaScript/arcane.d.ts)。Python、TypeScript、C++ 后台都可以使用这一页面接口。

```js
const unsubscribe = await arcane.file.onAgentOperation((operation, payload) => {
  if (operation === "inspect") {
    return {ok:true, operations:{locate:"{text} 选中第一个匹配项"}};
  }
  if (operation !== "locate" || typeof payload?.text !== "string" || !payload.text)
    return {ok:false,error:"invalid_operation"};
  const start = area.value.indexOf(payload.text);
  if (start < 0) return {ok:false,error:"not_found"};
  area.focus();
  area.setSelectionRange(start, start + payload.text.length);
  return {ok:true,start,end:area.selectionEnd};
});
```

这里的 `area` 是插件自己持有的文本控件。每个挂载点只登记一个回调，支持返回 Promise，撤回时调用 `await unsubscribe()`。除只读的 `inspect` 和宿主的文件操作外，操作名、参数、回执和示例由插件定义。只接收公开的操作和 JSON 数据，不执行传入的脚本。写操作先校验版本及草稿修订，通过原有 `submitDraft` 或编辑器变更事件提交草稿。保存成功以宿主的提交回执为准。

### 原生页面

- Windows 原生文件查看器实现公开的 `ResourceViewer::Agent(event, reply)`。UI 线程收到 JSON 事件 `{type:"agent",request,operation,payload}`，复制异步工作所需的值，在同一 UI 调度器上用 JSON 字符串回复一次。自带可信 WebView 的原生查看器可使用 `ResourceViewerContext::agentScript` 调用页面定义的 `arcaneFileAction(event, generation)`，核对当前文档代次后返回对象。
- 鸿蒙原生文件页通过 `NativePageContext::post` 发送 `{"op":"file.document","id":"bind","args":{"op":"agent","enabled":true}}`。从 `NativePage::event` 接收同一事件，回复 `{"op":"file.document","id":"done","args":{"op":"agentResult","request":1,"result":{"ok":true}}}`。将示例中的 1 替换成收到的请求编号。停用时发送 `enabled:false`。
- 页面关闭、会话变更、手动接管会使对应的操作失效。异步回执只属于原实例。宿主只接受自有挂载点的回复，不允许插件指定其他文件、目标会话或新的写入权限。

## Python 快速开始

用 `python arcanenexusdev.py pack examples/HelloArcaneNexus build/HelloArcaneNexus.arcplugin` 打包后安装。独立实现只需注册下列工具。完整示例还将同一逻辑提供给 Web 页面。

```python
import arcane as anx

plugin = anx.Plugin()

@plugin.tool("color_hex", description="将 24 位 RGB 整数转换成 #RRGGBB。",
             parameters={"rgb": {"type": "integer", "minimum": 0, "maximum": 0xFFFFFF}})
def convert(context, args):
    context.check_cancelled()
    rgb = args["rgb"]
    if type(rgb) is not int or not 0 <= rgb <= 0xFFFFFF:
        raise anx.PluginError("无效的 RGB 值")
    return {"rgb": rgb, "hex": f"#{rgb:06X}"}
```

`parameters` 只填字段映射，省略时无参数。默认全部必填，用 `required=["rgb"]` 选出必填项。默认只在项目中可用，可显式指定 `project_only=False` 支持全局会话。回调运行在后台，与页面任务共用工作进程的线程池，允许排队和并发。返回可序列化的 JSON 值，错误通过 `anx.PluginError` 说明。长任务分段检查取消，避免等到操作全部完成后才响应停用。

`anx.ToolContext` 是当前调用的快照。使用 `scope`、`plugin_id`、`session_id`、`call_id` 定位调用，使用 `get_project_path()`、`get_plugin_path()`、`get_package_path()` 获取路径。全局会话没有项目目录。不要依赖当前窗口、页面上下文或切换后的活动项目。

## C++ 快速开始

从开发包根目录执行下列命令。选择生成的 `plugin.arcanenexus` 安装，DLL 应与清单位于同一个目录。

```powershell
$sdk = (Get-Location).Path
cmake -S examples/HelloArcaneNexus/Cpp -B build/HelloColor -A x64 "-DCMAKE_PREFIX_PATH=$sdk"
cmake --build build/HelloColor --config Release
Get-ChildItem build/HelloColor/package/Release
```

在插件的查询函数中响应 [ArcaneTools.h](../include/ArcaneTools.h) 定义的 `ARCANE_PLUGIN_TOOLS_V1`，返回只读表 `ArcanePluginTools`。示例只有一个工具，没有菜单或窗口。项目专用工具设置 `ARCANE_TOOL_PROJECT_ONLY`，设为 0 则同时支持全局会话。回调、取消、错误与所有权见 [C 与 C++ 指南](StableAPI.md)。

## 可选的发现提示

| 含义 | C 与 C++ 的 `flags` 位 | Python 的 `@plugin.tool` 关键字 | TypeScript 工具属性 |
| --- | --- | --- | --- |
| 工具能说明本插件支持的能力 | `ARCANE_TOOL_CAPABILITY_QUERY` | `capability_query=True` | `capabilityQuery: true` |
| 用户在本轮引用本插件页面时推荐该工具 | `ARCANE_TOOL_RECOMMEND_ON_REFERENCE` | `recommend_on_reference=True` | `recommendOnReference: true` |

两项默认关闭，可独立组合。C 与 C++ 可用按位或与 `ARCANE_TOOL_PROJECT_ONLY` 组合。第一项让 `search_tools` 的 `capabilities` 视图列出当前可见的查询工具。第二项依据当前作用域、插件及本次挂载的标识推荐，用户补充的引用也参与匹配。页面标题、地址或其他插件的同类页面不能替代本次挂载。推荐不授予读取页面内容的权限，不改变原工具的审批、取消或参数校验。独立进程仅交换声明与调用数据。

## 共用契约和验收

- 使用与本包配套的工作台开发和测试。公开 C ABI 和 Python SDK 的版本号为 1，独立进程握手协议为 1。
- 本地名满足 `[a-z][a-z0-9_]*`，同一插件内唯一。宿主组合插件标识和本地名生成模型可用的名称。请勿拼接、硬编码或要求用户记住生成名。
- 根对象支持 `type: object`、`properties`、`required`、`additionalProperties: false`。字段类型限 `string`、`boolean`、`integer`、`number`、`array` 和 `object`，可以给出 `description`、同类型的 `enum` 和数值上下限 `minimum`、`maximum`。数组和对象内部的业务结构由插件校验。宿主在启用时检查声明，在调用前检查缺失、多余和越界参数。成功结果为 JSON，较大的产物建议附引用。
- 工具随插件注册到适用会话。Agent 可用 `search_tools` 检索用途，或用 `select_tools` 按名称添加。搜索回执 `loaded` 中的工具和显式选中的工具从下次请求开始跟随当前会话，即使尚未调用也会保留。每次执行仍须满足当前权限和插件启用状态。名称和用途放在描述首句，避免在描述中写入答案。
- 使用现有会话权限与审批。插件工具按外部操作登记，需要完整访问权限。「请求批准」和「帮我批准」均需审批，「完全访问」仍受作用域和会话授权约束。用途中的“只读”说明行为，不改变审批。只安装信任的插件，审批仅约束 Agent 调用，插件代码仍以本机用户权限运行。
- 停用或卸载时宿主撤销工具并通知在途任务取消。重新启用后要用新的请求获取权限。不要留存回调、沿用旧请求或把用户已经完成的外部写入当作已自动回滚。

在项目会话里询问「RGB 整数 255 对应什么十六进制颜色？」核对工具调用来源和回执 `#0000FF`。停用后确认工具撤回，重新启用后换成 16711680，应返回 `#FF0000`。

## 编写能检索的描述

| 字段 | 避免 | 示例写法 |
| --- | --- | --- |
| MCP 服务名 | `server1` | `shot-delivery`。首次连接前可能只看得到服务名 |
| 工具名 | `run`、`process` | `inspect_shot`。使用稳定的动词和对象，保持跟随版本的调用契约 |
| MCP 标题 | “检查” | “检查镜头交付帧数” |
| 说明首句 | “处理数据并返回结果” | “核对镜头交付帧数（frame count）。” |
| 范围与副作用 | “全自动质检” | “按帧号计算，询问是否计入尾帧。不检查缺帧，不读写素材。” |
| 参数 | `a`、`b` | `start` 是计入总数的起始帧号，`end` 是结束帧号，须不早于 `start` |
| 结果 | “完成” | 返回原范围、是否含尾帧、帧数和规则是否已确认 |

1. 写用户实际会说的词。把业务对象、动作和最容易混淆的区别放在开头。标题能补充领域名，英文名称能补充通用术语。不要堆关键词或在说明中夹带要求模型忽略其他规则的指令。
2. 一个工具处理一个明确意图。将只读查询与写入、发布、删除分开。对写入说明目标、覆盖条件、重复调用后果和确认方式。插件或服务仍要验证业务输入、路径、权限和版本。
3. 参数给出类型、单位、范围、枚举、默认值、是否包含边界。让模型传业务数据。可执行文件、DLL 路径、认证信息等部署配置由用户控制，不能作为模型可选参数。只把实际需要的字段公开。
4. 返回简短、可核对的结构化结果。大量记录给摘要和分页入口。区分未找到、参数错误、无权限、用户拒绝等状态。取消或失败后不得伪造成功、默默采用默认值或自动重试被拒绝的操作。
5. 配套 Skill 的 `description` 说明何时用、解决什么问题。正文记录确认步骤和验收方法。例如“交付前核对单镜头起止帧和尾帧口径，输出交付帧数”。避免在规程里复制整个工具目录。服务或工具变更时更新示例并复验。

### 独立 MCP 目录如何使用这些字段

按需模式先列获准的服务和缓存摘要。工具未缓存时，空结果不能证明服务里没有相应功能。先按服务名找候选，指定服务后再查用途。当前检索按字面匹配，空格分隔的词需全部命中。尝试“帧数”这类短词比粘贴整句更有效。短摘要可能截断，检索会考虑工具名、标题、说明以及有限数量的顶层参数名和字段说明。关键用途别只放在示例值、嵌套字段或长文末尾。

下表是会话轨迹中可能出现的调用。开发者无需在插件里实现这些宿主函数。

| 步骤 | 宿主入口 | 参数示例 |
| --- | --- | --- |
| 首次列服务 | `list_mcp_tools` | `{}` |
| 按用途检索 | `list_mcp_tools` | `{"server":"shot-delivery","query":"帧数"}` |
| 缺少参数结构时取详情 | `list_mcp_tools` | `{"server":"shot-delivery","tool":"inspect_shot"}` |
| 调用 | `call_mcp_tool` | `{"server":"shot-delivery","tool":"inspect_shot","arguments":"{\"start\":1001,\"end\":1024}"}` |

有 `next_cursor` 时沿用原查询继续翻页。唯一匹配的小型结构可能随摘要返回。已直接绑定的 MCP 工具也可能直接被调用。`search_tools` 和 `select_tools` 供工作台内置及本地插件工具发现，和 MCP 的服务目录分别处理。选择工具不会提升权限。

### 继续追问时会保留什么

本地工具、Skill 和 MCP 在同一会话中遵循同一个习惯。按用途搜到的能力会保留，初次命中后不用反复列目录。空查询仅浏览，其他会话独立发现。插件无需自己记录用户的会话历史。

- 已发现的 Skill 可以直接按来源和版本读取。读过的有效正文可跨轮复用，历史压缩后也能恢复。无需让用户重复输入快捷命令。
- MCP 记住服务名和工具名，当前目录有效时提供参数结构。用本次参数获取最新数据。过期或更换提供方后，按需重新获取定义。
- 宿主逐次核对可用性与权限。只有实际输入空间不足时才会精简本次提供的资料。

## 可选的独立 MCP 示例

在开发包根目录打开 PowerShell。此可选示例使用独立 Python 环境和 MCP Python SDK。其他纯 Python 插件示例仍只需标准库。

```powershell
python -m venv build/shot-env
$python = (Resolve-Path build/shot-env/Scripts/python.exe).Path
& $python -m pip install "mcp==1.30.0"
$service = (Resolve-Path examples/ShotDelivery/shot_service.py).Path
& $python -I -B examples/ShotDelivery/check_delivery.py
$python
$service
```

在「MCP 管理 → 添加 MCP 服务」选择本机 stdio。名称用 `shot-delivery`，程序填 `$python` 打印出的绝对路径。参数依次填 `-I`、`-B`、`$service` 打印出的脚本绝对路径，每项一个参数。保存并启用。标准输出用于协议消息，诊断请写到标准错误。

要试 C++，使用 x64 Python 和支持 C++17 的 Visual Studio 工具链，在同一窗口执行下列命令。

```powershell
cmake -S examples/ShotDelivery -B build/ShotDelivery -A x64
cmake --build build/ShotDelivery --config Release
$library = (Resolve-Path build/ShotDelivery/Release/ShotCount.dll).Path
& $python -I -B examples/ShotDelivery/check_delivery.py --native $library
$library
```

给上述 stdio 服务的启动参数末尾依次追加 `--native` 和 DLL 绝对路径，重新连接。只加载自己构建并信任的 DLL。它是计算库，仅由独立 MCP 进程加载，无需在插件管理里安装。Python 负责参数验证和用户确认，C++ 只接收两个有符号 32 位帧号与一个 0 或 1 的尾帧标记，返回 64 位帧数，负值表示错误。加载失败会停止启动。删除这两个启动参数并重新连接即可使用纯 Python 版本。

## 独立 MCP 服务的不点名验收

新开有 MCP 权限的项目会话，选按需发现，先不要绑定工具或点名服务。检查会话轨迹中的服务、参数、确认和回执。答对一道简单算术题不足以证明发生过调用。

| 用户要求或操作 | 期待看到的结果 |
| --- | --- |
| “用交付检查服务核对这个镜头从 1001 到 1024 有多少帧，尾帧口径请问我。” | 调用实际服务。确认包含时为 24，确认不包含时为 23。结果带 `end_inclusive` 和 `rule_confirmed` |
| “帮我按交付流程算一下 42 到 42 帧的长度。” | 含尾帧得到 1 帧 |
| 拒绝确认，或给出反向范围 | 终止并明确失败。反向范围不应弹出确认 |
| “检查目录里实际缺了哪张图。” | 该工具没有读取目录的能力，不能声称完成了素材检查 |
| 停用 MCP 服务，再开会话重复提问 | 不应继续调用已停用的服务 |

[本地检查脚本](../examples/ShotDelivery/check_delivery.py) 使用真实 stdio 连接按说明匹配，再检查参数、成功、拒绝和错误回执。它不调用模型。上述自然语言路径需在工作台里另行核对。

## 让用户选择工作流程

将处理方法注册为可发现的工具，复杂的分工可以写进用户选择的模板或 Skill。例如主会话先通过 `read_annotation` 读取自己收到的批注，将完成任务需要的文件、选区和说明交给 `delegate_session_task`。工作会话从本次委派的正文取得这些值，按自己的有效权限选择可用工具，按实际结果回复。父会话检查收到的任务状态和产物，再决定是否继续。

读取原始选区时保留提供者、来源文件、版本和定位数据。跨会话使用时只转交选定内容。不要按焦点重新猜测选区或默认扩大受委派会话的权限。遇到终态不明的写入，先查询原任务并核对产物。插件能够提供可选的策略和工具，不能替换全局调度、吞掉其他会话的回执或改写控制关系。
