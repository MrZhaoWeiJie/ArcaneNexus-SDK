# JavaScript 页面与独立执行端

## Windows 设置与快捷键

后台 TypeScript 的 `Plugin.settings` 包含 `sections`、`fields`、可选 `pages` 和 `run(context, request)`。`run` 可以返回 Promise。使用 `SettingRequest` 按 `op` 区分 `read`、`write`、`reset` 并返回 `{value, revision?}`。由插件处理 `expectedRevision`。`int64` 的默认值、选项、入参和回执使用 `bigint`。应用和项目数据目录分别取 `context.application_plugin_path` 和 `context.plugin_path`。`views[].shortcuts` 的 `key` 是主键，例如 `"K"`，`control`、`alt`、`shift` 为独立布尔值，`mode` 指向当前编辑模式。

专用设置 HTML 通过 `pages: [{id:"advanced",html:...}]` 与 `sections: [{id:"options",label:"高级",view:"advanced"}]` 接入。工作台只给当前设置实例绑定已声明字段。Web 端的 `int64` 始终使用十进制字符串。一个有修订的开关可以这样写。

```js
const before = await arcane.settings.read("showPaths");
const desired = !before.value;
await arcane.settings.stage("showPaths", desired, before.revision);
const saved = await arcane.settings.write("showPaths", desired, before.revision);
```

`stage` 可选，用于将未提交的值交给宿主处理离开确认。`discard(key)` 清除本页已交付的草稿。`reset(key, expectedRevision)` 由插件恢复默认。保存结果以返回的实际值为准。工作进程的普通页面可通过 `arcane.on("settings.changed", ({key, scope}) => ...)` 收到变更通知，重新读取相关配置。保持业务草稿，不要因此重载整个文档。

文件插件只在交给宿主管理的正文控件上加 `data-arcane-file-body`，并通过 `arcane.file.setOperations` 声明能处理的命令。控件原生的六个标准组合在保持默认时照常执行。改键后在 `onOperation` 中实现对应命令。查找框、设置表单、输入法和其他输入区域保持各自的操作。页面模式键先于文件通用命令。同一事件只处理一次。

## 编写 TypeScript 业务插件

清单指定 `runtime` 为 `javascript`。`module` 指向编译后的 ES 模块，例如 `main.mjs`。Windows 宿主先查包内的 `runtime/node.exe`，再解析用户 PATH 中的 Node.js。找不到可用运行环境时本次启用失败。编译期需要 TypeScript，运行期只需 Node.js 和插件自己的依赖。

鸿蒙 PC 和平板使用独立执行端。清单的 `platforms` 包含 `HarmonyOS`。TypeScript 在开发机编译成 ES 模块，示例见 [HelloArcaneNexus/TypeScript](../examples/HelloArcaneNexus/TypeScript/)。每次启用通过 AbilityKit 启动随应用提供的 QuickJS-NG，模块只可相对导入包内的 `.mjs` 与 `.js` 文件。可使用 Promise、计时器、任务取消信号及 SDK 对象字节通道。需要第三方库时在构建期打入兼容的纯 JavaScript 依赖。此执行端没有 Node 内置模块、DOM、原生扩展加载或直接文件接口。导入失败会使本次启用失败，更新沿用宿主回滚流程。

同一个 [worker.mjs](../JavaScript/worker.mjs)负责两端的声明、握手、请求、语言、设置、任务和对象回调。鸿蒙的传输适配在 SDK 模块初始化时注入，只为本次激活提供帧收发。插件的 `import.meta` 无此通道。长任务需主动让出事件循环以接收取消，不要在当前线程忙等。

开发包内的 `JavaScript/worker.d.mts` 声明后台契约，`JavaScript/worker.mjs` 完成握手和请求分派。`examples/HelloArcaneNexus/TypeScript/main.mts` 是可独立运行的示例。命令、工具、公开对象和页面用 JSON 描述，二进制内容另传。耗时异步操作使用 `ctx.signal` 响应取消，调用 `await ctx.report(...)` 发进度。CPU 密集计算可交给插件的工作线程，避免堵住 Node 事件循环。停用时归还插件自己创建的定时器、连接与后台资源。

页面使用 `arcane.js` 和 `arcane.d.ts`。业务模块无需打开页面或创建浏览器。两种脚本的身份和生存期不同。

## Python 插件页面的 JavaScript SDK

Windows 与鸿蒙工作台为每个脚本插件的 Web 页面注入只读的 `window.arcane`，页面脚本可直接调用。宿主负责加载 SDK，不需要在插件包里复制 SDK、安装 npm 依赖或启动 HTTP 服务。工作台的普通浏览器标签不提供这套接口。

在开发包的 `JavaScript/` 下可找到 `arcane.js` 和 `arcane.d.ts`。示例位于 `examples/ProjectPulse`。参见 [Python 插件与 SDK](Python插件与SDK.md) 和 [静态资源](Python插件静态资源.md)。

## 注册页面和读取项目

在包的 Python 入口登记页面和允许使用的查询、事件。下例用 `plugin.view_file` 读取 Web 目录中的 HTML。也可用 `plugin.view` 直接提供内联 HTML。

