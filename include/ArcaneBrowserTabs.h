#ifndef ARCANE_BROWSER_TABS_H
#define ARCANE_BROWSER_TABS_H
#include "ArcaneObjects.h"

/* A capability borrowed by the existing application script for one call.
   Possession of a tab ID, a page reference or this header does not grant it.
   There is no process-wide accessor and no script-provided caller identity. */
#define ARCANE_BROWSER_TABS_V1 "arcane.browser.tabs/1"
#define ARCANE_HOST_BROWSER_SCRIPT_V1 "arcane.host.browser-script/1"
#define ARCANE_BROWSER_TABS_ABI 1u
#define ARCANE_BROWSER_READ 1u
#define ARCANE_BROWSER_CAPTURE 2u
#define ARCANE_BROWSER_ACT 3u
#define ARCANE_BROWSER_INSPECT 4u

#ifdef __cplusplus
extern "C" {
#endif

/* The strings are UTF-8. IDs and action names are NUL-terminated. value is
   a counted string, e.g. text to insert. The host never accepts a scope,
   session, profile, connection or child-frame grant in this request.
   READ may omit the document ID. CAPTURE and ACT require the document ID
   returned by an earlier read. INSPECT reads the session's own selection.
   Scroll deltas are CSS pixels. No scripting, navigation or file transfers. */
typedef struct ArcaneBrowserTabAction {
    uint32_t size, abi, method;
    const char* tab_id;
    const char* document_id;
    const char* action;
    const char* element_id;
    const char* value;
    size_t value_length;
    double delta_x, delta_y;
} ArcaneBrowserTabAction;

/* Worker only. All arguments expire when invoke returns. Reply exactly once
   with JSON and optional PNG bytes, or with a diagnostic. The receiver must
   copy both buffers before returning. Preserve action_applied=null and
   retry_action=false. Never retry a gesture on a replacement document. */
typedef struct ArcaneBrowserTabs {
    uint32_t size, abi;
    void* context;
    void (ARCANE_PLUGIN_CALL *invoke)(void* context, const ArcaneBrowserTabAction* action,
        void* sink, ArcaneObjectReply reply);
} ArcaneBrowserTabs;

/* host.query(ARCANE_HOST_BROWSER_SCRIPT_V1) returns a process-lifetime,
   stateless argument adapter. It owns no tab, cannot issue a grant, and can
   only dispatch through the caller's supplied per-call table. The plugin
   may copy invoke during activation, never the host context. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneBrowserScriptInvoke)(const ArcaneBrowserTabs* tabs,
    const ArcaneObjectPacket* request, void* sink, ArcaneObjectReply reply);
typedef struct ArcaneBrowserScriptAdapter {
    uint32_t size, abi;
    ArcaneBrowserScriptInvoke invoke;
} ArcaneBrowserScriptAdapter;

static inline ArcaneBrowserScriptInvoke arcane_browser_script(ArcanePluginQuery query, void* context)
{
    if (!query) return NULL;
    const ArcaneBrowserScriptAdapter* adapter =
        (const ArcaneBrowserScriptAdapter*)query(context, ARCANE_HOST_BROWSER_SCRIPT_V1);
    return adapter && adapter->size >= sizeof(*adapter) && adapter->abi == ARCANE_BROWSER_TABS_ABI
        ? adapter->invoke : NULL;
}

#ifdef __cplusplus
}
#endif
#endif
