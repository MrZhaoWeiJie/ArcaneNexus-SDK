// Offline contract checks against the exact JS injected into a WebView2 page.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../JavaScript/arcane.js"), "utf8");
const tick = () => new Promise(resolve => setImmediate(resolve));

function page(interactive = false) {
  const requests = [], timers = new Map(), listeners = new Map(), errors = [];
  const handlers = {
    addEventListener(name, callback) { listeners.set(name, callback); },
    removeEventListener(name, callback) {
      if (listeners.get(name) === callback) listeners.delete(name);
    },
  };
  const bridge = {
    ...handlers,
    postMessage(data) { requests.push(structuredClone(data)); },
  };
  const window = {chrome: {webview: bridge}, ...handlers};
  if (interactive) window.document = {hasFocus: () => true};
  vm.runInNewContext(source, {
    window, AbortSignal, AbortController, TextEncoder, console: {error: e => errors.push(e)},
    setTimeout(fn, ms) { timers.set(fn, ms); return fn; },
    clearTimeout(fn) { timers.delete(fn); },
  });
  const send = data => listeners.get("message")?.({data});
  return {
    window, api: window.arcane, bridge, requests, timers, errors, listeners, send,
    reply(request, result = null) { send({id: request.id, result}); },
    fail(request, error) { send({id: request.id, error}); },
    event(request, data) { send({event: request.id, data}); },
    close() { listeners.get("pagehide")?.(); },
    expire() { for (const fn of [...timers.keys()]) fn(); },
  };
}

test("page Agent operations opt in, reply once and discard work after takeover", async () => {
  const p=page();
  let signal, resolve;
  const ready=p.api.page.onAgentOperation(async (op, payload, stop) => {
    if (op==="inspect") return {ok:true,color:payload.hex};
    signal=stop;
    return new Promise(done=>{ resolve=done; });
  });
  const sub=p.requests[0];
  assert.equal(sub.name,"page.operation");
  p.reply(sub,4);
  await tick();
  assert.equal(p.requests[1].name,"page.agent");
  assert.deepEqual(p.requests[1].args,{op:"agent",enabled:true});
  p.reply(p.requests[1],true);
  const disable=await ready;
  await assert.rejects(p.api.page.onAgentOperation(()=>{}),{name:"TypeError"});
  p.event(sub,{type:"agent",request:30,operation:"inspect",payload:{hex:"#3366FF"}});
  await tick();
  assert.deepEqual(p.requests[2].args,{op:"agentResult",request:30,result:{ok:true,color:"#3366FF"}});
  p.reply(p.requests[2],true);
  p.event(sub,{type:"agent",request:31,operation:"select",payload:{}});
  await tick();
  p.event(sub,{type:"agentCancel",request:31});
  assert.ok(signal.aborted);
  resolve({ok:true});
  await tick();
  assert.equal(p.requests.length,3);
  const stopped=disable();
  assert.deepEqual(p.requests[3].args,{op:"agent",enabled:false});
  p.reply(p.requests[3],true);
  await stopped;
  p.close();
});

test("scoped locale, late snapshots, switch, unsubscribe and teardown", async () => {
  const p = page(), api = p.api.language, seen = [];
  const state = {language:"en-US",locale:"en-US",supported:["en-US","zh-CN"],strings:{title:"Alert"}};
  const value = api.current();
  const listener = api.onChanged(v=>seen.push([v.language,v.text("title")]));
  assert.equal(p.requests.length,1);
  assert.equal(p.requests[0].op,"language");
  p.send({refreshLanguage:true});
  p.reply(p.requests[1],{...state,language:"zh-CN",locale:"zh-CN",strings:{title:"提醒"}});
  p.reply(p.requests[0],state);
  const initial = await value, unsubscribe = await listener;
  assert.ok(Object.isFrozen(initial) && Object.isFrozen(initial.supported) && Object.isFrozen(initial.strings));
  assert.equal(initial.text("title"),"提醒");
  assert.equal(initial.text("constructor"),"constructor");
  assert.equal(initial.text("missing","default"),"default");
  p.send({refreshLanguage:true});
  p.reply(p.requests[2],state);
  await tick();
  assert.deepEqual(seen,[["zh-CN","提醒"],["en-US","Alert"]]);
  unsubscribe();
  p.send({refreshLanguage:true});
  assert.equal(p.requests.length,3);
  const pending = api.current();
  p.close();
  p.reply(p.requests[3],state);
  await assert.rejects(pending,{name:"AbortError"});
  await assert.rejects(api.current(),{name:"AbortError"});
  assert.equal(seen.length,2);
});

