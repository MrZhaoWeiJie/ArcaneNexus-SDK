# Windows 工作台 Python 插件与 SDK

在 Windows 工作台里，Python 插件可以直接登记 Agent 工具、向「＋」登记 Web 标签页，也可以在帮助菜单、应用导航、项目操作区或会话输入工具区添加命令。宿主通过独立 Python 进程运行每次启用的插件。纯 Python 包不需要编译 Windows DLL，也不需要 MSVC。进程内 WinUI 控件仍使用匹配的原生 SDK。

## 从插件管理卡片进入设置

在导入阶段调用一次 `plugin.settings(声明, 处理函数)`。可只登记设置。表单由宿主生成，无需 WebView2。以下最小示例在内存中保存值，重新启用后回到默认值。需要持久化时可参考 `examples/ProjectPulse/main.py` 的修订检查、原子替换、应用级打开偏好和项目级路径显示。

```python
import arcane

plugin = arcane.Plugin()
width = 4

def setting(ctx, req):
    global width
    if req["op"] == "write":
        width = req["value"]
    elif req["op"] == "reset":
        width = req["default"]
    return {"value": width}

plugin.settings({
    "sections": [{"id": "editor", "label": "编辑"}],
    "fields": [{"id": "width", "section": "editor", "label": "缩进宽度",
                "scope": "application", "type": "int64", "default": 4}],
}, setting)
```

鸿蒙 PC 和平板也可从插件管理卡片进入设置。只有设置声明的插件可单独启用。普通字段、分组与专用设置页都使用当前启用代次及作用域，专用页可以读写同一插件、同一启用代次在有效作用域中已声明的其他分组字段，与原生字段共用设置草稿。应用级回调收到 `global`，项目级回调收到项目作用域。退出设置或切换分组时可以保留、放弃或保存草稿。

`req["key"]` 为本地字段名。`scope` 支持 `application` 和 `project`。应用数据目录由 `ctx.get_application_plugin_path()` 给出，需要写入时才创建。项目数据目录仍用 `ctx.get_plugin_path()`。字段支持 `bool`、`double`、`string` 和 `int64`，枚举选项用 `choices=[{"label": ..., "value": ...}]`。Python 端直接使用 `int`，SDK 在传输边界处理十进制字符串。插件通过返回 `revision` 启用修订校验，写入和重置核对 `expectedRevision`。错误用 `arcane.PluginError` 报告。进程断开时先重读，避免重复写入。

专用设置页面以 `pages=[{"id": ..., "html": ...}]` 声明，通过 `sections` 的 `view` 指定，保留普通页面和工具的独立性。页面按需装载，仅能访问当前来源和有效作用域的设置。工作进程页面可监听 `settings.changed`，按需重新读取相关内容，并保留正在编辑的文本。

## 向 Agent 提供业务能力

在入口脚本中用 `@plugin.tool` 显式登记。只提供工具时，插件包可以只有 `plugin.arcanenexus` 和 `main.py`，无需打开页面或配置 MCP。工作台命令、页面方法和页面任务不会自动成为 Agent 工具。若要供其他客户端独立连接，或提供 MCP 资源与提示模板，可另看开发包的 `docs/AgentTools.md` 和 `examples/ShotDelivery`。

下例接收首尾帧号。说明首句使用用户会说的动作和对象，参数说明补足单位及范围。模型可按用途查找工具，实际调用前仍受会话审批约束。

```python
import arcane as anx

plugin = anx.Plugin()

@plugin.tool(
    "count_frames",
    description="核对镜头交付帧数，首尾帧都计入。返回总帧数，不修改文件。",
    parameters={
        "first": {"type": "integer", "minimum": 0, "description": "首帧编号"},
        "last": {"type": "integer", "minimum": 0, "description": "尾帧编号"},
    },
)
def count_frames(context: anx.ToolContext, args: dict):
    context.check_cancelled()
    if args["last"] < args["first"]:
        raise anx.PluginError("尾帧编号不能小于首帧编号")
    return {"frames": args["last"] - args["first"] + 1}
```

