# 原生插件快速开始 · Native plugin quickstart

**[下载 alpha.3 SDK · Download the alpha.3 SDK](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.3/ArcaneNexus-1.0.0-alpha.3-SDK.zip)**　Release · 包含 Windows 与鸿蒙原生开发接口。Includes both the WinUI and ArkUI development files.

只需解压一个开发包，准备 Python 3.10+ 和目标工具链。创建、编译和打包无需客户端或应用源码。

Extract the SDK once. You need Python 3.10+ and the target toolchain. Building and packaging work without installing ArcaneNexus or obtaining its application source.

| 目标 · Target | SDK 内目录 · Native directory | 示例 · Example |
| --- | --- | --- |
| HarmonyOS PC / tablet | `Native/HarmonyOS/` | [Hello ArcaneNexus · ArkUI](../examples/HelloArcaneNexus/HarmonyOS/Card.cpp) · 色块批注和回跳 · Color annotation and reveal |
| Windows x64 | `Native/Windows/` | [Hello ArcaneNexus · WinUI](../examples/HelloArcaneNexus/Windows/HelloWinUI.cpp) · 嵌入合成图形 · Embedded Composition visual |

## 选择接口 · Choosing an interface

**先看目标客户端。** 原版 alpha.2 提供基础 C ABI 1 和平台 C++ 页面 ABI 6。以下 Hello 原生示例使用 alpha.3 引入的 `arcane.page.native/1`。alpha.2 客户端和 SDK 均未包含该入口。维护现有插件时请保留原包，先在新客户端打开原功能。仅因客户端版本号变化无需重编。

**Check the target host first.** The original alpha.2 release supports the C entry ABI 1 and platform C++ page ABI 6. The native Hello samples require alpha.3 or later with `arcane.page.native/1`. Keep the original binary when testing an upgrade. A change in the client version alone does not require rebuilding.

| 选择 · Choice | 边界 · Boundary |
| --- | --- |
| 新建标签或文件页 · Native tabs and file views | [ArcaneNativePages.h](../include/ArcaneNativePages.h) 固定 C 函数表，[C++ 包装](../include/ArcaneNativePages.hpp)在插件内构造和销毁实例。只传 UTF-8、固定宽度整数、函数指针和不透明句柄。The client never imports a plugin's C++ objects or allocator through this table. |
| 已有深度集成 · Existing integration | ABI 6 继续按各平台的 `workbenchInterface` 完整匹配。使用该接口的插件依赖宿主导出符号和布局。Keep the existing C++ entry for integrations requiring that interface. Its compiler and runtime fingerprint still applies. |

普通升级保持已发布的字段顺序、大小、调用约定和事件语义。新能力另行查询。不兼容的大版本或系统限制可能需要迁移。Windows DLL、鸿蒙 ARM64 和 x86_64 SO 分开编译。平台依赖、签名和设备授权仍需满足。

For routine updates, the host preserves the table layout, calling convention and event semantics. New capabilities use separate queries. A major redesign or platform change can require migration. Ship a binary for each target platform and architecture. OS permissions, platform libraries and signing still apply.

## 现有页面的可选接口 · Optional page interfaces

以下接口随 alpha.3 SDK 提供。旧版客户端不会因为插件返回一张新表就自动认识它。开发者应当按目标客户端选择入口，升级包保留原插件 ID、文件入口 ID 和页面类型。通过 `ArcanePluginEntry` 返回的查询函数按名称提供能力，未知名称返回空。仅在内核提供的有效作用域内处理文件和调用。

These tables are available in the alpha.3 SDK. Keep the same plugin ID, handler ID and page type on upgrades. Return null for unknown queries. A new table does not make older hosts understand a new feature. The host supplies the calling scope and the activation lifetime.

