#ifndef ARCANE_GRAPHICS_H
#define ARCANE_GRAPHICS_H
#include "ArcaneResources.h"

#ifdef __cplusplus
extern "C" {
#endif
#define ARCANE_PLUGIN_GRAPHICS_V1 "arcane.graphics/1"
#define ARCANE_GRAPHICS_ABI 1u
#define ARCANE_GRAPHICS_WINUI 1u
#define ARCANE_GRAPHICS_STAGE 2u

/* Synchronous calls borrow all arguments for the duration of invoke. Strings
   are UTF-8. A reply supplies one JSON value, optional bytes and a borrowed
   Windows IInspectable*, or only an error. Copy / AddRef before returning.
   No C++ objects, graphics devices or renderer handles are transferred. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneGraphicsReply)(void*,const char* json,
    const uint8_t* bytes,size_t length,void* control,const char* error);
typedef void (ARCANE_PLUGIN_CALL *ArcaneGraphicsJob)(void*);
typedef struct ArcaneGraphicsCall {
    uint32_t size;
    const char* json;
    const uint8_t* bytes;
    size_t length;
    void* control;
    const ArcaneResources* resources;
    void* cancel;
    /* Register one cancellation listener, or clear with NULL before return.
       Clearing drains an in-flight signal. NULL watch means no cancellation. */
    void (ARCANE_PLUGIN_CALL *watch)(void*,void* listener,ArcaneGraphicsJob signal);
} ArcaneGraphicsCall;
typedef void (ARCANE_PLUGIN_CALL *ArcaneGraphicsInvoke)(void*,const ArcaneGraphicsCall*,
    void* sink,ArcaneGraphicsReply reply);

/* Copy this table and acquire a separate context before retaining it. Pair
   every successful retain with release after the last job. Neither callback
   extends permission to use a withdrawn window or project.
   post submits one graphics job to the serial device lane.
   On OK the receiver invokes the job exactly once. The sender frees its own
   captures in the callback. There is no synchronous UI wait. The host keeps
   the activation image loaded through the last callback. The platform call
   uses only the authority of the bound activation, viewport and workspace. */
typedef struct ArcaneGraphicsHost {
    uint32_t size,abi;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *post)(void*,void* job,ArcaneGraphicsJob run);
    ArcaneGraphicsInvoke invoke;
    /* Stateless label lookup on the Windows UI thread, before navigation
       and on language changes. No script or arbitrary code execution. */
    void (ARCANE_PLUGIN_CALL *text)(const char* key,void* sink,ArcaneWebReply reply);
    void* (ARCANE_PLUGIN_CALL *retain)(void*);
    ArcanePluginDestroy release;
} ArcaneGraphicsHost;

/* Controller calls activate once, passing a host valid through revoke and
   drain. Copies the returned JSON description. Windows calls invoke on the
   window dispatcher for mounts, state, file viewers and close. Stage invokes
   viewport operations on a worker and lifecycle on the controller. revoke
   cancels new work without waiting. Poll idle before unloading the image. */
typedef struct ArcaneGraphics {
    uint32_t size,abi,platform;
    void* context;
    void (ARCANE_PLUGIN_CALL *activate)(void*,const ArcaneGraphicsHost*,void* sink,ArcaneWebReply reply);
    ArcaneGraphicsInvoke invoke;
    void (ARCANE_PLUGIN_CALL *revoke)(void*);
    int32_t (ARCANE_PLUGIN_CALL *idle)(void*);
    /* Optional Windows startup declaration. Must match the manifest. */
    const char* standalone_option;
    const char* standalone_directory;
} ArcaneGraphics;

#ifdef __cplusplus
}
#endif
#endif