`parameters` 直接传字段字典，默认全部必填。可用 `required` 指定必填字段，省略的可选项由回调处理。工具名以小写英文字母开头，只含小写英文字母、数字或下划线。宿主按插件 ID 和本地名称生成模型别名。根参数为对象，字段允许 `string`、`integer`、`number`、`boolean`、`object`、`array`。声明支持描述、枚举和数值范围，复杂对象内部由插件校验。成功回执为 JSON 值。

工具默认只供项目会话使用。设置 `project_only=False` 时也向全局会话登记。同步回调在后台执行，`anx.ToolContext` 提供本次调用的 `plugin_id`、`scope`、`session_id`、`call_id` 和安装目录 `package_path`。项目根目录 `project_path` 和本插件的项目数据目录 `plugin_path` 在全局会话中均为 `None`。工具没有发起页或窗口系统快照。用 `context.report(0.5, "正在核对帧号")` 报告进度，耗时步骤之间调用 `context.check_cancelled()`，为外部 I/O 设置超时。不要把部署路径或访问凭据设为模型参数。

启用时统一登记工具。会话选择「请求批准」或「帮我批准」时，插件调用须经审批。选择「完全访问」时，Agent 可直接调用已获授权的工具。停用会撤回登记并请求取消在途调用。重新启用后，旧请求不能使用新登记的回调。可用开发包中的 `examples/HelloArcaneNexus` [验证完整流程](Python插件快速开发.md)。

## 从原型开始

在 SDK 根目录使用 Python 3.10 或更高版本运行[创建和打包命令](Python插件快速开发.md)。`new` 必须指定语言和平台，插件 ID 自动生成，显示名称默认取目录名。下例生成带 Web 标签页和帮助菜单的 Python 插件，`both` 让同一个安装包支持 Windows 和鸿蒙。只面向一端时改用 `windows` 或 `harmonyos`。

```powershell
python arcanenexusdev.py new Hello --language python --platform both
python arcanenexusdev.py pack Hello Hello.arcplugin
```

在设置的插件管理页选择 `Hello.arcplugin`，核实来源后选择「安装并启用」。只在本机调试时也能安装独立目录里的 `plugin.arcanenexus`。安装后修改源文件，需从本地更新受管副本。程序安装包只携带运行所需的脚本。创建工具、示例、接口声明和文档由开发包提供。

## 先运行项目概览

1. Windows 工作台已提供基础 Python。需要使用本机 Python 3.10 或更新版本时，打开「设置 → Python 环境」选择默认值或为插件单独绑定。
2. 在工作台「设置 → 插件管理 → 从本地安装或更新」选择 `examples/ProjectPulse/plugin.arcanenexus`，首次安装确认后自动启用。此示例只依赖标准库与工作台随附的 `SDK/Python`。不要把 SDK 或项目素材复制进插件包。
3. 打开一个项目，从标签栏「＋」选择「项目概览」。也可通过帮助菜单的「打开项目概览」或导航栏的「项目概览」打开。可查看文件数、会话标题、已启用插件数。点击「统计文件类型」可在后台根据修订游标读取所有可见文件并统计扩展名。展开「查看文件路径」可查看前 12 个可见文件的路径。
4. 输入项目便笺，点击「保存便笺」。关闭标签再打开应读回同一内容。切换项目时各自使用独立文件。另一窗口已经修改同一便笺时，保存将提示先复制草稿再重新读取。
5. 停用后工作台撤回本次登记的页面和命令。重新启用后可再次打开。更新继续使用同一个插件 ID。卸载不会删除项目下的便笺。

## 插件包

在独立、可写目录中准备 `plugin.arcanenexus`、`main.py` 和 `Web/index.html`。从本地安装时会复制清单所在的整个包目录。也可以将这些文件直接放到 ZIP 或 ZIP 格式的 `.arcplugin` 根目录。插件管理器在启用时才运行代码。

