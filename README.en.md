# ArcaneNexus · Desktop AI workbench and plugin SDKs for Windows and HarmonyOS

[简体中文](README.md) · **English**

**[Get it free from Microsoft Store](https://apps.microsoft.com/detail/9N6RLVV6TJZV?hl=en-US) · [Release notes and compatibility](CHANGELOG.md) · [Windows prerelease and SDKs](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases) · [Native quickstart](docs/NativePages.md) · [Website](https://arcanenexus.cn/en/) · [Examples](examples/README.md) · [Developer guide](docs/StableAPI.md) · [MITNC-1.0](LICENSE)**

**ArcaneNexus is a free desktop AI workbench.** Register a single function as an agent tool, or bring in an interactive view where people can inspect the result, ask for changes and take control.

**[▶ Watch the alpha.3 demo on YouTube · 1:12](https://youtu.be/cbbq_vX2z9k)** · Mandarin with English captions. GPT finds an aurora shader, turns the aurora ice blue and triples its speed in the 2D canvas. The new workbench also loads the original alpha.2 Graphics Studio and Browser plugins without a rebuild.

[![ArcaneNexus is free on the Microsoft Store. Watch the alpha.3 demo on YouTube.](docs/screenshots/tour-en.jpg)](https://youtu.be/cbbq_vX2z9k)

**1.0.0-alpha.3** · Download the Windows x64 client or build and package plugins independently for Windows WinUI and HarmonyOS ArkUI. The HarmonyOS client is in private testing.

**Start with a sample** · [Hello ArcaneNexus](examples/README.md) demonstrates native views, a web canvas and annotation reveal. Its [native page C interface V1](docs/NativePages.md) requires the alpha.3 host and SDK or later. For the original alpha.2 client, build against its original SDK.

## Same file, two tabs. Which one should the agent change?

The user asks, “Keep the first view as it is. Change the lighting in the second.” Both views point to the same file, and the user might switch tabs while the agent works.

ArcaneNexus assigns each tab a unique `page_instance_id`. Use it to target a view and publish its relevant state to the conversation. When someone adds an annotation, the workbench records the source tab, selection and revision. Use your own JSON structure in the annotation's `payload` to describe the object. Your plugin defines how to locate, read or edit it. Switching tabs leaves the original target intact.

| What you want to build | Where to start |
| --- | --- |
| An agent tool backed by an existing function | Compare [the same lookup in Python, TypeScript and C++](examples/README.md) |
| A page where users can select something and ask the agent to act | See [ProjectPulse](examples/ProjectPulse/Web/main.js) for page state and [FileNotes](examples/FileNotes/page.html) for selections, navigation and agent actions |
| A native C++ interface | Build a [WinUI visual](examples/HelloArcaneNexus/Windows/HelloWinUI.cpp) or an [ArkUI tab](examples/HelloArcaneNexus/HarmonyOS/Card.cpp) with the [native guide](docs/NativePages.md) |

In-process C++ plugins can call host functions directly. Worker plugins and web pages use communication channels provided by the SDK. You can connect a tool without starting a local server, and keep any protocols your external software already uses.

**Build and package a plugin with the standalone SDK and your target toolchain.** Run `python arcanenexusdev.py help new` to see the available languages, platforms and templates, or give a coding agent the SDK folder and the [plugin development skill](skills/arcane-plugin-development/SKILL.md). Install and try your plugin in the matching client.

When upgrading from alpha.1, rebuild WinUI page plugins that use ABI 3. The base C ABI remains at 1.

**New here?** Describe a tool with `/createplugin`. Below you’ll find a request you can copy, installation steps, seven bundled plugins and 16 ways to extend the workbench. For a visual tour, see **Features** and **Developers** on the [website](https://arcanenexus.cn/en/). The website is available in English and Chinese. Some linked SDK guides are in Chinese.

## Platforms and downloads

**Install ArcaneNexus free from Microsoft Store on Windows.** Look for the publisher MrZhaoWeiJie. Microsoft signs the Store edition and delivers updates. GitHub prereleases follow a separate schedule, so versions can differ.

| Download | Use it for |
| --- | --- |
| [Microsoft Store](https://apps.microsoft.com/detail/9N6RLVV6TJZV?hl=en-US) | Install and update through the Store for everyday use |
| [Windows x64 installer](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.3/ArcaneNexus-1.0.0-alpha.3-Windows-x64-Setup.exe) | Standard installation, shortcuts and in-place upgrades |
| [Windows x64 portable ZIP](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.3/ArcaneNexus-1.0.0-alpha.3-Windows-x64-Portable.zip) | Extract to a new writable folder and run `ArcaneNexus.exe` |
| [Cross-platform plugin SDK](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/releases/download/v1.0.0-alpha.3/ArcaneNexus-1.0.0-alpha.3-SDK.zip) | One package for Windows and HarmonyOS with Release libraries, examples, an agent skill and the packer |

**Running ArcaneNexus?** Choose the Store edition, GitHub installer or portable ZIP. To test the new alpha.3 interfaces, check your host version or use the GitHub prerelease above. To update the portable edition, exit the app and extract the new ZIP to a fresh folder. Settings, credentials and conversation history stay in user and project locations when you move the program folder. The HarmonyOS client remains in private testing.

**Writing a plugin?** Extract the unified SDK to `SDK/` and run `python arcanenexusdev.py help new` at its root. Use the WinUI build files in `Native/Windows/` or the ArkUI build files in `Native/HarmonyOS/`. Scripts, web views and C plugins use the root SDK. Running native pages requires a matching client and device permissions.

Compare `Get-FileHash -Algorithm SHA256 -LiteralPath .\filename` with the digest beside that file on GitHub. The SDK includes a per-file `MANIFEST.sha256`.

The Windows installer on GitHub is unsigned. Windows may warn about the publisher or block it. GitHub’s automatic Source code archives contain the tagged repository. Download the full SDK above to build native plugins.

**Updating the workbench**　Starting with `1.0.0-alpha.1`, standalone installations check daily. Choose **Help → Check for updates** to check manually or turn off automatic checks. Download the indicated GitHub release, save your work, quit ArcaneNexus and disconnect the browser extension. Run the new installer without uninstalling first. If you have `1.0.0-alpha`, download the first update manually. Microsoft Store installations update through the Store.

**Upgrades** · New native pages use `arcane.page.native/1`, a C function table with platform UI handles and JSON messages. Routine updates preserve that contract. Existing alpha.2 C++ pages still require ABI 6 and their platform fingerprint. Major API changes, dependencies, architecture or OS signing policy can require a plugin update.

## Connect a model

- **ChatGPT subscription** — Go to **Settings → Subscription access → ChatGPT**. Follow the prompts in your system browser to sign in and authorize Codex. Available models and usage limits depend on your account.
- **Custom API** — Go to **Settings → API connections → + Add connection** and choose **Custom connection**. Enter the endpoint, protocol and model your provider specifies, add an API key if required and save the connection.

You can use the local workspace offline. The workbench does not include a model account or usage credits. Your chosen provider handles API charges separately.

## Build a plugin with an agent

These steps use the SDK in this checkout. Check `hostVersion` in [SDKInfo.json](SDKInfo.json) before installing your plugin.

Give an external coding agent the SDK root and ask it to read the [plugin development skill](skills/arcane-plugin-development/SKILL.md) and its [API examples](skills/arcane-plugin-development/references/interfaces.md). The same skill covers both platforms. Pick the target independently of the development computer. Writing and packaging a plugin requires the matching toolchain and SDK. The client is only needed for installation and runtime checks.

> Read `skills/arcane-plugin-development/SKILL.md`. Use Hello ArcaneNexus as a starting point for a Python color converter on Windows and HarmonyOS. Check that RGB 255 produces `#0000FF`. Deliver the source and `.arcplugin` without installing it.

With the unified SDK, try this HarmonyOS request.

> Use Hello ArcaneNexus as a starting point. Create an ArkUI tab that displays a color and lets me annotate it. Deliver the project and an ARM64 plugin without installing it.

In a main project conversation on Windows or HarmonyOS, type **`/createplugin`**, a space and your request. You can also type `/` and select **Build and install or update a plugin**. Selecting the command fills in a draft. Work starts when you send it.

**Before you start**, extract the unified SDK into `SDK/` in a trusted project. Check that you can open [ProjectPulse](examples/ProjectPulse/). Have Python 3.10 or later available, connect a model and enable built-in tools. The command requires **Full access** to tools. Your approval settings still apply.

By default, the agent requests installation or an update after testing. Check the source and permissions before approving. New plugins are enabled automatically. The example below pauses for a code review. Omit the last sentence to continue directly to the installation request.

**1. Build and test**

```text
/createplugin Use SDK/examples/ProjectPulse to build a Python and web plugin called FileStats. Add a navigation entry, count project files by extension and refresh on F8. Support English and Chinese. Keep project files read-only. Test and package it as build/FileStats.arcplugin. Do not install it yet.
```

The workbench directs the agent to the built-in `arcane-plugin-development` guide. The agent uses the SDK and local tools to write, build and test the plugin in your project. Review the source, tool results and output files. Resolve any missing dependencies before continuing. The desktop installer alone does not include the full set of development examples.

**2. Install the package once you’ve checked it**

```text
/installplugin build/FileStats.arcplugin
```

Use a project-relative path. Starting with `1.0.0-alpha.1`, new plugins are enabled automatically when you approve installation. On `1.0.0-alpha`, enable the plugin under **Settings → Plugins**. Open the statistics tab, add a test file and press F8. Check the count and both languages. Disable the plugin and verify that its navigation entry and shortcut disappear.

**Updating the same plugin** — Ask the agent to keep the manifest `id` unchanged and request an update after rebuilding. To update manually, under **Settings → Plugins**, find the installed plugin and choose **⋯ → Update from file**. Select the new package. Its version and filename can change. You can update without uninstalling, and the plugin keeps its enabled or disabled state. **Reload** reads the installed copy.

If you only need an agent to call a script, start with [HelloArcaneNexus](examples/HelloArcaneNexus/main.py). For a standalone service, see [MCP integration](docs/AgentTools.md) and `/createmcp`. These slash commands belong to ArcaneNexus. In another coding assistant, provide the SDK directory, an example and your request in plain language.

## What you can do in the workbench

Expand each group for features and requirements in Windows x64 Alpha 1.0. Model features and charges depend on the provider you choose.

<details>
<summary><strong>Projects, files and conversations</strong></summary>

| Feature | How to use it |
| --- | --- |
| Projects and files | Start a project from a local folder. Browse project files and shared assets. Right-click to choose how to open a file, set a default or attach it to a conversation. |
| Tabs and windows | Keep conversations and files side by side. Detach tabs and dock panels. Adjust the page interface and zoom its content separately. |
| Conversations | Search, pin, group, archive and restore global or project conversations. Branch from a completed turn to try another approach while keeping the original. Edit and resend a message or share text through Windows. |
| Context and annotations | Use attachments, @ references and annotations to identify the material. Check the selection, source and revision in the destination draft. Compatible plugins can take you back to the source. |
| Dictation and references | Dictate a draft or type @ to reference a file, folder, asset, conversation or connected tab. Speech recognition depends on your language and system configuration. |

</details>

<details>
<summary><strong>Models, agents and automation</strong></summary>

| Feature | How to use it |
| --- | --- |
| Model connections | Authorize Codex with your ChatGPT subscription or enter a custom API endpoint, protocol and model. Available models, usage details, reasoning effort and support for fast or persistent mode depend on the model and provider. |
| Agent templates and instructions | Save role instructions, working practices, tool choices and permission limits in Settings. Use `/createagent` to create a template or `/createworkspec` to save reusable instructions. |
| Delegation and progress | Delegate tasks in parallel from a main conversation. Choose each worker’s template, model and readable files. Check progress, collect results or request a stop. Project settings control requests between conversations. |
| Tool history and file changes | Inspect the conversation timeline, model requests, tool results and context usage. Review file changes for a turn and undo them when recovery data is complete and there are no conflicts. |
| Permissions and execution | Choose an access level in the composer. Agents can search, read or edit project files and run commands within that scope. Add guidance or interrupt work while it runs. |
| Scripts and terminals | Right-click a project Python script to run it with JSON input, inspect its output or stop it. Project conversations can use a permitted local shell and, with SSH configured, run non-interactive remote commands. |
| Image generation and editing | Configure a supported OpenAI image API in the project and enable it as a tool. An agent can generate an image or edit a PNG reference you have permission to use. This requires separate API access and credit. |
| Skills and MCP | Save procedures with `/createskill` or install an existing skill with `/installskill`. Build an MCP server with `/createmcp` or register one with `/installmcp`. Verify connections and inspect tools, resources and prompts in MCP settings. External services may require authorization. |

</details>

<details>
<summary><strong>Plugins, settings and privacy</strong></summary>

| Feature | How to use it |
| --- | --- |
| Plugin development | Send `/createplugin` with a brief in a main project conversation. The agent uses the matching SDK to develop and test the plugin and can request installation or an update. Use `/installplugin` for an existing package. |
| Plugins and Python | Install, enable, disable and uninstall plugins in **Settings → Plugins**. Use the bundled Python runtime or go to **Python environments** to create a virtual environment, install dependencies and assign it to a plugin. |
| Languages, appearance and shortcuts | Switch between English and Chinese, change the theme and adjust reading preferences. Rebind, clear or restore shortcuts for the workbench and plugins. |
| Privacy and feedback | Work on local projects offline. Usage sharing is off by default. Online requests go to the service you choose. Use **Help → Report AI-generated content** to review and send an email yourself. |

</details>

<details>
<summary><strong>Seven bundled plugins for Windows</strong></summary>

| Plugin | How to use it |
| --- | --- |
| Asset Preview | Zoom in on an image, select a region and add it to a discussion. Preview Markdown and HTML. Audio and video playback uses Media Engine. |
| Document Studio | Review and annotate DOCX, XLSX, PPTX, ODT, ODS, ODP and PDF files. Edit supported Office and ODF fields in **Content**. PDFs are read-only and support text and area selection without automatic OCR. |
| Code editor | Edit and save code with Monaco. Configure a supported local language server with `/installlsp` for completions, diagnostics, definitions and references. |
| Graphics Studio | Tune a shader in the 2D canvas, pause playback and choose **Save PNG** to export the rendered frame. Use Model Viewer to inspect GLB and static FBX models and adjust the camera and lighting without changing the source file. |
| Media Engine | Play audio and video in replies and asset tabs. Extract frames or audio clips, export PNGs or compress video to MP4. Format support depends on the system and installed codecs. |
| Browser | Choose **View → New web tab** and reference a connected tab with @. Within the access you grant, an agent can read, interact with or capture the page. External Chrome or Edge tabs require an extension. |
| Conversation Effects | Adjust streamed text animation and backgrounds in **Preferences → Appearance**. Disabling this plugin restores the native conversation view. |

</details>

**New in 1.0.0-alpha.3.** Tools and opted-in views can use the [resource service](docs/StableAPI.md) to search the current project and read versioned files. Web and native tabs can [expose their own actions](docs/AgentTools.md) to the agent on a specific live instance. Check for these capabilities at runtime when supporting older hosts.

## What can a plugin register?

Start with an operation that returns a result you can verify. Add a page, selections or services as needed. If you already have a renderer or computing library, you can start with a native example.

| Capability | Registration and calls | Example |
| --- | --- | --- |
| **Agent tools** · Expose an RGB conversion to your agent and reuse it in a web tab. | `@plugin.tool` · `ARCANE_PLUGIN_TOOLS_V1` | [Hello ArcaneNexus](examples/HelloArcaneNexus/main.py) |
| **Workbench commands** · Use a slot to place an action in Help, navigation, project actions or the message composer. Several entries can call one handler. | `@plugin.command` · `menu / navigation / project / composer` | [ProjectPulse](examples/ProjectPulse/) |
| **Web tabs** · Bundle HTML, CSS and JavaScript. Open a project panel on demand and call the plugin backend through the host. | `plugin.view_file` · `anx.OpenView` · `arcane.invoke` | [ProjectPulse](examples/ProjectPulse/) |
| **File handlers** · Map extensions and entry IDs to registered pages in the manifest. One Markdown file can open in a reader or an editor. | `fileHandlers` · `arcane.file.read` · `submitDraft` · `onCommit` | [FileNotes](examples/FileNotes/) |
| **Selections, annotations and navigation** · Send a versioned selection to a conversation. Define the JSON payload and check the source revision before navigating back. | `arcane.view.submitSelection` · `onReveal` · `read_annotation` | [FileNotes](examples/FileNotes/) |
| **Page shortcuts** · Scope commands to a page or editing mode. Let F8 perform different actions on different pages and allow users to rebind it. | `plugin.shortcut` · `arcane.view.setMode` · `onShortcut` | [ProjectPulse](examples/ProjectPulse/) |
| **App and project settings** · Share the default tab across projects and save file path display options separately for each project. | `plugin.settings` · `settings` | [ProjectPulse](examples/ProjectPulse/) |
| **Language resources** · Bundle translations and declare the default and supported locales. The host notifies active plugins of language changes and withdraws registrations on disable. | `textKey` · `localization.default` · `localization.resources` | [ProjectPulse](examples/ProjectPulse/) · [HelloArcaneNexus/TypeScript](examples/HelloArcaneNexus/TypeScript/) |
| **Background tasks and page events** · Report progress to the calling page, handle cancellation and subscribe to declared workspace changes. | `@plugin.method` · `@plugin.task` · `arcane.startTask` · `arcane.on` | [ProjectPulse](examples/ProjectPulse/) |
| **Objects, properties and events** · Expose objects such as a color palette to scripts and tools. Sample pixels, adjust colors and notify listeners of changes. | `plugin.publish` · `Event.emit` | [StudioPalette](examples/StudioPalette/) |
| **Cross-plugin services** · Declare required and optional services. | `services.provides / requires / optional` | [Service contracts](docs/StableAPI.md) |
| **Language servers** · Associate file types with a local stdio language server. For C++, enable the code editor and install clangd. | `languageServers` | [ClangdLite](examples/ClangdLite/) |
| **Standalone MCP servers** · Share a script or team query with multiple clients. An agent can help build and configure the server. | `/createmcp` · `/installmcp` · `stdio` | [MCP integration](docs/AgentTools.md) |
| **Conversation slash commands** · A native plugin can register both an MCP server and a command. Once ShotQC is configured, selecting `/shotqc` drafts an inspection request. You review and send it. | `SessionCommandSystem::Register` · `McpSystem::Register` | Windows Native SDK · ShotQC |
| **Native pages and rendering** · Manage WinUI or ArkUI controls, a renderer and GPU resources in a hosted page. Controls and device pointers stay in their owning process. | `WorkbenchSystem::RegisterViews` · `WorkbenchExtensions::RegisterViews` | ArkUI · WinUI · GraphicsStudio |
| **Attachment icons and viewers** · Draw custom attachment icons or provide a native viewer. Register the icon and file-opening action separately. | `RegisterAttachmentPreviews` · `AddViewers` | Windows · ShotQC |

**Open a tab from navigation**

This Python snippet also needs `plugin.arcanenexus`, `Web/index.html` and a refresh handler. See the [ProjectPulse backend](examples/ProjectPulse/main.py) and [page script](examples/ProjectPulse/Web/main.js) for the full example.

```python
from pathlib import Path
import arcane as anx

plugin = anx.Plugin()
plugin.view_file("overview", "File stats",
    Path(__file__).parent / "Web" / "index.html",
    project_only=True, queries=["resource.files"])
plugin.shortcut("overview", "refresh", "Refresh",
    key="F8", category_label="File stats")

@plugin.command("open", "File stats",
                slot="navigation", project_only=True)
def show(context, args):
    return anx.OpenView("overview")
```

The registered page and the navigation command use the same page ID, `overview`. In the page script, bind F8 with `arcane.view.onShortcut("refresh", refreshFiles)`. Selecting the navigation entry opens the plugin’s page.

**Choose the right interface**

- Use Python or TypeScript for background tools, web panels and tasks. For a C or C++ library, see [Hello](examples/Hello/) and [HelloColor](examples/HelloArcaneNexus/Cpp/). The [examples directory](examples/README.md) compares three implementations of the same tool.
- A `composer` button, an agent tool and a command that fills a draft such as `/shotqc` are separate entry points. Custom slash commands cannot replace built-in commands, send messages automatically or grant extra permissions. Configure the inspection service before using ShotQC.
- The full SDK includes Hello ArcaneNexus, ShotQC and GraphicsStudio. The step-by-step example covers Web, WinUI and ArkUI. The prebuilt Web sample is in `examples/Packages/`.
- Users configure model connections in Settings. Connect other systems through tools, objects or MCP servers. The public SDK currently has no dedicated registration API for a new model protocol or messaging platform.

## Annotations that identify exactly what you mean

| 1. Select the glow | 2. Review the annotation in the conversation draft |
| --- | --- |
| ![A selection around the glow in an image](docs/screenshots/desktop-image-en.png) | ![The same selection in the message composer](docs/screenshots/desktop-note-en.png) |

> Keep the warm highlight and narrow the glow on the right.

When you add an annotation, the workbench records the source, selection, revision and destination draft. The plugin describes the selection in a JSON `payload` and knows how to locate it. An image plugin might use a rectangle. [FileNotes](examples/FileNotes/page.html) uses text offsets. Its `revision` comes from reading the file.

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

After you send the message, the agent can call `read_annotation` to inspect the selection. FileNotes handles navigation back to it with `onReveal`. If you are building a profiler, put the recording ID, revision and time range in the `payload`. Supply a tool to query function timings for that range. The raw samples can stay in your plugin.

## Native rendering with Graphics Studio

Graphics Studio is a bundled example of a native plugin. Its 2D canvas and Model Viewer share a plugin that manages its own renderer and GPU resources. Ask an agent to adjust shader parameters and capture the same instant before and after a change.

| Compare frames under the same conditions | Inspect a model in the project |
| --- | --- |
| ![A glowing ring on the Vulkan canvas](docs/screenshots/desktop-shader-en.png) | ![A GLB model in a project tab](docs/screenshots/desktop-model-en.png) |

**Build GraphicsStudio** from `examples/GraphicsStudio/` in the unified SDK. Follow its README to set up Windows rendering dependencies and run `Build.ps1`. For your own renderer, start with the [native templates](docs/NativePages.md).

## What’s in the SDK?

This repository includes plugin development tools, six public headers, the Hello ArcaneNexus tutorial and additional examples and one standalone MCP server. You can package plugins and run offline tests without the desktop app. For interactive use, install the workbench version listed under `hostVersion` in [SDKInfo.json](SDKInfo.json). The interface protocol is 1.0. Set `sdkVersion` to the integer `1` in the manifest.

## Run a first example

Start with the Web example. Run these commands at the SDK root with Python 3.10+.

```powershell
python -B arcanenexusdev.py pack examples/HelloArcaneNexus build/HelloArcaneNexus.arcplugin
python -B -m unittest discover -s Tests -p "PythonWorker.py" -k palette_tool -v
```

Install the plugin and open Hello ArcaneNexus from + in a project. Pick a swatch, annotate it, choose another, then follow the annotation back to the original color. The example registers a Web page, draws with Canvas 2D and exposes a color tool to the agent. See the [native guide](docs/NativePages.md) for WinUI Composition and ArkUI.

### Create a plugin project

Run `python arcanenexusdev.py help` for an overview. Use `python arcanenexusdev.py help new` or `python arcanenexusdev.py help pack` for options and examples. Each command also accepts `-h` and `--help`.

Open PowerShell at the SDK root and run `arcanenexusdev.py` with Python 3.10 or later. Choose a new directory. The display name defaults to the directory name. Set `--name` to override it.

```text
python arcanenexusdev.py new <new-directory> [--name <display-name>] --language python|ts|cpp --platform windows|harmonyos|both [--template winui|arkui]
```

`new` generates an ID once per project using `plugin.` followed by the 32 lowercase hex digits of a random UUID v4. It writes the ID to the manifest and any entry points that need it. Projects with identical names get separate IDs. Keep the generated files in version control and reuse them across updates, computers and target platforms. `pack` preserves the manifest ID. To publish a distinct plugin based on an example or a fork, create a fresh project with `new` and move the implementation into it.

Both `--language` and `--platform` are required. Choose one value for each. Values are case-insensitive. You can use `--lang` for `--language`, `typescript` for `ts` and `c++` for `cpp`.

```powershell
python arcanenexusdev.py new build/MyPanel --name "Workspace panel" --language python --platform both
python arcanenexusdev.py pack build/MyPanel build/MyPanel.arcplugin

python arcanenexusdev.py new HelloTS --language ts --platform both
tsc -p HelloTS
python arcanenexusdev.py pack HelloTS build/HelloTS.arcplugin

python arcanenexusdev.py new HelloCpp --language cpp --platform both
cmake -S HelloCpp -B build/hello -DCMAKE_PREFIX_PATH="$PWD"
cmake --build build/hello --config Release
python arcanenexusdev.py pack build/hello/package/Release build/HelloCpp-Windows.arcplugin
```

- **Python** creates a Web tab and a Help menu command. Package the project root directly.
- **TypeScript** creates `main.mts`, `tsconfig.json` and the SDK type declarations in `worker.d.mts`. After `tsc` produces `dist/main.mjs`, package the project root containing the manifest.
- **C++** creates `main.cpp`, `plugin.arcanenexus.in` and `CMakeLists.txt`. The example uses the Windows x64 Visual Studio toolchain and packages `build/hello/package/Release`.

The TypeScript and C++ examples each expose a `hello` greeting tool to the Agent. With `both`, a Python or TypeScript plugin uses one package for both platforms. For C++, build the same project separately for each platform and architecture. CMake generates a single-platform manifest for the actual target. For [HarmonyOS builds](docs/StableAPI.md), use a separate build directory, the Native SDK toolchain and `-DCMAKE_BUILD_TYPE=Release`. Sign the `.so` as required by the device before packaging.

### Package a plugin

The SDK and your language toolchain are sufficient for building and packaging a basic plugin. Use the client for installation, activation, UI checks and conversation tools.

You can organize your source tree freely. Place `plugin.arcanenexus` at the root of the folder you pass to `pack`. Use paths relative to that folder, with `/` between components. Choose your own entry filename. Each manifest declares one entry. Package native binaries separately for each platform and architecture.

| Language | `runtime` | Example `module` | Before packaging |
| --- | --- | --- | --- |
| Python | `python` | `main.py` | Prepare the script and any supporting files |
| TypeScript | `javascript` | `main.mjs` | Compile `.mts` to `.mjs` first. The host also accepts `.js` and `.cjs` |
| C++ on Windows | `native` or `native-process` | `HelloColor.dll` | Build the DLL for the host architecture |
| C++ on HarmonyOS | `native` or `native-process` | `libHelloColor.so` | Build for the target ABI and sign the library as required |

For C++ projects, pass `--runtime native-process` to `new` to run in a separate process. The default is `native`. Both require the device to permit loading the library.

See the [HelloColor build instructions](docs/StableAPI.md). The packer creates a new ZIP-format `.arcplugin` and includes the manifest, entry point, declared language resources and supported static files in `Web/`. Add other files individually with `--include`. For example, FileNotes stores its page at the root.

```powershell
python -B arcanenexusdev.py pack examples/FileNotes build/FileNotes.arcplugin --include page.html
```

Choose **Install or update from file** in plugin management and select the new package. Signing and host permissions are separate from packaging.

## Pick an example

| Your goal | Example | Requirements |
| --- | --- | --- |
| Build an HTML, CSS and JavaScript UI with Python for project data and cancellable tasks | [ProjectPulse](examples/ProjectPulse) | Python 3.10+ with the standard library |
| Register an interactive palette with selection and reveal | [Hello ArcaneNexus](examples/HelloArcaneNexus) | Python 3.10+ and Web |
| Compare the same tool across languages | [C++](examples/HelloArcaneNexus/Cpp), [Python](examples/HelloArcaneNexus) and [TypeScript](examples/HelloArcaneNexus/TypeScript) | A C++ toolchain, Python, or a TypeScript compiler and Node.js |
| Open a file in a tab and share a selection | [FileNotes](examples/FileNotes) | Python 3.10+ and a web page |
| Expose an object with properties, events and pixel operations | [StudioPalette](examples/StudioPalette) | Python 3.10+ with the standard library |
| Share a standalone server across clients | [MCP integration](docs/AgentTools.md) | The runtime and credentials required by your server |
| Associate extensions with a local language server | [Clangd Lite](examples/ClangdLite) and the [manifest guide](docs/StableAPI.md) | Python 3.10+ and clangd on PATH |
| Add a Help menu command through the stable C interface | [Hello](examples/Hello) | CMake 3.21+ and an x64 C++17 compiler |

Run the following commands in PowerShell from the writable root of the extracted SDK. Use free paths for generated projects and packages.

## Open a Python tab

1. The Windows workbench includes a basic Python runtime. To use another version, add, create or assign an environment under **Settings → Python environments**. Standalone development commands need Python 3.10 or later. See the environment and dependencies section of the [Python SDK guide](docs/Python插件与SDK.md).
2. Go to **Settings → Plugins → Install or update from file**. Select [examples/ProjectPulse/plugin.arcanenexus](examples/ProjectPulse/plugin.arcanenexus), check the source and approve installation.
3. Open a project and choose **+ → Project overview** on the tab bar. Save a note, close and reopen the tab, or select **Count file types**. The example keeps notes in the current project’s plugin data directory.

For the Python starter above, install `build/MyPanel.arcplugin` and open it from the new tab menu. After changing the source, rebuild and use **Update from file** in the plugin settings. The entry script imports `arcane as anx`. The page can use `window.arcane` directly. The workbench loads the runtime, so distribute only your plugin code and resources.

Further reading includes [creating and packaging](docs/Python插件快速开发.md), the [Python API](docs/Python插件与SDK.md), the [JavaScript API](docs/JavaScript插件SDK.md), [type definitions](JavaScript/arcane.d.ts), [static assets](docs/Python插件静态资源.md) and [project data paths](docs/Python插件运行时与路径.md).

## Make your tools discoverable

See [StudioPalette](examples/StudioPalette/main.py) to expose objects, properties and methods to scripts. Scripts can call them in a local loop or combine them with tools.

Read [the Web backend](examples/HelloArcaneNexus/main.py) to see the page method and Agent tool share a single conversion. Compare [the C++ and TypeScript implementations](docs/StableAPI.md).

## Build Hello with CMake

Open an x64 Developer PowerShell for Visual Studio. Hello uses the base C ABI. The SDK includes the C++ wrapper and CMake configuration.

```powershell
$sdk = (Get-Location).Path
cmake -S examples/Hello -B build/HelloMenu -A x64 "-DCMAKE_PREFIX_PATH=$sdk"
cmake --build build/HelloMenu --config Release
```

Install `build/HelloMenu/package/Release/plugin.arcanenexus`, enable it and choose **Help → SDK Hello**. Look for `example.greet` in the host log. Other CMake projects can use `find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)` and `ArcaneNexus::PluginSDK`. See the [C and C++ guide](docs/StableAPI.md).

Hello runs inside the workbench. For an independent process, see the [HelloColor build options](examples/HelloArcaneNexus/Cpp/CMakeLists.txt). Only install plugins you trust. When distributing a plugin, put `plugin.arcanenexus` at the archive root and include the applicable license notices. Keep keys, account information and private project data out of the package.

## Check the SDK locally

You can run each group separately. The JavaScript tests use Node.js with its built-in test runner. The CMake C test host loads the Hello and HelloColor libraries and checks commands, tool calls, results and cancellation. Check menus, windows and authorization flows in the workbench itself.

```powershell
python -B -m unittest discover -s Tests -p "*.py" -v
node --test Tests/JavaScriptSDK.cjs
cmake -S Tests/Host -B build/Host -A x64 "-Dsdk=$((Get-Location).Path)"
cmake --build build/Host --config Release
ctest --test-dir build/Host -C Release --output-on-failure
```

## Releases, feedback and licensing

Use [GitHub Discussions](https://github.com/MrZhaoWeiJie/ArcaneNexus-SDK/discussions) to ask questions, share a plugin or suggest a feature. Keep private project files, keys and account details out of your posts.

Original material in this repository uses [MIT + NO CLAUDE 1.0](LICENSE) (`LicenseRef-MITNC-1.0`), a source-available license with exclusions. Section 2 describes the exclusions covering Anthropic, related parties and systems, and the conditions for independent users. The desktop application is distributed separately and is outside the scope of this license.

See [third-party notices](THIRD-PARTY-NOTICES.txt) for CMake and other components. Both Windows editions include licenses and corresponding source materials. Open `Notices/index.en.html` offline or use Help → About ArcaneNexus.

See the [publisher and branding notes](BRANDING.md), [changelog](CHANGELOG.md) and [contribution guide](CONTRIBUTING.md). For sensitive reports or suspected impersonation, follow the [security instructions](SECURITY.md) to contact the maintainer privately.
