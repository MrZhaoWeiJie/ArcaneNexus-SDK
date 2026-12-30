#ifndef ARCANE_NATIVE_PAGES_H
#define ARCANE_NATIVE_PAGES_H
#include "ArcanePlugin.h"

/* Optional in-process workbench tabs. Entry ABI and page ABI are independent.
   V1 structs are frozen. Check the known prefix, ignore larger trailing data.
   All strings are NUL-terminated UTF-8. No allocator, exception or C++ type
   crosses this boundary. Only the owning UI thread may touch a page. */
#define ARCANE_PLUGIN_NATIVE_PAGES_V1 "arcane.page.native/1"
#define ARCANE_NATIVE_PAGE_ABI 1u
#define ARCANE_NATIVE_WINUI 1u
#define ARCANE_NATIVE_ARKUI 2u

#ifdef __cplusplus
extern "C" {
#endif

/* Borrowed through page destruction. post copies a JSON request during the
   call, after the initial state event and before teardown. OK means accepted,
   not committed. Request an asynchronous selection reply with a string id.
   Never pass the context between instances, store it after destroy, or wait. */
typedef struct ArcaneNativePageHost {
    uint32_t size, abi;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *post)(void* context, const char* request_json);
} ArcaneNativePageHost;

/* The snapshot and all strings expire on return from open. handler is empty
   for a workbench tab. The host assigns all identities, including type. */
typedef struct ArcaneNativePageOpen {
    uint32_t size, abi;
    const char* type;
    const char* instance;
    const char* scope;
    const char* owner_session;
    const char* handler;
    uint32_t payload_version;
    const char* payload_json;
} ArcaneNativePageOpen;

/* Host presets size and abi. On success return one unattached root borrowed
   from instance: WinUI UIElement as IInspectable*, or ArkUI_NodeHandle.
   event borrows JSON until return. For "locate", OK means actually located.
   After detaching, host calls destroy once on this UI thread, including on
   attachment failure. Revoke delegates and dispose the plugin's own objects.
   On open failure the plugin must release its partial objects itself. */
typedef struct ArcaneNativePage {
    uint32_t size, abi;
    void* instance;
    void* root;
    int32_t (ARCANE_PLUGIN_CALL *event)(void* instance, const char* event_json);
    ArcanePluginDestroy destroy;
} ArcaneNativePage;

/* Query on the controller. Keep the table, context and declaration array
   immutable until module teardown. Each page declares a local id and label.
   idle runs on the controller after withdrawal. Return zero while any native
   code can still run (including delayed WinRT delegate destruction). */
typedef struct ArcaneNativePages {
    uint32_t size, abi;
    uint32_t platform;
    const char* declarations_json;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *open)(void* context, const ArcaneNativePageHost* host,
        const ArcaneNativePageOpen* input, ArcaneNativePage* page);
    int32_t (ARCANE_PLUGIN_CALL *idle)(void* context);
} ArcaneNativePages;

#ifdef __cplusplus
}
#endif
#endif
