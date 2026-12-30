"use strict";
// Per-tab state. The host adds the source page, plugin and receiving draft.
const canvas = document.querySelector("canvas");
const ctx = canvas.getContext("2d");
const quote = document.querySelector("#quote");
const statusLine = document.querySelector("#status");
const columns = 9, rows = 4, cell = 80;
const colors = [];
for (let y = 0; y < rows; y++) {
  for (let x = 0; x < columns; x++) {
    ctx.fillStyle = "hsl(" + x * 360 / columns + ", 76%, " + (78 - y * 18) + "%)";
    ctx.fillRect(x * cell, y * cell, cell, cell);
    const [r,g,b] = ctx.getImageData(x * cell + 1, y * cell + 1, 1, 1).data;
    colors.push((r << 16) | (g << 8) | b);
  }
}
const palette = ctx.getImageData(0, 0, canvas.width, canvas.height);
let index = 14, selected, posting = false, revision = 0;
let en = false;
arcane.language.onChanged(({locale}) => {
  en = locale === "en-US";
  document.documentElement.lang = en ? "en" : "zh-CN";
  document.querySelector("#help").textContent = en
    ? "Pick a swatch with the pointer or arrow keys. F8 selects the next one."
    : "点选色块或用方向键选择颜色。F8 切换到下一格。";
  quote.textContent = en ? "Annotate color" : "批注这个颜色";
}).catch(report);
function report(error) { statusLine.textContent = error.message || String(error); }
async function choose(i, signal) {
  if (!Number.isInteger(i) || i < 0 || i >= colors.length) return;
  const rev = ++revision;
  // Keep the current swatch usable if an Agent call is cancelled in flight.
  let color;
  if (signal) {
    color = await arcane.invoke("color", {rgb: colors[i]});
    if (rev !== revision || signal.aborted) return;
  }
  index = i;
  quote.disabled = true;
  selected = null;
  statusLine.textContent = "";
  ctx.putImageData(palette, 0, 0);
  const x = i % columns, y = Math.floor(i / columns);
  ctx.beginPath();
  ctx.arc((x + .5) * cell, (y + .5) * cell, 13, 0, Math.PI * 2);
  for (const [ink, width] of [["#172030", 7], ["white", 4]]) {
    ctx.strokeStyle = ink;
    ctx.lineWidth = width;
    ctx.stroke();
  }
  // A delayed response from an earlier click cannot replace a newer choice.
  try {
    color ??= await arcane.invoke("color", {rgb: colors[i]});
    if (rev !== revision || signal?.aborted) return;
    document.querySelector("#hex").textContent = color.hex;
    document.querySelector("#details").textContent = "RGB " + color.rgb + " · (" + (x+1) + ", " + (y+1) + ")";
    selected = {kind: "swatch", version: 1, index: i, ...color};
    quote.disabled = posting;
    await arcane.view.publishMetadata(selected);
    return rev === revision && !signal?.aborted;
  } catch (error) { if (rev === revision) report(error); }
}
canvas.onclick = event => {
  const r = canvas.getBoundingClientRect();
  const x = Math.floor((event.clientX - r.left) * columns / r.width);
  const y = Math.floor((event.clientY - r.top) * rows / r.height);
  if (x >= 0 && x < columns && y >= 0 && y < rows) choose(y * columns + x);
};
canvas.onkeydown = event => {
  const step = {ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns}[event.key];
  if (!step || event.altKey || event.ctrlKey || event.metaKey) return;
  event.preventDefault();
  choose((index + step + colors.length) % colors.length);
};
arcane.view.onShortcut("next", () => choose((index + 1) % colors.length));
quote.onclick = async () => {
  const payload = selected;
  if (!payload || posting) return;
  posting = quote.disabled = true;
  try {
    await arcane.view.submitSelection({anchor: "RGB", excerpt: payload.hex, payload});
    statusLine.textContent = en ? "Added to the draft." : "已加入会话草稿。";
  } catch (error) { report(error); }
  finally { posting = false; quote.disabled = !selected; }
};
arcane.view.onReveal(({payload}) => {
  if (payload?.kind !== "swatch" || payload.version !== 1 || !Number.isInteger(payload.index) ||
      !Number.isInteger(payload.rgb) || colors[payload.index] !== payload.rgb) {
    statusLine.textContent = en ? "The original swatch is unavailable." : "原色块已变化，无法定位。";
    return;
  }
  choose(payload.index);
  canvas.focus();
});
choose(index);
// The Agent uses the same selection path as the pointer. An annotation
// still requires the user's own action on the chosen color.
arcane.page?.onAgentOperation(async (operation, payload, signal) => {
  if (operation === "select") {
    const i = payload?.index;
    if (!Number.isInteger(i) || i < 0 || i >= colors.length) return {ok:false, error:"unknown_swatch"};
    if (!await choose(i, signal)) return {ok:false, error:"selection_changed"};
  } else if (operation !== "inspect") return {ok:false, error:"unknown_operation"};
  return {ok:true, selected, columns, rows,
    operations:{select:"{index} chooses a swatch in row-major order, starting at 0"}};
}).catch(report);
