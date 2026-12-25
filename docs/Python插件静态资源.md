# Python 插件静态资源

使用 `plugin.view_file` 可以将 HTML、CSS、JavaScript 和图片分开维护。插件启用时，Python SDK 将入口及其引用的本地资源合并成一个 HTML 文档。宿主在文档中注入页面桥，再用 WebView2 的 `NavigateToString` 加载。插件无需启动 HTTP 服务，也无需提供网络地址。

## 最小示例

在插件包根目录放置 `plugin.arcanenexus` 和 `main.py`。在 `Web/` 下创建 `index.html`、`style.css` 和 `app.js`。插件清单和页面调用协议见 [Python 插件与 SDK](Python插件与SDK.md)。

```python
from pathlib import Path
import arcane as anx

plugin = anx.Plugin()
plugin.view_file("overview", "项目概览", Path(__file__).parent / "Web/index.html",
                 project_only=True, queries=["resource.files"], events=["workspace.changed"])
```

`Web/index.html` 引用同目录下的两个文件。

```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <link rel="stylesheet" href="style.css">
  <script defer src="app.js"></script>
</head>
<body><p id="message">正在加载</p></body>
</html>
```

`Web/style.css` 使用系统字体。

```css
:root { color-scheme: light dark }
body { font: 14px/1.6 system-ui; margin: 24px }
```

`Web/app.js` 直接操作本页的 DOM。已有自包含 HTML 的插件仍可使用 `plugin.view`。

```js
document.getElementById("message").textContent = "页面已就绪"
```

## 支持范围

| 写法 | 启用时的处理 |
| --- | --- |
| `<link rel="stylesheet" href="styles/app.css">` | 生成内联 `style`，保留 `media` 等普通属性 |
| `<script src="app.js"></script>` | 按原位置插入普通脚本。使用 `defer` 时按声明顺序移到正文末尾，缺少正文结束标签时放在文档末尾 |
| `<img src="img/cover.webp">`、`<link rel="icon" href="icons/app.ico">` | 使用图片 MIME 类型和 Base64 生成 `data:` 地址 |
| CSS `url("img/cover.webp")` | 外部样式以 CSS 文件所在目录为起点，内联样式以入口 HTML 所在目录为起点。保留 `url(#id)` 文档内引用 |

支持 PNG、JPEG、GIF、WebP、SVG、ICO 和 AVIF。图片按扩展名标识，实际解码由 WebView2 处理。为便于 CSS 复用图片，可以把 `style.css` 放在 `Web/` 根下，把图片放在 `Web/img/`。不能从 `Web/styles/` 用 `../img/` 访问同级目录。

请将脚本依赖预先合并为经典 `.js` 文件。外部脚本须显式闭合，不能同时包含内联代码。SDK 不解析 JavaScript 依赖，不支持 `type="module"`、`importmap`、`async`、`nomodule`、`integrity` 或 `srcset`。脚本中出现字面量 `</script` 会导致登记失败，可以在字符串里写成 `<\/script>`。含 `</style` 的外部样式也会被拒绝。

样式支持简单的 `url(...)`、单引号或双引号路径。含空格的路径请加引号。样式不支持 `@import`、`image-set()`、转义路径和外部字体。请使用系统字体。声明 `defer` 时脚本在文档末尾按序运行，如果依赖浏览器的完整加载时序，需自行监听 `DOMContentLoaded`。

## 路径、大小与失败行为

- 入口接受插件脚本指定的本地 `.html` 或 `.htm` 文件。推荐用 `Path(__file__).parent` 定位。相对入口从工作进程当前目录开始。不要把页面或用户传来的任意路径用作入口。
- 资源只允许引用当前文件所在目录及其子目录，使用 `/` 分隔，支持 `./`。禁止上级路径、绝对地址、外部 URL、编码路径、查询串和资源片段。页内 `#id` 链接可以保留。文件和目录不能经过符号链接或重解析点，文件不能有其他硬链接。
- HTML、CSS、JS 使用 UTF-8，可带 BOM。合并页面时会展开引用，图片的 Base64 编码通常会增加约三分之一体积。较大页面需要考虑合并时的内存和 Web 容器实际加载能力，资源无法读取时检查对应路径和错误。
- 缺失文件、路径错误、格式不受支持或超限时抛出 `PluginError`。未处理的登记错误会阻止插件启用。静态资源在启用时读取，修改源包后需要更新已安装副本。已启用的插件更新成功后自动恢复启用。

资源处理只负责合并声明的本地文件。动态创建的 URL、脚本逻辑和 SVG 内容不会被 SDK 解析或执行。宿主继续通过 WebView2 导航限制和内容安全策略阻止外部连接、子页面与表单提交。插件进程本身仍有当前用户的权限，仅运行可信来源的插件。