test("focused mode dispatch, rebinding and stale acknowledgements", async () => {
  const p = page(true), view = p.api.view, seen = [];
  const key = (fields = {}) => {
    let handled = false;
    p.listeners.get("keydown")({key:"F8", code:"F8", ctrlKey:false, altKey:false, shiftKey:false,
      preventDefault() { handled = true; }, ...fields});
    return handled;
  };
  const base = {local:"all", id:"test.all", web:true, key:"F8", mode:"",
    control:false, shift:false, alt:false, generation:"12345678901234567890"};
  const special = {...base, mode:"paths", local:"paths", id:"test.paths"};
  assert.equal(p.requests[0].op, "shortcuts");
  p.reply(p.requests[0], [special, base]);
  await tick();
  const remove = view.onShortcut("all", e => seen.push(e.id));
  view.onShortcut("paths", e => seen.push(e.mode));
  assert.equal(key({target:{isContentEditable:true}}), false);
  assert.equal(key({target:{closest: () => true}}), false);
  assert.equal(key({isComposing:true}), false);
  assert.equal(key({defaultPrevented:true}), false);
  assert.equal(key({repeat:true}), true);
  assert.equal(p.requests.length, 1);
  assert.equal(key(), true);
  assert.deepEqual(p.requests[1].args, {binding:base, mode:""});
  p.reply(p.requests[1], true);
  await tick();
  view.setMode("paths");
  key();
  assert.deepEqual(p.requests[2].args, {binding:special, mode:"paths"});
  p.reply(p.requests[2], true);
  await tick();
  key();
  view.setMode("");
  p.reply(p.requests[3], true);
  key();
  p.listeners.get("blur")();
  p.reply(p.requests[4], true);
  await tick();
  assert.deepEqual(seen, ["all","paths"]);
  p.send({refreshShortcuts:true});
  p.reply(p.requests[5], [{...base, key:"G", control:true}]);
  await tick();
  assert.equal(key(), false);
  assert.equal(key({code:"KeyG", key:"g", ctrlKey:true}), true);
  remove();
  p.reply(p.requests[6], true);
  await tick();
  assert.deepEqual(seen, ["all","paths"]);
  p.close();
  assert.equal(p.listeners.size, 0);
});

test("GUI scaling is separate from pointer-targeted content zoom", () => {
  const p = page(true), zoom = [];
  const off = p.api.view.onZoom(({target,step,clientX}) => zoom.push([target,step,clientX]));
  const event = {ctrlKey:true, preventDefault() {}};
  for (const code of ["Equal", "NumpadSubtract", "Digit0"]) p.listeners.get("keydown")({...event,code});
  p.listeners.get("wheel")({...event,deltaY:-1,clientX:10});
  const target = {closest: selector => selector === "[data-arcane-content]"};
  p.listeners.get("wheel")({...event,deltaY:-1,clientX:20,target});
  off();
  p.listeners.get("keydown")({...event,code:"Minus"});
  assert.deepEqual(zoom, [["gui",1,undefined],["gui",-1,undefined],["gui",0,undefined],["content",1,20]]);
  const field = {target:{closest: selector => selector === "[data-arcane-content]" || selector.includes("textarea")},
    ctrlKey:true, code:"Equal", deltaY:1, clientX:30, preventDefault() {}};
  p.api.view.onZoom(({target,step,clientX}) => zoom.push([target,step,clientX]));
  for (const type of ["keydown","wheel"]) {
    for (const flag of [{isComposing:true},{defaultPrevented:true},{keyCode:229},{getModifierState:()=>true}])
      p.listeners.get(type)({...field,...flag});
    p.listeners.get(type)(field);
  }
  assert.equal(zoom.length, 6);
  assert.deepEqual(zoom.slice(-2), [["gui",1,undefined],["content",-1,30]]);
  p.close();
});

