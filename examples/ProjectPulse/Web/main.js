"use strict";

const element = id => document.getElementById(id);
// Keep user content and task state separate from the translated labels.
// Each binding replaces only its own text or generated list, never an editor.
let language;
const bindings = new Map();
const text = key => language.text("example.projectpulse." + key);
function bind(id, draw) {
  bindings.set(id, draw);
  if (language) draw(element(id));
}
function label(id, key, detail = "") {
  bind(id, target => { target.textContent = [key && text(key), detail].filter(Boolean).join(" · "); });
}
function list(id, rows, empty, detail = "") {
  bind(id, target => {
    const values = rows.length ? rows : [[text(empty),detail].filter(Boolean).join(" · ")];
    target.replaceChildren(...values.map(value => {
      const item = document.createElement("li");
      item.textContent = value || text("Untitled");
      return item;
    }));
  });
}
function statusText(key, error = false, detail = "") {
  label("status", key, detail);
  element("status").toggleAttribute("data-error", error);
}
function translate(state) {
  language = state;
  document.documentElement.lang = state.locale;
  for (const item of document.querySelectorAll("[data-label]")) item.textContent = text(item.dataset.label);
  note.placeholder = text("Placeholder");
  note.setAttribute("aria-label", text("Note"));
  element("progress").setAttribute("aria-label", text("Progress"));
  for (const [id, draw] of bindings) draw(element(id));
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
    statusText("SelectionChanged", true);
    return;
  }
  note.focus();
  note.setSelectionRange(payload.start, payload.end);
  statusText("Located");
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
    await arcane.view.submitSelection({anchor: text("Note"), excerpt: original.slice(start, end),
      payload: {kind: "note", version: 1, revision, start, end}});
    statusText("Added");
  } catch (error) { statusText("QuoteFailed", true, error.message); }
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
  statusText(save.disabled ? "Clean" : "Dirty");
};
let showPaths = true;
arcane.on("settings.changed", async ({key}) => {
  // The opening mode applies on the next open. Preserve the user's note and
  // the current disclosure state when only the file labels change.
  if (key !== "showPaths") return;
  try {
    showPaths = (await arcane.invoke("preferences")).showPaths;
    if (element("preview").open) await refreshPaths();
  } catch (error) { statusText("", true, error.message); }
}).catch(error => statusText("", true, error.message));
async function read() {
  if (note.value !== original && !discard) {
    discard = true;
    statusText("Discard", true);
    return;
  }
  discard = false;
  busy(true);
  statusText("Reading");
  try {
    const data = await arcane.invoke("read");
    element("project").textContent = data.project;
    const {file_count, indexing} = data;
    bind("files", row => {
      row.textContent = indexing ? text("IndexingCount").replace("{count}", file_count) : file_count;
    });
    element("count").textContent = data.session_count;
    element("plugins").textContent = data.plugin_count;
    element("folder").textContent = await arcane.paths.getPluginPath();
    list("sessions", data.sessions, "NoSessions");
    showPaths = data.showPaths;
    const preview = element("preview");
    const choice = (await arcane.view.info()).data?.launch?.payload?.startView;
    const showList = (["paths", "overview"].includes(choice) ? choice : data.startView) === "paths";
    if (preview.open && showList) await refreshPaths();
    preview.open = showList;
    await arcane.view.publishMetadata({mode: showList ? "paths" : "overview",
      file_count, indexing, session_count: data.session_count});
    note.value = data.note;
    original = note.value;
    revision = data.revision;
    statusText("Read");
  } catch (error) {
    statusText("ReadFailed", true, error.message);
  } finally {
    busy(false);
  }
}
save.onclick = async () => {
  discard = false;
  busy(true);
  statusText("Saving");
  try {
    const data = await arcane.invoke("save", {note: note.value, revision});
    revision = data.revision;
    original = note.value;
    statusText("Saved");
  } catch (error) {
    statusText("SaveFailed", true, error.message);
  } finally {
    busy(false);
  }
};
async function refreshPaths() {
  list("paths", [], "Reading");
  try {
    const page = await arcane.query("resource.files", {paged:true, filesOnly:true, limit:12});
    list("paths", page.items.map(row => showPaths ? row.label : row.label.split(/[\\/]/).pop()), page.indexing ? "Indexing" : "NoFiles");
  } catch (error) {
    list("paths", [], "ReadFailed", error.message);
  }
}
element("preview").ontoggle = event => {
  arcane.view.setMode(event.target.open ? "paths" : "");
  if (event.target.open) refreshPaths();
};
arcane.view.onShortcut("refresh", () => reload.click());
arcane.view.onShortcut("paths", refreshPaths);
reload.onclick = read;

const analyze = element("analyze"), cancel = element("cancel");
const progress = element("progress");
analyze.onclick = async () => {
  const controller = new AbortController();
  analyze.disabled = true;
  cancel.hidden = progress.hidden = false;
  cancel.disabled = false;
  progress.removeAttribute("value");
  bindings.delete("types");
  element("types").replaceChildren();
  label("summary","Listing");
  cancel.onclick = () => {
    cancel.disabled = true;
    label("summary","Cancelling");
    controller.abort();
  };
  let unsubscribe;
  try {
    const names = [];
    let cursor = {};
    do {
      controller.signal.throwIfAborted();
      const page = await arcane.query("resource.files", {paged:true, filesOnly:true, limit:256, ...cursor});
      if (page.indexing || page.needsRefresh) { label("summary","Updating"); return; }
      names.push(...page.items.map(item => item.label));
      if (page.next === null) break;
      cursor = {offset:page.next, revision:page.revision};
    } while (true);
    const files = names;
    unsubscribe = await arcane.on("inventory.started", ({count}) => {
      bind("summary", row => { row.textContent = text("Counting").replace("{count}", count); });
    });
    const handle = await arcane.startTask("inventory", {files}, {
      signal: controller.signal,
      onProgress(update) {
        progress.value = update.progress;
        const count = Math.round(update.progress * files.length);
        bind("summary", row => { row.textContent = text("Counted").replace("{count}", count); });
      }
    });
    const {total, types, top} = await handle.result;
    bind("summary", row => {
      const result = text("Stats").replace("{total}",total).replace("{types}",types);
      row.textContent = types > 6 ? result + " · " + text("TopSix") : result;
    });
    if (!top.length) list("types",[],"Empty");
    else bind("types", target => {
      target.replaceChildren(...top.map(([suffix, count]) => {
        const item = document.createElement("li");
        item.textContent = (suffix || text("NoExtension")) + " × " + count;
        const bar = document.createElement("meter");
        bar.max = total;
        bar.value = count;
        bar.setAttribute("aria-hidden", "true");
        item.append(bar);
        return item;
      }));
    });
  } catch (error) {
    if (error.name === "AbortError") label("summary","Cancelled");
    else label("summary","Failed",error.message);
  } finally {
    unsubscribe?.();
    cancel.onclick = null;
    progress.hidden = cancel.hidden = true;
    analyze.disabled = false;
  }
};

label("summary","Hint");
arcane.language.onChanged(translate).then(read).catch(error => {
  element("status").textContent = error.message;
});
