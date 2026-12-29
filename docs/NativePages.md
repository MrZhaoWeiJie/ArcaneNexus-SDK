# 原生插件快速开始 · Native plugin quickstart

**1.0.0-alpha.2 · Release**　选择目标平台，解压下面的一个开发包。包里有工程模板、头文件、链接库、打包工具和开发 Skill。准备 Python 3.10+ 和目标工具链即可编译，无需安装客户端或拉取应用源码。

Choose one archive for your target. Each includes the templates, headers, link libraries, packer and agent skill. Building requires Python 3.10+ and the target toolchain. You can build and package before installing ArcaneNexus.

| 目标 · Target | 独立开发包 · Standalone SDK | 示例 · Example |
| --- | --- | --- |
| HarmonyOS PC / tablet | [ArkUI Release ZIP](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.2/ArcaneNexus-HarmonyNativeSDK-1.0.0-alpha.2-Release.zip) · [SHA-256](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.2/ArcaneNexus-HarmonyNativeSDK-1.0.0-alpha.2-Release.zip.sha256) | [NativeCard](../examples/NativeCard/Card.cpp) · 工作标签和只读文件页 · Workspace tab and file viewer |
| Windows x64 | [WinUI Release ZIP](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.2/ArcaneNexus-WindowsNativeSDK-1.0.0-alpha.2-x64.zip) | [ShotCards](../examples/ShotCards/ShotCards.cpp) · 帧数工具、菜单和附件图标 · Frame count tool, menu and attachment icon |

以下命令从**目标原生 SDK 的根目录**运行。仓库 main 分支也能创建工程，链接时仍要用目标开发包。先看 [SDKInfo.json](../SDKInfo.json) 的 `distribution` 和 `configuration`。两个平台的页面 ABI 都是 6，链接库和工具链各自独立。普通 C 接口仍为 ABI 1。

Run the commands below from the **extracted native SDK root** in PowerShell. The main branch can also scaffold projects. Use the target SDK for linking. Check `distribution` and `configuration` in that archive's `SDKInfo.json`. Both page interfaces use ABI 6 with their own libraries and toolchains. The C plugin ABI remains at 1.

## HarmonyOS · ArkUI

在 Windows 开发机上将 `DEVECO_HOME` 指向 DevEco Studio 正式版安装目录。该版使用 Native SDK `26.0.1.130`、API 22 兼容目标和 `c++_shared`。CMake 和 Ninja 随开发套件提供。示例默认构建 ARM64，若目标为 x86_64 模拟器，改 `$abi` 后复用同一工程。

On Windows, set `DEVECO_HOME` to your stable DevEco Studio installation. This release uses Native SDK `26.0.1.130`, compatibility level 22 and `c++_shared`. Use the bundled CMake and Ninja. For an x86_64 emulator, change `$abi` to `'x86_64'` and reuse the same project.

**首次创建 · Create once**

```powershell
python -I -B arcanenexusdev.py new ../MyCard --name "Workspace Card" --language cpp --platform harmonyos --template arkui
if ($LASTEXITCODE) { throw 'Project creation failed' }
```

**编译 · Build**

```powershell
$info = Get-Content -Raw -Encoding utf8 SDKInfo.json | ConvertFrom-Json
if ($info.distribution -ne 'harmony-native' -or $info.configuration -ne 'Release') { throw 'Use the ArkUI Release SDK root' }
$abi = 'arm64-v8a'
$oh = "$env:DEVECO_HOME/sdk/default/openharmony/native"
$hm = "$env:DEVECO_HOME/sdk/default/hms/native"
$tools = "$oh/build-tools/cmake/bin"
$installed = Get-Content -Raw -Encoding utf8 "$oh/oh-uni-package.json" | ConvertFrom-Json
if ($installed.version -ne $info.nativeSdk) { throw "Expected Native SDK $($info.nativeSdk), found $($installed.version)" }
$out = "../MyCard/build/$abi"
& "$tools/cmake.exe" -S ../MyCard -B $out -G Ninja `
    "-DCMAKE_MAKE_PROGRAM=$tools/ninja.exe" `
    "-DCMAKE_TOOLCHAIN_FILE=$hm/build/cmake/hmos.toolchain.cmake" `
    "-DOHOS_SDK_NATIVE=$oh" "-DHMOS_SDK_NATIVE=$hm" `
    "-DArcaneNexusHarmonySDK_DIR=$PWD" "-DOHOS_ARCH=$abi" `
    "-DOHOS_COMPATIBLE_SDK_VERSION=$($info.compatibleSdkVersion)" `
    "-DOHOS_STL=$($info.runtime)" "-DCMAKE_BUILD_TYPE=$($info.configuration)"
if ($LASTEXITCODE) { throw 'CMake configuration failed' }
& "$tools/cmake.exe" --build $out --parallel 4
if ($LASTEXITCODE) { throw 'NativeCard build failed' }
```