test("late reveal listener receives the most recent navigation once", () => {
  const p = page(), seen = [];
  p.send({reveal:{anchor:"old"}});
  p.send({reveal:{anchor:"current"}});
  const off = p.api.view.onReveal(ref => seen.push(ref.anchor));
  const more = p.api.view.onReveal(ref => seen.push(ref.anchor));
  assert.deepEqual(seen, ["current"]);
  off();
  more();
  p.send({reveal:{anchor:"discard-on-close"}});
  p.close();
  assert.throws(() => p.api.view.onReveal(ref => seen.push(ref.anchor)), /关闭/);
  assert.deepEqual(seen, ["current"]);
});

test("selection keeps opaque JSON and reveals only while subscribed", async () => {
  const p = page(), seen = [];
  const data = {anchor:"shape:42", excerpt:"灯", payload:[{id:7},null,"x".repeat(1024*1024)]};
  const submit = p.api.view.submitSelection(data);
  data.payload[0].id = 8;
  assert.equal(p.requests[0].op, "selection");
  assert.equal(p.requests[0].args.payload[0].id, 7);
  p.reply(p.requests[0], true);
  assert.equal(await submit, true);
  const off = p.api.view.onReveal(ref => seen.push(ref.anchor));
  p.send({reveal:data});
  off();
  p.send({reveal:data});
  assert.deepEqual(seen, ["shape:42"]);
  await assert.rejects(p.api.view.submitSelection({...data, payload:NaN}), /JSON/);
});

test("one immutable API, correlated replies, restore payload and no raw commands", async () => {
  const p = page(), api = p.api;
  for (const obj of [api, api.view, api.plugins, api.workspace, api.paths, api.resources]) assert.ok(Object.isFrozen(obj));
  assert.throws(() => { p.window.arcane = {}; }, TypeError);
  assert.throws(() => { delete p.window.arcane; }, TypeError);
  assert.equal(api.command, undefined);
  const info = api.view.info();
  const save = api.view.save({filter: "a"});
  const files = api.query("resource.files");
  const [a, b, c] = p.requests;
  assert.equal(a.op, "init");
  assert.deepEqual(b, {op: "save", data: {filter: "a"}, version: 1, id: b.id});
  assert.deepEqual(c, {op: "query", name: "resource.files", args: {}, id: c.id});
  p.reply(c, [{label: "abc", directory: false}]);
  p.reply(c, ["late"]);
  p.reply(a, {version: 1, data: {filter: "orig"}});
  p.reply(b);
  assert.equal((await files)[0].label, "abc");
  const lookup = api.resources.search("Assets",{extensions:[".glb",".gltf"],keyword:"car"});
  const request = p.requests.at(-1);
  assert.equal(request.name,"resource.query");
  assert.deepEqual(request.args,{op:"search",root:"Assets",extensions:[".glb",".gltf"],keyword:"car"});
  p.reply(request,{items:[],next:null});
  assert.equal((await lookup).next,null);
  const text = api.resources.searchText("色彩",{root:"notes",limit:2});
  const search = p.requests.at(-1);
  assert.equal(search.name,"resource.query");
  assert.deepEqual(search.args,{op:"searchText",keyword:"色彩",root:"notes",limit:2});
  p.reply(search,{matches:[],complete:false,skipped:{unavailable:1}});
  assert.equal((await text).complete,false);
  assert.equal((await info).data.filter, "orig");
  assert.equal(await save, undefined);
  await assert.rejects(api.view.save({}, 0), /版本/);
  await assert.rejects(api.view.save({}, 2 ** 32), /版本/);
  await assert.rejects(api.query("plugin.call"), /查询/);
  await assert.rejects(api.query("unknown.channel"), /查询/);
  await assert.rejects(api.invoke("bad method"), /方法/);
  await assert.rejects(api.invoke("m", []), /JSON/);
  await assert.rejects(api.invoke("m", {bad: NaN}), /JSON/);
  const large = api.view.save("中".repeat(360000));
  assert.equal(p.requests.at(-1).data.length, 360000);
  p.reply(p.requests.at(-1));
  await large;
  assert.equal(p.requests.length, 6);
  assert.equal(p.timers.size, 0);
});

