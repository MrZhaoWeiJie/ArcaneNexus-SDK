# ArcaneNexus · Windows 工作台与插件 SDK

**[下载 Windows 预发布版和 SDK](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases)　·　[官网](https://arcanenexus.cn/)　·　[插件示例](examples/README.md)　·　[开发指南](docs/StableAPI.md)　·　[MITNC-1.0](LICENSE)**

**让你的工具与 AI Agent 协作。** ArcaneNexus 是一款可通过插件扩展的 Windows 原生 AI 工作台。把已有的 C++ 库、脚本或服务接进来，让用户选中一个对象，带着版本和批注交给 Agent。你的插件决定这个对象如何定位、读取和修改。

## 平台与下载

**GitHub 上的 Windows Alpha 1.0 是预发布测试版，参与测试完全自愿。** Microsoft Store 正在审核 Windows 版。商店版正式上架后，我们会在官网和本仓库提供下载链接。

| 平台 | 当前状态 |
| --- | --- |
| Windows x64 | Alpha 1.0 预发布测试版，Microsoft Store 审核中。 |
| 鸿蒙 PC 版 | 正在制作中，暂未开放下载。 |
| 鸿蒙平板版 | 正在制作中，暂未开放下载。 |

自愿参加测试的用户可在 **Releases** 中下载 `ArcaneNexus-1.0.0-alpha-Windows-x64-Setup.exe`，并用同页的 `SHA256SUMS` 核对文件。

独立安装程序尚未进行代码签名，Windows 可能提示未知发布者或阻止运行。GitHub 自动生成的 Source code 压缩包只含 SDK、文档和示例。

本次 Windows x64 独立安装版与送审的 MSIX 1.0.4.0 共用同一套插件 SDK（`1.0.0-alpha`）。开发插件请使用本次发布配套的 SDK。WinUI 原生插件还需匹配原生 SDK 的 `SDKInfo.json` 中记录的接口版本和编译环境。

## 连接模型

- **ChatGPT 订阅登录**　打开「设置 → 订阅授权 → ChatGPT」，按提示在系统浏览器中登录并授权连接 Codex。可用模型和额度取决于你的账号权益。
- **自定义 API**　打开「设置 → API 连接 → ＋ 添加连接」，选择「自定义连接」，按服务商要求填写请求地址、协议和模型，按需填写 API 密钥，然后保存连接。

本地工作区可以离线使用。工作台不附带模型账号或调用额度，API 费用由你选择的服务商另行计算。

## 选择插件接入方式

| 你已经有了什么 | 可以先做什么 | 参考示例 |
| --- | --- | --- |
| C++ 计算库或本地工具 | 保留内存管理和计算逻辑，向 Agent 提供一个可调用的操作 | [RenderRoutes](examples/RenderRoutes/) |
| 业务脚本或团队服务 | 只注册查询工具，按需返回结构化结果 | [ShotLedger](examples/ShotLedger/main.py) · [RenderRoutesTS](examples/RenderRoutesTS/) |
| Web 页面或文件查看器 | 接入工作台标签页、页面快捷键和项目配置 | [ProjectPulse](examples/ProjectPulse/) |
| 自定义数据对象 | 定义属性、方法和事件，让脚本与 Agent 使用同一份业务数据 | [StudioPalette](examples/StudioPalette/main.py) |

## 统一批注协议 · 让 Agent 知道你指的是哪里

| 1　框出发光层 | 2　在会话草稿中查看批注 |
| --- | --- |
| ![图片里的选区](docs/screenshots/desktop-image.webp) | ![同一条批注出现在输入框里](docs/screenshots/desktop-note.webp) |

> 保留这层暖色的高光，把右侧的溢光收窄一点。

工作台在提交时记录来源、选区、版本与接收草稿。插件通过 JSON `payload` 描述所选对象，负责解释数据和定位。图片里的区域可以是矩形，[FileNotes](examples/FileNotes/page.html) 则用文本偏移量。下面是它的选区提交片段，`revision` 来自读取文件时返回的版本。

```js
const a = area.selectionStart, b = area.selectionEnd;
if (a !== b) {
  await arcane.view.submitSelection({
    anchor: a + "-" + b,
    excerpt: area.value.slice(a, b),
    payload: { range: [a, b], unit: "utf16-lf", revision }
  });
}
```

发送后，Agent 可以通过 `read_annotation` 按需读取选区。FileNotes 用 `onReveal` 接收回跳请求。如果你开发的是性能分析器，可以在 `payload` 中保存采样记录 ID、版本和时间区间，再提供按区间查询调用耗时的工具。原始数据可以留在插件里。

## 原生绘制示例 · 图形工作室

Windows 工作台使用 C++ 内核和 WinUI 3。图形工作室在原生页面中管理自己的渲染器与 GPU 资源，把参数调整、固定条件取帧等能力提供给 Agent。下面两张图展示同一插件的不同页面。

| 在相同条件下复查一帧 | 在项目里打开模型 |
| --- | --- |
| ![Vulkan 画布中的星环](docs/screenshots/desktop-shader.webp) | ![资源浏览器中的 GLB 模型](docs/screenshots/desktop-model.webp) |

**开发原生页面**　基础包提供 C/C++ 工具与服务、多语言后台插件和 Web 页面。把同版的 `ArcaneNexus-WindowsNativeSDK` 和 `ArcaneNexus-GraphicsStudio` 源码包分别解压，按图形工作室 README 运行 `Build.ps1`。可以独立编译原生控件、自绘画布和视口，按需使用自己的图形库。编译需要匹配的 MSVC 工具链与第三方依赖，加载页面还需要同版 Windows 工作台。

## 开发包内容

这个仓库包含插件开发工具、6 个公共头文件、9 个插件示例和 1 个独立 MCP 服务。无需桌面应用就能打包插件、运行离线测试。使用工作台交互时，请另行安装与 [SDKInfo.json](SDKInfo.json) 中 `hostVersion` 匹配的版本。接口协议为 1.0，清单的 `sdkVersion` 写整数 `1`。

## 从一个能运行的例子开始

在仓库根目录打开 PowerShell。只需 Python 3.10 或更新版本，即可打包一个只读查询工具。

```powershell
python -B Python/dev.py pack examples/ShotLedger build/ShotLedger.arcplugin
python -B -m unittest discover -s Tests -p "PythonWorker.py" -k shot_ledger -v
```

第二条命令会在本地启停工具并检查回执，不调用在线模型。安装生成的插件后，在项目会话中问「SH-017 的灯光交付由哪一组签收？签收单号是什么？」示例数据应返回青岚组和 `LX-7284-QN`。请检查实际工具调用记录，确认结果来自插件。

## 按任务选择入口

| 想实现的功能 | 示例 | 开发环境 |
| --- | --- | --- |
| 用 HTML、CSS、JavaScript 做界面，Python 读写项目数据、执行可取消任务 | [ProjectPulse 项目概览](examples/ProjectPulse) | Python 3.10 或更新版本，自带标准库即可 |
| 在项目会话直接查询灯光交付和渲染批次 | [ShotLedger](examples/ShotLedger) 和 [RenderRoutes](examples/RenderRoutes) | Python 3.10+ 标准库或 CMake 3.21+ 与 C++17 x64 编译器 |
| 比较不同语言下的同一工具 | [C++](examples/RenderRoutes)、[Python](examples/RenderRoutesPython) 与 [TypeScript](examples/RenderRoutesTS) | C++ 工具链、Python 或 TypeScript 编译器与 Node.js |
| 在标签页中打开文件、交付选区 | [FileNotes](examples/FileNotes) | Python 3.10+ 和 Web 页面 |
| 公开一个带属性、事件和像素操作的对象 | [StudioPalette](examples/StudioPalette) | Python 3.10+ 标准库 |
| 为多个客户端提供独立服务 | [镜头交付示例](examples/ShotDelivery) | Python 3.10+ 和独立的 MCP 环境，可选 C++17 编译器 |
| 为文件后缀接入本机语言服务 | [Clangd Lite](examples/ClangdLite) 和 [清单说明](docs/StableAPI.md) | Python 3.10+ 和已安装到 PATH 的 clangd |
| 通过稳定的 C 入口添加帮助菜单命令 | [Hello](examples/Hello) | CMake 3.21 或更新版本、支持 C++17 的 x64 编译器 |

下文命令均在解压后的可写根目录中使用 PowerShell 执行。示例生成目录和安装文件请使用未被占用的路径。

## 先打开一个 Python 标签页

1. Windows 工作台已提供基础 Python。需要另一个版本时，在「设置 → Python 环境」添加、创建或绑定。独立开发命令使用 Python 3.10 或更高版本。详见 [Python SDK 指南](docs/Python插件与SDK.md)的「环境和依赖」。
2. 在工作台「设置 → 插件 → 从本地安装」选择 [examples/ProjectPulse/plugin.arcanenexus](examples/ProjectPulse/plugin.arcanenexus)，确认来源并启用。
3. 打开一个项目，点标签栏「＋ → 项目概览」。试着保存便笺、关闭标签再打开，或点击「统计文件类型」。示例只把便笺留在当前项目的插件目录中。

创建自己的插件并打包。将 `com.example.hello` 换成你维护的稳定 ID。

```powershell
python -B Python/dev.py new com.example.hello build/MyPanel
python -B Python/dev.py pack build/MyPanel build/MyPanel.arcplugin
```

安装 `build/MyPanel.arcplugin` 后从新标签菜单打开。修改源文件后重新打包，使用插件管理页的本地更新。插件在入口脚本中使用 `import arcane as anx`，页面可直接调用 `window.arcane`。工作台负责加载运行时，发布插件时只提供自己的代码和资源。

进一步阅读 [创建和打包](docs/Python插件快速开发.md)、[Python API](docs/Python插件与SDK.md)、[JavaScript API](docs/JavaScript插件SDK.md)、[类型声明](JavaScript/arcane.d.ts)、[本地静态资源](docs/Python插件静态资源.md) 及 [项目数据路径](docs/Python插件运行时与路径.md)。

## 让 Agent 找到工具

需要把一组对象、属性和方法提供给脚本时，可参考 [StudioPalette](examples/StudioPalette/main.py)。脚本可在本地循环调用它们，也可和工具配合使用。

查看 [ShotLedger 的实现](examples/ShotLedger/main.py)，了解如何声明用途与参数、报告进度和响应取消。C++ 开发者可照[工具开发规范](docs/AgentTools.md)构建 RenderRoutes，试着查渲染批次 7319。两者都支持纯工具插件，随插件启停，无需另配 MCP。

## 用 CMake 构建 Hello

打开 Visual Studio 的 x64 开发者 PowerShell。这个例子使用基础 C ABI，C++ 包装器和 CMake 配置均随开发包提供。

```powershell
$sdk = (Get-Location).Path
cmake -S examples/Hello -B build/Hello -A x64 "-DCMAKE_PREFIX_PATH=$sdk"
cmake --build build/Hello --config Release
```

安装 `build/Hello/package/Release/plugin.arcanenexus` 后启用并点击「帮助 → SDK Hello」。宿主日志会出现 `example.greet`。其他 CMake 工程可使用 `find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)` 和 `ArcaneNexus::PluginSDK`。详见 [C 和 C++ 开发指南](docs/StableAPI.md)。

Hello 在工作台内加载。需要独立进程时请参考 [RenderRoutes 的构建选项](examples/RenderRoutes/CMakeLists.txt)。只安装可信插件。发布时确保 `plugin.arcanenexus` 位于归档根目录，带上适用的许可声明。请勿打包密钥、账号信息或个人项目数据。

## 在本地检查 SDK

各组可单独运行。JavaScript 测试使用带有内置测试运行器的 Node.js。CMake 的 C 测试程序会实际加载 Hello 和 RenderRoutes 动态库，检查命令、工具、回执和取消。工作台菜单、窗口和授权流程需要在实际应用中验收。

```powershell
python -B -m unittest discover -s Tests -p "*.py" -v
node --test Tests/JavaScriptSDK.cjs
cmake -S Tests/Host -B build/Host -A x64 "-Dsdk=$((Get-Location).Path)"
cmake --build build/Host --config Release
ctest --test-dir build/Host -C Release --output-on-failure
```

## 版本、反馈与授权

本仓库自有内容使用 [MIT + NO CLAUDE 1.0](LICENSE)（`LicenseRef-MITNC-1.0`）。这是一份有排除条款的源码可用许可。第 2 节说明 Anthropic、相关主体及系统的排除范围，以及独立使用者的适用条件。桌面应用另行分发，未在此授权。

CMake 配置模板等第三方材料保留各自的许可，详见[第三方声明](THIRD-PARTY-NOTICES.txt)。发布插件时，请按实际随包的依赖提供许可和所需源码。Windows 安装包对应的第三方声明和源码可在同一版本的 ThirdParty ZIP 中查阅。

请阅读[发布者与品牌说明](BRANDING.md)、[版本记录](CHANGELOG.md)和[贡献指南](CONTRIBUTING.md)。涉及敏感信息或疑似冒名发布时请按[安全说明](SECURITY.md)私下联系。