**打包 · Package**

在同一终端继续。要在设备加载时，先按设备要求签名 `$out/package/NativeCard/libNativeCard.so`。只验证编译和打包时可以跳过签名。SDK 内的 `libarcaneworkbench.so` 仅供链接，宿主提供共享运行库。打包目录只需插件清单和自身的 SO。

Continue in the same shell. For device use, sign the built `libNativeCard.so` as required by your target before packing. You can verify the build and archive without signing. Keep the SDK link stub and shared C++ runtime out of the package.

```powershell
python -I -B arcanenexusdev.py pack "$out/package/NativeCard" "$out/MyCard-$abi.arcplugin"
if ($LASTEXITCODE) { throw 'NativeCard packaging failed' }
```

在 `MyCard/Card.cpp` 中，`CardModule` 注册工作标签与 `.anxcard` 只读入口，`OpenCard` 为每个实例创建节点。试着修改 `Card::Refresh` 的文字后重新编译。文件页通过 `file.document` 读取 UTF-8 文本。工作标签通过 `selection` 发送带定位信息的批注。

In `MyCard/Card.cpp`, `CardModule` registers a tab and a read-only `.anxcard` handler. `OpenCard` creates one node per instance. Try changing the text in `Card::Refresh`. The viewer reads UTF-8 through `file.document`. The tab sends a locatable annotation through `selection`.

**鸿蒙客户端尚未公开。** 运行页面需要匹配的客户端和设备授权。**The HarmonyOS client is not publicly available.** Running a page requires a matching host and device permissions.

## Windows x64 · WinUI

使用 Visual Studio 开发者 PowerShell。按 Windows SDK 包内的 `SDKInfo.json` 匹配 MSVC、Windows SDK、`/MD` 和迭代器设置。首次还原需要可用的 NuGet 源或已缓存的依赖。

Use a Visual Studio Developer PowerShell with the MSVC toolset, Windows SDK, `/MD` runtime and iterator settings in the Windows archive's `SDKInfo.json`. The first restore needs a NuGet source or cached dependencies.

**首次创建 · Create once**

```powershell
python -I -B arcanenexusdev.py new ../MyShots --name "Shot Counter" --language cpp --platform windows --template winui
if ($LASTEXITCODE) { throw 'Project creation failed' }
```

**编译与打包 · Build and package**

```powershell
$info = Get-Content -Raw -Encoding utf8 SDKInfo.json | ConvertFrom-Json
if ($info.distribution -ne 'windows-native' -or $info.configuration -ne 'Release') { throw 'Use the WinUI Release SDK root' }
MSBuild.exe ../MyShots/ShotCards.vcxproj /restore /p:Platform=x64 /p:Configuration=Release `
    "/p:VCToolsVersion=$($info.vcToolsVersion)" "/p:ArcaneSdkDir=$PWD/"
if ($LASTEXITCODE) { throw 'ShotCards build failed' }
python -I -B arcanenexusdev.py pack ../MyShots/x64/Release/package ../MyShots/MyShots-x64.arcplugin
if ($LASTEXITCODE) { throw 'ShotCards packaging failed' }
```

在 `MyShots/ShotCards.cpp` 里改 `CountFrames` 可调整帧数计算。默认包含首尾帧，1001 到 1024 共 24 帧。`Bind` 登记附件图标。包中保留清单、`ShotCards.dll` 和 `Locales/`。

Edit `CountFrames` in `MyShots/ShotCards.cpp` to change the counting rule. The default includes both endpoints, so 1001 through 1024 gives 24 frames. `Bind` registers the attachment icon. The archive contains the manifest, `ShotCards.dll` and `Locales/`.

## 更新与交付 · Updating a plugin

`new` 为新工程生成唯一 ID。更新或换架构时，只重复构建和打包，保留 `plugin.arcanenexus` 中的 `id`。`pack` 会拒绝覆盖文件，下一次请选择新的输出文件名。向 Agent 交代目标平台、功能和输出位置，并让它先读 [Skill](../skills/arcane-plugin-development/SKILL.md)。

Keep the `id` created by `new` when updating or changing architecture. Repeat only the build and package steps. Choose a fresh filename each time because `pack` refuses to overwrite a file. Give your agent the SDK directory, target, task and output location and point it to the [interface reference](../skills/arcane-plugin-development/references/interfaces.md).
