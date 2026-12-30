export type Packet = {value:unknown,bytes?:Uint8Array};
/** The host UI language and the actual resource locale (empty without resources).
 * Strings are already resolved against this package's default locale. */
export interface Language {
  readonly language:string;
  readonly locale:string;
  readonly supported:readonly string[];
  readonly strings:Readonly<Record<string,string>>;
  text(key:string,fallback?:string):string;
}
export interface Context {
  /** Immutable snapshot captured when this request started. */
  readonly language:Language;
  readonly signal:AbortSignal;
  readonly scope?:string;
  readonly owner_session?:string;
  readonly project_path?:string | null;
  readonly plugin_path?:string | null;
  readonly application_plugin_path?:string | null;
  report(progress:number,message?:string):Promise<void>;
  emit(name:string,data:unknown):Promise<void>;
  committed(receipt:unknown):Promise<void>;
  call(request:unknown,bytes?:Uint8Array):Promise<Packet>;
}
export type Handler = (ctx:Context,args:Record<string,unknown>)=>unknown;
type Batch<T> = T | readonly T[];
export type ResourcePaths = Batch<string>;
export type ResourcePath = {path:string};
export type ResourceWrite = ResourcePath & {data:string;encoding?:"utf8"|"base64";expectedVersion?:string};
export type ResourceTransfer = {source:string;destination:string};
export type ResourceRemove = ResourcePath & {expectedVersion:string};
export type ResourceExport = ResourcePath & {id:string};
export type ResourceOptions = {
  keyword?:string; extensions?:readonly string[]; kind?:"file"|"directory"|"any";
  recursive?:boolean; offset?:number; limit?:number; revision?:number;
};
type ResourceResult<T> = {items:Array<{path:string} & (({ok:true} & T) | {ok:false;error:string})>};
export type ResourceStatus = ResourceResult<{exists:boolean;kind:"file"|"directory"|"missing"|"other";bytes?:number;version?:string}>;
export type ResourcePage = ResourceResult<{kind:"file"|"directory"}> &
  {revision:number;indexing:boolean;needsRefresh:boolean;next:number|null};
export type ResourceReceipt = ResourceResult<{version?:string;id?:string}>;
export type ResourceText = {
  matches:Array<{path:string;line:number;column_byte:number;excerpt:string}>;
  complete:boolean; limited:boolean; checked_files:number; matched_files:number;
  skipped:{binary_or_non_utf8:number;unavailable:number;not_regular_file:number};
};
/** Only in an active Agent tool. Await each call. A batch can partly succeed.
 * Check each item's ok flag in input order.
 * Continue a page with offset=next and its original revision. Indexing or
 * needsRefresh cannot prove that a path is missing. */
export interface Resources {
  stat(paths:ResourcePaths):Promise<ResourceStatus>;
  exists(paths:ResourcePaths):Promise<ResourceStatus>;
  read(paths:ResourcePaths,encoding?:"utf8"|"base64"):
    Promise<ResourceResult<{data:string;version:string;encoding:"utf8"|"base64"}>>;
  list(root?:string,options?:ResourceOptions):Promise<ResourcePage>;
  search(root?:string,options?:ResourceOptions):Promise<ResourcePage>;
  searchText(keyword:string,options?:{root?:string;limit?:number}):Promise<ResourceText>;
  /** Omit expectedVersion to create. Use the read version to replace. */
  write(items:Batch<ResourceWrite>):Promise<ResourceReceipt>;
  createDirectory(items:Batch<string|ResourcePath>):Promise<ResourceReceipt>;
  copy(items:Batch<ResourceTransfer>):Promise<ResourceReceipt>;
  move(items:Batch<ResourceTransfer>):Promise<ResourceReceipt>;
  /** Files and empty directories only. Use stat for the directory version. */
  remove(items:Batch<ResourceRemove>):Promise<ResourceReceipt>;
  importAttachment(items:Batch<string|ResourcePath>):Promise<ResourceReceipt>;
  /** Only IDs imported by this tool invocation, saved to new project paths. */
  exportAttachment(items:Batch<ResourceExport>):Promise<ResourceReceipt>;
}
export interface ToolContext extends Context { readonly resources: Resources }
export type ToolHandler = (ctx:ToolContext,args:Record<string,unknown>)=>unknown;
export type Shortcut = {
  id:string; label:string; key:string; mode?:string; control?:boolean; shift?:boolean;
  alt?:boolean; category?:string; categoryLabel?:string; description?:string;
};
type Values = {bool:boolean, string:string, double:number, int64:bigint};
type Value = Values[keyof Values];
type Scope = "application" | "project";
export type SettingField = {
  [T in keyof Values]: {id:string,section:string,label:string,description?:string,scope?:Scope,
    type:T,default:Values[T],choices?:Array<{value:Values[T],label:string}>}
}[keyof Values];
export type SettingRequest = {key:string,scope:string,generation:string,requestId:string,expectedRevision?:unknown} &
  ({op:"read"} | {op:"write",value:Value} | {op:"reset",default:Value});
export type SettingResult = {value:Value,revision?:unknown};
export interface Settings {
  sections:Array<{id:string,label:string,order?:number,scope?:Scope,view?:string}>;
  fields?:SettingField[];
  pages?:Array<{id:string,html:string}>;
  run?(ctx:Context,request:SettingRequest):SettingResult|Promise<SettingResult>;
}
export interface Plugin {
  settings?:Settings;
  id:string;
  enable?(directory:string,language:Language):void|Promise<void>;
  /** After enable and on host language changes. Update local UI state only. */
  onLanguageChanged?(state:Language):void|Promise<void>;
  disable?():void|Promise<void>;
  methods?:Record<string, Handler>;
  tasks?:Record<string, Handler>;
  tools?:Record<string,{description:string,schema:object,projectOnly?:boolean,capabilityQuery?:boolean,recommendOnReference?:boolean,pageEntries?:string[],run:ToolHandler}>;
  commands?:Record<string,{label:string,slot?:string,projectOnly?:boolean,run:Handler}>;
  views?:Array<{id:string,label:string,html:string,launch?:{description?:string,path?:"none"|"optional"|"required",extensions?:string[],payload?:string},shortcuts?:Shortcut[],queries?:string[],events?:string[],projectOnly?:boolean}>;
  objects?:{roots:object,types:object};
  object?(ctx:Context,request:Record<string,unknown>,bytes:Uint8Array):Packet|Promise<Packet>;
}
