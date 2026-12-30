#pragma once
#include "ArcaneFileHandlers.h"
#include <cstring>
#include <string>

namespace arcane::sdk
{
// Describe owns its string until the synchronous copy completes.
template<auto Describe>
ArcaneFileHandlers const* FileHandlers() noexcept
{
    static const ArcaneFileHandlers table{sizeof(ArcaneFileHandlers),nullptr,
        [](void*,int32_t web,void* sink,ArcaneFileHandlersReply reply) noexcept -> int32_t {
            if (!reply) return ARCANE_PLUGIN_FAILED;
            try {
                auto json=Describe(web!=0);
                if (json.find('\0')!=std::string::npos) return ARCANE_PLUGIN_FAILED;
                reply(sink,json.c_str());
                return ARCANE_PLUGIN_OK;
            } catch (...) { return ARCANE_PLUGIN_FAILED; }
        }};
    return &table;
}
}
