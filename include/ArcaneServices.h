#ifndef ARCANE_SERVICES_H
#define ARCANE_SERVICES_H

#include "ArcanePlugin.h"

#define ARCANE_PLUGIN_SERVICES_V1 "arcane.plugin.services/1"
#define ARCANE_HOST_SERVICES_V1 "arcane.host.services/1"
#define ARCANE_PLUGIN_SERVICE_CLIENT_V1 "arcane.plugin.service-client/1"

/* Query ARCANE_PLUGIN_SERVICES_V1 on the provider after entry. Tables and IDs
   remain immutable and provider-owned through destroy. Each service ID includes
   its ABI version (e.g. "vendor.service/1"). A collision rejects the entire
   activation. The provider declares the table's actual size in bytes. */
typedef struct ArcaneServiceDescriptor {
    const char* id;
    uint32_t size;
    const void* api;
} ArcaneServiceDescriptor;

typedef struct ArcanePluginServices {
    uint32_t size;
    uint32_t count;
    const ArcaneServiceDescriptor* services;
} ArcanePluginServices;

/* Each successful acquisition owns exactly one reference. Do not shallow-copy
   ownership. Keep it until all in-flight calls, objects, returned buffers and
   callbacks from this provider have been disposed of. On freeze active returns
   zero: stop work and release promptly. Cleanup calls are still safe until
   release. Never retain an API pointer across release or a new activation. */
typedef struct ArcaneServiceLease {
    void* handle;
    const void* api;
    uint64_t generation;
    int32_t (ARCANE_PLUGIN_CALL *active)(void* handle);
    void (ARCANE_PLUGIN_CALL *release)(void* handle);
} ArcaneServiceLease;

/* Query ARCANE_HOST_SERVICES_V1 on host->query. The table lives as long as the
   host. Calls are thread-safe. expectedGeneration=0 selects the current provider.
   An unavailable, stale or undersized service clears out and returns FAILED.
   Long operations must observe active, including while waiting for new work. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneServiceVisitor)(void*, const char* provider, uint64_t generation);
typedef struct ArcaneHostServices {
    uint32_t size;
    int32_t (ARCANE_PLUGIN_CALL *acquire)(const char* id, uint32_t minSize,
        uint64_t expectedGeneration, ArcaneServiceLease* out);
    /* Enumeration copies a point-in-time snapshot, then visits outside the
       registry lock. Borrowed name valid during visit only. Recheck both
       provider and generation on acquisition. Ambiguity never selects by order. */
    int32_t (ARCANE_PLUGIN_CALL *acquireFrom)(const char*, uint32_t, uint64_t, const char*, ArcaneServiceLease*);
    int32_t (ARCANE_PLUGIN_CALL *enumerate)(const char*, uint32_t, void*, ArcaneServiceVisitor);
    /* project is a host-issued scope ID, not a new access grant. An explicit
       provider overrides settings. Ambiguous/unavailable returns FAILED. */
    int32_t (ARCANE_PLUGIN_CALL *acquireIn)(const char* id, uint32_t minSize, uint64_t expectedGeneration,
        const char* project, const char* provider, ArcaneServiceLease* out);
} ArcaneHostServices;

/* Optional plugin interface for cached leases and private background work.
   Both methods run on the controller and must return promptly without throwing.
   A service withdrawal names the retiring ID and its generation. Ignore
   unrelated IDs. A NULL ID means this client itself is freezing: cancel every
   job and drop every cached lease. After that signal no further notifications
   are delivered. idle must return zero while any client-owned work can
   execute plugin code, including while releasing borrowed provider objects.
   Never wait for destroy() to return a lease. Start asynchronous work only
   after activation; failed entry/activation must roll back synchronously. */
typedef struct ArcaneServiceClient {
    uint32_t size;
    void* context;
    void (ARCANE_PLUGIN_CALL *withdraw)(void*, const char* id, uint64_t generation);
    int32_t (ARCANE_PLUGIN_CALL *idle)(void*);
} ArcaneServiceClient;

#endif