```python
import arcane as anx

plugin = anx.Plugin()
plugin.view_file(
    "overview", "项目概览", "Web/index.html", project_only=True,
    queries=["plugin.workspace", "resource.files"],
    events=["workspace.changed"],
)

@plugin.method("greet")
def greet(context: anx.Context, args: dict):
    return {"message": f"当前项目为{context.project['name']}"}
```

在 `Web/index.html` 中一次查询项目、目录和已安装插件，适合需要同一时刻数据的页面。下例也演示调用本插件的 Python 方法。

```html
<!doctype html>
<meta charset="utf-8">
<h1 id="title"></h1>
<p id="summary"></p>
<script>
  async function load() {
    const {project, plugins} = await arcane.query("plugin.workspace");
    document.querySelector("#title").textContent = project?.name ?? "全局";
    const {message} = await arcane.invoke("greet");
    document.querySelector("#summary").textContent =
      message + "，已安装 " + plugins.length + " 个插件";
  }
  load().catch(error => {
    document.querySelector("#summary").textContent = error.message;
  });
</script>
```

查询返回当前视图所属作用域的快照。每次读取都会重新向宿主请求，修改返回的对象不会改变工作台状态。异步刷新时，页面应丢弃旧请求迟到的回复，避免覆盖用户正在编辑的内容。

| 页面操作 | Python 视图需要声明 | 返回值和行为 |
| --- | --- | --- |
| `await arcane.invoke(method, args)` | `@plugin.method` | 调用本插件已登记的页面方法。省略参数时传入空对象。 |
| `await arcane.query("resource.files")` | 同名查询 | 当前快照中可见文件和目录的 `{label, directory}` 列表。大型目录建议分页读取。 |
| `await arcane.query("resource.files", {paged:true, limit:128, filesOnly:true})` | 同名查询 | 返回 `{items, revision, indexing, needsRefresh, next}`。`limit` 为正整数，默认 128 项。宿主可按字节提前结束本页，单条超过预算也会返回。`next` 为 `null` 时结束。续页需同时发送 `offset: page.next` 和 `revision: page.revision`，快照变更后从首页重读。 |
| `await arcane.query("session.references")` | 同名查询 | 当前页面可引用的会话，包含 `id`、`scope`、`label`、`archived`。 |
| `await arcane.query("plugin.workspace")` | 同名查询 | 一份 `{project, project_path, plugin_path, plugins}` 快照。全局作用域前三项为 `null`。 |
| `await arcane.workspace.getProject()` | `plugin.workspace` | 当前项目的 `{id, name}` 或 `null`。 |
| `await arcane.paths.getProjectPath()` | `plugin.workspace` | 项目根目录字符串或 `null`。 |
| `await arcane.paths.getPluginPath(nameOrId?)` | `plugin.workspace` | 省略参数时返回本插件在当前项目的数据目录。传参时查指定已安装插件的数据目录。全局返回 `null`。 |
| `await arcane.plugins.list()` | `plugin.workspace` | 已安装插件的 `id`、`name`、`version`、`state`、`runtime`、`author`、`category`、`plugin_path`。 |
| `await arcane.plugins.exists(nameOrId)` | `plugin.workspace` | 已安装的停用插件也返回 `true`。未安装返回 `false`。 |
| `await arcane.view.publishMetadata(data)` | 本页 JSON 或 null | 替换当前实例交给 Agent 的状态，null 撤回。宿主决定来源和权限。 |
| `await arcane.view.info()` | 无 | 本标签页的类型、实例、作用域、来源、所属会话、启用代次、恢复数据版本和数据。 |
| `await arcane.view.save(data, version)` | 无 | 更新本实例恢复数据。版本为正的 32 位无符号整数，默认 1。宿主保存布局时读取它。 |

查询插件先精确匹配 ID，再匹配唯一的显示名。同名时请求失败，改用 ID 即可。指定不存在的插件查路径会失败。路径仅表示位置，不提供文件读写权限。查询其他插件的目录不会创建该目录。作者和分类来自清单，用于展示和过滤。

## 当前页面的快捷键、缩放与批注

在 Python 视图后声明快捷键。这里使用同一个测试键 F8，在“文件清单”模式下只刷新文件清单，其他时候重新加载项目概览。

```python
plugin.shortcut("overview", "refresh", "重新读取项目概览", key="F8")
plugin.shortcut("overview", "paths", "刷新文件清单", key="F8", mode="paths")
```

```js
const preview = document.getElementById("preview");
const off = arcane.view.onShortcut("refresh", () => document.getElementById("reload").click());
arcane.view.onShortcut("paths", refreshPaths);
preview.ontoggle = () => arcane.view.setMode(preview.open ? "paths" : "");
```