```json
{
  "id": "studio.report",
  "name": "项目报告",
  "version": "1.0.0",
  "category": "交付与检查",
  "author": "制作部",
  "description": "查看本项目的文件数。",
  "usage": "在打开的项目中点击「＋」选择项目报告。",
  "runtime": "python",
  "sdkVersion": 1,
  "platforms": ["Windows"],
  "module": "main.py"
}
```

`id` 是安装与项目数据的稳定身份。分类 `category` 和作者 `author` 各为一个显示字符串。工作台安装本地包后使用受管副本，修改原始目录需要重新执行「从本地更新」。若包含第三方原生 Python 扩展，其轮子仍须适配解释器版本、平台和位数。安装会复制目录，含绝对路径的普通虚拟环境可能无法搬迁。

## 环境和依赖

### 鸿蒙 PC 与平板

原生解释器由应用随附。进入「设置 → Python 环境」后可以给插件和本机脚本选择共享的库环境，或为有依赖冲突的插件分别创建环境。默认内置 CPython 3.12。项目模式使用单独的 WASI，项目权限不会因库绑定而扩大。

- 添加环境时，只填名称会创建独立的库目录。也可输入或选择已授权的库目录、现有 Python 3.12 环境根目录，或直接指定 `site-packages`。点击“查找库环境”可查看应用管理的环境，填入目录后只检查该目录和直接子目录。选择环境根目录时检查 `pyvenv.cfg` 中声明的 Python 主次版本，识别 `lib/python3.12/site-packages`、`Lib/site-packages` 或 `site-packages`。仅复用其中的库，解释器仍由应用提供，不执行激活脚本。其他平台编译的原生模块不能直接使用。
- 插件优先使用明确绑定。自动选择依次检查插件包中 `.venv` 和 `Python` 下的库目录，最后使用应用默认。SDK 的插件入口和 `vendor` 仍作为包内代码加载。显式绑定失效会报错。检查读取清单和分发包元数据，不导入插件代码。“填入缺失项”只收集选定环境中缺失的依赖，保留版本约束，不自动安装。安装后重新核对。
- 在线安装从 PyPI 解析依赖并校验 wheel。离线导入需自行选择依赖所需的所有 wheel。两者均解包到应用管理的独立目录，不执行源码构建或安装脚本。支持纯 Python 和与 CPython 3.12、鸿蒙系统及当前架构匹配的 wheel。原生扩展还受设备签名和加载权限限制。更换同名库需明确允许升级。
- 项目文件的“运行 Python 脚本…”菜单使用保存的相对路径，先选择运行环境和参数，再点“运行”。项目环境通过 `app.project` 读写，本机运行可选择已配置的库环境并从脚本所在目录导入同级模块。编辑器里的“运行当前文本”执行点按时的文本，包含未保存的编辑。
- 绑定、默认值、目录及 wheel 引用由应用数据目录下 `Settings/python.json` 管理。保存复核读取修订。提交前可取消，提交开始后以写入结果为准。已启动的子进程保留原来的导入路径。移除配置不删除库目录或用户文件。本机脚本可用 `python` 指定环境名，不能用它启动任意外部解释器。

插件启用时可以在管理页取消正在进行的启动。日常停止任务应选择对应的任务号。强制结束进程会中断该次启用的全部在途请求，界面会先列出受影响的插件。未确认的操作可能已经产生外部副作用，请先核对原始结果。再次启用会创建新进程，旧请求不会换到新进程重放。

### Windows x64

「设置 → Python 环境」提供默认值、插件绑定、版本检查、添加已有环境、创建虚拟环境和安装库。Windows x64 工作台随附 CPython 3.13.17、pip 工具和依赖解析器。独立源码开发包不包含解释器。首次启动默认使用内置环境。已有 `ARCANE_PYTHON` 的机器在首次配置前沿用该变量，保存后以设置为准。

