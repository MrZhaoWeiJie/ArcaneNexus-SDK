"""Two independent factories. Each WebView owns one file channel."""
from pathlib import Path

import arcane

plugin = arcane.Plugin()
for page, label in (("reader", "Markdown 阅读器"), ("studio", "Markdown 工作室")):
    plugin.view_file(page, label, Path(__file__).with_name("page.html"), project_only=True)
