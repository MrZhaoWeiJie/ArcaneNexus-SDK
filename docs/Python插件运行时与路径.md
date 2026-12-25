# Python 插件运行时与路径

[Python 插件](Python插件与SDK.md) 的命令和页面回调使用独立的 `anx.Context` 快照。插件可以修改本地副本，变更不会写回工作台。不要在项目切换或回调结束后复用之前的路径。

[Agent 工具](AgentTools.md) 使用发起会话的 `anx.ToolContext`。它只支持下表前三项无参路径方法，不提供其他插件的目录或系统快照。全局会话中只能读取安装目录，另两个方法抛出 `anx.PluginError`。

## 选择目录

假设当前项目中安装了 `studio.notes`。插件 ID 是稳定标识，插件显示名称不参与路径拼接。

| 用途 | Python | 结果 |
| --- | --- | --- |
| 项目根目录 | `ctx.get_project_path()` | 当前项目的绝对路径 |
| 本插件的项目数据 | `ctx.get_plugin_path()` | 项目内的 `.arcaneNexus/Plugins/studio.notes` |
| 本插件代码和资源 | `ctx.get_package_path()` | 受管安装目录，更新时可能替换 |
| 检查安装 | `ctx.plugin_exists(key)` | 已安装但停用时也返回真 |
| 检查其他插件的数据目录 | `ctx.plugin(key).exists` | 当前项目中该目录在本次快照时是否存在 |

`get_plugin_path` 和 `get_package_path` 可传入其他已安装插件的 ID 或显示名称。先精确匹配 ID，找不到再精确匹配唯一的显示名称。名称重复时抛出 `anx.PluginError`，请改用 ID。未知插件的安装检查返回假，查询信息或路径时抛出 `KeyError`。查询其他插件不会替它创建目录。

在 `global` 作用域，`ctx.project`、`ctx.project_path`、`ctx.plugin_path` 为 `None`，各插件的 `exists` 为假。仍可查看安装目录和清单，尝试获取项目路径时会抛出 `anx.PluginError`。

## 文件边界

进入项目回调前，工作台检查目录并创建本插件的项目数据目录。路径存在冲突或包含重解析点时，本次回调失败。读取或写入具体文件前仍需检查文件名、符号链接和写入冲突。请勿将页面传来的任意路径直接交给文件 API。

更新、停用或卸载会保留项目数据。重新安装相同 ID 的插件可读回之前的文件。插件进程具有当前本机用户的权限，项目目录约定不提供系统级隔离。示例中的实际读写逻辑见 [ProjectPulse](../examples/ProjectPulse/main.py)。

## Python 系统快照

`ctx.system(id)` 与 `ctx.subsystem(id)` 接受下表的精确 ID，未知或不适用的 ID 抛出 `KeyError`。一次请求取一次快照，不会返回对象指针、凭据、日志内容、会话正文或草稿。下表覆盖当前完整 Windows 工作台的内建系统。插件私有的 DLL、模块和任意新增系统不会自动成为 Python API。

| 系统 ID | `ctx.system(id)` 的内容 |
| --- | --- |
| `arcane.plugins` | `installed_count`、`enabled_count`。逐包数据见 `ctx.plugins` |
| `arcane.sessions` | 可见作用域数 `scope_count`、导航变更号 `navigation_revision`。全局作用域还含全局会话摘要 |
| `arcane.resources` | 资源系统可用时提供空字典。文件编辑没有固定字节上限，插件可按需指定读取范围 |
| `arcane.tools` | `scope`、内置工具开关 `builtin_enabled`、工具变更号 `revision`。不授予执行权限 |
| `arcane.session_commands` | 内建会话命令名称列表 `commands` |
| `arcane.skills` | 库所属 `scope`、是否全局 `global` |
| `arcane.mcp` | `scope` 和宿主系统可用性 `available`。此字段不表示任何远端服务已经连接 |
| `arcane.model_providers` | 模型模板数 `template_count`、模板诊断数 `diagnostic_count` |
| `arcane.render` | `backends` 中每项的 `id`、`label`、`probed`、`available`。读取不触发硬件探测 |
| `arcane.log` | 日志系统诊断数 `diagnostic_count` |
| `shortcuts` | 快捷键命令 ID 列表 `commands`、分类数 `category_count` |
| `workbench` | `revision`、`webview`、当前作用域可用的 `views`，含 `id`、`label`、`project_only`、`container` |
| `workbench.settings` | 可见顶层设置分区路径 `sections`，不读取任何设置值 |
| `workbench.language` | 调用开始时宿主的 `language`（如 `zh-CN`、`en-US`）与本插件已登记的 `supported` 语言列表。运行期间的切换通过 `@plugin.on_language_changed` 送达，按 [语言系统契约](StableAPI.md) 处理 |
| `workbench.appearance` | `profile_id` 和 `mode`，后者为 `system`、`light` 或 `dark` |

项目级子系统只对应发起请求的挂载项目，`global` 下 `ctx.subsystems` 为空。

| 子系统 ID | `ctx.subsystem(id)` 的内容 |
| --- | --- |
| `arcane.sessions` | 会话摘要。含 `selected_id`、`session_count`、`running_count`、`truncated`、`sessions` |
| `arcane.resources` | 已发布索引的 `revision`、`indexing`、`visited`、`watching`、`needs_refresh`、`file_count` 和含目录的 `entry_count` |
| `workbench` | `scope`、`owner_session`、`view_count` 和工作区挂载状态 `open` |

会话摘要与页面的 `session.references` 采用相同可见范围。有所属会话时仅含该会话及其直接子会话，`selected_id` 表示所属主会话。未绑定时 `selected_id` 为空，摘要覆盖当前作用域。`sessions` 包含上述可见会话，每项含 `id`、`title`、`archived`、`running`。`truncated` 表示返回行数少于可见计数。资源索引构建期间 `indexing` 为真，此时文件数为零不代表项目为空。
