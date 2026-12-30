#ifndef ARCANE_PAGE_CONTROL_H
#define ARCANE_PAGE_CONTROL_H

#include "ArcaneObjects.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Optional companion to arcane.page.native/1. Existing page structs are
   unchanged. The host assigns identities. Every attachment has a fresh
   mount, even after moving the same tab to another window. */
#define ARCANE_PLUGIN_PAGE_CONTROL_V1 "arcane.page.control/1"
#define ARCANE_PAGE_CONTROL_ABI 1u
enum {
    ARCANE_PAGE_MOUNTED=1, ARCANE_PAGE_STATE=2, ARCANE_PAGE_PINNED=3,
    ARCANE_PAGE_TAKEOVER=4, ARCANE_PAGE_UNMOUNTED=5, ARCANE_PAGE_CLOSED=6,
    ARCANE_PAGE_REVOKED=7, ARCANE_PAGE_ACTIVATED=8
};

typedef struct ArcanePageIdentity {
    uint32_t size, abi;
    const char *plugin_id, *generation, *scope, *owner_session, *type, *instance, *mount;
} ArcanePageIdentity;

/* One operation, one exact mount. All fields are borrowed for invoke.
   For async work retain once during invoke, copy *only* this function table,
   and release once after the last callback. Never retain the UI object.
   valid is a hint. Call dispatch exactly once just before the side effect.
   valid returns nonzero while live. Other int32_t calls return ARCANE_PLUGIN_OK on success.
   A rejected dispatch must not run. Complete once with a JSON object
   containing boolean ok. The host copies the reply and rejects late replies.
   Revoking a dispatched write without a receipt gives action_applied:null
   and retry_action:false. Cancellation never implies a rollback.
   These callbacks may be called from a worker and never enter the page UI.
   Keep idle() false until all plugin code and delegates have returned. */
typedef struct ArcanePageGrant {
    uint32_t size, abi;
    void* context;
    uint64_t request;
    int32_t writes;
    int32_t (ARCANE_PLUGIN_CALL *retain)(void*);
    void (ARCANE_PLUGIN_CALL *release)(void*);
    int32_t (ARCANE_PLUGIN_CALL *valid)(void*);
    int32_t (ARCANE_PLUGIN_CALL *dispatch)(void*);
    int32_t (ARCANE_PLUGIN_CALL *complete)(void*, const char* result_json);
} ArcanePageGrant;

/* UI thread only. state receives borrowed JSON snapshots. unmounted revokes
   the exact mount, closed ends the logical instance. lifecycle may receive a
   null page when the old UI has already detached. Invoke is optional and
   still requires page.agent opt-in. Return OK after taking responsibility
   for a reply. No exception may escape a callback. */
typedef struct ArcanePageControl {
    uint32_t size, abi;
    void* context;
    void (ARCANE_PLUGIN_CALL *lifecycle)(void*, void* page, const ArcanePageIdentity*,
        uint32_t event, const char* state_json);
    int32_t (ARCANE_PLUGIN_CALL *invoke)(void*, void* page, const ArcanePageIdentity*,
        const ArcanePageGrant*, const char* operation, const char* payload_json);
} ArcanePageControl;

/* A worker borrows this capability only for its admitted call. Scope, owner,
   source and generation cannot be selected by input JSON. request accepts
   list/open/close for this provider. begin admits one live page at a time.
   The host invokes signal on cancellation or takeover; only set local
   stop state there. end detaches the signal before returning. */
typedef void (ARCANE_PLUGIN_CALL *ArcanePageSignal)(void*);
typedef struct ArcanePageAccess {
    uint32_t size, abi;
    void* context;
    const char *plugin_id, *generation, *scope, *session, *parent;
    int32_t (ARCANE_PLUGIN_CALL *listen)(void*, void* receiver, ArcanePageSignal);
    void (ARCANE_PLUGIN_CALL *request)(void*, const char* request_json, void* sink, ArcaneObjectReply);
    int32_t (ARCANE_PLUGIN_CALL *begin)(void*, const char* instance, int32_t writes,
        void* receiver, ArcanePageSignal, void* sink, ArcaneObjectReply);
    void (ARCANE_PLUGIN_CALL *end)(void*);
} ArcanePageAccess;
#ifdef __cplusplus
}
#endif
#endif
