"use strict";

const element = id => document.getElementById(id);
function list(id, rows, empty) {
  element(id).replaceChildren(...(rows.length ? rows : [empty]).map(label => {
    const item = document.createElement("li");
    item.textContent = label;
    return item;
  }));
}
function statusText(text, error = false) {
  element("status").textContent = text;
  element("status").toggleAttribute("data-error", error);
}
const note = element("note"), save = element("save"), reload = element("reload");
let revision, original = "", discard = false;
const discuss = element("discuss");
let pendingSelection, submitting = false;
function updateSelection() {
  discuss.disabled = submitting || note.disabled || note.value !== original || note.selectionStart === note.selectionEnd;
}
// Only this example knows how a saved note is identified. Offsets index the
// textarea's normalized UTF-16 text. Never guess after the file has changed.
function showSelection() {
  if (!pendingSelection || note.disabled) return;
  const {payload, excerpt} = pendingSelection;
  pendingSelection = undefined;
  if (payload?.kind !== "note" || payload.version !== 1 || payload.revision !== revision ||
      note.value !== original || !Number.isInteger(payload.start) || !Number.isInteger(payload.end) ||
      payload.start < 0 || payload.start >= payload.end || payload.end > original.length ||
      original.slice(payload.start, payload.end) !== excerpt) {
    statusText("便笺或选区已变化，请查看会话中的原始摘录", true);
    return;
  }
  note.focus();
  note.setSelectionRange(payload.start, payload.end);
  statusText("已定位到便笺中的原文");
}
arcane.view.onReveal(value => { pendingSelection = value; showSelection(); });
note.addEventListener("select", updateSelection);
note.addEventListener("selectionchange", updateSelection);
discuss.onclick = async () => {
  const start = note.selectionStart, end = note.selectionEnd;
  if (submitting || note.disabled || note.value !== original || start === end) return;
  submitting = true;
  updateSelection();
  try {
    await arcane.view.submitSelection({anchor: "项目便笺", excerpt: original.slice(start, end),
      payload: {kind: "note", version: 1, revision, start, end}});
    statusText("已添加到会话草稿，可在发送前补充意见");
  } catch (error) { statusText("引用失败 · " + error.message, true); }
  finally { submitting = false; updateSelection(); }
};
function busy(active) {
  reload.disabled = active;
  note.disabled = active || revision === undefined;
  save.disabled = note.disabled || note.value === original;
  updateSelection();
  if (!active) showSelection();
}
note.oninput = () => {
  discard = false;
  busy(false);
  statusText(save.disabled ? "没有未保存的更改" : "草稿尚未保存");
};
let showPaths = true;
arcane.on("settings.changed", async ({key}) => {
  // The opening mode applies on the next open. Preserve the user's note and
  // the current disclosure state when only the file labels change.
  if (key !== "showPaths") return;
  try {
    showPaths = (await arcane.invoke("preferences")).showPaths;
    if (element("preview").open) await refreshPaths();
  } catch (error) { statusText(error.message, true); }
}).catch(error => statusText(error.message, true));
async function read() {
  if (note.value !== original && !discard) {
    discard = true;
    statusText("再次点击「重新读取」将丢弃未保存的草稿", true);
    return;
  }
  discard = false;
  busy(true);
  statusText("正在读取…");
  try {
    const data = await arcane.invoke("read");
    element("project").textContent = data.project;
    element("files").textContent = data.file_count + (data.indexing ? " · 索引中" : "");
    element("count").textContent = data.session_count;
    element("plugins").textContent = data.plugin_count;
    element("folder").textContent = await arcane.paths.getPluginPath();
    list("sessions", data.sessions, "暂无可见会话");
    showPaths = data.showPaths;
    const preview = element("preview");
    if (preview.open && data.startView === "paths") await refreshPaths();
    preview.open = data.startView === "paths";
    note.value = data.note;
    original = note.value;
    revision = data.revision;
    statusText("已读取 · 便笺仅保存在当前项目");
  } catch (error) {
    statusText("读取失败 · " + error.message, true);
  } finally {
    busy(false);
  }
}
save.onclick = async () => {
  discard = false;
  busy(true);
  statusText("正在保存…");
  try {
    const data = await arcane.invoke("save", {note: note.value, revision});
    revision = data.revision;
    original = note.value;
    statusText("已保存 · 便笺仅保存在当前项目");
  } catch (error) {
    statusText("保存失败 · " + error.message, true);
  } finally {
    busy(false);
  }
};
async function refreshPaths() {
  list("paths", [], "正在读取…");
  try {
    const page = await arcane.query("resource.files", {paged:true, filesOnly:true, limit:12});
    list("paths", page.items.map(row => showPaths ? row.label : row.label.split(/[\\/]/).pop()), page.indexing ? "正在建立文件索引…" : "暂无可见文件");
  } catch (error) {
    list("paths", [], "读取失败 · " + error.message);
  }
}
element("preview").ontoggle = event => {
  arcane.view.setMode(event.target.open ? "paths" : "");
  if (event.target.open) refreshPaths();
};
arcane.view.onShortcut("refresh", () => reload.click());
arcane.view.onShortcut("paths", refreshPaths);
reload.onclick = read;
read();

const analyze = element("analyze"), cancel = element("cancel");
const progress = element("progress"), summary = element("summary");
analyze.onclick = async () => {
  const controller = new AbortController();
  analyze.disabled = true;
  cancel.hidden = progress.hidden = false;
  cancel.disabled = false;
  progress.removeAttribute("value");
  element("types").replaceChildren();
  summary.textContent = "正在读取工作区文件清单…";
  cancel.onclick = () => {
    cancel.disabled = true;
    summary.textContent = "正在取消…";
    controller.abort();
  };
  let unsubscribe;
  try {
    const names = [];
    let cursor = {};
    do {
      controller.signal.throwIfAborted();
      const page = await arcane.query("resource.files", {paged:true, filesOnly:true, limit:256, ...cursor});
      if (page.indexing || page.needsRefresh) throw new Error("文件索引正在更新，请稍后再试");
      names.push(...page.items.map(item => item.label));
      if (page.next === null) break;
      cursor = {offset:page.next, revision:page.revision};
    } while (true);
    const files = names;
    unsubscribe = await arcane.on("inventory.started", ({count}) => {
      summary.textContent = "正在统计 " + count + " 个文件…";
    });
    const handle = await arcane.startTask("inventory", {files}, {
      signal: controller.signal,
      onProgress(update) {
        progress.value = update.progress;
        summary.textContent = update.message;
      }
    });
    const {total, types, top} = await handle.result;
    const prefix = total < names.length ? "仅前 " : "";
    summary.textContent = prefix + total + " 个文件 · " + types + " 类" + (types > 6 ? " · 显示前 6 类" : "");
    list("types", top.map(([suffix, count]) => suffix + " × " + count), "当前工作区没有文件");
    top.forEach(([, count], index) => {
      const bar = document.createElement("meter");
      bar.max = total;
      bar.value = count;
      bar.setAttribute("aria-hidden", "true");
      element("types").children[index].append(bar);
    });
  } catch (error) {
    summary.textContent = error.name === "AbortError" ? "统计已取消" : "统计失败 · " + error.message;
  } finally {
    unsubscribe?.();
    cancel.onclick = null;
    progress.hidden = cancel.hidden = true;
    analyze.disabled = false;
  }
};