| 目标 | 操作 |
| --- | --- |
| 已有 Python、Conda 或 venv | 在「添加环境」中用「查找本机 Python」查注册表、PATH 和应用创建的环境，或直接选择目标 `python.exe`，填写名称并添加。查找不运行插件。 |
| 解释器搬迁或插件卸载 | 用「更换解释器」更新对应名称的路径，沿用原绑定。插件暂时找不到时可以保留或单独清除绑定，不删除任何环境。 |
| 再装一个版本 | 在「创建虚拟环境」中填写名称和版本，例如 3.11，目录可留空。首次使用时下载版本管理工具 uv 和需要的 Python，环境和缓存放在应用数据目录。已有完整解释器时也可选它作基础并将版本留空。 |
| 多个插件复用同一份库 | 让它们跟随同一默认环境或在「插件绑定」中选择相同的名称。点「检查版本与依赖」后，可在指定环境填入缺失项，核对再安装。升级会影响所有使用该环境的插件。 |
| 两个版本要求冲突 | 保留原环境，创建第二个环境，给有冲突的插件单独绑定，再检查一次。已启用的插件在下次启用时切换，新脚本在下次运行时生效。 |
| 插件自带环境 | 「自动选择」先找插件目录内的 `.venv/Scripts/python.exe`，其次找 `Python/python.exe`，最后使用应用默认值。指定绑定优先于自动选择。「跟随应用默认」可覆盖自带环境。所选路径失效时显示错误。 |

插件在 `plugin.arcanenexus` 顶层可增加依赖声明。以下片段举例说明两个依赖，示例插件本身不需要安装它们。

```json
{
  "pythonRequirements": ["Pillow>=10", "numpy>=2,<3"]
}
```

设置页与启用流程按选定解释器的安装元数据核对包名、版本范围和环境标记。缺失或不兼容时，在插件入口执行前提示具体原因。名称写分发包名，如 Pillow。包能否导入、GPU 驱动等运行条件仍由插件自行判断。检查不会自动安装。内置环境的用户库放在应用数据目录的 `Python/cp313-win_amd64/Lib/site-packages`。选择本机环境时安装到相应解释器。移除绑定或配置不删除环境文件。

### 命令行与自动配置

从 Windows 工作台安装目录运行下列只读命令。默认数据目录为 `%LOCALAPPDATA%/ArcaneNexus`，可通过 `--data` 指定独立目录。

```powershell
$python = ".\SDK\Python\Runtime\python.exe"
$envTool = ".\SDK\Python\env.py"
& $python -I -B -X utf8 $envTool list
& $python -I -B -X utf8 $envTool discover
& $python -I -B -X utf8 $envTool check
```

`list` 返回 `config`、`revision`、`profiles` 和 `plugins`。要写设置，保留返回的 `revision`，在 `config.profiles` 中维护名称到解释器绝对路径的映射。`config.default` 选择默认名称，`config.bindings` 将插件 ID 映射到环境名。把包含 config 和 revision 的 JSON 以 UTF-8 写到 `save` 的标准输入。冲突时重新读取再合并。移除某个插件的映射可恢复自动选择。

`venv --version 3.11` 下载所选版本并返回新环境的解释器路径。`venv --name 名称` 使用已有完整环境。两者都可带 `--destination 新目录`。命令行创建后用 `save` 登记路径，设置页会自动登记。`install --name builtin "Pillow>=10"` 在内置环境安装库，带 `--offline 轮子目录` 可用本地 wheel。也能选择自定义名称。使用 `--upgrade` 时先核对共享该环境的插件。

### 从脚本调用插件

安装并启用 `examples/StudioPalette`。在项目里创建一个 Python 文件，从资源浏览器右键选择「运行 Python 脚本…」。下例不需要模型或额外第三方库。

```python
from arcane import Frame, app

palette = app.plugins["example.studio.palette"].palette
palette.gains.red = 0.5
image = Frame(1, 1, bytes([80, 100, 120, 255]), 4)
result = list(palette.apply(image).pixels)
assert result == [40, 100, 120, 255]
```