| 需求 · Use case | 公开声明 · Public contract |
| --- | --- |
| 文件入口 · File handlers | [ArcaneFileHandlers.h](../include/ArcaneFileHandlers.h) 与 [C++ 辅助函数](../include/ArcaneFileHandlers.hpp) 在启用时按运行环境列出可用后缀。固定关联继续使用清单中的 `fileHandlers`。Choose either a static manifest or a dynamic table. |
| 一个页面的多个新建入口 · Page presets | [ArcanePagePresets.h](../include/ArcanePagePresets.h) 为同一工厂提供不同的初始参数。Each preset has a stable local key. The host still issues a new instance and owns the session. |
| 会话效果 · Session effects | [ArcaneSessionEffects.h](../include/ArcaneSessionEffects.h) 只接收显示参数，插件负责绘制和缓存。Windows uses a composition surface. HarmonyOS receives RGBA pixels. |
| 资产预览 · Asset preview | [ArcaneAssetPreview.h](../include/ArcaneAssetPreview.h) 描述绑定的 WinUI 控件或鸿蒙缩略图、波形与内容准备。The host binds the selected resource. Media services remain tied to the captured activation. |
| 托管文档 · Managed documents | [ArcaneDocumentCodec.h](../include/ArcaneDocumentCodec.h) 提供模型、纯文本、编辑回写、读取和脚本对象。The host retains file versions and commits writes. The plugin owns its document format. |
| 编辑器 · Editors | [ArcaneEditor.h](../include/ArcaneEditor.h)、[编辑器工具](../include/ArcaneEditorTools.h) 和[鸿蒙语言进程](../include/ArcaneEditorProcess.h) 分开描述文件页、项目工具和受控服务进程。Stop accepting work before closing the language client. Close it off the UI thread. |
| 操作和生命周期 · Page control | [ArcanePageControl.h](../include/ArcanePageControl.h) 绑定挂载、授权及异步回执。Opt in alongside native pages. |
| 图形 · Graphics | [ArcaneGraphics.h](../include/ArcaneGraphics.h) 与[图形工具](../include/ArcaneGraphicsTools.h) 分开传递绘制请求、作用域内工具及脚本对象。Only the plugin owns its renderer, devices and scene data. |
| 浏览器 · Browser | [ArcaneBrowserProvider.h](../include/ArcaneBrowserProvider.h) 提供自动化行为与工具说明，[ArcaneBrowserPage.h](../include/ArcaneBrowserPage.h) 提供平台脚本。The host binds the approved tab, frame and document. |
| 浏览器脚本 · Browser scripts | [ArcaneBrowserTabs.h](../include/ArcaneBrowserTabs.h) 规定已获准调用中的读取、截图、操作和选区检查。The adapter has no global tab access. A tab ID does not authorize a command. |

例如，一个已注册的原生页面类型 `example.viewer.preview` 可在 `arcane.page.presets/1` 中为“原图”和“对照”提供两个入口。工作台只把对应的初始数据交给实际工厂。下例不会创建任何额外进程或新页面类型。

For an existing native page type, return two presets from the same factory. The plugin receives the selected payload when the tab opens.

```json
[
  {"id":"original","type":"example.viewer.preview","label":"Original","payload":{"compare":false}},
  {"id":"compare","type":"example.viewer.preview","label":"Compare","payload":{"compare":true}}
]
```

配置文件入口时，`page` 必须与本插件登记的页面类型一致。普通原生文件页只填下列公共字段。宿主在打开前核对文件来源、可用工厂和版本。查询后缀时不要解码文件。

For an ordinary native file page, the full type must match the plugin's registered file factory. Listing associations does not open a file or grant access.

```json
[{"id":"preview","name":"Preview","page":"example.viewer.preview","extensions":[".sample"],"project":true,"attachment":true}]
```

## 从创建到回跳 · From creation to reveal

