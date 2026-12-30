#ifndef ARCANE_ASSET_PREVIEW_H
#define ARCANE_ASSET_PREVIEW_H
#include "ArcanePlugin.h"

#define ARCANE_PLUGIN_ASSET_PREVIEW_V1 "arcane.asset.preview/1"
#define ARCANE_PLUGIN_WINUI_ASSETS_V1 "arcane.winui.assets/1"

#ifdef __cplusplus
extern "C" {
#endif

enum {
    ARCANE_ASSET_PREPARE = 1,
    ARCANE_ASSET_POSTER = 2
};

/* Optional companion to arcane.file.handlers/1 for the host's image, video
   and audio adapters. Markdown and HTML adapters only need the declaration.
   PREPARE image borrows one snapshot and its display path. All other requests
   borrow an authorized local path and the exact service generation captured
   at dispatch. Do not reopen a snapshot, switch providers or retain inputs. */
typedef struct ArcaneAssetPreviewRequest {
    uint32_t size, operation;
    const char* adapter;
    const char* path;
    const uint8_t* bytes;
    size_t length;
    uint64_t generation;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *cancelled)(void* context);
} ArcaneAssetPreviewRequest;

/* Reply exactly once before returning. On failure supply only error.
   PREPARE returns {"fingerprint":string} plus an image data URI for an
   image, or {"durationUs":integer,"width":integer,"height":integer} for
   audio/video. POSTER returns {} plus a PNG data URI, or {"peaks":[0..1]}
   for audio. The large URI travels outside JSON to avoid escaping and
   parsing a second copy. All output pointers expire when reply returns. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneAssetPreviewReply)(void* sink, const char* json,
    const char* image_uri, const char* error);

/* generation is a non-blocking catalog query. Zero means the optional media
   service is unavailable. Image PREPARE remains usable without it. request
   runs synchronously on a worker, may run concurrently for separate files,
   and must poll cancellation including during decoding. The immutable table
   and context are borrowed for the activation. No exceptions cross this ABI. */
typedef struct ArcaneAssetPreview {
    uint32_t size;
    void* context;
    uint64_t (ARCANE_PLUGIN_CALL *generation)(void* context);
    void (ARCANE_PLUGIN_CALL *request)(void* context, const ArcaneAssetPreviewRequest* input,
        void* sink, ArcaneAssetPreviewReply reply);
} ArcaneAssetPreview;

/* Windows adapter for plugins which compose the built-in player, Markdown,
   WebView and selection services with their own WinUI controls. The same
   activation must expose arcane.file.handlers/1. Use the platform's
   IInspectable ABI only. Controls are borrowed during a synchronous
   request/reply. Take a COM reference before keeping a control. Input
   data, JSON and output strings are borrowed only during their calls. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneWinUIAssetReply)(void* sink, const char* json,
    void* control, const char* error);

/* UI thread, from mount to destroy. Copy the table, never retain its context
   after destroy. Each call replies once before returning. The operation is
   request.op. A non-null retain result must be paired with release on any
   thread. It guards delayed native code only, never access to a retired host.
   Do not pass file paths, scopes, provider identities or recipients to call.
   The host resolves these from its own active view.

   Additional request fields are listed in parentheses. The reply supplies
   {} on success unless a JSON value or a returned control is listed.
   active -> bool, text(key) -> localized string, status(message),
   show(scroll) + FrameworkElement mounts the view. The boolean selects the
   host's text surface. zoom(step: -1/0/1) -> current text zoom percentage.
   icon(glyph,key) -> Button, label(text,style) -> TextBlock, style + Button,
   spacing(key) + StackPanel, brush(key) -> Brush, badge(index) -> Button.
   image.load + Image starts reading the current file. The image event
   returns {error,version}. media.open starts the built-in player.
   media.control(action,value) -> {loading,playing,ms,durationMs,rate}.
   markdown + bytes (UTF-8) -> RichTextBlock. selectable(label) + that
   RichTextBlock -> ScrollViewer. web.own + WebView2 -> workspace profile
   directory. Check web.active -> bool after asynchronous initialization.
   web.selection(location,excerpt,payload,menu,x?,y?) submits a selection.
   tool(kind) selects arrow, rectangle or "" to exit. mark.begin(sequence,
   anchor) fixes a draft. mark.commit(sequence,kind,points,version,x,y)
   + FrameworkElement and PNG bytes shows the editor. The closed event
   returns {sequence}. points are four normalized coordinates [x0,y0,x1,y1].
   mark.edit(id) + Button reopens a saved mark. mark.reveal asks the host to
   show its snapshot if the current image no longer matches. */
typedef struct ArcaneWinUIAssetHost {
    uint32_t size;
    void* context;
    void* window;
    void (ARCANE_PLUGIN_CALL *call)(void* context, const char* request, void* control,
        const uint8_t* bytes, size_t length, void* sink, ArcaneWinUIAssetReply reply);
    void* (ARCANE_PLUGIN_CALL *retain)(void* context);
    void (ARCANE_PLUGIN_CALL *release)(void* lease);
} ArcaneWinUIAssetHost;

/* Controller: match a display name without I/O. Return an immutable adapter
   name (image/video/audio/markdown/html), or NULL if unsupported. Report
   optional glyphs as [{kind,order,path,color}] in attachments_json. idle
   returns zero while any delegates or asynchronous plugin code can still
   execute. UI: state_json is {kind,managed,discuss,tool,marks}. managed
   indicates a read-only asset. discuss indicates a recipient. Each mark
   contains {id,kind,version,points,badge} with badge zero for a jump target
   outside the draft. mount returns a plugin-owned instance or NULL. Dispatch events
   open, refresh, text, agent, image and closed to that instance. The text
   input is decoded UTF-8, all other events contain JSON. Reply synchronously
   once with JSON or an error. The host destroys every successful mount once.
   All entry points must contain exceptions. */
typedef struct ArcaneWinUIAssets {
    uint32_t size;
    void* context;
    const char* attachments_json;
    const char* (ARCANE_PLUGIN_CALL *match)(void* context, const char* name, int32_t web_view_available);
    void* (ARCANE_PLUGIN_CALL *mount)(void* context, const ArcaneWinUIAssetHost* host, const char* state_json);
    void (ARCANE_PLUGIN_CALL *event)(void* instance, const char* name, const char* input,
        size_t length, void* sink, ArcaneWebReply reply);
    ArcanePluginDestroy destroy;
    int32_t (ARCANE_PLUGIN_CALL *idle)(void* context);
} ArcaneWinUIAssets;

#ifdef __cplusplus
}
#endif
#endif
