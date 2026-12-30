// Injected once, before the Python plugin's local HTML. The host still checks
// the view, current scope, source generation and declared channels on each call.
(() => {
  "use strict";
  const bridge = window.chrome?.webview;
  if (!bridge) throw new Error("此页面需要 ArcaneNexus 工作台");

  const pending = new Map();
  const subscriptions = new Map();
  const listeners = new Set();
  const tasks = new Map();
  const early = new Map();
  let closed = false;
  let sequence = 0;
  let starting = 0;

  function failure(name, message) {
    const error = new Error(message);
    error.name = name;
    return error;
  }
  const aborted = () => failure("AbortError", "任务已取消");
  const gone = () => failure("AbortError", "工作台视图已关闭");
  const nextId = () => "arcane.js/" + (++sequence);
  const object = value => value !== null && typeof value === "object" && !Array.isArray(value);

  // Take ownership before an asynchronous subscribe. Do not silently discard
  // unsupported fields, turn NaN into null, or send mutable application objects.
  function snapshot(value) {
    const text = JSON.stringify(value, (_, item) => {
      if (typeof item === "number" ? !Number.isFinite(item) :
          !["boolean", "string", "object"].includes(typeof item))
        throw new TypeError("请提供可序列化的 JSON 值");
      return item;
    });
    return JSON.parse(text);
  }

  function callArgs(method, args) {
    if (typeof method !== "string" ||
        !/^[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*$/.test(method))
      throw new TypeError("无效的插件方法名");
    const payload = snapshot({method, args});
    if (!object(payload.args)) throw new TypeError("插件参数必须是 JSON 对象");
    return payload;
  }

  // Register before postMessage. A thrown send, page close or reply
  // settles a request once. Unknown and late replies cannot target a newer ID.
  function request(message, id = nextId()) {
    return new Promise((resolve, reject) => {
      if (closed) return reject(gone());
      function finish(error, result) {
        if (!pending.delete(id)) return;
        if (error) reject(error);
        else resolve(result);
      }
      pending.set(id, finish);
      try { bridge.postMessage({id, ...message}); }
      catch (error) { finish(error); }
    });
  }

  function receive({data}) {
    if (closed || !object(data)) return;
    if (object(data.reveal)) {
      // A restored page may still be initializing when navigation completes.
      if (!revealListeners.size) pendingReveal = data.reveal;
      else for (const callback of [...revealListeners]) deliver(callback, data.reveal);
      return;
    }
    if (data.refreshShortcuts === true) { refreshBindings(); return; }
    if (data.refreshLanguage === true) {
      selectedLanguage = undefined;
      if (languageObservers.size) readLanguage().catch(error => { if (!closed) console.error(error); });
      return;
    }
    if (typeof data.event === "string") {
      for (const channel of subscriptions.values()) {
        if (channel.id === data.event) channel.dispatch(data.data);
      }
      return;
    }
    const finish = pending.get(data.id);
    if (!finish) return;
    if (typeof data.error === "string") finish(new Error(data.error));
    else if (Object.hasOwn(data, "result")) finish(null, data.result);
    else finish(new Error("工作台回复格式无效"));
  }

  // Native view closure also revokes these subscriptions. Cleanup cannot
  // depend on a reply from a disappearing WebView.
  function notify(message) {
    try { bridge.postMessage({id: nextId(), ...message}); }
    catch { /* The native context owns any remaining cleanup. */ }
  }

  function subscribe(name, dispatch) {
    if (closed) return Promise.reject(gone());
    const existing = subscriptions.get(name);
    if (existing) return existing.ready;
    const channel = {id: nextId(), dispatch};
    subscriptions.set(name, channel);
    channel.ready = request({op: "subscribe", name}, channel.id).then(token => {
      if (!Number.isSafeInteger(token) || token <= 0) throw new Error("订阅编号无效");
      if (closed) throw gone();
      channel.token = token;
    }).catch(error => {
      if (subscriptions.get(name) === channel) subscriptions.delete(name);
      throw error;
    });
    return channel.ready;
  }

  function unsubscribe(name) {
    const channel = subscriptions.get(name);
    subscriptions.delete(name);
    if (channel?.token) notify({op: "unsubscribe", subscription: channel.token});
  }

  function deliver(callback, data) {
    // User callbacks can fail synchronously or return a rejected promise.
    // Neither should prevent another observer from receiving its notification.
    try { Promise.resolve(callback(data)).catch(error => console.error(error)); }
    catch (error) { console.error(error); }
  }

  function emit(name, data) {
    for (const listener of [...listeners]) {
      if (listener.name === name && listeners.has(listener)) deliver(listener.callback, data);
    }
  }

  function languageSnapshot({language, locale, supported, strings}) {
    if (typeof language !== "string" || !language || typeof locale !== "string" ||
        !Array.isArray(supported) || supported.some(tag => typeof tag !== "string") ||
        (supported.length ? !supported.includes(locale) : locale !== "") ||
        !strings || typeof strings !== "object" || Array.isArray(strings) ||
        Object.values(strings).some(value => typeof value !== "string"))
      throw Error("invalid_plugin_language");
    const values = Object.freeze({...strings});
    return Object.freeze({language, locale, supported:Object.freeze([...supported]), strings:values,
      text:(key, fallback=key) => Object.hasOwn(values,key) ? values[key] : fallback});
  }

  let selectedLanguage;
  const languageObservers = new Set();
  function publishLanguage(observer, value) {
    if (languageObservers.has(observer) && observer.tag !== value.language) {
      observer.tag = value.language;
      deliver(observer.callback, value);
    }
  }

  function readLanguage() {
    if (closed) return Promise.reject(gone());
    if (selectedLanguage) return selectedLanguage;
    const read = request({op:"language"}).then(state => {
      if (closed) throw gone();
      // Another invalidation may already have overtaken the pending reply.
      if (read !== selectedLanguage) return readLanguage();
      const value = languageSnapshot(state);
      for (const observer of [...languageObservers]) publishLanguage(observer, value);
      return value;
    }).catch(error => {
      if (selectedLanguage === read) selectedLanguage = undefined;
      throw error;
    });
    selectedLanguage = read;
    return read;
  }

  async function observeLanguage(callback) {
    if (typeof callback !== "function") throw new TypeError("请提供语言变更回调");
    const observer = {callback};
    languageObservers.add(observer);
    try {
      const read = readLanguage();
      const value = await read;
      if (closed) throw gone();
      if (selectedLanguage === read) publishLanguage(observer, value);
    } catch (error) {
      languageObservers.delete(observer);
      throw error;
    }
    return () => languageObservers.delete(observer);
  }

  function pluginEvents() { return subscribe("plugin.events", route); }

  async function listen(name, callback) {
    if (typeof callback !== "function") throw new TypeError("请提供事件回调");
    const listener = {name, callback};
    listeners.add(listener);
    try {
      if (name === null) await subscribe("workspace.changed", data => emit(null, data));
      else await pluginEvents();
      if (closed) throw gone();
    } catch (error) {
      listeners.delete(listener);
      throw error;
    }
    return () => {
      if (!listeners.delete(listener)) return;
      if (name === null && ![...listeners].some(item => item.name === null))
        unsubscribe("workspace.changed");
    };
  }

  function route(packet) {
    if (!object(packet)) return;
    const {event, task, data} = packet;
    if (event === "message") {
      if (typeof data?.name === "string") emit(data.name, data.data);
      return;
    }
    if (typeof task !== "string" || !task ||
        !["progress", "complete", "error", "cancelled"].includes(event)) return;
    const active = tasks.get(task);
    if (active) return active.accept(packet);
    // A local task may finish before the dispatcher returns its identifier.
    // Retain only the newest progress and the first terminal for each start.
    if (!starting) return;
    const held = early.get(task) || {};
    if (held.terminal) return;
    if (event === "progress") held.progress = packet;
    else held.terminal = packet;
    early.set(task, held);
  }

  function taskHandle(id, onProgress, signal) {
    let resolve, reject, cancellation;
    const result = new Promise((ok, fail) => { resolve = ok; reject = fail; });
    // A rejection may already be queued when startTask returns the handle.
    result.catch(() => {});
    const state = {accept, close() {
      if (!cancellation) notify({op: "command", name: "plugin.cancel", args: {task: id}});
      finish(gone());
    }};
    function finish(error, data) {
      if (tasks.get(id) !== state) return;
      tasks.delete(id);
      signal?.removeEventListener("abort", abort);
      if (error) reject(error);
      else resolve(data);
    }
    function accept({event, data}) {
      if (event === "progress") {
        if (onProgress && object(data)) deliver(onProgress, data);
      } else if (event === "complete") finish(null, data);
      else if (event === "cancelled") finish(aborted());
      else finish(new Error(typeof data === "string" ? data : "插件任务失败"));
    }
    function cancel() {
      if (tasks.get(id) !== state) return Promise.resolve();
      if (!cancellation) {
        cancellation = request({op: "command", name: "plugin.cancel", args: {task: id}})
          .then(() => {}, error => { cancellation = undefined; throw error; });
      }
      return cancellation;
    }
    function abort() { cancel().catch(error => finish(error)); }
    tasks.set(id, state);
    signal?.addEventListener("abort", abort, {once: true});
    const held = early.get(id);
    early.delete(id);
    if (held?.progress) accept(held.progress);
    if (held?.terminal) accept(held.terminal);
    if (signal?.aborted) abort();
    return Object.freeze({id, result, cancel});
  }

  async function startTask(method, args = {}, {onProgress, signal} = {}) {
    if (onProgress !== undefined && typeof onProgress !== "function")
      throw new TypeError("进度回调无效");
    if (signal !== undefined && !(signal instanceof AbortSignal))
      throw new TypeError("请传入 AbortSignal");
    if (signal?.aborted) throw aborted();
    const input = callArgs(method, args);
    ++starting;
    try {
      await pluginEvents();
      if (signal?.aborted) throw aborted();
      const reply = await request({op: "command", name: "plugin.start", args: input});
      if (closed) throw gone();
      if (typeof reply?.id !== "string" || !reply.id || tasks.has(reply.id))
        throw new Error("插件任务编号无效或重复");
      return taskHandle(reply.id, onProgress, signal);
    } finally {
      --starting;
      if (!starting) early.clear();
    }
  }

  async function query(name, args = {}) {
    if (!["resource.files", "resource.query", "session.references", "plugin.workspace"].includes(name))
      throw new TypeError("不支持此工作台查询");
    const input = snapshot(args);
    if (!object(input)) throw new TypeError("查询参数必须是 JSON 对象");
    return request({op: "query", name, args: input});
  }

  const resourcePaths = (op, paths, encoding) => query("resource.query", {
    op, paths:typeof paths === "string" ? [paths] : paths, ...(encoding ? {encoding} : {})
  });
  const resources = Object.freeze({
    stat: paths => resourcePaths("stat", paths),
    exists: paths => resourcePaths("exists", paths),
    read: (paths, encoding="utf8") => resourcePaths("read", paths, encoding),
    list: (root=".", options={}) => query("resource.query", {...options, root, op:"list"}),
    search: (root=".", options={}) => query("resource.query", {...options, root, op:"search"}),
    searchText: (keyword, options={}) => query("resource.query", {...options, keyword, op:"searchText"}),
    async watch(callback) {
      if (typeof callback !== "function") throw new TypeError("请提供文件树变化回调");
      // Share the existing workspace subscription. A session or settings
      // change alone carries no file-tree revision.
      let previous;
      return listen(null, ({resourceRevision}) => {
        if (!Number.isSafeInteger(resourceRevision) || resourceRevision === previous) return;
        previous = resourceRevision;
        return callback({revision:resourceRevision});
      });
    }
  });
  const workspace = () => query("plugin.workspace");
  async function lookup(key) {
    if (typeof key !== "string" || !key) throw new TypeError("请提供插件 ID 或名称");
    const {plugins} = await workspace();
    const exact = plugins.find(item => item.id === key);
    if (exact) return exact;
    const matches = plugins.filter(item => item.name === key);
    if (matches.length > 1) throw new Error("有多个同名插件，请改用插件 ID");
    return matches[0];
  }

  // Bindings belong to this one Web document. Resolve before consuming the
  // keystroke. The native side checks the owner, generation and binding again.
  const actions = new Map();
  // No file discovery request is issued by ordinary tabs. A file channel
  // always belongs to this WebView, including before a pending commit returns.
  let fileKeys = [], fileActions = null, operation;
  const commitListeners = new Set();
  const fileRequest = args => request({op:"command", name:"file.document", args});
  // One opt-in callback and one set of outstanding requests per document.
  // A late promise must never settle a later registration or a different tab.
  function operationPort(send, observe) {
    let handler;
    const running = new Map();
    function revoke() {
      handler = undefined;
      for (const control of running.values()) control.abort();
      running.clear();
    }
    function dispatch(event) {
      if (closed || !object(event)) return;
      const id = event.request;
      if (event.type === "agentCancel") {
        running.get(id)?.abort();
        running.delete(id);
        return;
      }
      if (event.type !== "agent" || !handler || running.has(id)) return;
      const control = new AbortController(), callback = handler;
      running.set(id, control);
      Promise.resolve().then(() => {
        if (control.signal.aborted || closed || callback !== handler) throw gone();
        return callback(event.operation, event.payload, control.signal);
      }).then(result => {
        if (!object(result) || typeof result.ok !== "boolean") throw Error("invalid_page_response");
        return JSON.parse(JSON.stringify(result));
      }).catch(error => ({ok:false,error:String(error?.message || error)}))
        .then(result => {
          if (closed || control.signal.aborted || running.get(id) !== control) return;
          running.delete(id);
          return send({op:"agentResult", request:id, result});
        }).catch(error => { if (!closed) console.error(error); });
    }
    async function register(callback) {
      if (typeof callback !== "function" || handler) throw new TypeError("需要唯一的页面操作处理函数");
      const registration = (...args) => callback(...args);
      handler = registration;
      try { await observe(dispatch); await send({op:"agent",enabled:true}); }
      catch (error) { if (handler === registration) revoke(); throw error; }
      return async () => {
        if (handler !== registration) return;
        revoke();
        if (!closed) await send({op:"agent",enabled:false});
      };
    }
    return {dispatch,register,revoke};
  }
  const pagePort = operationPort(args => request({op:"command",name:"page.agent",args}),
    dispatch => subscribe("page.operation",dispatch));
  const filePort = operationPort(fileRequest, () => observeFile());
  function fileEvent(event) {
    if (closed || !object(event)) return;
    if (event.type === "agent" || event.type === "agentCancel") return filePort.dispatch(event);
    if (event.type === "commit") {
      for (const callback of [...commitListeners]) deliver(callback,event);
    } else if (event.type === "operation") {
      const handler = operation;
      Promise.resolve().then(() => {
        if (closed || handler !== operation) return "cancelled";
        return handler ? handler(event.id) : "unsupported";
      }).then(status => ["failed","unsupported","cancelled"].includes(status) ? status : "completed",
        () => "failed").then(status => {
        if (!closed) return fileRequest({op:"result", request:event.request, status});
      }).catch(error => { if (!closed) console.error(error); });
    }
  }
  const observeFile = () => subscribe("file.operation",fileEvent);
  const file = Object.freeze({
    info: () => fileRequest({op:"info"}),
    read: (encoding="utf8") => fileRequest({op:"read",encoding}),
    async submitDraft(data, revision, encoding="utf8") {
      if (typeof data !== "string" || !Number.isSafeInteger(revision) || revision < 0)
        throw new TypeError("请提供内容与读取时的草稿修订");
      return fileRequest({op:"draft",data,revision,encoding});
    },
    async setOperations(actions) {
      if (!object(actions) || Object.values(actions).some(value => typeof value !== "boolean"))
        throw new TypeError("文件操作状态应为布尔值");
      const next = {...actions};
      await observeFile();
      const result = await fileRequest({op:"state",actions:next});
      fileActions = next;
      fileKeys = result.bindings;
      return result;
    },
    onAgentOperation: filePort.register,
    async onOperation(callback) {
      if (typeof callback !== "function" || operation) throw new TypeError("需要唯一的文件操作处理函数");
      operation = callback;
      try { await observeFile(); }
      catch (error) { if (operation === callback) operation = undefined; throw error; }
      return () => { if (operation === callback) operation = undefined; };
    },
    async onCommit(callback) {
      if (typeof callback !== "function") throw new TypeError("需要保存回执处理函数");
      await observeFile();
      commitListeners.add(callback);
      return () => commitListeners.delete(callback);
    },
    run: id => fileRequest({op:"execute",id}),
  });
  function fileKeydown(event) {
    if (!fileActions || !window.document?.hasFocus() || reservedInput(event)) return;
    const key = /^(Key[A-Z]|Digit[0-9])$/.test(event.code) ? event.code.slice(-1) : event.key;
    const input = editable(event);
    const body = (event.composedPath?.()[0] || event.target)?.closest?.("[data-arcane-file-body]");
    const match = b => b && b.key === key && b.control === event.ctrlKey &&
      b.alt === event.altKey && b.shift === event.shiftKey;
    const binding = fileKeys.find(match);
    const text = id => ["edit.cut","edit.copy","edit.paste","edit.undo","edit.redo","edit.selectAll"].includes(id);
    if (input && !body && (!binding || text(binding.id) || fileKeys.some(b=>text(b.id)&&match(b.original)))) return;
    if (!binding || !(fileActions[binding.id] || binding.id === "file.saveAs")) {
      if (body && fileKeys.some(b => Object.hasOwn(fileActions,b.id) && match(b.original))) event.preventDefault();
      return;
    }
    if (input && text(binding.id) && match(binding.original)) return;
    event.preventDefault();
    if (!event.repeat) file.run(binding.id).catch(error => { if (!closed) console.error(error); });
  }

  const revealListeners = new Set();
  let pendingReveal;
  let bindings = [], mode = "", focusEpoch = 0, revision = 0, zoom;
  function invalidate() { ++focusEpoch; }
  function refreshBindings() {
    if (closed) return;
    const current = ++revision;
    if (fileActions) file.info().then(info => {
      if (!closed && current === revision) fileKeys = info.bindings;
    }).catch(error => { if (!closed) console.error(error); });
    request({op: "shortcuts"}).then(value => {
      if (current === revision) bindings = Array.isArray(value) ? value : [];
    }).catch(error => {
      if (!closed && current === revision) { bindings = []; console.error(error); }
    });
  }
  function setMode(value) {
    if (typeof value !== "string" || (value && !/^[A-Za-z0-9_-]+(?:[.][A-Za-z0-9_-]+)*$/.test(value)))
      throw new TypeError("无效的页面模式");
    if (mode !== value) { invalidate(); mode = value; }
  }
  function onShortcut(id, callback) {
    if (typeof id !== "string" || !id || typeof callback !== "function" || actions.has(id))
      throw new TypeError("页面命令名称重复或无效");
    actions.set(id, callback);
    return () => { if (actions.get(id) === callback) actions.delete(id); };
  }
  function onZoom(callback) {
    if (typeof callback !== "function" || zoom) throw new TypeError("页面缩放处理已登记或无效");
    zoom = callback;
    return () => { if (zoom === callback) zoom = undefined; };
  }
  function reservedInput(event) {
    return event.isComposing || event.keyCode === 229 || event.defaultPrevented ||
      event.getModifierState?.("AltGraph") || event.metaKey;
  }
  function editable(event) {
    const el = event.composedPath?.()[0] || event.target;
    return el?.isContentEditable ||
      el?.closest?.('textarea,input,select,[role="textbox"],[role="combobox"]');
  }
  function keydown(event) {
    pageKeydown(event);
    if (!closed && !event.defaultPrevented) fileKeydown(event);
  }
  function pageKeydown(event) {
    if (closed || reservedInput(event) || !window.document?.hasFocus()) return;
    if (zoom && event.ctrlKey && !event.altKey) {
      const step = ["Equal","NumpadAdd"].includes(event.code) || event.key === "+" ? 1 :
        ["Minus","NumpadSubtract"].includes(event.code) ? -1 :
        ["Digit0","Numpad0"].includes(event.code) && !event.shiftKey ? 0 : undefined;
      if (step !== undefined) {
        event.preventDefault();
        if (!event.repeat) deliver(zoom, {target:"gui", step});
        return;
      }
    }
    if ((editable(event) && !(fileActions && (event.composedPath?.()[0] || event.target)?.closest?.("[data-arcane-file-body]"))) || (event.key === "Enter" && event.target?.closest?.("a,button,[role=button]"))) return;
    const key = /^(Key[A-Z]|Digit[0-9])$/.test(event.code) ? event.code.slice(-1) : event.key;
    const binding = bindings.find(b => (!b.mode || b.mode === mode) && b.key === key &&
      b.control === event.ctrlKey && b.alt === event.altKey && b.shift === event.shiftKey);
    if (!binding) return;
    const callback = actions.get(binding.local);
    if (binding.web && !callback) return;
    event.preventDefault();
    if (event.repeat) return;
    const at = focusEpoch;
    request({op:"shortcut", args:{binding,mode}}).then(web => {
      if (web === true && binding.web && !closed && at === focusEpoch && window.document.hasFocus() &&
          actions.get(binding.local) === callback)
        deliver(callback, {id:binding.local, mode});
    }).catch(error => {
      if (!closed) { console.error(error); refreshBindings(); }
    });
  }
  function wheel(event) {
    if (closed || !zoom || !event.ctrlKey || event.altKey || reservedInput(event) || !event.deltaY ||
        !event.target?.closest?.("[data-arcane-content]")) return;
    event.preventDefault();
    deliver(zoom, {target:"content", step:event.deltaY < 0 ? 1 : -1,
      clientX:event.clientX, clientY:event.clientY});
  }
  if (window.document) {
    window.addEventListener("focus", refreshBindings);
    window.addEventListener("blur", invalidate);
    window.addEventListener("keydown", keydown);
    window.addEventListener("wheel", wheel, {passive:false});
    refreshBindings();
  }

  function close() {
    if (closed) return;
    closed = true;
    window.removeEventListener("focus", refreshBindings);
    window.removeEventListener("blur", invalidate);
    window.removeEventListener("keydown", keydown);
    window.removeEventListener("wheel", wheel);
    fileActions = null;
    operation = undefined;
    pagePort.revoke();
    filePort.revoke();
    commitListeners.clear();
    actions.clear();
    revealListeners.clear();
    pendingReveal = undefined;
    zoom = undefined;
    bridge.removeEventListener("message", receive);
    window.removeEventListener("pagehide", close);
    window.removeEventListener("unload", close);
    for (const state of tasks.values()) state.close();
    for (const name of subscriptions.keys()) unsubscribe(name);
    for (const finish of pending.values()) finish(gone());
    listeners.clear();
    languageObservers.clear();
    selectedLanguage = undefined;
    early.clear();
  }

  bridge.addEventListener("message", receive);
  window.addEventListener("pagehide", close);
  window.addEventListener("unload", close);
  Object.defineProperty(window, "arcane", {value: Object.freeze({
    query, startTask, file, resources,
    page: Object.freeze({onAgentOperation: pagePort.register}),
    language: Object.freeze({current:readLanguage, onChanged:observeLanguage}),
    settings: Object.freeze({
      read: key => request({op:"query",name:"settings.read."+key,args:{op:"read"}}),
      stage: (key,value,expectedRevision) => request({op:"command",name:"settings.stage."+key,
        args:snapshot({op:"write",value,...(expectedRevision === undefined ? {} : {expectedRevision})})}),
      discard: key => request({op:"command",name:"settings.stage."+key,args:null}),
      write: (key,value,expectedRevision) => request({op:"command",name:"settings.write."+key,
        args:snapshot({op:"write",value,...(expectedRevision === undefined ? {} : {expectedRevision})})}),
      reset: (key,expectedRevision) => request({op:"command",name:"settings.write."+key,
        args:snapshot({op:"reset",...(expectedRevision === undefined ? {} : {expectedRevision})})})
    }),
    async invoke(method, args = {}) {
      const input = callArgs(method, args);
      await pluginEvents();
      return request({op: "command", name: "plugin.call", args: input});
    },
    async on(name, callback) {
      if (typeof name !== "string" || !name.trim() || /[\p{C}\p{Zl}\p{Zp}]/u.test(name) ) throw new TypeError("请提供有效的插件事件名");
      return listen(name, callback);
    },
    view: Object.freeze({
      info: () => request({op: "init"}),
      setMode, onShortcut, onZoom,
      async publishMetadata(value) {
        if (value === undefined) throw new TypeError("Expected JSON metadata");
        return request({op:"metadata",args:snapshot(value)});
      },
      async submitSelection(value) {
        if (!object(value) || typeof value.anchor !== "string" || typeof value.excerpt !== "string" ||
            !Object.hasOwn(value, "payload")) throw new TypeError("请选择来源并提供批注内容");
        return request({op:"selection", args:snapshot(value)});
      },
      onReveal(callback) {
        if (typeof callback !== "function") throw new TypeError("请提供回跳处理函数");
        if (closed) throw gone();
        revealListeners.add(callback);
        if (pendingReveal) {
          const value = pendingReveal;
          pendingReveal = undefined;
          deliver(callback, value);
        }
        return () => revealListeners.delete(callback);
      },
      async save(data, version = 1) {
        if (!Number.isInteger(version) || version <= 0 || version > 0xffffffff)
          throw new RangeError("视图数据版本须为正的 32 位整数");
        await request({op: "save", data: snapshot(data), version});
      },
    }),
    workspace: Object.freeze({
      getProject: async () => (await workspace()).project,
      onChanged: callback => listen(null, callback),
    }),
    paths: Object.freeze({
      getProjectPath: async () => (await workspace()).project_path,
      async getPluginPath(nameOrId) {
        if (nameOrId === undefined) return (await workspace()).plugin_path;
        const entry = await lookup(nameOrId);
        if (!entry) throw new Error("未找到已安装的插件");
        return entry.plugin_path;
      },
    }),
    plugins: Object.freeze({
      list: async () => (await workspace()).plugins,
      exists: async nameOrId => !!(await lookup(nameOrId)),
    }),
  })});
})();
