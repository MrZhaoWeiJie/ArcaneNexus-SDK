#ifndef ARCANE_EDITOR_H
#define ARCANE_EDITOR_H

#include "ArcanePlugin.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Optional language client for a file handler published by this activation.
   Activation and client handles are opaque. All text is NUL-terminated UTF-8.
   Calls never transfer ownership of buffers and never propagate exceptions. */
#define ARCANE_PLUGIN_EDITOR_V1 "arcane.editor/1"
#define ARCANE_EDITOR_ABI 1u

enum {
    /* The host supplies the enabled languageServers array, never page input. */
    ARCANE_EDITOR_CONFIGURE = 1,
    /* An editor LSP message, including $/cancelRequest. */
    ARCANE_EDITOR_SEND = 2,
    /* One mounted Stage document. open {uri,language,version,text}, then
       edit {version,changes}, saved {version} or lsp {rpc}, selected by type.
       The provider translates these to its service protocol. */
    ARCANE_EDITOR_DOCUMENT = 3
};

typedef struct ArcaneEditorEvents {
    uint32_t size, abi;
    void* context;
    /* Worker callbacks. Copy before returning, never block on the UI.
       emit carries JSON replies, diagnostics and service status. */
    void (ARCANE_PLUGIN_CALL *emit)(void*, const char* json);
    void (ARCANE_PLUGIN_CALL *log)(void*, const char* event, const char* result);
} ArcaneEditorEvents;

typedef struct ArcaneEditor {
    uint32_t size, abi;
    void* context;
    /* Immutable for this activation. On Windows, declare one source handler,
       files[] (names under Web/ including index.html), uiPrefix, automationId,
       uiKeys[], localeInit {locale:script} (only before first navigation in
       this local viewer) and actions [{id,action,label?,automationId?}].
       Labeled actions appear in the toolbar.
       Stage supplies languageServers [{command,args}].
       Declarations never grant permission to execute a command. */
    const char* window_json;
    /* Synchronous, potentially concurrent. Reply exactly once with JSON or
       a UTF-8 error. describe returns {language,available}. available denotes
       platform access, not successful process startup. The file URI decoder
       returns a JSON absolute path string. The host must still resolve and
       authorize it in the mounted workspace before opening or revealing it. */
    void (ARCANE_PLUGIN_CALL *describe)(void* context, const char* relative_path,
        const char* fallback_language, const char* providers_json, void* sink, ArcaneWebReply reply);
    void (ARCANE_PLUGIN_CALL *local_path)(void* context, const char* uri, void* sink, ArcaneWebReply reply);
    /* One client per authorized project stream. Copy events on success.
       The host keeps their context alive through close. On failure leave
       *client null, with no outstanding callbacks. */
    int32_t (ARCANE_PLUGIN_CALL *open)(void* context, const char* project_root,
        const ArcaneEditorEvents* events, void** client);
    /* Serialized per client. Reply synchronously with JSON null on admission
       or a UTF-8 error. Results arrive independently through events.emit. */
    void (ARCANE_PLUGIN_CALL *post)(void* client, uint32_t operation, const char* json,
        void* sink, ArcaneWebReply reply);
    /* Idempotent nonblocking cancellation. May overlap an admitted post.
       Once posts have returned, close once off UI and callback threads.
       Close drains callbacks and releases this plugin's client allocation. */
    void (ARCANE_PLUGIN_CALL *stop)(void* client);
    void (ARCANE_PLUGIN_CALL *close)(void* client);
} ArcaneEditor;

#ifdef __cplusplus
}
#endif
#endif