作者在入口脚本调用 `plugin.publish("palette", Palette(), version=1)` 即可公开一个根对象。脚本通过 `app.plugins.catalog()` 查看目录，用 `app.plugins.describe(插件ID)` 或 `app.plugins.stubs(插件ID)` 查看类型或生成存根。对象属于本次运行及当前插件实例，重新启用后需重新获取。跨进程传递 JSON、原始字节和具有代次的对象引用。清单声明对象服务后，可用 `app.plugins.service("example.palette/1", provider="example.provider.ts").colors.hex(255)` 按契约获取对象，只有一个候选时可省略 `provider`。服务有多个候选且未指定时返回歧义错误。

项目模式使用内置解释器及共享库。通过 `app.project.read(path)` 得到 data 和 version，更新文件时把原版本传给 `app.project.write(path, data, expected_version)`。本机模式可从设置里选择环境，也能使用当前系统用户的文件、命令和网络。`app.report(text)` 用于报告进度。`app.publish(name, frame, show=True)` 主动保存并请求向模型展示图像。脚本可自行决定取帧次数、计算和交付内容。

### main.py

推荐 `import arcane as anx`。`anx.Context` 的完整公开名称是 `arcane.Context`，类型只需在代码提示和注解中使用。`context` 或 `ctx` 都是回调的局部参数名，可自由命名。其他依赖也有 `Context` 时，通过各自的模块名访问可避免同一文件内的后一次导入覆盖前一次导入。

工作进程先加载宿主提供的 `arcane`，再加入插件目录。`anx` 只是本文件中的别名。插件模块与依赖请避开顶层包名 `arcane`，否则同名导入仍会指向宿主 SDK。不同插件使用各自的进程。

```python
from pathlib import Path
import arcane as anx

plugin = anx.Plugin()
plugin.view_file("overview", "项目报告", Path(__file__).parent / "Web/index.html",
                 project_only=True, queries=["plugin.workspace"])

@plugin.command("report", "打开项目报告", slot="menu", project_only=True)
def show(context: anx.Context, args: dict):
    return anx.OpenView("overview")

@plugin.method("read")
def read(context: anx.Context, args: dict):
    if context.project is None:
        raise anx.PluginError("请先打开项目")
    files = context.subsystem("arcane.resources")
    return {"count": files["file_count"]}
```

### Web/index.html

工作台在每个 Python 标签页的 WebView2 中自动加载 [JavaScript SDK](JavaScript插件SDK.md)。直接调用 `arcane` 即可，不必启用浏览器插件、手写消息编号、启动本地服务或安装 npm 依赖。可使用独立的 HTML、CSS、JS 和图片，引用规则见[静态资源](Python插件静态资源.md)。界面内部的排序、筛选、绘图等逻辑直接用 JavaScript 完成。

```html
<p id="report" role="status">正在读取…</p>
<script>
async function refresh() {
  const project = await arcane.workspace.getProject();
  const files = await arcane.invoke("read");
  document.getElementById("report").textContent =
    project.name + " · 文件数 " + files.count;
}
refresh().catch(error => {
  document.getElementById("report").textContent = error.message;
});
</script>
```

## 注册与请求契约

入口脚本在模块顶层建立一个名为 `plugin` 的 `Plugin` 对象。导入期间一次性声明贡献。已提供 Agent 工具或语言服务时允许零项。SDK 自动给视图和命令的本地名称添加稳定的插件 ID 前缀，例如 `studio.report.overview`。方法使用本地名称。普通命令和方法在工作进程的方法队列串行执行。对象有独立的执行队列。后台任务和 Agent 工具可以与这些调用并发执行。

