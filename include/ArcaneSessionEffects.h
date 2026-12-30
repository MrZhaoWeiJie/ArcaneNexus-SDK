#ifndef ARCANE_SESSION_EFFECTS_H
#define ARCANE_SESSION_EFFECTS_H
#include "ArcanePlugin.h"

/* Optional in-process session presentation. The plugin owns all compilation,
   graphics resources and caches. No transcript, file grant or device crosses
   this boundary. V1 tables are immutable; ignore unknown trailing data. */
#define ARCANE_PLUGIN_SESSION_EFFECTS_V1 "arcane.session.effects/1"
#define ARCANE_SESSION_EFFECTS_ABI 1u
#define ARCANE_SESSION_WINUI 1u
#define ARCANE_SESSION_RGBA8 2u
#define ARCANE_EFFECT_BACKGROUND 0u
#define ARCANE_EFFECT_REVEAL 1u
#define ARCANE_EFFECT_RENDER_QUEUE 1u
#define ARCANE_EFFECT_UI_QUEUE 2u
#define ARCANE_EFFECT_PRESENTING 1u
#define ARCANE_EFFECT_NEEDS_FRAMES 2u

#ifdef __cplusplus
extern "C" {
#endif

typedef void (ARCANE_PLUGIN_CALL *ArcaneEffectTask)(void* task);

/* One borrowed host per layer. Valid during layer callbacks and any tasks
   posted through this table, through destruction of the task. A valid post
   transfers ownership even on rejection. The host calls run at most once,
   then destroy exactly once, including cancelled/rejected tasks. No blocking.
   Only WINUI provides post. RENDER_QUEUE is serial; UI_QUEUE targets this
   window. During shutdown only enqueue final render-lane cleanup. Log stable
   event/result codes only. Scope is optional and never grants file access. */
typedef struct ArcaneSessionEffectHost {
    uint32_t size, abi;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *post)(void* context, uint32_t lane, void* task,
        ArcaneEffectTask run, ArcanePluginDestroy destroy);
    void (ARCANE_PLUGIN_CALL *log)(void* context, int32_t level, const char* event,
        const char* result, const char* scope);
} ArcaneSessionEffectHost;

/* Display values only. values[0..5] are activity, extents, ink, region rect,
   motion and reading column. WINUI receives DIPs, scale and canvas RGB.
   RGBA8 receives the exact target pixel size. Borrowed for render only. */
typedef struct ArcaneSessionFrame {
    uint32_t size, abi;
    uint64_t region;
    uint32_t pixel_width, pixel_height;
    float width_dip, height_dip, raster_scale, seconds;
    float canvas_rgb[3];
    float values[6][4];
} ArcaneSessionFrame;

/* open returns a plugin-owned layer. On failure leave *layer null. close is
   called once for each successful open. prepare receives a borrowed UTF-8
   program (counted bytes) on a source change. render is asynchronous on
   WINUI (rgba=null, bytes=0) and synchronous on RGBA8 (fill all bytes with
   tightly packed top-down RGBA8). Diagnostic text is UTF-8, plugin-owned
   through the next layer call. All operations including close run on the
   UI thread for WINUI or on the serial render queue for RGBA8. No exceptions
   may escape. idle runs on the controller after withdrawal; return zero
   while private code, callbacks or deferred destruction can still execute.
   WINUI additionally implements bind/status/bitmap/suspend. grid is a
   borrowed WinUI Grid ABI pointer, bitmap returns a borrowed WriteableBitmap
   ABI pointer or null. Copy the reference before returning to the UI loop.
   draw_rect, if non-null, receives four floats from the completed frame.
   suspend revokes pending display without waiting. No DLL allocator crosses. */
typedef struct ArcaneSessionEffects {
    uint32_t size, abi;
    uint32_t transport;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *open)(void* context, const ArcaneSessionEffectHost* host,
        uint32_t kind, void** layer);
    ArcanePluginDestroy close;
    int32_t (ARCANE_PLUGIN_CALL *prepare)(void* layer, const char* source, size_t length,
        const char* scope, uint32_t opaque_canvas);
    int32_t (ARCANE_PLUGIN_CALL *render)(void* layer, const ArcaneSessionFrame* frame,
        uint8_t* rgba, size_t bytes);
    const char* (ARCANE_PLUGIN_CALL *diagnostic)(void* layer);
    int32_t (ARCANE_PLUGIN_CALL *idle)(void* context);
    int32_t (ARCANE_PLUGIN_CALL *bind)(void* layer, void* grid);
    uint32_t (ARCANE_PLUGIN_CALL *status)(void* layer);
    void* (ARCANE_PLUGIN_CALL *bitmap)(void* layer, uint64_t region, float* draw_rect);
    void (ARCANE_PLUGIN_CALL *suspend)(void* layer);
} ArcaneSessionEffects;

static inline int ArcaneSessionEffectsCompatible(const ArcaneSessionEffects* api, uint32_t transport)
{
    if (!api || api->size < sizeof(*api) || api->abi != ARCANE_SESSION_EFFECTS_ABI ||
        api->transport != transport || !api->open || !api->close || !api->prepare ||
        !api->render || !api->diagnostic || !api->idle) return 0;
    if (transport == ARCANE_SESSION_WINUI)
        return api->bind && api->status && api->bitmap && api->suspend;
    return transport == ARCANE_SESSION_RGBA8;
}

#ifdef __cplusplus
}
#endif
#endif