1. `ArcanePluginEntry` 沿用基础 ABI 1。`query` 对 `ARCANE_PLUGIN_NATIVE_PAGES_V1` 返回只读 `ArcaneNativePages`，未知查询返回空。宿主在准备阶段检查大小、版本、平台和回调。只使用进程内 `native`。The provider keeps the table alive through teardown.
2. 阅读[共用色板](../examples/HelloArcaneNexus/Cpp/Palette.h)。`declarations_json` 是数组，每项包含局部 `id` 和 `label`，可附 `projectOnly`、`launch`、`menus`。宿主拼接 `插件 ID.局部 ID`。清单 `fileHandlers[].page` 引用完整 ID，文件页由打开方式选中。The host owns routing, the project, the current draft and the page instance.
3. 每次打开调用一次 `open`，按 `payload_version` 校验 `payload_json`。`input` 只在调用期间有效。Windows 返回由插件保活的 `IInspectable*`，鸿蒙返回 `ArkUI_NodeHandle`。两者都须尚未挂入其他父节点。Create and release each root on its UI thread. The host detaches the root before calling `destroy`. Revoke callbacks there and keep `idle` false until all deferred work drains.
4. 收到首次 `state` 后，使用当前实例的 `host.post` 发送 JSON。返回成功表示请求已受理。`selection` 和 `file.document` 可指定字符串 `id`，检查同 ID 的 `reply.result` 或 `reply.error`。`metadata` 发布临时元状态，`restore` 保存下次打开所需的版本和数据。`references` 更新标签引用描述。The host sends `invoke` for a tab menu command and `locate` for a saved selection. Do not block the UI or let exceptions cross the C boundary.

```json
{"op":"selection","id":"color","args":{"anchor":"RGB","excerpt":"#FF8844","payload":{"version":1,"hex":"#FF8844"}}}
```

在已保存的项目会话中从「＋」打开色板。用按钮或标签右键菜单批注当前颜色，切换颜色后在会话中选择原批注。鸿蒙点「查看原处」。`locate` 的 `selection` 包含原锚点、摘要和业务载荷。插件验证版本与颜色，再重绘原标签，失效时返回失败。不要查找同名标签代替原实例。

In a saved project conversation, open the palette from **+**, annotate a color, change it, then follow the annotation back. On HarmonyOS choose **查看原处**. Validate the anchor, version and color before redrawing the original tab. Reject a stale selection.

## 页面授权与回执 · Page grants and replies

在基础页面之外，可为 `ARCANE_PLUGIN_PAGE_CONTROL_V1` 返回只读的 `ArcanePageControl`。只需要状态通知时可省略 `invoke`。两端的[色板](../examples/HelloArcaneNexus/Cpp/Palette.h)共用一份实现。旧宿主继续向 `event` 发送原来的 `agent` 消息。新宿主选择 `invoke` 后，每个请求只投递一次。

1. 每次挂载都获得新的 `mount`。UI 线程提供 `plugin_id`、启用代次、项目、所属会话、页面类型与实例。状态通知涵盖首次挂载、激活、固定、用户接管、卸载控件、关闭标签和撤权。切换窗口可以只卸载控件，保留逻辑实例。不要把标题或标签位置当作身份。
2. 页面仍须通过 `page.agent` 自愿开启操作。同步处理可直接使用借来的表。异步处理须在 `invoke` 返回前调用 `retain(context)`，成功后复制该授权表和需要的参数。不要在后台保存页面指针、输入字符串或 UI 回调。返回 `ARCANE_PLUGIN_OK` 表示已受理。
3. `valid` 仅用来尽早停止工作。写入前检查 `writes`，紧靠首次副作用调用一次 `dispatch`，拒绝时立即停止。用 `complete` 交付包含布尔 `ok` 的 JSON 对象。保留的授权在最后一次调用后必须 `release`，插件的 `idle` 仍需等待后台代码和委托全部结束。
4. 同一请求只接收一次终态。接管、关闭或停用后不得向新挂载改投。已派发的写入若没有回执，`action_applied` 为 `null` 且 `retry_action` 为 `false`。重新读取实际状态后再由用户或 Agent 决定下一步。
5. 图形等工作线程通过借用的 `ArcanePageAccess` 访问自身页面。宿主确定项目、会话、插件、启用代次。可按声明的入口创建标签，失败清理只能关闭本次新建的实例。对指定页面的 `begin` 成功后必须配对 `end`。中断回调只发送停止信号。工作线程返回前解除监听。

