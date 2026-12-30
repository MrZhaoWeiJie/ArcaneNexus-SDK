#ifndef ARCANE_FILE_HANDLERS_H
#define ARCANE_FILE_HANDLERS_H
#include "ArcanePlugin.h"

#define ARCANE_PLUGIN_FILE_HANDLERS_V1 "arcane.file.handlers/1"

#ifdef __cplusplus
extern "C" {
#endif
/* Optional alternative to static manifest fileHandlers. Discovery does not
   call the plugin. During activation, describe reports a JSON array of
   {id,name,page,extensions,project?,asset?,attachment?}. Only project
   defaults to true. page belongs to this plugin. An optional adapter,
   attachmentKind or webEntry selects a presentation provided by the same
   activation. This grants no access to files. No decoding or window creation.
   Call reply exactly once before returning OK. All pointers except the table
   and its context expire at return. No exception may cross the boundary. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneFileHandlersReply)(void* sink, const char* json);
typedef struct ArcaneFileHandlers {
    uint32_t size;
    void* context;
    int32_t (ARCANE_PLUGIN_CALL *describe)(void* context, int32_t web_view_available,
        void* sink, ArcaneFileHandlersReply reply);
} ArcaneFileHandlers;
#ifdef __cplusplus
}
#endif
#endif
