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
  tools?:Record<string,{description:string,schema:object,projectOnly?:boolean,capabilityQuery?:boolean,recommendOnReference?:boolean,pageEntries?:string[],run:Handler}>;
  commands?:Record<string,{label:string,slot?:string,projectOnly?:boolean,run:Handler}>;
  views?:Array<{id:string,label:string,html:string,launch?:{description?:string,path?:"none"|"optional"|"required",extensions?:string[],payload?:string},shortcuts?:Shortcut[],queries?:string[],events?:string[],projectOnly?:boolean}>;
  objects?:{roots:object,types:object};
  object?(ctx:Context,request:Record<string,unknown>,bytes:Uint8Array):Packet|Promise<Packet>;
}