test("workspace query honors rejection, fresh scope, null paths and ID priority", async () => {
  const p = page(), api = p.api;
  const denied = api.workspace.getProject();
  p.fail(p.requests[0], "视图未获准查询");
  await assert.rejects(denied, /未获准/);
  const snapshot = {
    project: {id: "p", name: "Demo"}, project_path: "/demo/project", plugin_path: "/demo/project/me",
    plugins: [
      {id: "a", name: "duplicate", plugin_path: "/demo/project/a", state: "disabled"},
      {id: "b", name: "duplicate", plugin_path: "/demo/project/b", state: "enabled"},
      {id: "c", name: "a", plugin_path: "/demo/project/c", state: "enabled"},
    ],
  };
  function answer(promise) {
    const r = p.requests.at(-1);
    assert.equal(r.op, "query");
    assert.equal(r.name, "plugin.workspace");
    p.reply(r, structuredClone(snapshot));
    return promise;
  }
  assert.equal((await answer(api.workspace.getProject())).id, "p");
  assert.equal(await answer(api.paths.getProjectPath()), "/demo/project");
  assert.equal(await answer(api.paths.getPluginPath()), "/demo/project/me");
  assert.equal(await answer(api.paths.getPluginPath("a")), "/demo/project/a");
  assert.equal(await answer(api.plugins.exists("a")), true);
  assert.equal(await answer(api.plugins.exists("absent")), false);
  await assert.rejects(answer(api.plugins.exists("duplicate")), /同名/);
  await assert.rejects(answer(api.paths.getPluginPath("absent")), /未找到/);
  assert.equal((await answer(api.plugins.list())).length, 3);
  snapshot.project = snapshot.plugin_path = snapshot.project_path = null;
  assert.equal(await answer(api.workspace.getProject()), null);
  assert.equal(await answer(api.paths.getProjectPath()), null);
  assert.equal(await answer(api.paths.getPluginPath()), null);
  assert.equal(p.requests.length, 13);
});

test("subscribe once before calls, isolate events and clean up shared subscribers", async () => {
  const p = page(), api = p.api, seen = [];
  const off = api.on("done", data => seen.push(data));
  const extra = api.on("done", () => { throw Error("callback"); });
  const input = {value: 1};
  const call = api.invoke("read", input);
  input.value = 2;
  assert.equal(p.requests.length, 1);
  const sub = p.requests[0];
  assert.equal(sub.name, "plugin.events");
  p.reply(sub, 9);
  const stop = await off;
  const stopExtra = await extra;
  const request = p.requests[1];
  assert.equal(request.op, "command");
  assert.equal(request.name, "plugin.call");
  assert.deepEqual(request.args, {method: "read", args: {value: 1}});
  const push = name => p.event(sub, {event: "message", data: {name, data: 42}});
  push("unrelated");
  push("done");
  stop(); stop(); stopExtra();
  push("done");
  assert.deepEqual(seen, [42]);
  assert.equal(p.errors.length, 1);
  p.fail(request, "请先打开项目");
  await assert.rejects(call, /打开项目/);
  await assert.rejects(api.on("x\n", () => {}), /事件名/);
  (await api.on("名".repeat(100), () => {}))();
  const one = api.workspace.onChanged(x => seen.push(x.revision));
  const two = api.workspace.onChanged(x => seen.push(x.revision * 10));
  const workspace = p.requests.at(-1);
  const changes=[];
  const watch=api.resources.watch(({revision})=>changes.push(revision));
  assert.equal(p.requests.at(-1),workspace);
  assert.equal(workspace.name, "workspace.changed");
  p.reply(workspace, 10);
  const a = await one, b = await two, detach=await watch;
  p.event(workspace, {revision: 1});
  a(); p.event(workspace, {revision: 2,resourceRevision:7});
  b(); p.event(workspace, {revision: 3,resourceRevision:7});
  p.event(workspace,{revision:4,resourceRevision:9});
  detach(); p.event(workspace,{revision:5,resourceRevision:10});
  assert.deepEqual(changes,[7,9]);
  assert.deepEqual(seen, [42, 1, 10, 20]);
  assert.equal(p.requests.at(-1).op, "unsubscribe");
  assert.equal(p.requests.at(-1).subscription, 10);
  p.close();
  assert.equal(p.requests.at(-1).subscription, 9);
  assert.equal(p.listeners.size, 0);
});

test("failed subscription does not admit an invocation and can be retried", async () => {
  const p = page();
  const a = p.api.invoke("one"), b = p.api.startTask("two");
  p.fail(p.requests[0], "denied");
  await assert.rejects(a, /denied/);
  await assert.rejects(b, /denied/);
  assert.equal(p.requests.length, 1);
  const retry = p.api.invoke("one");
  p.reply(p.requests[1], 11);
  await tick();
  p.reply(p.requests[2], "ok");
  assert.equal(await retry, "ok");
});

