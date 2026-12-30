# 选择一个示例

从 [Hello ArcaneNexus](HelloArcaneNexus/main.py) 开始，按同一个选色操作学习页面、工具、绘制和批注。所有命令从 [SDK 根目录](../README.md) 执行。每次打包请使用新的输出文件名。

## Hello ArcaneNexus · 选色与批注

```powershell
python -B arcanenexusdev.py pack examples/HelloArcaneNexus build/HelloArcaneNexus.arcplugin
```

在插件管理中安装生成的包。打开一个项目会话，从「＋」打开 Hello ArcaneNexus。在色板中点选一格，点击「批注这个颜色」。切到另一格后，从会话批注回跳，原页面应重新选中提交时的色块。再打开第二个标签，观察每个实例独立的选择。Press F8 or use the arrow keys to move through the palette. Annotate a swatch, change colors, then follow the annotation back to the original selection.

| 入口 · Source | 学习内容 · What to look for |
| --- | --- |
| [Python](HelloArcaneNexus/main.py) | `view_file` 注册工作页，`@plugin.method` 响应界面，`@plugin.tool` 给 Agent 同一个颜色转换函数。Two callers share one conversion. |
| [Web](HelloArcaneNexus/Web/main.js) | Canvas 2D 绘制和像素采样，按页面发布元状态。`submitSelection` 固定色块与版本，`onReveal` 校验并定位。Recheck the saved color before revealing it. |
| [WinUI](HelloArcaneNexus/Windows/HelloWinUI.cpp) | `Query` 提供 V1 页面表。`ElementCompositionPreview` 挂入 Composition 图形，原生按钮切换颜色。The button updates a Composition visual and publishes the current color. |
| [ArkUI](HelloArcaneNexus/HarmonyOS/Card.cpp) | 节点所有权、标签菜单、批注和恢复。Native node lifetime, tab actions, selection and restore. |
| [C++](HelloArcaneNexus/Cpp/HelloColor.cpp) · [TypeScript](HelloArcaneNexus/TypeScript/main.mts) | 用不同后端提供同一 `color_hex` 工具。Compare the C function table and worker interfaces. |

两个原生示例共用 [Palette.h](HelloArcaneNexus/Cpp/Palette.h)。在同一标签批注、切色、回跳，观察 `selection` 和 `locate` 如何传递原始 JSON。原生 V1 需要支持此接口的新宿主。The original alpha.2 client predates native page V1.

Web 入口只打包 Python、Web 和语言资源。原生工程由[双端构建指南](../docs/NativePages.md)单独构建，一个包只含目标平台的模块。Windows 和鸿蒙的原生示例共用示例 ID。开发自己的插件请用 `new` 生成新 ID。完整 GPU 渲染和视口嵌入可继续读统一 SDK 的 `examples/GraphicsStudio/`。

## 从工作台进入

| 想试的操作 | 先读这些文件 | 怎样验证 |
| --- | --- | --- |
| 打开项目面板，区分页面与项目数据 | [ProjectPulse 后台](ProjectPulse/main.py) 和 [页面脚本](ProjectPulse/Web/main.js) | 在两个项目中保存不同的便笺。切换概览和文件清单，分别按 F8。默认打开页面是应用设置，是否显示路径是项目设置 |
| 接管文件，向会话提交批注 | [FileNotes 清单](FileNotes/plugin.arcanenexus) 和 [页面](FileNotes/page.html) | 用同一份 UTF-8 Markdown 依次打开阅读器和工作室。空选区应提示先选文字。选区批注包含 UTF-16 范围和当时的修订号。验证回跳时再检查对应文件版本 |
| 用 C++ 加一条菜单命令 | [Hello](Hello/Hello.cpp) | 按[构建指南](../README.md)编译，启用后触发「帮助 → SDK Hello」。停用后该入口应撤回 |
| 登记语言服务 | [ClangdLite 清单](ClangdLite/plugin.arcanenexus) | 安装本机 clangd 并确保工作台能从 PATH 找到它。启用代码编辑器后打开 C++ 文件，查看当前语言服务 |

