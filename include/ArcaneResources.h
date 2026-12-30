#ifndef ARCANE_RESOURCES_H
#define ARCANE_RESOURCES_H

#include "ArcaneTools.h"

#define ARCANE_RESOURCES_V1 "arcane.resources/1"
#define ARCANE_RESOURCES_ABI 1u

#ifdef __cplusplus
extern "C" {
#endif

/* Synchronous, invoking worker only. Inputs and results are borrowed
   during their respective calls. Copy before returning, never retain a table,
   pointer or callback. No scope ID or absolute path is accepted as authority.
   query: UTF-8 JSON request and response. Errors in an item stay in that item.
   A host may admit mutations on an authorized tool call. Page reads and
   capability probes have no such grant. Check each ordered result before
   proceeding. Never retry a submitted batch on a lost response.
   read: one project-relative path, original bytes and matching version.
   An unsuccessful request may pass a diagnostic to the receiver with error
   non-null. Never throw across a callback or assume a terminator on data. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneResourceResult)(void* context, const char* error,
    const char* data, size_t length, const char* version);
typedef struct ArcaneResources {
    uint32_t size, abi;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *query)(void*, const char* json, void*, ArcaneResourceResult);
    int32_t (ARCANE_PLUGIN_CALL *read)(void*, const char* path, void*, ArcaneResourceResult);
} ArcaneResources;

/* Optional tail after the frozen ArcaneToolCall prefix. Old hosts and workers
   can pass just that prefix. Use the helper, never assume a tail is present. */
typedef struct ArcaneToolCallWithQueries {
    ArcaneToolCall call;
    ArcanePluginQuery query;
} ArcaneToolCallWithQueries;

static inline const ArcaneResources* arcane_tool_resources(const ArcaneToolCall* call)
{
    if (!call || call->size < sizeof(ArcaneToolCallWithQueries)) return NULL;
    const ArcaneToolCallWithQueries* ext = (const ArcaneToolCallWithQueries*)call;
    if (!ext->query) return NULL;
    const ArcaneResources* api = (const ArcaneResources*)ext->query(call->context, ARCANE_RESOURCES_V1);
    return api && api->size >= sizeof(*api) && api->abi == ARCANE_RESOURCES_ABI &&
        api->query && api->read ? api : NULL;
}

#ifdef __cplusplus
}
#endif
#endif