test("concurrent starts tolerate progress and terminals arriving before the start replies", async () => {
  const p = page(), seen = [];
  const first = p.api.startTask("scan", {root: "a"}, {onProgress: x => seen.push(x)});
  const second = p.api.startTask("fail");
  const sub = p.requests[0];
  p.reply(sub, 1);
  await tick();
  const [_, a, b] = p.requests;
  assert.equal(a.name, "plugin.start");
  assert.deepEqual(a.args, {method: "scan", args: {root: "a"}});
  const push = (task, event, data) => p.event(sub, {task, event, data});
  push("a", "progress", {progress: 0, message: "starting"});
  push("a", "progress", {progress: .8, message: "reading"});
  push("b", "error", "bad file");
  push("a", "complete", {total: 3});
  push("a", "cancelled");
  p.reply(b, {id: "b"});
  await assert.rejects((await second).result, /bad file/);
  p.reply(a, {id: "a"});
  const handle = await first;
  assert.ok(Object.isFrozen(handle));
  assert.equal(handle.id, "a");
  assert.deepEqual(await handle.result, {total: 3});
  push("a", "progress", {progress: 1});
  await handle.cancel();
  assert.deepEqual(seen, [{progress: .8, message: "reading"}]);
  assert.equal(p.requests.length, 3);
});

test("cooperative cancellation is scoped, idempotent, and distinct from the terminal", async () => {
  const p = page(), signal = new AbortController();
  signal.abort();
  await assert.rejects(p.api.startTask("task", {}, {signal: signal.signal}), {name: "AbortError"});
  assert.equal(p.requests.length, 0);
  const next = new AbortController();
  const start = p.api.startTask("task", {}, {signal: next.signal});
  const sub = p.requests[0];
  p.reply(sub, 1);
  await tick();
  next.abort();
  p.reply(p.requests[1], {id: "work"});
  const handle = await start;
  const cancel = handle.cancel();
  assert.equal(cancel, handle.cancel());
  assert.equal(p.requests.length, 3);
  const r = p.requests[2];
  assert.equal(r.name, "plugin.cancel");
  assert.deepEqual(r.args, {task: "work"});
  p.reply(r);
  await cancel;
  let settled = false;
  handle.result.catch(() => { settled = true; });
  await tick();
  assert.equal(settled, false);
  p.event(sub, {event: "cancelled", task: "work"});
  await assert.rejects(handle.result, {name: "AbortError"});
});

test("active progress, failed cancellation retry, close and late results", async () => {
  const p = page(), seen = [];
  const start = p.api.startTask("scan", {}, {onProgress: value => seen.push(value.progress)});
  const sub = p.requests[0];
  p.reply(sub, 1);
  await tick();
  p.reply(p.requests[1], {id: "t"});
  const handle = await start;
  p.event(sub, {event: "progress", task: "t", data: {progress: .5, message: "half"}});
  const cancel = handle.cancel();
  p.fail(p.requests[2], "busy");
  await assert.rejects(cancel, /busy/);
  const retry = handle.cancel();
  p.reply(p.requests[3]);
  await retry;
  const info = p.api.view.info();
  p.close();
  await assert.rejects(info, {name: "AbortError"});
  await assert.rejects(handle.result, {name: "AbortError"});
  await assert.rejects(p.api.invoke("read"), {name: "AbortError"});
  p.event(sub, {event: "progress", task: "t", data: {progress: 1}});
  assert.deepEqual(seen, [.5]);
  assert.equal(p.timers.size, 0);
});

test("outstanding requests stay correlated beyond the former timeout and queue depth", async () => {
  const p = page();
  const many = Array.from({length: 70}, () => p.api.view.info());
  p.expire();
  for (let i = many.length-1; i >= 0; --i) p.reply(p.requests[i],i);
  assert.deepEqual(await Promise.all(many),many.map((_,i)=>i));
  p.reply(p.requests[0], "too late");
  p.bridge.postMessage = () => { throw Error("offline"); };
  await assert.rejects(p.api.query("resource.files"), /offline/);
  assert.equal(p.timers.size, 0);
});

