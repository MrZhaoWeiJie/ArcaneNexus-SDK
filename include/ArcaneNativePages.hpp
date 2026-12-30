#pragma once
#include "ArcaneNativePages.h"
#include <memory>

// This helper is instantiated in the plugin. Page owns its root and callbacks.
// Its constructor may copy the host pointer, but never the input pointers.
namespace arcane::sdk
{
template<class Page>
int32_t ARCANE_PLUGIN_CALL OpenNativePage(void*, ArcaneNativePageHost const* host,
    ArcaneNativePageOpen const* input, ArcaneNativePage* output) noexcept
{
    if (!host || host->size < sizeof(*host) || host->abi != ARCANE_NATIVE_PAGE_ABI || !host->post ||
        !input || input->size < sizeof(*input) || input->abi != ARCANE_NATIVE_PAGE_ABI ||
        !output || output->size < sizeof(*output) || output->abi != ARCANE_NATIVE_PAGE_ABI)
        return ARCANE_PLUGIN_INCOMPATIBLE;
    try
    {
        auto page = std::make_unique<Page>(*host, *input);
        auto root = page->Root();
        if (!root) return ARCANE_PLUGIN_FAILED;
        *output = {sizeof(*output), ARCANE_NATIVE_PAGE_ABI, page.get(), root,
            [](void* object, char const* message) noexcept -> int32_t {
                try { return static_cast<Page*>(object)->Event(message) ? ARCANE_PLUGIN_OK : ARCANE_PLUGIN_FAILED; }
                catch (...) { return ARCANE_PLUGIN_FAILED; }
            },
            [](void* object) noexcept { delete static_cast<Page*>(object); }};
        page.release();
        return ARCANE_PLUGIN_OK;
    }
    catch (...) { return ARCANE_PLUGIN_FAILED; }
}
}
