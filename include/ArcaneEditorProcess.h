#ifndef ARCANE_EDITOR_PROCESS_H
#define ARCANE_EDITOR_PROCESS_H
#include "ArcanePlugin.h"

/* Optional HarmonyOS language-client transport. The application owns the
   existing system and Python launchers. This is not a shell or an Agent tool.
   Only exact, active language-server command/argument tuples are eligible.
   A declaration never substitutes for the platform's permission check. */
#define ARCANE_HOST_EDITOR_PROCESS_V1 "arcane.host.editor.process/1"
#define ARCANE_EDITOR_PROCESS_ABI 1u
#ifdef __cplusplus
extern "C" {
#endif
enum {
    ARCANE_EDITOR_PROCESS_UNSUPPORTED=0,
    ARCANE_EDITOR_PROCESS_DENIED=1,
    ARCANE_EDITOR_PROCESS_READY=2,
    ARCANE_EDITOR_PYTHON_UNAVAILABLE=3
};
typedef int32_t (ARCANE_PLUGIN_CALL *ArcaneEditorProcessStop)(void*);
typedef void (ARCANE_PLUGIN_CALL *ArcaneEditorProcessReply)(void* sink, const void* bytes,
    size_t length, const char* error);

/* host.query returns one borrowed table per activation. Workers only.
   Arguments are UTF-8, args_json is a JSON array. validate performs no I/O.
   open returns an owned stream for an absolute project directory. One
   serialized worker owns the stream until close, including during revocation.
   validate, open, write and read reply once synchronously. Callbacks and
   buffers are borrowed until return. Empty read means no data yet, negative
   timeout_ms means no time limit. No implicit restart or replay. */
typedef struct ArcaneEditorProcessHost {
    uint32_t size, abi;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *access)(void*, const char* command);
    const char* (ARCANE_PLUGIN_CALL *reason)(int32_t access);
    void (ARCANE_PLUGIN_CALL *validate)(void*, const char* command, const char* args_json,
        const char* directory, void* sink, ArcaneEditorProcessReply reply);
    void* (ARCANE_PLUGIN_CALL *open)(void*, const char* command, const char* args_json,
        const char* directory, void* sink, ArcaneEditorProcessReply reply);
    int32_t (ARCANE_PLUGIN_CALL *running)(void* stream);
    void (ARCANE_PLUGIN_CALL *write)(void* stream, const void* bytes, size_t length,
        int64_t timeout_ms, void* sink, ArcaneEditorProcessStop stop, ArcaneEditorProcessReply reply);
    void (ARCANE_PLUGIN_CALL *read)(void* stream, void* sink, ArcaneEditorProcessStop stop,
        ArcaneEditorProcessReply reply);
    ArcanePluginDestroy close;
} ArcaneEditorProcessHost;
#ifdef __cplusplus
}
#endif
#endif