test("concurrent starts retain all task handles and stop on close", async () => {
  const p = page();
  const starts = Array.from({length: 40}, () => p.api.startTask("scan"));
  p.reply(p.requests[0], 1);
  await tick();
  const requests = p.requests.slice(1);
  assert.equal(requests.length, 40);
  requests.forEach((request, i) => p.reply(request, {id: "id." + i}));
  const handles = await Promise.all(starts);
  assert.equal(p.timers.size, 0);
  p.close();
  assert.equal(p.requests.filter(r => r.name === "plugin.cancel").length, 40);
  for (const handle of handles) await assert.rejects(handle.result, {name: "AbortError"});
});

function pulseLanguage() {
  let change;
  return {
    switch(locale) {
      const file = path.join(__dirname, "../examples/ProjectPulse/Locales",locale + ".json");
      const strings = JSON.parse(fs.readFileSync(file,"utf8"));
      change({locale,text:key=>{ assert.ok(Object.hasOwn(strings,key), key); return strings[key]; }});
    },
    async onChanged(callback) { change = callback; this.switch("zh-CN"); }
  };
}

function pulseDocument(getElementById) {
  const label = getElementById("reload");
  label.dataset = {label:"Reload"};
  return {documentElement:{},getElementById,querySelectorAll:()=>[label],createElement:()=>({})};
}

test("ProjectPulse settings translate without loading or submitting a second time", async () => {
  const source = fs.readFileSync(path.join(__dirname,"../examples/ProjectPulse/main.py"),"utf8");
  const script = source.match(/<script>([\s\S]*?)<\/script>/)[1];
  const nodes = {"#title":{}, "#sample":{}, "#change":{}, "#status":{}};
  const document = {documentElement:{},querySelector:id=>nodes[id]};
  const language = pulseLanguage();
  let reads = 0, writes = 0;
  const settings = {
    async read() { reads++; return {value:true,revision:"abc"}; },
    async write(key,value,rev) {
      assert.deepEqual([key,value,rev],["showPaths",false,"abc"]);
      writes++;
      return {value,revision:"def"};
    }
  };
  vm.runInNewContext(script,{document,arcane:{language,settings}});
  await tick();
  assert.equal(nodes["#sample"].textContent,"素材/场景/夜航.png");
  language.switch("en-US");
  assert.equal(nodes["#sample"].textContent,"Assets/Scenes/Night.png");
  assert.equal(nodes["#change"].textContent,"Toggle relative paths");
  await nodes["#change"].onclick();
  assert.equal(nodes["#sample"].textContent,"Night.png");
  language.switch("zh-CN");
  assert.equal(nodes["#sample"].textContent,"夜航.png");
  assert.deepEqual([reads,writes],[1,1]);
});

test("ProjectPulse keeps a frozen UTF-16 excerpt and refuses stale offsets", async () => {
  const elements = new Map();
  function getElementById(id) {
    if (!elements.has(id)) elements.set(id, {
      disabled: true, value:"", addEventListener() {}, focus() {}, replaceChildren() {}, toggleAttribute() {}, setAttribute() {},
      setSelectionRange(start, end) { this.selectionStart = start; this.selectionEnd = end; }
    });
    return elements.get(id);
  }
  const note = getElementById("note");
  const paths = getElementById("paths");
  paths.replaceChildren=(...items)=>{paths.items=items;};
  let reveal, sent, changed;
  const arcane = {
    language:pulseLanguage(),
    async on(name,fn) { assert.equal(name,"settings.changed"); changed=fn; },
    resources:{search:async () => ({items:[{ok:true,path:"图纸/夜航.png",kind:"file"}]})},
    view: { async info() { return {}; }, async publishMetadata() {}, onReveal(fn) { reveal = fn; }, onShortcut() {}, submitSelection(data) { sent=data; } },
    paths: { getPluginPath: async () => "demo" },
    invoke: async name => name==="preferences" ? {showPaths:false}
      : {note:"🌙 夜航 · 镜头", revision:"abc", sessions:[], showPaths:true,startView:"overview"}
  };
  const script = fs.readFileSync(path.join(__dirname, "../examples/ProjectPulse/Web/main.js"), "utf8");
  vm.runInNewContext(script, {document:pulseDocument(getElementById), arcane});
  await tick();
  note.setSelectionRange(3, 5);
  await getElementById("discuss").onclick();
  assert.equal(sent.excerpt,"夜航");
  note.setSelectionRange(0, 0);
  reveal(sent);
  assert.equal(note.selectionStart,3);
  assert.equal(note.selectionEnd,5);
  note.setSelectionRange(0, 0);
  reveal({...sent, payload:{...sent.payload, revision:"stale"}});
  assert.equal(note.selectionEnd,0);
  assert.match(getElementById("status").textContent,/已变化/);
  note.value="未提交的便笺";
  note.oninput();
  note.setSelectionRange(1,3);
  getElementById("preview").open=true;
  arcane.language.switch("en-US");
  assert.equal(getElementById("reload").textContent,"Reload");
  assert.equal(getElementById("status").textContent,"Unsaved draft");
  assert.equal(note.value,"未提交的便笺");
  assert.deepEqual([note.selectionStart,note.selectionEnd],[1,3]);
  assert.equal(getElementById("preview").open,true);
  arcane.language.switch("zh-CN");
  assert.equal(getElementById("status").textContent,"草稿尚未保存");
  await changed({key:"showPaths",scope:"a"});
  assert.equal(note.value,"未提交的便笺");
  assert.equal(paths.items[0].textContent,"夜航.png");
  assert.equal(getElementById("preview").open,true);
});

