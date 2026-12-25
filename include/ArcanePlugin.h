#ifndef ARCANE_PLUGIN_H
#define ARCANE_PLUGIN_H

#include <stddef.h>
#include <stdint.h>

#define ARCANE_PLUGIN_ABI 1u
#define ARCANE_PLUGIN_ENTRY_NAME "ArcanePluginEntry"
#define ARCANE_PLUGIN_COMMANDS_V1 "arcane.commands/1"
#define ARCANE_PLUGIN_SHORTCUTS_V1 "arcane.page.shortcuts/1"
#define ARCANE_PLUGIN_LANGUAGE_V1 "arcane.plugin.language/1"

#if defined(_WIN32)
#define ARCANE_PLUGIN_EXPORT __declspec(dllexport)
#define ARCANE_PLUGIN_CALL __cdecl
#else
#define ARCANE_PLUGIN_EXPORT __attribute__((visibility("default")))
#define ARCANE_PLUGIN_CALL
#endif

#ifdef __cplusplus
#define ARCANE_PLUGIN_LINKAGE extern "C"
extern "C" {
#else
#define ARCANE_PLUGIN_LINKAGE
#endif

enum {
    ARCANE_PLUGIN_OK = 0,
    ARCANE_PLUGIN_INCOMPATIBLE = 1,
    ARCANE_PLUGIN_FAILED = 2
};
enum {
    ARCANE_PLUGIN_INFO = 0,
    ARCANE_PLUGIN_WARNING = 1,
    ARCANE_PLUGIN_ERROR = 2
};

/* ABI v1. All strings are NUL-terminated UTF-8. All functions must contain
   exceptions. A query returns NULL for an unknown interface. Returned tables
   and strings are immutable and owned by the provider until instance teardown. */
typedef const void* (ARCANE_PLUGIN_CALL *ArcanePluginQuery)(void* context, const char* interfaceId);
typedef void (ARCANE_PLUGIN_CALL *ArcanePluginDestroy)(void* instance);
typedef void (ARCANE_PLUGIN_CALL *ArcanePluginLog)(void* context, int32_t level, const char* event, const char* result);

/* The host table is stable from entry through destroy. Optional services can be
   NULL. Log only event and result codes. The host supplies the source identity. */
typedef struct ArcaneHostApi {
    uint32_t size;
    uint32_t abi;
    void* context;
    ArcanePluginQuery query;
    ArcanePluginLog log;
} ArcaneHostApi;

/* The host presets size and abi. On success the module returns a complete table
   with its manifest ID and a query callback. A non-NULL instance requires a
   destroy callback. Entry and destroy run on the host control thread. On entry
   failure the plugin retains ownership and must roll back before returning. */
typedef struct ArcanePluginApi {
    uint32_t size;
    uint32_t abi;
    const char* id;
    void* instance;
    ArcanePluginQuery query;
    ArcanePluginDestroy destroy;
} ArcanePluginApi;

typedef int32_t (ARCANE_PLUGIN_CALL *ArcanePluginEntryFn)(const ArcaneHostApi* host, ArcanePluginApi* plugin);

#define ARCANE_PLUGIN_ENTRY ARCANE_PLUGIN_LINKAGE ARCANE_PLUGIN_EXPORT int32_t ARCANE_PLUGIN_CALL ArcanePluginEntry(const ArcaneHostApi* host, ArcanePluginApi* plugin)

static inline int ArcanePluginCompatible(const ArcaneHostApi* host, const ArcanePluginApi* plugin)
{
    return host && plugin && host->size >= sizeof(ArcaneHostApi) && plugin->size >= sizeof(ArcanePluginApi)
        && host->abi == ARCANE_PLUGIN_ABI && plugin->abi == ARCANE_PLUGIN_ABI;
}

/* Optional ARCANE_PLUGIN_LANGUAGE_V1. The host resolves the manifest's
   localization resources before notifying this activation, initially and on
   UI language changes. language is the host tag, locale the selected resource
   tag. strings includes per-key fallback. Every pointer in this view is
   borrowed for the call only. Copy values needed by concurrent work. */
typedef struct ArcaneLanguageText {
    const char* key;
    const char* value;
} ArcaneLanguageText;

typedef struct ArcaneLanguageView {
    uint32_t size;
    const char* language;
    const char* locale;
    size_t supportedCount;
    const char* const* supported;
    size_t stringCount;
    const ArcaneLanguageText* strings;
} ArcaneLanguageView;

/* The plugin owns this table through destroy. Run on the host control thread
   or in the worker, never directly access UI or wait on it. Return
   ARCANE_PLUGIN_OK after accepting the new snapshot. No exception crosses
   the boundary. No registration remains after the activation is withdrawn. */
typedef struct ArcanePluginLanguage {
    uint32_t size;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *changed)(void* context, const ArcaneLanguageView* view);
} ArcanePluginLanguage;

/* Optional worker Web pages. views_json is a UTF-8 array matching the web
   declaration schema. call runs off the UI thread and borrows every pointer.
   Reply exactly once with a JSON value or error before returning. */
#define ARCANE_PLUGIN_WEB_V1 "arcane.plugin.web/1"
typedef void (ARCANE_PLUGIN_CALL *ArcaneWebReply)(void*, const char* json, const char* error);
typedef struct ArcanePluginWeb {
    uint32_t size;
    const char* views_json;
    void* context;
    void (ARCANE_PLUGIN_CALL *call)(void*, const char* method, const char* args_json,
        const char* context_json, void* sink, ArcaneWebReply reply);
} ArcanePluginWeb;

/* Optional settings for native plugins (both transports). declarations_json
   is a UTF-8 object with sections, fields and optional pages. It and the table
   live through destroy. Each call runs off the UI thread. Inputs are borrowed
   during the call. Reply exactly once before returning, with JSON {value,
   revision?} or an error. The caller copies the reply immediately. No exceptions
   or ownership cross this boundary. Different fields may run concurrently. */
#define ARCANE_PLUGIN_SETTINGS_V1 "arcane.plugin.settings/1"
typedef struct ArcanePluginSettings {
    uint32_t size;
    const char* declarations_json;
    void* context;
    void (ARCANE_PLUGIN_CALL *call)(void* context,const char* request_json,
        const char* context_json,void* sink,ArcaneWebReply reply);
} ArcanePluginSettings;

/* ARCANE_PLUGIN_COMMANDS_V1. A command is a short, nonblocking invocation on the
   window dispatcher. Return ARCANE_PLUGIN_OK on success. The host must hold a
   module lease and verify the active source generation before each invocation. */
typedef struct ArcanePluginCommand {
    const char* id;
    const char* label;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *invoke)(void* context);
} ArcanePluginCommand;

typedef struct ArcanePluginCommands {
    uint32_t size;
    uint32_t count;
    const ArcanePluginCommand* commands;
} ArcanePluginCommands;

/* Optional ARCANE_PLUGIN_SHORTCUTS_V1, valid through destroy.
   commands_json is a UTF-8 JSON array of {id,label,page,mode?,key?,control?,
   alt?,shift?,description?,category?,categoryLabel?}. id and category are local
   names. page is the stable full view type. Empty mode applies to all modes.
   The control thread holds the offering generation while calling invoke once
   per matched press. Both strings are borrowed only until return. target_json
   carries type, instance, scope, source, generation, window and mode. Never
   wait for UI, throw across the ABI or look up the currently selected tab. */
typedef struct ArcanePageShortcuts {
    uint32_t size;
    const char* commands_json;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *invoke)(void* context, const char* id, const char* target_json);
} ArcanePageShortcuts;

#ifdef __cplusplus
}
#endif
#endif