| Python API | 输入、作用和结果 |
| --- | --- |
| `@plugin.tool(name, *, description, parameters=None, required=None, project_only=True)` | 仅向 Agent 登记。同步回调接收 `(context: anx.ToolContext, args: dict)`，返回 JSON 值或抛出 `anx.PluginError`。 |
| `plugin.view(name, label, html, project_only=False, queries=(), events=())` | 可选参数按关键字传递。HTML 为 UTF-8 文本。查询和事件为名称列表。按需声明查询 `resource.files`、`session.references`、`plugin.workspace` 和事件 `workspace.changed`。 |
| `plugin.view_file(name, label, path, ...)` | 从本地 HTML 入口合并允许的静态资源。其余参数同 `view`。 |
| `@plugin.task(name)` | `(context, args, task)` 在新线程中运行。通过 `task.report(进度, 说明)` 报告 0 到 1 的进度，使用 `task.check_cancelled()` 检查取消，正常结束时直接返回 JSON 值。 |
| `context.emit(name, data)`、`task.emit(name, data)` | 页面方法或任务向发起页推送消息。菜单、工具按钮没有发起页。 |
| `@plugin.command(name, label, slot="menu", project_only=False)` | 同步回调接收 `(ctx, args)`。位置 `menu`、`navigation`、`project`、`composer` 分别对应帮助菜单、导航栏、项目操作区和输入工具区。可返回 `anx.OpenView("本地视图名")`，交给工作台打开本插件已登记的标签。 |
| `@plugin.method(name)` | 页面只能通过 `plugin.call` 调用显式登记的方法。同步回调接收当次上下文和 JSON 对象，返回 JSON 可表示的值。禁止返回文件对象或异步协程。 |
| `@plugin.on_disable` | 可选的单个无参同步回调，用于快速释放资源。强制终止进程时无法保证执行。关键写入应在用户操作时完成。 |
| `raise anx.PluginError(message)` | 将可向用户展示的错误消息完整返回宿主。请勿包含凭据和文件内容。其他异常只回传异常类型。 |

页面通过 `await arcane.invoke("read", {})` 调用本插件方法。`await arcane.query("resource.files")` 获取可见路径，每项含 `label` 和 `directory`。`await arcane.view.save(data)` 仅保存实例的恢复载荷，便笺持久化另由 Python 写入项目目录。`plugin.workspace` 只返回项目基本信息、项目根和数据目录路径、已安装插件的公开元数据及项目数据路径。未声明此查询时，`arcane.paths`、`arcane.plugins` 和 `arcane.workspace.getProject()` 都会失败。

### 页面快捷键

在 `view` 或 `view_file` 之后，用 `plugin.shortcut(view, name, label, *, key="", mode="", category="page", category_label="", description="")` 声明本页快捷键。`view` 是本插件的视图本地名，`name` 在插件内唯一。`key` 留空可让用户自行分配，也可以填写 `Ctrl+F`、`Alt+F8` 等默认组合。`mode` 留空适用于该页的任意模式。宿主按插件 ID 和命令名持久化用户覆盖，分类使用稳定 ID 并保持显示名称一致。处理函数在收到按键的 Web 页面通过 `arcane.view.onShortcut` 绑定。需要 Python 数据时由它调用 `arcane.invoke`，不会向所有实例广播。完整用法见 `ProjectPulse` 的 `main.py` 和 `Web/main.js`。

## 任务与消息

通过 `await arcane.startTask("inventory", {files}, {onProgress})` 取得句柄。`await handle.result` 接收结果，`await handle.cancel()` 发出取消请求。页面任务与工具在工作进程的线程池中执行，忙时排队。收到任务号后可以查询句柄或请求停止。取消采用协作方式，Python 代码需在耗时步骤之间检查取消，为外部 I/O 单独设置超时。多个任务访问可变状态或写入同一文件时需自行同步。

进度是可替换的状态，命名消息与终态独立交付。大产物可写入项目目录并返回引用。关页和关闭项目撤销对应通道并请求取消，切换标签不改变所属项目。停用时先停止受理，再等待已运行的回调结束，最后执行 `on_disable`。使用 `ctx.committed(receipt)` 确认已经完成的外部效果。长对象调用可读取 `app.cancelled`。调用遇到断线时先核对原操作，避免重复写入。

## 页面、任务与命令的 anx.Context

