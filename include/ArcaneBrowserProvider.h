#ifndef ARCANE_BROWSER_PROVIDER_H
#define ARCANE_BROWSER_PROVIDER_H
#include "ArcaneBrowserTabs.h"
#include "ArcanePageControl.h"

#ifdef __cplusplus
extern "C" {
#endif

#define ARCANE_BROWSER_PROVIDER_V1 "arcane.browser.provider/1"
#define ARCANE_BROWSER_PROVIDER_ABI 1u

/* Borrowed on a worker for one admitted tool call. The host fixes the
   caller, target and connection. command takes a JSON page operation for
   that target, or {method,arguments} in a script. The reply contains
   metadata and optional PNG bytes. Recheck authorization on every dispatch.
   listen(signal) links cancellation to plugin-local work until listen(NULL)
   returns. The signal can run on another thread and must only request stop.
   cancel_script also accepts a timer thread; it stops the current nested
   script operation only. All remaining callbacks are synchronous. */
typedef struct ArcaneBrowserOperator {
    uint32_t size, abi;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *listen)(void*, void* receiver, ArcanePageSignal signal);
    int32_t (ARCANE_PLUGIN_CALL *guidance_pending)(void*);
    void (ARCANE_PLUGIN_CALL *progress)(void*, const char* text);
    void (ARCANE_PLUGIN_CALL *command)(void*, const char* request_json, void* sink, ArcaneObjectReply reply);
    void (ARCANE_PLUGIN_CALL *cancel_script)(void*);
} ArcaneBrowserOperator;

/* A trusted in-process browser provider returns this immutable table for
   ARCANE_BROWSER_PROVIDER_V1. tools_json maps the standard browser tool IDs
   to their UTF-8 descriptions. One open/close pair owns one scope's sequence
   continuations. The host holds the activation until all calls and close
   finish. Independent workers may invoke the same scope concurrently.
   project_script is the stateless adapter returned by arcane_browser_script
   during activation, or NULL on a host without application scripts.
   Read-only transforms (schema, singleInput, expression, exception,
   project, evaluationIds, merge, taskNote) can omit both scope and worker.
   Commands (send, wait, ready, evidence, sequence, begin, end, entries,
   script) use only their borrowed worker. observed invalidates stale plans.
   Request and result are UTF-8 JSON with an optional binary sidecar. Send
   exactly one reply before returning. Never retain input, callback or result
   buffers. Never raise through the C boundary.

   The input to each worker method is an object with target and, for
   timed operations, timeout in milliseconds. target identifies the
   host-admitted tab_id, document_id, frame_id, frame_url, scope and caller.
   Dispatch page commands with tab_id, document_id, operation, element_id,
   value, dx and dy. Optional point and destination are [x,y] in CSS pixels.
   The first command of send runs the original host request exactly once.
   A send with view=auto/full/compact returns {page,raw}, where raw is null
   unless the host asked to cache a complete observation. Ordinary sends
   return the page result directly. begin and sequence return baseline
   for end. No retained grant is embedded in a baseline or resume ID.
   script invokes registered methods with a JSON-encoded arguments string.
   Only attachment IDs supplied by this call may appear in its result. */
typedef struct ArcaneBrowserProvider {
    uint32_t size, abi;
    const char* tools_json;
    ArcaneBrowserScriptInvoke project_script;
    void* (ARCANE_PLUGIN_CALL *open)(void);
    void (ARCANE_PLUGIN_CALL *close)(void* scope);
    void (ARCANE_PLUGIN_CALL *invoke)(void* scope, const ArcaneBrowserOperator* worker,
        const char* method, const ArcaneObjectPacket* request, void* sink, ArcaneObjectReply reply);
} ArcaneBrowserProvider;

#ifdef __cplusplus
}
#endif
#endif
