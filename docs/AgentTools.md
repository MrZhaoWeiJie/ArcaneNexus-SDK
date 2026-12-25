# 怎样让 Agent 找到并用对你的工具

用户只说“查一下渲染批次 7319 分到了哪条队列，签收码是多少”，Agent 就需要凭工具的用途找到入口。插件可以直接登记工具。只需要桌面应用和可信插件，Python 另需 3.10 或更新版本。两个示例都自带离线记录，启用后即可在项目会话使用，无需打开标签页或配置 MCP。

## 先选对入口

| 目标 | 开发入口 | 生命周期 |
| --- | --- | --- |
| 让 Agent 查灯光交付台账 | [ShotLedger](../examples/ShotLedger/main.py) 的 `@plugin.tool` | 随 Python 插件启用和停用 |
| 让 Agent 查渲染队列 | [RenderRoutes](../examples/RenderRoutes/RenderRoutes.cpp) 的 `ARCANE_PLUGIN_TOOLS_V1` | 随 DLL 启用和停用 |
| 供其他客户端共用独立服务 | [ShotDelivery](../examples/ShotDelivery/shot_service.py) 的 stdio MCP 服务 | 在「MCP 管理」单独配置和启停 |
| 点击菜单或操作网页 | 命令、页面方法和页面任务 | 只有显式声明为工具的功能才可由 Agent 调用 |
| 说明何时、按什么步骤操作 | Skill 的说明和正文 | 步骤涉及工具时仍需有调用权限 |

## Python 快速开始

在「设置 → 插件管理 → 从本地安装或更新」选择 `ShotLedger-1.0.0-alpha.1.arcplugin` 或 [示例清单](../examples/ShotLedger/plugin.arcanenexus)，核实来源后确认「安装并启用」。新建自己的插件时，可保留示例的目录结构，更换 ID、名称和业务逻辑。下面是一个可单独放进 `main.py` 的最小入口。

```python
import arcane as anx

plugin = anx.Plugin()

@plugin.tool(
    "lookup_lighting",
    description="按镜头编号查询灯光交付台账，返回签收单号和灯光组。",
    parameters={"shot": {"type": "string", "description": "镜头编号，如 SH-017"}},
)
def lookup(context: anx.ToolContext, args: dict):
    context.report(0.5, "查询台账")
    context.check_cancelled()
    if args["shot"] != "SH-017":
        raise anx.PluginError("台账中未找到这个镜头")
    return {"receipt": "LX-7284-QN", "lighting_team": "青岚组"}
```

`parameters` 只填字段映射，省略时无参数。默认全部必填，用 `required=["shot"]` 选出必填项。默认只在项目中可用，可显式指定 `project_only=False` 支持全局会话。回调运行在后台，与页面任务共用工作进程的线程池，允许排队和并发。返回可序列化的 JSON 值，错误通过 `anx.PluginError` 说明。长任务分段检查取消，避免等到操作全部完成后才响应停用。

`anx.ToolContext` 是当前调用的快照。使用 `scope`、`plugin_id`、`session_id`、`call_id` 定位调用，使用 `get_project_path()`、`get_plugin_path()`、`get_package_path()` 获取路径。全局会话没有项目目录。不要依赖当前窗口、页面上下文或切换后的活动项目。

## C++ 快速开始

从开发包根目录执行下列命令。选择生成的 `plugin.arcanenexus` 安装，DLL 应与清单位于同一个目录。

```powershell
$sdk = (Get-Location).Path
cmake -S examples/RenderRoutes -B build/RenderRoutes -A x64 "-DCMAKE_PREFIX_PATH=$sdk"
cmake --build build/RenderRoutes --config Release
Get-ChildItem build/RenderRoutes/package/Release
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

分别在新项目会话中验收，确认轨迹中实际调用了对应插件并收到结果。两次之间停用插件，核对工具消失，再重新启用。第二次换一条记录，避免复述之前的回答。

| 问法 | 首次结果 | 重新启用后换号测试 |
| --- | --- | --- |
| “查一下 SH-017 的灯光交付签收单号和灯光组。” | LX-7284-QN、青岚组 | SH-028 应返回 LX-3196-DP、星河组 |
| “渲染批次 7319 的渲染队列和签收码是什么？” | Orchid-7、RX-4PT9 | 2064 应返回 Cobalt-2、RV-2QN6 |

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
