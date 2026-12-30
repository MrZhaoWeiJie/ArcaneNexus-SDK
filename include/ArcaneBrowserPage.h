#ifndef ARCANE_BROWSER_PAGE_H
#define ARCANE_BROWSER_PAGE_H

#include "ArcanePlugin.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Browser page scripts belong to the browser provider. This optional
   in-process table carries no WebView handle, permission or session.
   It is consumed only by the native browser adapter for this activation. */
#define ARCANE_BROWSER_PAGE_V1 "arcane.browser.page/1"
#define ARCANE_BROWSER_PAGE_ABI 1u

/* Exactly one borrowed UTF-8 script or error. Copy before returning. */
typedef void (ARCANE_PLUGIN_CALL *ArcaneBrowserPageReply)(void* sink,
    const char* script, const char* error);

typedef struct ArcaneBrowserPage {
    uint32_t size, abi;
    void* context;
    /* Synchronous, reentrant. Keys "document" and "inspector" are shared.
       WebView2 also uses "input", "links", "zoom". ArkWeb also uses
       "frame", "network", "evaluate". Only "evaluate" accepts an argument,
       a host-authorized expression bound to one document. All other calls
       pass NULL. "inspector" is an initialization script. "links" and
       "zoom" return functions of (external, localExternal) and (percent),
       respectively. "document" implements the browser operation protocol
       (operation, arguments, documentId, expectedUrl, ...). Unknown keys
       fail. Strings and sink are borrowed for this call. The host owns
       tab, frame, document and action authorization. */
    void (ARCANE_PLUGIN_CALL *read)(void* context, const char* key, const char* argument,
        void* sink, ArcaneBrowserPageReply reply);
} ArcaneBrowserPage;

#ifdef __cplusplus
}
#endif
#endif
