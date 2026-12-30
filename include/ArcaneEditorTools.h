#ifndef ARCANE_EDITOR_TOOLS_H
#define ARCANE_EDITOR_TOOLS_H
#include "ArcaneResources.h"

#define ARCANE_EDITOR_TOOLS_V1 "arcane.editor.tools/1"
#define ARCANE_EDITOR_TOOLS_ABI 1u
#ifdef __cplusplus
extern "C" {
#endif

enum { ARCANE_EDITOR_QUERY=1, ARCANE_EDITOR_MANAGE=2 };
enum {
    ARCANE_EDITOR_SUCCESS=0, ARCANE_EDITOR_UNAVAILABLE=1, ARCANE_EDITOR_DENIED=2,
    ARCANE_EDITOR_INVALID=3, ARCANE_EDITOR_FAILED=4, ARCANE_EDITOR_CONFLICT=5
};
typedef void (ARCANE_PLUGIN_CALL *ArcaneEditorSignal)(void*);
typedef void (ARCANE_PLUGIN_CALL *ArcaneEditorToolReply)(void*,int32_t status,const char* text);

/* One admitted full-access project worker. No selected-file grants. Management
   is root-session-only. All strings are UTF-8, all pointers borrowed through
   invoke, and all calls synchronous. Never invoke from another thread or retain
   callbacks. The host owns user confirmation and package installation. */
typedef struct ArcaneEditorToolCall {
    uint32_t size,operation;
    const char* arguments_json;
    const char* project_path;
    const ArcaneResources* resources; /* read-only */
    void* context;
    /* Subscribe once, then pass NULL to detach before releasing the signal's
       state. May signal immediately. Only set stop state in this callback. */
    int32_t (ARCANE_PLUGIN_CALL *listen)(void*,void* state,ArcaneEditorSignal);
    void (ARCANE_PLUGIN_CALL *progress)(void*,const char*);
    /* Latest map of provider to JSON declarations. Copy before next call. */
    const char* (ARCANE_PLUGIN_CALL *providers)(void*);
    /* Resolve a visible project file through this grant. Borrowed until
       the next resolve. Returns NULL if missing or access was withdrawn. */
    const char* (ARCANE_PLUGIN_CALL *resolve)(void*,const char* path);
    int32_t (ARCANE_PLUGIN_CALL *confirm)(void*,const char* prompt);
    void (ARCANE_PLUGIN_CALL *install)(void*,const char* server,const char* source,
        void* sink,ArcaneEditorToolReply reply);
} ArcaneEditorToolCall;

/* One table per activation. The host calls configure before opening projects.
   Project handles belong to the plugin. Open, close and invalidate do no I/O.
   Invalidate retires the old provider epoch. Close cancels the project. Both
   may race worker calls. Only after draining does the host call destroy on a
   background thread. Never throw across an ABI callback. */
typedef struct ArcaneEditorTools {
    uint32_t size,abi;
    void* instance;
    /* Immutable query and manage declarations with name, description, action,
       optional argument help, query actions[] and optional manage servers[]. */
    const char* declarations_json;
    int32_t (ARCANE_PLUGIN_CALL *configure)(void*,const char* installation_root);
    void* (ARCANE_PLUGIN_CALL *open)(void*,const char* scope);
    ArcaneEditorSignal invalidate;
    ArcaneEditorSignal close;
    ArcanePluginDestroy destroy;
    /* Project handle, borrowed call, reply target. Reply exactly once. */
    void (ARCANE_PLUGIN_CALL *invoke)(void*,const ArcaneEditorToolCall*,void*,ArcaneEditorToolReply);
} ArcaneEditorTools;
#ifdef __cplusplus
}
#endif
#endif