各系统公开字段和原生路径接口详见 [运行时与路径](Python插件运行时与路径.md)。

可调用 `ctx.get_project_path()`、`ctx.get_plugin_path()` 获取绝对路径，或使用 `ctx.get_plugin_path("example.projectpulse")`、`ctx.get_plugin_path("项目概览")` 按 ID 或唯一名称查询。没有项目时这两个方法抛出 `PluginError`。可空属性适合需要处理全局作用域的代码。安装目录由 `ctx.get_package_path()` 及其带 ID 或名称的形式取得。

下表使用简写参数名 `ctx`。每次回调重新取得当前作用域。上下文是一次性值快照，不持有可跨调用使用的宿主句柄。修改快照不会写回宿主。切换项目后，不要复用旧路径或缓存的系统数据。

| 成员 | 语义 |
| --- | --- |
| `ctx.scope`、`ctx.owner_session`、`ctx.instance` | 当前作用域、所属会话和发起调用的实例。页面请求的实例为标签标识，菜单或工具按钮请求的实例为命令完整 ID。 |
| `ctx.project`、`ctx.project_path` | 项目标识与名称、项目根目录。无项目时均为 `None`。路径使用 `pathlib.Path`。 |
| `ctx.plugin_id`、`ctx.package_path` | 当前插件 ID 和已安装的代码目录。安装更新会替换包文件。 |
| `ctx.plugin_path` | 当前项目内本插件的数据目录，路径为 `<项目根>/.arcaneNexus/Plugins/<插件ID>`。宿主按作用域检查并创建当前插件目录。无项目时为 `None`，禁止回退到工作目录、安装包或其他项目。 |
| `ctx.plugins`、`ctx.plugin(id_or_name)` | 已安装插件快照与单项查找。先精确匹配 ID，再精确匹配唯一名称。未安装抛出 `KeyError`，重名抛出 `PluginError`。每项有 `id`、`name`、`version`、`state`、`author`、`category`、`runtime`、`package_path`、`plugin_path` 和 `exists`。 |
| `ctx.plugin_exists(id_or_name)` | 是否已安装，含处于停用状态的插件。重名需要改用 ID。另用 `ctx.plugin(key).exists` 判断本项目是否已有其数据目录。查询不会为别的插件创建目录。 |
| `ctx.systems`、`ctx.system(id)` | 应用级系统快照及按 ID 精确查找。示例使用 `arcane.plugins` 的 `enabled_count`。 |
| `ctx.subsystems`、`ctx.subsystem(id)` | 项目级子系统快照及按 ID 精确查找。示例使用 `arcane.resources` 和 `arcane.sessions`。无项目时子系统为空。未知系统或子系统均抛出 `KeyError`。 |

独立进程提供生命周期管理，仍持有当前系统用户权限。仅安装可信来源的代码和依赖。路径检查无法隔离恶意脚本。插件只应在本项目自己的数据目录写入私有文件，拒绝外部传入的任意路径和重解析点。ProjectPulse 的便笺为 UTF-8 文本。提交前比较读取版本，再在同目录替换文件，可识别旧标签覆盖和已发生的外部修改。它不提供跨程序并发写锁。

## 运行边界

工作台在启用时通过所选解释器的 `python.exe -I -u -B SDK/Python/runner.py <入口绝对路径>` 启动工作进程。每次启用使用独立进程，多项目及多标签共享该进程。应用对象协议用长度头、UTF-8 消息和独立二进制传输帧，按实际字节数读取。其他请求也有本连接唯一的请求号。进度等事件使用操作通道和任务号路由。任务与方法还可向发起页发送独立事件。标准输入输出保留给宿主，普通 `print` 会重定向到标准错误。不要直接操作进程管道。

Windows 在后台执行环境准备与握手，用户可取消启用。普通回调、任务和对象调用互相独立，插件应为自身使用的网络连接和外部服务选择适当的等待方式。管理页可强制结束本次启用的独立进程，影响此进程全部任务，强停无法保证执行清理回调。
