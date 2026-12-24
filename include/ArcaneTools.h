#ifndef ARCANE_TOOLS_H
#define ARCANE_TOOLS_H

#include "ArcanePlugin.h"

/* Optional query on ArcanePluginApi. Does not change ARCANE_PLUGIN_ABI. */
#define ARCANE_PLUGIN_TOOLS_V1 "arcane.plugin.tools/1"

#ifdef __cplusplus
extern "C" {
#endif

enum {
    ARCANE_TOOL_PROJECT_ONLY = 1u,
    /* Discovery hints only. Neither flag grants access to a page or its data. */
    ARCANE_TOOL_CAPABILITY_QUERY = 2u,
    ARCANE_TOOL_RECOMMEND_ON_REFERENCE = 4u,
    ARCANE_TOOL_KNOWN_FLAGS = ARCANE_TOOL_PROJECT_ONLY | ARCANE_TOOL_CAPABILITY_QUERY |
        ARCANE_TOOL_RECOMMEND_ON_REFERENCE
};

/* Additional invoke results alongside ARCANE_PLUGIN_OK and ARCANE_PLUGIN_FAILED. */
enum {
    ARCANE_TOOL_INVALID_ARGUMENTS = 3,
    ARCANE_TOOL_CANCELLED = 4
};

/* Borrowed for one synchronous invoke on a background worker. Never retain
   pointers or callbacks. Each string is NUL-terminated UTF-8. projectPath is
   the calling project's absolute directory, or NULL for the global scope.
   argumentsJson is a validated, compact JSON object. Only the invoking thread
   may use these callbacks. All callbacks must contain exceptions.

   Poll cancelled during long operations and return ARCANE_TOOL_CANCELLED
   promptly if nonzero. progress accepts short text. Before
   returning OK, call reply exactly once with a JSON value.
   For FAILED or INVALID_ARGUMENTS, supply a nonempty diagnostic instead.
   The host copies text during the callback. progress and reply return
   ARCANE_PLUGIN_OK on acceptance. Stop on failure. */
typedef struct ArcaneToolCall {
    uint32_t size;
    const char* scopeId;
    const char* projectPath;
    const char* sessionId;
    const char* callId;
    const char* argumentsJson;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *cancelled)(void*);
    int32_t (ARCANE_PLUGIN_CALL *progress)(void*, const char* text);
    int32_t (ARCANE_PLUGIN_CALL *reply)(void*, const char* text);
} ArcaneToolCall;

/* Use a stable local name (lowercase ASCII letter, followed by zero or more
   lowercase letters, digits or underscores). The host supplies the public
   name, source identity and permissions. Lead description with
   the task in user vocabulary. inputSchema describes a JSON
   object with typed fields. flags combines ARCANE_TOOL_* bits, or zero.
   Concurrent sessions may invoke the same tool. Synchronize shared state. */
typedef struct ArcanePluginTool {
    const char* name;
    const char* description;
    const char* inputSchema;
    uint32_t flags;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *invoke)(void* context, const ArcaneToolCall* call);
} ArcanePluginTool;

/* The plugin owns this immutable v1 table, its array, strings
   and callbacks until teardown. The host queries it during activation. A bad
   declaration fails activation. Disabling stops new calls and signals active
   workers before teardown. No plugin cleanup is needed for registration. */
typedef struct ArcanePluginTools {
    uint32_t size;
    uint32_t count;
    const ArcanePluginTool* tools;
} ArcanePluginTools;

#ifdef __cplusplus
}
#endif
#endif