test("long invoke payloads and shared listeners stay distinct", async () => {
  const p = page(), seen = [];
  const listeners = Array.from({length:80},(_,i) => p.api.on("更新".repeat(130),()=>seen.push(i)));
  const sub = p.requests[0];
  p.reply(sub,1);
  const stops = await Promise.all(listeners);
  p.event(sub,{event:"message",data:{name:"更新".repeat(130),data:1}});
  assert.equal(new Set(seen).size,80);
  const pending = Array.from({length:35},(_,i)=>p.api.invoke("m".repeat(257),{i,body:i ? "" : "中".repeat(360000)}));
  await tick();
  for (const r of p.requests.slice(1)) p.reply(r,r.args.args.i);
  assert.equal((await Promise.all(pending)).at(-1),34);
  stops.forEach(stop=>stop());
});

test("ProjectPulse follows the final cursor even for long multibyte names", async () => {
  const elements = new Map();
  function getElementById(id) {
    if (!elements.has(id)) elements.set(id,{
      addEventListener(){},toggleAttribute(){},setAttribute(){},removeAttribute(){},replaceChildren(...items){this.children=items;}
    });
    return elements.get(id);
  }
  const names = Array.from({length:4098},(_,i)=>"名".repeat(60)+i+".txt");
  let received, pages=0;
  const arcane = {
    language:pulseLanguage(),
    view:{async info(){return {};},async publishMetadata(){},onReveal(){},onShortcut(){}}, paths:{getPluginPath:async()=>"demo"},
    invoke:async()=>({note:"",sessions:[]}), on:async()=>()=>{},
    resources:{search:async(root,args)=>{
      assert.equal(root,".");
      assert.equal(args.kind,"file");
      const {offset=0,limit,revision} = args;
      if(offset) assert.equal(revision,"snap");
      ++pages;
      return {items:names.slice(offset,offset+limit).map(path=>({path,kind:"file",ok:true})),
              revision:"snap",next:offset+limit>=names.length ? null : offset+limit};
    }},
    startTask:async(_,args)=>{
      received = Array.from(args.files);
      return {result:Promise.resolve({total:received.length,types:1,top:[]})};
    }
  };
  const script = fs.readFileSync(path.join(__dirname, "../examples/ProjectPulse/Web/main.js"),"utf8");
  vm.runInNewContext(script,{document:pulseDocument(getElementById),arcane,AbortController});
  await tick();
  await getElementById("analyze").onclick();
  assert.equal(pages,17);
  assert.deepEqual(received,names);
});

