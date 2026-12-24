# 选择一个示例

这里有 9 个工作台插件和 1 个独立 MCP 服务。下列命令都从 [SDK 根目录](../README.md) 的 PowerShell 执行。生成文件放进 `build/`。打包工具保留已有输出，重新打包可换一个文件名。

## 从工作台进入

| 想试的操作 | 先读这些文件 | 怎样验证 |
| --- | --- | --- |
| 打开项目面板，区分页面与项目数据 | [ProjectPulse 后台](ProjectPulse/main.py) 和 [页面脚本](ProjectPulse/Web/main.js) | 在两个项目中保存不同的便笺。切换概览和文件清单，分别按 F8。默认打开页面是应用设置，是否显示路径是项目设置 |
| 接管文件，向会话提交批注 | [FileNotes 清单](FileNotes/plugin.arcanenexus) 和 [页面](FileNotes/page.html) | 用同一份 UTF-8 Markdown 依次打开阅读器和工作室。空选区应提示先选文字。选区批注包含 UTF-16 范围和当时的修订号。验证回跳时再检查对应文件版本 |
| 用 C++ 加一条菜单命令 | [Hello](Hello/Hello.cpp) | 按[构建指南](../README.md)编译，启用后触发「帮助 → SDK Hello」。停用后该入口应撤回 |
| 登记语言服务 | [ClangdLite 清单](ClangdLite/plugin.arcanenexus) | 安装本机 clangd 并确保工作台能从 PATH 找到它。启用代码编辑器后打开 C++ 文件，查看当前语言服务 |

```powershell
python -B Python/dev.py pack examples/ProjectPulse build/ProjectPulse.arcplugin
python -B Python/dev.py pack examples/FileNotes build/FileNotes.arcplugin --include page.html
```

在「设置 → 插件 → 从本地安装」选择生成的包。ProjectPulse 的 `Web/` 会自动收集，FileNotes 的 `page.html` 位于根目录，需显式包含。使用临时项目和文件试验编辑、保存、撤回与切换。

## 从 Agent 或脚本进入

| 示例 | 入口 | 预期结果 |
| --- | --- | --- |
| [ShotLedger](ShotLedger/main.py) | 在项目会话里询问镜头 SH-017 的灯光交付 | 青岚组，签收单号 `LX-7284-QN`。查询不存在的编号会失败 |
| [StudioPalette](StudioPalette/main.py) | 查看公开对象 `palette` 的属性、方法和事件 | 读取 RGBA8 帧中的一个像素，改变 RGB 增益后生成新帧，原帧与透明度保持不变 |
| [ShotDelivery](ShotDelivery/shot_service.py) | 在 MCP 管理中配置 stdio，或运行[本地检查脚本](ShotDelivery/check_delivery.py) | 1001 到 1024 含尾帧为 24 帧，不含为 23 帧。此目录没有插件清单。依赖及可选 C++ 后端见 [Agent 工具指南](../docs/AgentTools.md) |

### 同一次渲染队列查询，三种实现

按[构建和打包步骤](../docs/StableAPI.md)选择一种实现。每次只启用本轮要验证的示例，问同一个问题「批次 7319 分到了哪条渲染队列？签收码是多少？」核对调用记录中的插件 ID、参数和回执。三种实现都应返回 `Orchid-7` 和 `RX-4PT9`。

| 实现 | 运行方式 | 值得对照的地方 |
| --- | --- | --- |
| [RenderRoutes](RenderRoutes/RenderRoutes.cpp) | C++17，宿主内或独立进程 | 同一份源码通过 `ARCANE_ISOLATED` 切换，两个包共用一个插件 ID |
| [RenderRoutesPython](RenderRoutesPython/main.py) | Python 独立进程 | 工具函数与公开对象分别登记，可以只使用其中一种能力 |
| [RenderRoutesTS](RenderRoutesTS/main.mts) | TypeScript 编译成 JavaScript，Node.js 独立进程 | 先用 `tsc` 生成清单指定的 `main.mjs`。后台类型在 [worker.d.mts](../JavaScript/worker.d.mts)，页面类型在 [arcane.d.ts](../JavaScript/arcane.d.ts) |

## 准备自己的版本

先在清单和入口中换成自己的插件 ID、名称与作者，核对页面 ID、菜单命令和设置作用域。测试关闭页面、取消任务和禁用插件后的行为。上面的打包命令用于本地试验。分发包含本仓库内容的包时，请按[许可](../LICENSE)保留声明。可把许可复制到待打包目录，在 `pack` 命令末尾加 `--include LICENSE`。发布前查看[如何标明来源](../BRANDING.md)。
