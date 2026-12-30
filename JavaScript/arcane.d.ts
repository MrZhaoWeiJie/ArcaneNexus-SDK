/** Ambient types for the JS SDK injected into ArcaneNexus plugin views.
 * Include this file in tsconfig.json. It does not load runtime code.
 */
declare namespace ArcaneNexus {
  type Json = null | boolean | number | string | readonly Json[] | { readonly [name: string]: Json };
  type Args = Record<string, Json>;
  type Unsubscribe = () => void;
  type Listener<T> = (data: T) => void | Promise<void>;
  /** The host UI language and the actual resource locale (empty without resources).
   * Strings are already resolved against this package's default locale. */
  interface Language {
    readonly language:string;
    readonly locale:string;
    readonly supported:readonly string[];
    readonly strings:Readonly<Record<string,string>>;
    text(key:string,fallback?:string):string;
  }

  interface ViewInfo<T = Json> {
    type: string;
    page_instance_id: string;
    entry_id: string;
    scope: string;
    plugin_id: string;
    owner_session: string;
    generation: number;
    version: number;
    data: T;
  }

  interface Project {
    id: string;
    name: string;
  }

  interface PluginInfo {
    id: string;
    name: string;
    version: string;
    state: "disabled" | "enabled";
    runtime: "native" | "native-process" | "python" | "javascript";
    category: string;
    author: string;
    /** Project data path, which may not exist yet. Null in global scope. */
    plugin_path: string | null;
  }

  interface Workspace {
    project: Project | null;
    project_path: string | null;
    plugin_path: string | null;
    plugins: PluginInfo[];
  }

  type ResourcePaths = string | readonly string[];
  type ResourceOptions = { keyword?:string; extensions?:readonly string[];
    kind?:"file"|"directory"|"any"; recursive?:boolean; offset?:number; limit?:number; revision?:number };
  type ResourceResult<T> = {items:Array<{path:string} & (({ok:true} & T) | {ok:false; error:string})>};
  type ResourceStatus = ResourceResult<{exists:boolean;kind:"file"|"directory"|"missing"|"other";bytes?:number;version?:string}>;
  type ResourcePage = {items:Array<{ok:true;path:string;kind:"file"|"directory"}>;
    revision:number; indexing:boolean; needsRefresh:boolean; next:number|null};
  type ResourceTextSearch = {
    matches:Array<{path:string; line:number; column_byte:number; excerpt:string}>;
    path:string; read_scope:"project"; checked_files:number; matched_files:number; read_bytes:number;
    complete:boolean; limited:boolean; limit_reason?:string; next_action?:string;
    skipped_binary_or_large:number;
    skipped:{binary_or_non_utf8:number; unavailable:number; not_regular_file:number};
  };
  interface Resources {
    stat(paths:ResourcePaths):Promise<ResourceStatus>;
    exists(paths:ResourcePaths):Promise<ResourceStatus>;
    read(paths:ResourcePaths, encoding?:"utf8"|"base64"):
        Promise<ResourceResult<{data:string;version:string;encoding:"utf8"|"base64"}>>;
    list(root?:string,options?:ResourceOptions):Promise<ResourcePage>;
    search(root?:string,options?:ResourceOptions):Promise<ResourcePage>;
    /** Case-sensitive, single-line UTF-8 substring search. Line and byte column start at 1. */
    searchText(keyword:string, options?:{root?:string; limit?:number}):Promise<ResourceTextSearch>;
    /** Requires workspace.changed. Re-query after a change. Events carry no paths or content. */
    watch(callback:Listener<{revision:number}>):Promise<Unsubscribe>;
  }
  interface Queries {
    "resource.files": {label: string; directory: boolean}[];
    "session.references": {id: string; scope: string; label: string; archived: boolean}[];
    "plugin.workspace": Workspace;
  }

  interface Progress {
    /** Fraction from 0 to 1, inclusive. */
    progress: number;
    message: string;
  }

  interface TaskOptions {
    onProgress?: Listener<Progress>;
    /** Requests cooperative cancellation for this task only. */
    signal?: AbortSignal;
  }

  interface TaskHandle<T = Json> {
    readonly id: string;
    /** Rejects with AbortError on cancellation and Error on task failure. */
    readonly result: Promise<T>;
    /** Resolves when cancellation is acknowledged. Await result for the outcome. */
    cancel(): Promise<void>;
  }

  interface Selection<T = Json> {
    anchor: string;
    excerpt: string;
    payload: T;
  }
  interface PageShortcut {
    id: string;
    mode: string;
  }
  interface ZoomInput {
    target: "gui" | "content";
    step: -1 | 0 | 1;
    clientX?: number;
    clientY?: number;
  }

