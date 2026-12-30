// One worker protocol. Only the host embedding this SDK module can supply
// a transport on its import.meta. Node keeps its private stdout writer.
const parse = text => JSON.parse(text, (_, value) => {
  if (typeof value === "number" && Number.isInteger(value) && !Number.isSafeInteger(value))
    throw new RangeError("Use strings for identifiers outside the safe integer range");
  return value;
});
const encode = value => JSON.stringify(value, (_, item) => {
  if (typeof item === "number" && (!Number.isFinite(item) ||
      (Number.isInteger(item) && !Number.isSafeInteger(item)))) throw new RangeError("Unsafe JSON number");
  return item;
});

async function nodeTransport() {
  const {pathToFileURL} = await import("node:url");
  const {once} = await import("node:events");
  const write = process.stdout.write.bind(process.stdout);
  process.stdout.write = process.stderr.write.bind(process.stderr);
  const decoder = new TextDecoder("utf-8", {fatal:true});
  let writes = Promise.resolve();
  function send(body, data = new Uint8Array()) {
    const json = Buffer.from(encode(body)), bytes = Buffer.from(data);
    const header = Buffer.from(JSON.stringify({json_bytes:json.length,binary:bytes.length}) + "\n");
    writes = writes.then(async () => {
      for (const part of [header,json,bytes]) if (part.length && !write(part)) await once(process.stdout,"drain");
    });
    return writes;
  }
  async function* packets() {
    const chunks = process.stdin[Symbol.asyncIterator]();
    let bytes = Buffer.alloc(0);
    async function fill() {
      if (bytes.length) return true;
      const next = await chunks.next();
      if (next.done) return false;
      bytes = next.value;
      return true;
    }
    async function take(n) {
      if (!Number.isSafeInteger(n) || n < 0) throw Error("invalid_frame_size");
      const result = Buffer.allocUnsafe(n);
      for (let i = 0; i < n;) {
        if (!await fill()) throw Error("short_payload");
        const k = Math.min(n-i, bytes.length);
        bytes.copy(result,i,0,k);
        bytes = bytes.subarray(k); i += k;
      }
      return result;
    }
    while (await fill()) {
      const pieces = [];
      for (;;) {
        const end = bytes.indexOf(10);
        if (end >= 0) {
          pieces.push(bytes.subarray(0,end));
          bytes = bytes.subarray(end+1);
          break;
        }
        pieces.push(bytes); bytes = Buffer.alloc(0);
        if (!await fill()) throw Error("short_header");
      }
      const h = parse(decoder.decode(Buffer.concat(pieces)));
      yield Object.hasOwn(h,"json_bytes") ? [parse(decoder.decode(await take(h.json_bytes))),await take(h.binary)] : [h,Buffer.alloc(0)];
    }
  }
  return {send, packets, load:() => import(pathToFileURL(process.argv[2]).href),
    pid:process.pid, fail:() => {process.exitCode = 1;}, flush:() => writes};
}
const {send, packets, load, pid, fail, flush} = Object.hasOwn(import.meta, "arcane")
  ? import.meta.arcane(parse, encode) : await nodeTransport();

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
let plugin, identity, language;
const active = new Map(), nested = new Map();
const reason = e => e instanceof Error ? e.message : String(e);
const integerKeys = new Set();
function encodeInteger(value) {
  if (typeof value !== "bigint" || BigInt.asIntN(64,value) !== value) throw Error("invalid_int64");
  return value.toString();
}
function decodeInteger(value) {
  if (typeof value !== "string" || !/^-?[0-9]+$/.test(value)) throw Error("invalid_int64");
  const n = BigInt(value);
  encodeInteger(n);
  return n;
}
async function setting(context,input) {
  const args = {...input};
  const integer = integerKeys.has(args.key);
  if (integer) for (const part of ["value","default"]) {
    if (Object.hasOwn(args,part)) args[part] = decodeInteger(args[part]);
  }
  const result = await plugin.settings.run(context,args);
  if (!result || !Object.hasOwn(result,"value")) throw Error("missing_setting_value");
  return integer ? {...result,value:encodeInteger(result.value)} : result;
}
async function enable(q) {
  if (plugin || q.protocol !== 1) throw Error("invalid_handshake");
  plugin = (await load(q)).default;
  identity = q.id;
  if (!plugin || plugin.id !== identity) throw Error("plugin_identity_mismatch");
  language = languageSnapshot(q.state);
  await plugin.enable?.(q.package,language);
  await plugin.onLanguageChanged?.(language);
  const tools = Object.entries(plugin.tools ?? {}).map(([name,t]) =>
    ({name,description:t.description,schema:t.schema,projectOnly:t.projectOnly ?? false,
      capabilityQuery:t.capabilityQuery ?? false,recommendOnReference:t.recommendOnReference ?? false,
      ...(t.pageEntries ? {pageEntries:t.pageEntries} : {})}));
  const views = (plugin.views ?? []).map(v => ({queries:[],events:[],projectOnly:false,...v,id:identity+"."+v.id}));
  const commands = Object.entries(plugin.commands ?? {}).map(([key,c]) =>
    ({id:identity+"."+key,label:c.label,slot:c.slot ?? "menu",projectOnly:c.projectOnly ?? false}));
  const result = {views,commands,tools};
  if (plugin.settings) {
    const {run,fields = [],...declaration} = plugin.settings;
    if (fields.length && typeof run !== "function") throw Error("missing_settings_handler");
    result.settings = {...declaration,fields:fields.map(f => {
      if (f.type !== "int64") return f;
      integerKeys.add(f.id);
      return {...f,default:encodeInteger(f.default),
        choices:f.choices?.map(c=>({...c,value:encodeInteger(c.value)}))};
    })};
  }
  if (plugin.objects) result.objects = plugin.objects;
  await send({ok:true,id:identity,protocol:1,pid,result});
}
function toolResources(query) {
  const batch = items => Array.isArray(items) ? items : [items];
  const paths = items => batch(items).map(item => typeof item === "string" ? {path:item} : item);
  return Object.freeze({
    stat: items => query({op:"stat",paths:batch(items)}),
    exists: items => query({op:"exists",paths:batch(items)}),
    read: (items,encoding="utf8") => query({op:"read",paths:batch(items),encoding}),
    list: (root=".",options={}) => query({...options,root,op:"list"}),
    search: (root=".",options={}) => query({...options,root,op:"search"}),
    searchText: (keyword,{root=".",limit}={}) => query({op:"searchText",root,keyword,limit}),
    write: items => query({op:"write",items:batch(items)}),
    createDirectory: items => query({op:"createDirectory",items:paths(items)}),
    copy: items => query({op:"copy",items:batch(items)}),
    move: items => query({op:"move",items:batch(items)}),
    remove: items => query({op:"remove",items:batch(items)}),
    importAttachment: items => query({op:"importAttachment",items:paths(items)}),
    exportAttachment: items => query({op:"exportAttachment",items:batch(items)})
  });
}
async function run(q, bytes, item) {
  const {op,rid,channel,method} = q;
  const task = op === "tool" || op === "start" ? "t"+rid : undefined;
  const event = (event,data) => send({channel,task,event,data});
  const signal = item.controller.signal;
  const invoke = (body,data) => new Promise((resolve,reject) => {
    signal.throwIfAborted();
    if (nested.has(rid) || active.get(rid) !== item) return reject(Error("invalid_nested_call"));
    nested.set(rid,{resolve,reject});
    send({rid,...body},data).catch(reject);
  });
  const context = {...q.context,signal,language,
    report: (progress,message="") => event("progress",{progress,message}),
    emit: (name,data) => event("message",{name,data}),
    committed: receipt => event("committed",receipt),
    call: (request,data) => op === "object" ? invoke({invoke:request},data) : Promise.reject(Error("invalid_nested_call"))};
  if (op === "tool") context.resources = toolResources(async request => {
    if (q.resource_service !== "arcane.resources/1") throw Error("resource_service_unavailable");
    const reply = await invoke({channel,task,invoke:{service:q.resource_service,request}});
    signal.throwIfAborted();
    return reply.value;
  });
  try {
    if (task) await send({ok:true,rid,result:{id:task}});
    signal.throwIfAborted();
    if (op === "object") {
      const result = await plugin.object(context,q.request,bytes);
      return await send({rid,ok:true,result:result.value ?? null},result.bytes);
    }
    if (q.context?.plugin_id !== identity) throw Error("wrong_plugin_context");
    const handler = op === "setting" ? setting :
      op === "tool" ? plugin.tools?.[method]?.run :
      op === "start" ? plugin.tasks?.[method] :
      op === "command" ? plugin.commands?.[method.slice(identity.length+1)]?.run :
      op === "call" ? plugin.methods?.[method] : undefined;
    if (typeof handler !== "function") throw Error("unknown_operation");
    const result = await handler(context,q.args ?? {});
    if (task) await event("complete",result ?? null);
    else await send({ok:true,rid,result:result ?? null});
  } catch (e) {
    if (task) await (signal.aborted && e === signal.reason ? event("cancelled",null) : event("error",reason(e)));
    else await send({ok:false,rid,error:reason(e)});
  } finally {
    active.delete(rid);
    nested.delete(rid);
  }
}
async function drain() {
  for (const item of active.values()) item.controller.abort();
  for (const item of nested.values()) item.reject(Error("worker_stopping"));
  await Promise.allSettled([...active.values()].map(item=>item.pending));
  try { await plugin?.disable?.(); }
  finally { plugin = language = undefined; }
}
try {
  for await (const [q,bytes] of packets()) {
    const {rid,op} = q;
    if (op === "enable") { await enable(q); continue; }
    if (!plugin || !rid) throw Error("worker_not_enabled");
    if (op === "disable") { await drain(); await send({rid,ok:true,result:null}); break; }
    if (op === "language") {
      try {
        language = languageSnapshot(q.state);
        await plugin.onLanguageChanged?.(language);
        await send({rid,ok:true,result:null});
      } catch (e) { await send({rid,ok:false,error:reason(e)}); }
      continue;
    }
    if (op === "return") {
      const waiter = nested.get(rid);
      nested.delete(rid);
      if (q.ok) waiter?.resolve({value:q.result,bytes});
      else waiter?.reject(Error(q.error));
      continue;
    }
    if (op === "cancel_object") {
      active.get(q.target)?.controller.abort();
      nested.get(q.target)?.reject(Error("object_call_cancelled"));
      nested.delete(q.target);
      await send({rid,ok:true,result:null});
      continue;
    }
    if (op === "cancel") {
      const task = active.get(q.task.slice(1));
      if (task && task.channel === q.channel && q.task.startsWith("t")) {
        task.controller.abort();
        nested.get(q.task.slice(1))?.reject(task.controller.signal.reason);
        nested.delete(q.task.slice(1));
        await send({rid,ok:true,result:null});
      } else await send({rid,ok:false,error:"task_not_active"});
      continue;
    }
    if (active.has(rid)) throw Error("duplicate_request");
    const item = {channel:q.channel,controller:new AbortController()};
    active.set(rid,item);
    item.pending = run(q,bytes,item);
  }
} catch (e) {
  await send({ok:false,error:reason(e)});
  fail();
} finally {
  if (plugin) await drain();
  await flush();
}
