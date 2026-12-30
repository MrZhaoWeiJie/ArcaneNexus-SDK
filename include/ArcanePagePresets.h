#ifndef ARCANE_PAGE_PRESETS_H
#define ARCANE_PAGE_PRESETS_H
#include "ArcanePlugin.h"

/* Optional in-process tab presets for an existing page factory. The host
   copies this immutable UTF-8 JSON array on the controller during enable.
   Each row has a package-local id, a registered full type, label, and
   optional object payload, labelKey, icon, glyph and automation. Each id
   identifies an entry, not an instance. The host assigns the owner, scope,
   instance, and generation. Presets cannot supply a grant or replace the
   factory's file associations, launch validation or operation policy. */
#define ARCANE_PLUGIN_PAGE_PRESETS_V1 "arcane.page.presets/1"
typedef struct ArcanePagePresets {
    uint32_t size;
    const char* declarations_json;
} ArcanePagePresets;
#endif