Return the optional control table beside the native page table. Select the current grant by the exact mount and request. For asynchronous work, retain the grant during `invoke` and copy its table and arguments. The page pointer stays on the UI thread. A successful return acknowledges admission. For a write, check `writes` and call `dispatch` once immediately before the first effect. Send one JSON object with a boolean `ok` via `complete`, then release the retained grant. Takeover, close and withdrawal interrupt the operation. Never replay a dispatched write when the result is unknown. Use `begin` and `end` in pairs on a borrowed worker channel and detach the stop listener before returning.

从含 `arcanenexusdev.py` 和 `Native/` 的配套 SDK 根目录运行以下命令。可先在源码仓库运行 `new`，再将 `$native` 指向带有本接口的目标平台 SDK 目录。Run these commands from a matching development SDK. Check for `include/ArcaneNativePages.h` and `include/ArcanePageControl.h` before building.

## HarmonyOS · ArkUI

在 Windows 开发机上将 `DEVECO_HOME` 指向 DevEco Studio 正式版安装目录。该版使用 Native SDK `26.0.1.130`、API 22 兼容目标和 `c++_shared`。CMake 和 Ninja 随开发套件提供。示例默认构建 ARM64，若目标为 x86_64 模拟器，改 `$abi` 后复用同一工程。

On Windows, set `DEVECO_HOME` to your stable DevEco Studio installation. This release uses Native SDK `26.0.1.130`, compatibility level 22 and `c++_shared`. Use the bundled CMake and Ninja. For an x86_64 emulator, change `$abi` to `'x86_64'` and reuse the same project.

**首次创建 · Create once**

```powershell
python -I -B arcanenexusdev.py new ../MyArkPalette --name "Hello ArcaneNexus" --language cpp --platform harmonyos --template arkui
if ($LASTEXITCODE) { throw 'Project creation failed' }
```

**编译 · Build**

```powershell
$native = Join-Path $PWD 'Native/HarmonyOS'
$info = Get-Content -Raw -Encoding utf8 "$native/SDKInfo.json" | ConvertFrom-Json
if ($info.distribution -ne 'harmony-native' -or $info.configuration -ne 'Release') { throw 'Check Native/HarmonyOS in the unified SDK' }
$abi = 'arm64-v8a'
$oh = "$env:DEVECO_HOME/sdk/default/openharmony/native"
$hm = "$env:DEVECO_HOME/sdk/default/hms/native"
$tools = "$oh/build-tools/cmake/bin"
$installed = Get-Content -Raw -Encoding utf8 "$oh/oh-uni-package.json" | ConvertFrom-Json
if ($installed.version -ne $info.nativeSdk) { throw "Expected Native SDK $($info.nativeSdk), found $($installed.version)" }
$out = "../MyArkPalette/build/$abi"
& "$tools/cmake.exe" -S ../MyArkPalette -B $out -G Ninja `
    "-DCMAKE_MAKE_PROGRAM=$tools/ninja.exe" `
    "-DCMAKE_TOOLCHAIN_FILE=$hm/build/cmake/hmos.toolchain.cmake" `
    "-DOHOS_SDK_NATIVE=$oh" "-DHMOS_SDK_NATIVE=$hm" `
    "-DArcaneNexusHarmonySDK_DIR=$native" "-DOHOS_ARCH=$abi" `
    "-DOHOS_COMPATIBLE_SDK_VERSION=$($info.compatibleSdkVersion)" `
    "-DOHOS_STL=$($info.runtime)" "-DCMAKE_BUILD_TYPE=$($info.configuration)"
if ($LASTEXITCODE) { throw 'CMake configuration failed' }
& "$tools/cmake.exe" --build $out --parallel 4
if ($LASTEXITCODE) { throw 'HelloArkUI build failed' }
```

**打包 · Package**

在同一终端继续。要在设备加载时，先按设备要求签名 `$out/package/HelloArkUI/libHelloArkUI.so`。只验证编译和打包时可以跳过签名。V1 色板直接使用 ArkUI 系统库，无需链接 `libarcaneworkbench.so`。打包目录只需插件清单和自身的 SO。

