#include <ArcanePlugin.hpp>

// Compiled with the installed public C++ SDK. Only the C host sees the table.
class PageKeys
{
    ArcanePageShortcuts keys_ = arcane::sdk::PageShortcuts(*this,
        R"([{"id":"next","label":"Next","page":"inspection.details","mode":"read","key":"F8"}])");
    ArcanePluginSettings settings_ = arcane::sdk::Settings(*this,
        R"({"sections":[{"id":"general","label":"General"}],"fields":[{"id":"n","label":"Index","section":"general","type":"int64","default":"9223372036854775807"}]})");
public:
    std::string Setting(std::string_view request, std::string_view context)
    {
        // These tests send the same compact JSON fixtures through the C table
        // and the worker. No JSON library is needed to consume the SDK.
        if (request.find("throws") != request.npos || context.empty() ||
            request.find(R"("key":"n")") == request.npos ||
            request.find(R"("expectedRevision":"stale")") != request.npos) throw 1;
        if (request.find(R"("op":"read")") != request.npos)
            return R"({"value":"9223372036854775807","revision":"v1"})";
        if (request.find(R"("op":"write")") != request.npos &&
            request.find(R"("value":"-9223372036854775808")") != request.npos &&
            request.find(R"("expectedRevision":"v1")") != request.npos)
            return R"({"value":"-9223372036854775808","revision":"v2"})";
        if (request.find(R"("op":"reset")") != request.npos &&
            request.find(R"("default":"9223372036854775807")") != request.npos &&
            request.find(R"("expectedRevision":"v2")") != request.npos)
            return R"({"value":"9223372036854775807","revision":"v3"})";
        throw 1;
    }
    explicit PageKeys(ArcaneHostApi const&) {}
    void const* Query(std::string_view name) const noexcept
    {
        if (name == ARCANE_PLUGIN_SETTINGS_V1) return &settings_;
        return name == ARCANE_PLUGIN_SHORTCUTS_V1 ? &keys_ : nullptr;
    }
    bool InvokeShortcut(std::string_view name, std::string_view context)
    {
        if (name == "throws") throw 1;
        return name == "next" && context == R"({"instance":"tab.2","mode":"read"})";
    }
};

ARCANE_PLUGIN_ENTRY
{
    return arcane::sdk::PublishInstance<PageKeys>(host, plugin, "test.page.keys");
}