- `onShortcut` 的回调接收 `{id, mode}`。此例的 `off()` 可撤销第一个监听。只在焦点页处理，匹配顺序为实时模式、页面通用动作，未匹配的事件保留原生行为。页面切换模式时立即调用 `setMode`。长按不会重复执行，编辑框、输入法组合及已消费的事件保留给控件。设置中可以改键、清空与恢复。请勿再安装一个全局按键监听器执行相同动作。
- 对可缩放页面使用 `arcane.view.onZoom(({target, step, clientX, clientY}) => …)`。`Ctrl + 加号 / 减号 / 0` 只调整或还原 `gui`。在正文容器标注 `data-arcane-content`，`Ctrl + 滚轮` 在此处产生 `content` 和指针坐标。`step` 为 1、−1 或 0。插件自行决定步幅并保持指针锚点，GUI 和正文分别保存比例。`onZoom` 返回取消监听函数。
- 拾取对象后，由页面响应用户的“添加到会话”操作。`await arcane.view.submitSelection({anchor:"light-2", excerpt:"窗边落地灯", payload:{scene:7, light:2}})` 提交定位字符串、可读描述和插件自定义 JSON。宿主识别当前页面身份，插件说明并解析 `payload`。该消息与 `view.save` 的页面恢复状态分开处理。`arcane.view.onReveal(({anchor, excerpt, payload}) => …)` 在回跳时由插件定位原对象，返回取消监听函数。若回跳早于首次监听，SDK 在绑定时补发最近一条并随即清空。页面关闭时清除未交付的回跳和监听。

### 可运行的批注示例

在 ProjectPulse 中保存一段项目便笺，选择文字，点击「引用选中文字」。提交时页面只提供选区标题、摘录和一个自定义 JSON 值。宿主把批注加入本次会话草稿，用户仍可编辑意见、移除或发送。Agent 收到摘要后可以按 ID 查询 `read_annotation`。回跳时页面先核对本次便笺的修订、UTF-16 起止位置和原文，再高亮。未保存的改动或不同版本会提示查看原始摘录。

`payload` 支持对象、数组、字符串、数字、布尔值和 `null`。页面负责解释，跨语言的大整数标识建议存成字符串。位置、方法名或业务动作不会从历史数据自动执行。

## 订阅和任务

`await arcane.on(name, callback)` 监听当前页发起的 Python 方法或任务发送的命名消息。Python 可使用 `context.emit(name, data)` 或 `task.emit(name, data)`。监听回调收到对应的 `data`。若不能错过首次消息，应在发起调用之前等待订阅完成。

`await arcane.workspace.onChanged(callback)` 需要页面声明 `events=["workspace.changed"]`，回调收到 `{revision}`。多个监听共享一条宿主订阅。两种监听都返回可重复调用的同步解绑函数。退出局部页面组件时主动解绑，关闭整页时 SDK 也会清理。

```js
const stop = await arcane.workspace.onChanged(({revision}) => {
  document.querySelector("#summary").textContent = "工作区已更新，修订 " + revision;
});
// 组件销毁时调用
stop();
```

把耗时操作注册为 Python 后台任务。任务在后台线程执行，共享可变状态由插件自行同步。每个阶段检查取消，特别是在耗时 I/O 之前和之后。

```python
@plugin.task("count")
def count(context: anx.Context, args: dict, task: anx.Task):
    items = args["items"]
    for i, item in enumerate(items):
        task.check_cancelled()
        task.report((i + 1) / len(items), str(item))
    return len(items)
```

在异步事件处理函数中启动任务，前端用 `AbortController` 或 `await handle.cancel()` 请求取消。取消是协作式的。取消请求返回时，Python 代码可能仍在收尾。以 `handle.result` 的终态为准。

```js
async function count(items, cancelButton, progressBar) {
  const controller = new AbortController();
  cancelButton.onclick = () => controller.abort();
  try {
    const handle = await arcane.startTask("count", {items}, {
      signal: controller.signal,
      onProgress({progress, message}) {
        progressBar.max = 1;
        progressBar.value = progress;
        progressBar.title = message;
      },
    });
    return await handle.result;
  } catch (error) {
    if (error.name === "AbortError") return;
    throw error;
  } finally {
    cancelButton.onclick = null;
  }
}
```

任务句柄还包含字符串 `id`。进度值在 0 到 1 之间。若任务在宿主返回 ID 之前已经结束，SDK 会保留该任务最近一次进度和首个终态。取消已结束任务直接返回。重复取消会共享同一次请求，显式取消失败后可重试。

## 调用边界和诊断

- 方法与查询参数为 JSON 对象。`arcane.d.ts` 的泛型描述预期返回值，调用方仍需校验实际数据。
- 同一页可并行请求和订阅。关闭时撤回监听，停止未完成的任务，并以 `AbortError` 结束尚未结算的等待。
- 请求按编号匹配原回复。取消是协作请求。遇到断线或回执缺失，尤其是已发出的写操作，应先核对原状态再决定是否重试。
- 宿主按视图声明、实例和插件启用代次检查操作。页面只使用 SDK 声明的查询和命令，不提供任意系统调用或通用 Python 执行入口。插件本身在独立 Python 进程中以当前用户权限运行，安装前应确认来源。

在仓库根目录运行 `node --test Tests/JavaScriptSDK.cjs` 可离线验证请求、订阅、任务、迟到回复和关闭行为。单元测试用模拟桥接控制应答次序。实际 WebView2 注入、宿主授权和插件进程生命周期需要另做工作台验收。
