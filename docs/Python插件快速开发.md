# Python 插件快速开发

用工作台开发包提供的 `arcanenexusdev.py` 创建一个带 Web 标签页和帮助菜单的插件，再将它打包成本地安装文件。开发命令使用 Python 3.10 或更高版本，Windows 工作台随附的基础解释器也可以使用。示例仅依赖标准库，不需要 MSVC、Node.js 或 Web 服务器。

直接在工作台使用插件时，可先到「设置 → Python 环境」查看默认解释器。插件需要其他库或版本时，参见 [Python SDK 指南](Python插件与SDK.md)的「环境和依赖」。使用同一版依赖的插件可以选用同一个环境。

## 先试一个纯工具插件

只需要让 Agent 按用途调用 Python 时，可以直接用 [`@plugin.tool`](Python插件与SDK.md) 登记。开发包的 `examples/ShotLedger` 只有入口脚本和清单，使用随包提供的灯光交付示例记录。无需添加标签页或配置 MCP。

1. 在「设置 → 插件管理 → 从本地安装或更新」选择该目录的 `plugin.arcanenexus`，核实来源并确认安装与启用。进入项目会话，不必打开任何插件页面。
2. 问「镜头 SH-017 交给了哪个灯光组？签收单号是多少？」按当前会话策略确认审批。检查工具调用记录和回执，应得到「青岚组」和 `LX-7284-QN`。
3. 停用插件，确认它从会话可用工具中消失。重新启用后，在新会话改问 SH-028，检查新的调用记录，应得到「星河组」和 `LX-3196-DP`。使用新问题能避免模型只复述历史答案。

说明、参数和审批规则见开发包的 `docs/AgentTools.md`。下方原型提供页面与菜单，页面方法只向插件自己的页面开放。

## 创建和安装

在 SDK 根目录打开 PowerShell。选择尚未创建的插件目录。`new` 自动生成插件 ID，`--name` 可指定显示名称，默认用目录名。`new` 必须指定语言和平台，取值不区分大小写。这里选择 `python` 和 `both`，同一份安装包可用于 Windows 和鸿蒙。只面向一端时将 `both` 换成 `windows` 或 `harmonyos`。

```powershell
$source = Join-Path $HOME "ArcanePlugins/Hello"
python arcanenexusdev.py new $source --name "问候助手" --language python --platform both
```

Python 模板会生成以下五个文件。

| 文件 | 修改位置 |
| --- | --- |
| `plugin.arcanenexus` | 保留自动生成的 ID，可改名称、作者、版本、说明及平台 |
| `main.py` | 用 `import arcane as anx` 引入 SDK，登记视图、菜单和页面可调用的 Python 方法 |
| `Web/index.html` | 页面结构和资源引用 |
| `Web/style.css` | 亮暗主题、排版和按钮样式 |
| `Web/main.js` | 通过宿主提供的 `arcane.invoke("hello", {})` 调用 Python 方法，在页面中呈现返回值 |

在工作台「设置 → 插件管理 → 从本地安装或更新」选择新目录里的 `plugin.arcanenexus`，确认「安装并启用」。点击标签栏「＋」中的「问候助手」或帮助菜单「打开 问候助手」。页面会显示当前项目名称，没有项目时显示 ArcaneNexus。点击「重新读取」会再次向 Python 发送请求。

工作台安装松散清单时复制其所在的整个目录。请把源码放在独立目录，勿混入其他项目或凭据。修改代码后用「从本地更新」替换已安装副本。「重新加载」只重启当前安装的副本。已启用的插件更新成功后会恢复启用状态。需要改页面名称时同时调整清单的 `name` 和 `main.py` 中的标签与菜单文字，保留原 ID 以继续使用项目数据。

## 打包并分发

```powershell
$output = Join-Path $HOME "ArcanePlugins/Hello-1.0.0.arcplugin"
python arcanenexusdev.py pack $source $output
```

`pack` 会打印实际收录的文件。请核对后再分发。使用者也可以在「从本地安装或更新」直接选择生成的 `.arcplugin`。它是根目录带 `plugin.arcanenexus` 的 ZIP。打包不会导入、执行、安装或上传插件。现有输出文件不会被替换，重新打包时请改用新文件名。

默认收录清单、清单 `module` 指定的 `.py` 入口以及 `Web/` 下的 HTML、CSS、JavaScript 和支持的图片。其他 Python 源码须显式指定。假设入口还导入了 `helpers.py` 和 `report/summary.py`，可以这样打包。

```powershell
$output = Join-Path $HOME "ArcanePlugins/Hello-1.1.0.arcplugin"
python arcanenexusdev.py pack $source $output --include helpers.py --include report/summary.py
```

- 每个 `--include` 选择一个相对于插件根目录的文件，路径使用 `/` 分隔。使用 Python 包目录时也要选择所需的 `__init__.py`。工具不会自动分析依赖、运行 pip 或复制解释器。
- 打包器按文件类型和路径筛选。默认不收录 `.env`、`.venv`、隐藏目录、缓存、`node_modules`、密钥文件和其他未选中的源码。待打包条目中疑似凭据的文件名会被拒绝。工具无法识别写在源码、清单或图片里的秘密。请勿在包内保存真实凭据。
- 入口和包内成员不能使用绝对路径、上级路径、设备名、链接、重解析点或重复的路径。打包和安装都要校验声明和成员。归档格式、可用内存、目标文件系统及解压错误会影响实际可用容量。
- 打包成功表示文件清单和归档通过检查。还应在工作台安装生成的包，实际检查启用、打开页面、调用 Python、项目切换及停用。页面静态引用在启用时由 SDK 验证。

## 继续扩展

更多用法见 [Python 插件与 SDK](Python插件与SDK.md)、[静态资源](Python插件静态资源.md)、[JS 接口](JavaScript插件SDK.md) 和 [运行时与路径](Python插件运行时与路径.md)。随附的 `examples/ProjectPulse` 示例包含项目数据、文件统计和取消操作。可以用同一个 `pack` 命令打包该示例。