test("file documents isolate revisions, dispatch, command results and actual commit receipts",async () => {
  const a=page(), b=page(), events=[];
  const first=a.api.file.read(), second=b.api.file.read("base64");
  assert.equal(a.requests[0].name,"file.document");
  assert.equal(b.requests[0].args.encoding,"base64");
  b.reply(b.requests[0],{data:"Yg==",revision:0});
  a.reply(a.requests[0],{data:"a",revision:3});
  assert.equal((await first).revision,3);
  assert.equal((await second).data,"Yg==");
  const watch=a.api.file.onOperation(id=>{events.push(id);});
  const sub=a.requests.at(-1);
  assert.equal(sub.name,"file.operation");
  a.reply(sub,1);
  const off=await watch;
  const stop=await a.api.file.onCommit(event=>events.push(event.ok));
  const state=a.api.file.setOperations({"edit.find":true,"file.save":true});
  await tick();
  a.reply(a.requests.at(-1),{bindings:[]});
  await state;
  const draft=a.api.file.submitDraft("修改",3);
  assert.deepEqual(a.requests.at(-1).args,{op:"draft",revision:3,data:"修改",encoding:"utf8"});
  a.fail(a.requests.at(-1),"草稿已变化");
  await assert.rejects(draft,/草稿已变化/);
  assert.equal(b.requests.length,1);
  a.event(sub,{type:"operation",request:92,id:"edit.find"});
  await tick();
  assert.deepEqual(a.requests.at(-1).args,{op:"result",request:92,status:"completed"});
  a.reply(a.requests.at(-1),true);
  const dispatch=a.api.file.run("file.save");
  a.reply(a.requests.at(-1),{dispatched:true});
  assert.ok((await dispatch).dispatched);
  assert.deepEqual(events,["edit.find"]);
  a.event(sub,{type:"commit",ok:false,dirty:true,revision:4});
  assert.deepEqual(events,["edit.find",false]);
  stop(); off();
  const pending=a.api.file.info();
  a.close();
  await assert.rejects(pending);
  b.close();
});

test("managed file body retires the original key without affecting searches or composition", async () => {
  const p=page(true), api=p.api.file;
  const listen=api.onOperation(()=>{});
  p.reply(p.requests.at(-1),1);
  await listen;
  const original={key:"C",control:true,alt:false,shift:false};
  async function set(key) {
    const state=api.setOperations({"edit.copy":true});
    await tick();
    p.reply(p.requests.at(-1),{bindings:[{id:"edit.copy",...original,key,original,bound:!!key}]});
    await state;
  }
  const press=(key,body=true,extra={})=>{
    let handled=false;
    const el={closest:q=>q==="[data-arcane-file-body]"?(body?el:null):el};
    p.listeners.get("keydown")({target:el,key,code:"Key"+key,ctrlKey:true,shiftKey:false,altKey:false,
      preventDefault(){this.defaultPrevented=handled=true;},...extra});
    return handled;
  };
  await set("C");
  assert.equal(press("C"),false);
  await set("K");
  const n=p.requests.length;
  assert.equal(press("C"),true);
  assert.equal(press("C",false),false);
  assert.equal(press("K",true,{isComposing:true}),false);
  assert.equal(press("K",true,{getModifierState:()=>true}),false);
  assert.equal(press("K",true,{repeat:true}),true);
  assert.equal(p.requests.length,n);
  assert.equal(press("K"),true);
  assert.equal(p.requests.length,n+1);
  assert.equal(p.requests.at(-1).args.id,"edit.copy");
  p.reply(p.requests.at(-1),{});
  await set("");
  assert.equal(press("C"),true);
  assert.equal(press("K"),false);
  p.close();
});

test("settings channels preserve revision, reset and int64 wire values", async () => {
  const p = page();
  const settings = p.api.settings;
  const read = settings.read("count");
  const first = p.requests.at(-1);
  assert.equal(first.name,"settings.read.count");
  assert.equal(first.op,"query");
  const n = "9223372036854775807";
  p.reply(first,{value:n,revision:"r1"});
  assert.equal((await read).value,n);
  const stage = settings.stage("count",n,"r1");
  assert.equal(p.requests.at(-1).name,"settings.stage.count");
  assert.equal(p.requests.at(-1).args.expectedRevision,"r1");
  p.reply(p.requests.at(-1),true);
  assert.equal(await stage,true);
  const discard = settings.discard("count");
  assert.equal(p.requests.at(-1).args,null);
  p.reply(p.requests.at(-1),true);
  await discard;
  const write = settings.write("count",n,"r1");
  const second = p.requests.at(-1);
  assert.equal(second.name,"settings.write.count");
  assert.equal(second.op,"command");
  assert.equal(second.args.value,n);
  assert.equal(second.args.expectedRevision,"r1");
  p.fail(second,"stale");
  await assert.rejects(write,/stale/);
  const reset = settings.reset("count");
  assert.equal(p.requests.at(-1).args.op,"reset");
  p.reply(p.requests.at(-1),{value:"0"});
  assert.equal((await reset).value,"0");
});