  type FileEncoding = "utf8" | "base64";
  type ActionStatus = "completed" | "cancelled" | "failed" | "unsupported";
  interface FileInfo {
    name: string;
    handler: string;
    version: string;
    revision: number;
    dirty: boolean;
    writable: boolean;
    /** Mark managed editable content with data-arcane-file-body. A cleared key has bound=false. */
    bindings: readonly {id: string; key: string; control: boolean; alt: boolean; shift: boolean;
      bound: boolean; original?: {key: string; control: boolean; alt: boolean; shift: boolean}}[];
  }
  interface FileReceipt {type:"commit"; ok:boolean; dirty:boolean; version:string; revision:number}
  interface FilePage {
    /** inspect reports live state and operation help. Use submitDraft for edits. */
    onAgentOperation(callback:(operation:string, payload:Json) =>
      {ok:boolean; [name:string]:Json} | Promise<{ok:boolean; [name:string]:Json}>): Promise<() => Promise<void>>;
    info(): Promise<FileInfo>;
    read(encoding?: FileEncoding): Promise<FileInfo & {data:string}>;
    submitDraft(data:string, revision:number, encoding?:FileEncoding): Promise<FileInfo>;
    setOperations(actions:Record<string, boolean>): Promise<FileInfo>;
    onOperation(callback:(id:string) => void | ActionStatus | Promise<void | ActionStatus>): Promise<Unsubscribe>;
    onCommit(callback:Listener<FileReceipt>): Promise<Unsubscribe>;
    /** Dispatch only. Observe onCommit for the actual file write. */
    run(id:string): Promise<{dispatched:true}>;
  }

  /** Settings page transport. Signed int64 values use decimal strings in the Web UI. */
  interface SettingResult {value:boolean | string | number; revision?:Json}
  interface SDK {
    /** Opt in from an ordinary workbench tab. The returned function revokes the
     * callback. Observe the signal before publishing asynchronous changes. */
    readonly page: {
      onAgentOperation(callback:(operation:string, payload:Json, signal:AbortSignal) =>
        {ok:boolean; [name:string]:Json} | Promise<{ok:boolean; [name:string]:Json}>): Promise<() => Promise<void>>;
    };
    readonly language: {
      current():Promise<Language>;
      /** Called immediately with this plugin's snapshot and after each language change. */
      onChanged(callback:Listener<Language>):Promise<Unsubscribe>;
    };
    readonly settings: {
      read(key:string):Promise<SettingResult>;
      stage(key:string,value:SettingResult["value"],expectedRevision?:Json):Promise<true>;
      discard(key:string):Promise<true>;
      write(key:string,value:SettingResult["value"],expectedRevision?:Json):Promise<SettingResult>;
      reset(key:string,expectedRevision?:Json):Promise<SettingResult>;
    };
    readonly file: FilePage;
    /** Requires resource.query on the project view. Continue with next and the original revision. */
    readonly resources: Resources;
    /** T describes the plugin's own JSON reply. The SDK does not validate its shape. */
    invoke<T = Json>(method: string, args?: Args): Promise<T>;
    /** Queries require an explicit declaration in the Python view. */
    /** Offset belongs to one revision. Restart at zero if the tree changes. */
    query(name: "resource.files", args: {paged: true; offset?: number; revision?: number; limit?: number; filesOnly?: boolean}):
        Promise<{items: Queries["resource.files"]; revision: number; indexing: boolean; needsRefresh: boolean; next: number | null}>;
    query<K extends keyof Queries>(name: K, args?: Args): Promise<Queries[K]>;
    startTask<T = Json>(method: string, args?: Args, options?: TaskOptions): Promise<TaskHandle<T>>;
    /** Listen for Python emit(name, data) on the current page. */
    on<T = Json>(name: string, callback: Listener<T>): Promise<Unsubscribe>;
    readonly view: {
      readonly info: <T = Json>() => Promise<ViewInfo<T>>;
      /** Set this instance's active mode, or "" to use page bindings only. */
      readonly setMode: (mode: string) => void;
      /** Handle the local name declared in plugin.shortcut. */
      readonly onShortcut: (id: string, callback: Listener<PageShortcut>) => Unsubscribe;
      /** Handle GUI + / - / 0 and Ctrl-wheel over [data-arcane-content]. */
      readonly onZoom: (callback: Listener<ZoomInput>) => Unsubscribe;
      /** Submit a JSON snapshot using this page's host-owned identity. */
      /** Replace this live page's Agent-visible JSON. null clears it. */
      readonly publishMetadata: (value: Json) => Promise<boolean>;
      readonly submitSelection: <T = Json>(value: Selection<T>) => Promise<Json>;
      /** First listener also receives the latest early reveal, once. */
      readonly onReveal: <T = Json>(callback: Listener<Selection<T>>) => Unsubscribe;
      /** Updates this tab's restore payload. Version defaults to 1. */
      readonly save: (data: Json, version?: number) => Promise<void>;
    };
    readonly workspace: {
      /** Requires plugin.workspace. Null in global scope. */
      readonly getProject: () => Promise<Project | null>;
      /** Requires workspace.changed in the view's events. */
      readonly onChanged: (callback: Listener<{revision: number}>) => Promise<Unsubscribe>;
    };
    /** Both methods require plugin.workspace. Paths are data, not access grants. */
    readonly paths: {
      readonly getProjectPath: () => Promise<string | null>;
      /** Defaults to this plugin. Missing or ambiguous names reject the request. */
      readonly getPluginPath: (nameOrId?: string) => Promise<string | null>;
    };
    /** Both methods require plugin.workspace. Includes disabled plugins. */
    readonly plugins: {
      readonly list: () => Promise<PluginInfo[]>;
      /** ID takes precedence over exact display name. Ambiguous names reject. */
      readonly exists: (nameOrId: string) => Promise<boolean>;
    };
  }
}

interface Window {
  readonly arcane: Readonly<ArcaneNexus.SDK>;
}
declare const arcane: Readonly<ArcaneNexus.SDK>;