Continue in the same shell. For device use, sign the built `libHelloArkUI.so` as required by your target before packing. You can verify the build and archive without signing. The V1 sample uses the system ArkUI library. Leave the SDK link stub and shared C++ runtime out of the package.

```powershell
python -I -B arcanenexusdev.py pack "$out/package/HelloArkUI" "$out/MyArkPalette-$abi.arcplugin"
if ($LASTEXITCODE) { throw 'HelloArkUI packaging failed' }
```

`Card.cpp` 的 `Query` 返回页面表。`ColorPage::Draw` 更新节点，`Event` 处理状态、标签菜单与定位。文件页只通过 `file.document` 读取 UTF-8 文本。

In `Card.cpp`, `Query` publishes the page table. `ColorPage::Draw` updates the ArkUI node. `Event` handles state, menu commands and reveal. The read-only file page uses the host's `file.document` byte channel.

**鸿蒙客户端尚未公开。** 运行页面需要匹配的客户端和设备授权。**The HarmonyOS client is not publicly available.** Running a page requires a matching host and device permissions.

## Windows x64 · WinUI

使用 Visual Studio 开发者 PowerShell。下列命令使用 SDK 验证过的工具链。V1 色板依赖系统 WinUI 和 C++/WinRT，设置 `ArcaneStablePage=true` 后无需链接工作台导入库。

Run these commands in a Visual Studio Developer PowerShell. The sample uses the tested toolchain and WinUI packages. `ArcaneStablePage=true` skips the C++ host import library.

**首次创建 · Create once**

```powershell
python -I -B arcanenexusdev.py new ../MyPalette --name "Hello ArcaneNexus" --language cpp --platform windows --template winui
if ($LASTEXITCODE) { throw 'Project creation failed' }
```

**编译与打包 · Build and package**

```powershell
$native = Join-Path $PWD 'Native/Windows'
$info = Get-Content -Raw -Encoding utf8 "$native/SDKInfo.json" | ConvertFrom-Json
if ($info.distribution -ne 'windows-native' -or $info.configuration -ne 'Release') { throw 'Check Native/Windows in the unified SDK' }
MSBuild.exe ../MyPalette/HelloWinUI.vcxproj /restore /p:Platform=x64 /p:Configuration=Release `
    "/p:VCToolsVersion=$($info.vcToolsVersion)" "/p:ArcaneSdkDir=$native/"
if ($LASTEXITCODE) { throw 'HelloWinUI build failed' }
python -I -B arcanenexusdev.py pack ../MyPalette/x64/Release/package ../MyPalette/MyPalette-x64.arcplugin
if ($LASTEXITCODE) { throw 'HelloWinUI packaging failed' }
```

`HelloWinUI.cpp` 的 `ColorPage` 为每个标签创建独立的 Grid 和按钮。`ElementCompositionPreview` 把系统合成的色块挂到 XAML 中。点击按钮更换颜色或提交批注。包中保留清单、`HelloWinUI.dll` 和 `Locales/`。

`HelloWinUI.cpp` registers a view and creates a new XAML tree per tab. `ElementCompositionPreview` attaches a Composition visual. Click the button to switch colors and publish metadata for that tab. The package includes the manifest, `HelloWinUI.dll` and `Locales/`.

## 更新与交付 · Updating a plugin

`new` 为新工程生成唯一 ID。更新或换架构时，只重复构建和打包，保留 `plugin.arcanenexus` 中的 `id`。`pack` 会拒绝覆盖文件，下一次请选择新的输出文件名。向 Agent 交代目标平台、功能和输出位置，并让它先读 [Skill](../skills/arcane-plugin-development/SKILL.md)。

Keep the `id` created by `new` when updating or changing architecture. Repeat only the build and package steps. Choose a fresh filename each time because `pack` refuses to overwrite a file. Give your agent the SDK directory, target, task and output location and point it to the [interface reference](../skills/arcane-plugin-development/references/interfaces.md).
