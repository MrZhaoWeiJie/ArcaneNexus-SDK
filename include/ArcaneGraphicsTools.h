#ifndef ARCANE_GRAPHICS_TOOLS_H
#define ARCANE_GRAPHICS_TOOLS_H
#include "ArcanePageControl.h"
#include "ArcaneResources.h"
#ifdef __cplusplus
extern "C" {
#endif
#define ARCANE_GRAPHICS_TOOLS_V1 "arcane.graphics.tools/1"
#define ARCANE_GRAPHICS_TOOLS_ABI 1u

/* Borrowed for one worker invocation. All callbacks are synchronous, including
   reply. publish is present only on a write grant. It commits the exact source
   and compiled bytes under the issuing turn, with version and path checks.
   observe imports one PNG into the current scope and returns its asset ID.
   Neither operation lets the plugin manufacture a file or attachment receipt. */
typedef struct ArcaneGraphicsWorker {
    uint32_t size,abi;
    const ArcanePageAccess* pages;
    const ArcaneResources* resources;
    void* context;
    void (ARCANE_PLUGIN_CALL *publish)(void*,const char* path,const void* source,size_t source_size,
        const uint8_t* output,size_t output_size,const char* suffix,const char* directory,void*,ArcaneWebReply);
    void (ARCANE_PLUGIN_CALL *observe)(void*,const char* name,const void* png,size_t length,void*,ArcaneWebReply);
} ArcaneGraphicsWorker;

/* open returns one immutable catalog per registered scope. declarations_json
   is a borrowed array of {name,description,writes,fields,...}. Fields use
   string, uint and bool. Info returns availability/context from in-memory
   data only. Invoke receives validated JSON and replies {status,content}.
   Destroy runs in the creating module after the last admitted call. */
typedef struct ArcaneGraphicsScope {
    uint32_t size,abi;
    void* context;
    const char* declarations_json;
    void (ARCANE_PLUGIN_CALL *info)(void*,const char* name,void*,ArcaneWebReply);
    void (ARCANE_PLUGIN_CALL *invoke)(void*,const char* name,const ArcaneGraphicsWorker*,
        const char* args_json,void*,ArcaneWebReply);
    void (ARCANE_PLUGIN_CALL *destroy)(void*);
} ArcaneGraphicsScope;

/* Script objects share this activation's viewport state with tools. Binary
   data is an owned copy on receipt. Freeze rejects new draws without waiting.
   Keep the module loaded until all scopes have drained and idle is nonzero. */
typedef struct ArcaneGraphicsTools {
    uint32_t size,abi;
    void* context;
    const char* objects_json;
    int32_t (ARCANE_PLUGIN_CALL *open)(void*,const char* scope,ArcaneGraphicsScope*);
    void (ARCANE_PLUGIN_CALL *object)(void*,const ArcaneGraphicsWorker*,const ArcaneObjectPacket*,
        void*,ArcaneObjectReply);
    void (ARCANE_PLUGIN_CALL *freeze)(void*);
    int32_t (ARCANE_PLUGIN_CALL *idle)(void*);
} ArcaneGraphicsTools;
#ifdef __cplusplus
}
#endif
#endif
