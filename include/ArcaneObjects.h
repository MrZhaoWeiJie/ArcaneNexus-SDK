#ifndef ARCANE_OBJECTS_H
#define ARCANE_OBJECTS_H
#include "ArcaneServices.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Publish <manifest id>.objects/1 through ARCANE_PLUGIN_SERVICES_V1.
   All strings are UTF-8 JSON. Only the binary sidecar may contain zeroes.
   The service table and description remain immutable through destruction. */
#define ARCANE_OBJECT_SERVICE_SUFFIX ".objects/1"

typedef struct ArcaneObjectPacket {
    const char* json;
    const void* bytes;
    uint64_t length;
} ArcaneObjectPacket;

/* Called exactly once before invoke returns. On failure set error, on success
   set value. The receiver copies both buffers before returning. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneObjectReply)(void* sink,
    const ArcaneObjectPacket* value, const char* error);

/* Borrowed for a synchronous worker invocation only. Nested calls use the
   same project and lifetime. Never retain these pointers or enter the caller
   recursively. Long operations must observe cancelled(). */
typedef struct ArcaneObjectContext {
    void* state;
    int32_t (ARCANE_PLUGIN_CALL *cancelled)(void* state);
    void (ARCANE_PLUGIN_CALL *call)(void* state, const ArcaneObjectPacket* request,
        void* sink, ArcaneObjectReply reply);
} ArcaneObjectContext;

typedef struct ArcaneObjectService {
    uint32_t size;
    const char* description;
    void* instance;
    /* Providers own handles under request.run until finish or deactivation.
       Different runs can execute concurrently. Never throw across this ABI. */
    void (ARCANE_PLUGIN_CALL *invoke)(void* instance, const ArcaneObjectContext* context,
        const ArcaneObjectPacket* request, void* sink, ArcaneObjectReply reply);
} ArcaneObjectService;

#ifdef __cplusplus
}
#endif
#endif
