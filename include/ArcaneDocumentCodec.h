#ifndef ARCANE_DOCUMENT_CODEC_H
#define ARCANE_DOCUMENT_CODEC_H

#include "ArcaneObjects.h"
#include "ArcaneResources.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Optional in-process codec for a packaged, managed Web file reader.
   Also publish one file handler via arcane.file.handlers/1. The
   handler owns the extensions, page identity, label and Web entry point.
   The host owns the file version, draft, write decision and cancellation.
   No allocator, exception, platform widget or C++ type crosses the table. */
#define ARCANE_DOCUMENT_CODEC_V1 "arcane.document.codec/1"
#define ARCANE_DOCUMENT_CODEC_ABI 1u

enum {
    /* File bytes + arguments {attachment, editing?, dark?, edits?}. Return
       {writable:bool} in json and the Web reader's UTF-8 model in bytes. */
    ARCANE_DOCUMENT_PREPARE = 1,
    /* Original file bytes or the previous Web model, respectively. Input
       json is the plugin's edits. Return the replacement bytes only. */
    ARCANE_DOCUMENT_APPLY = 2,
    ARCANE_DOCUMENT_ENCODE = 3,
    /* File bytes to a UTF-8 text projection in the binary sidecar. */
    ARCANE_DOCUMENT_TEXT = 4,
    /* Read-only tool {paths, query?, start?, count?} -> ordered JSON. */
    ARCANE_DOCUMENT_READ = 5,
    /* Application object protocol including finish. Release all run-owned
       snapshots on finish, even after project closure. */
    ARCANE_DOCUMENT_OBJECT = 6,
    /* Prepared Web model bytes -> {writable:bool}, without opening a file. */
    ARCANE_DOCUMENT_MODEL_INFO = 7
};

typedef struct ArcaneDocumentCall {
    uint32_t size, operation;
    const char* path;
    const char* destination;
    ArcaneObjectPacket input;
    const ArcaneResources* resources; /* read-only, READ/OBJECT only, null on finish */
    void* cancellation;
    int32_t (ARCANE_PLUGIN_CALL *cancelled)(void*);
} ArcaneDocumentCall;

typedef struct ArcaneDocumentCodec {
    uint32_t size, abi;
    void* instance;
    /* Immutable UTF-8 JSON. capabilities[], reader {name,description,
       paths,query,start,count}, objects (object service description),
       shortcuts[] and optional UI metadata. Lifetime equals this activation. */
    const char* declarations_json;
    /* Synchronous worker only. Calls on different workers may overlap.
       All inputs are borrowed until return. Reply once with a JSON packet
       (use "null" for bytes only), or a UTF-8 error. The receiver copies
       before returning. Poll cancellation before expensive work. */
    void (ARCANE_PLUGIN_CALL *invoke)(void*,const ArcaneDocumentCall*,void*,ArcaneObjectReply);
} ArcaneDocumentCodec;

#ifdef __cplusplus
}
#endif
#endif