```powershell
python -B arcanenexusdev.py pack examples/ProjectPulse build/ProjectPulse.arcplugin
python -B arcanenexusdev.py pack examples/FileNotes build/FileNotes.arcplugin --include page.html
```

在「设置 → 插件管理 → 从本地安装或更新」选择生成的包。确认后新插件会自动启用。更新时保留清单中的插件 ID，工作台会保留原有启停状态。ProjectPulse 的 `Web/` 和清单中声明的语言文件会自动收集，FileNotes 的 `page.html` 位于根目录，需显式包含。使用临时项目和文件试验编辑、保存、撤回与切换。

在 ProjectPulse 的便笺中输入文字，保留一段选区，再切换工作台语言。页面在 `arcane.language.onChanged` 中只刷新标签、提示和统计结果，保留草稿、选区和展开状态。菜单和导航使用 `Workbench.Contribution.` 加完整命令 ID，页签使用 `Workbench.View.` 加完整页面 ID。设置页和快捷键也从该包的同一份语言资源取词。项目名、路径、已有会话标题与便笺原文不翻译。

## 从 Agent 或脚本进入

| 示例 | 入口 | 预期结果 |
| --- | --- | --- |
| [Hello ArcaneNexus](HelloArcaneNexus/main.py) | 在项目中询问 RGB 整数 255 对应的十六进制颜色 | 回执 `{"rgb":255,"hex":"#0000FF"}` |
| [StudioPalette](StudioPalette/main.py) | 查看公开对象 `palette` 的属性、方法和事件 | 读取 RGBA8 帧中的一个像素，改变 RGB 增益后生成新帧，原帧与透明度保持不变 |
| [ShotDelivery](ShotDelivery/shot_service.py) | 在 MCP 管理中配置 stdio，或运行[本地检查脚本](ShotDelivery/check_delivery.py) | 1001 到 1024 含尾帧为 24 帧，不含为 23 帧。此目录没有插件清单。依赖及可选 C++ 后端见 [Agent 工具指南](../docs/AgentTools.md) |

### 颜色转换与多语言

按[构建步骤](../docs/StableAPI.md)选用上面的 Python、C++ 或 TypeScript 后端。用同一输入核对 `color_hex` 的来源、进度和结果。切换中英文后，进度会变化，颜色值保持一致。打包 TypeScript 时连同编译所得的 `main.mjs`、清单和 `Locales` 目录一起交付。

| 接入点 | 初始读取与后续切换 |
| --- | --- |
| C++ | 在 `ARCANE_PLUGIN_LANGUAGE_V1` 上提供 `arcane::sdk::Language`，通过 `LanguageChanged` 保存快照，用 `Text(key)` 查词 |
| Python | 在模块加载时声明同步函数 `@plugin.on_language_changed`，通过 `plugin.language.text(key)` 读取最新值。模块导入期间还没有快照 |
| TypeScript 后台 | `enable(directory, language)` 可读初始快照，`onLanguageChanged(state)` 在启用后和切换时调用。`ctx.language.text(key)` 使用本次请求开始时的快照 |
| Web 页面 | `await arcane.language.current()` 读取当前快照。`const off = await arcane.language.onChanged(state => button.textContent = state.text(key))` 首次即回调。调用 `off()` 或关闭页面后停止通知 |

快照中 `language` 是宿主语言，`locale` 是实际选中的资源语言，`supported` 是本插件声明的语言列表。缺失的词条先查包内默认语言，再用调用方指定的回退文字，最后显示键。后台语言回调在当前插件的控制通道执行，只更新展示数据，避免等待宿主或触发嵌套请求。停用后宿主撤回本次注册，再启用会重新读取当前语言。

## 准备自己的版本

先用 `arcanenexusdev.py new` 创建新工程，再移入需要的示例代码。保留生成的插件 ID，填写名称与作者，核对页面 ID、菜单命令和设置作用域。测试关闭页面、取消任务和禁用插件后的行为。上面的打包命令用于本地试验。分发包含本仓库内容的包时，请按[许可](../LICENSE)保留声明。可把许可复制到待打包目录，在 `pack` 命令末尾加 `--include LICENSE`。发布前查看[如何标明来源](../BRANDING.md)。
