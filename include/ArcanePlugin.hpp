#pragma once

#include "ArcanePlugin.h"
#include "ArcaneServices.h"
#include <map>
#include <memory>
#include <utility>
#include <string_view>
#include <string>
#include <exception>
#include <vector>

namespace arcane::sdk
{
// A plugin-owned value. An operation may keep its own snapshot after a
// switch. The next operation should read the latest one from its instance.
struct LanguageSnapshot
{
    std::string language, locale;
    std::vector<std::string> supported;
    std::map<std::string, std::string, std::less<>> strings;

    std::string Text(std::string_view key, std::string_view fallback = {}) const
    {
        auto it = strings.find(key);
        return it != strings.end() ? it->second : std::string(fallback.empty() ? key : fallback);
    }
};

// Store this table in the plugin instance and return it from Query for
// ARCANE_PLUGIN_LANGUAGE_V1. Owner::LanguageChanged(LanguageSnapshot) receives
// an owned copy. Synchronize publication if background callers also read it.
template<class Owner>
ArcanePluginLanguage Language(Owner& owner) noexcept
{
    return {sizeof(ArcanePluginLanguage), &owner,
        [](void* opaque, ArcaneLanguageView const* view) noexcept -> int32_t {
            if (!opaque || !view || view->size < sizeof(*view) || !view->language || !view->locale ||
                (view->supportedCount && !view->supported) || (view->stringCount && !view->strings))
                return ARCANE_PLUGIN_FAILED;
            try {
                LanguageSnapshot value;
                value.language = view->language;
                value.locale = view->locale;
                for (size_t i = 0; i < view->supportedCount; ++i)
                {
                    if (!view->supported[i]) return ARCANE_PLUGIN_FAILED;
                    value.supported.emplace_back(view->supported[i]);
                }
                for (size_t i = 0; i < view->stringCount; ++i)
                {
                    auto const& pair = view->strings[i];
                    if (!pair.key || !pair.value || !value.strings.emplace(pair.key, pair.value).second)
                        return ARCANE_PLUGIN_FAILED;
                }
                static_cast<Owner*>(opaque)->LanguageChanged(std::move(value));
                return ARCANE_PLUGIN_OK;
            }
            catch (...) { return ARCANE_PLUGIN_FAILED; }
        }};
}

// The controller and the native worker adapt the same resolved JSON value.
// Plugins that consume the C view need no JSON library or host allocator.
template<class Json>
int32_t NotifyLanguage(ArcanePluginLanguage const& api, Json const& state) noexcept
{
    if (api.size < sizeof(api) || !api.changed) return ARCANE_PLUGIN_FAILED;
    try {
        auto const& tags = state.at("supported");
        auto const& values = state.at("strings");
        if (!tags.is_array() || !values.is_object()) return ARCANE_PLUGIN_FAILED;
        auto string = [](Json const& item) { return item.template get_ref<std::string const&>().c_str(); };
        std::vector<char const*> supported;
        std::vector<ArcaneLanguageText> strings;
        supported.reserve(tags.size());
        strings.reserve(values.size());
        for (auto const& tag : tags) supported.push_back(string(tag));
        for (auto it = values.cbegin(); it != values.cend(); ++it)
            strings.push_back({it.key().c_str(), string(it.value())});
        ArcaneLanguageView view{sizeof(ArcaneLanguageView), string(state.at("language")), string(state.at("locale")),
            supported.size(), supported.data(), strings.size(), strings.data()};
        return api.changed(api.context, &view);
    }
    catch (...) { return ARCANE_PLUGIN_FAILED; }
}

// An owning handle is never copied. Destroy plugin-owned objects before the
// lease. Borrow() may only be used until Reset(), including during cleanup.
class ServiceLease final
{
    ArcaneServiceLease lease_{};
public:
    ServiceLease() noexcept = default;
    explicit ServiceLease(ArcaneServiceLease&& raw) noexcept : lease_(std::exchange(raw, {})) {}
    ServiceLease(ServiceLease const&) = delete;
    ServiceLease& operator=(ServiceLease const&) = delete;
    ServiceLease(ServiceLease&& other) noexcept : ServiceLease(std::move(other.lease_)) {}
    ServiceLease& operator=(ServiceLease&& other) noexcept
    {
        if (this != &other) { Reset(); lease_ = std::exchange(other.lease_, {}); }
        return *this;
    }
    ~ServiceLease() noexcept { Reset(); }
    void Reset() noexcept
    {
        auto retired = std::exchange(lease_, {});
        if (retired.handle && retired.release) retired.release(retired.handle);
    }
    bool Active() const noexcept { return lease_.handle && lease_.active && lease_.active(lease_.handle); }
    uint64_t Generation() const noexcept { return lease_.generation; }
    void const* Borrow() const noexcept { return lease_.api; }
};

// Owner::Setting(request,context) returns a UTF-8 result string. The owner
// and the declaration storage outlive all invocations, including shutdown.
template<class Owner>
ArcanePluginSettings Settings(Owner& owner,char const* declarations) noexcept
{
    return {sizeof(ArcanePluginSettings),declarations,&owner,
        [](void* opaque,char const* input,char const* context,void* sink,ArcaneWebReply reply) noexcept {
            try {
                std::string result=static_cast<Owner*>(opaque)->Setting(std::string_view(input),std::string_view(context));
                reply(sink,result.c_str(),nullptr);
            }
            catch (std::exception const& e) { reply(sink,nullptr,e.what()); }
            catch (...) { reply(sink,nullptr,"settings_failed"); }
        }};
}

// The owner and UTF-8 declaration buffer must live through plugin destruction.
// Owner::InvokeShortcut receives borrowed string views and returns true on success.
template<class Owner>
ArcanePageShortcuts PageShortcuts(Owner& owner, char const* declarations) noexcept
{
    return {sizeof(ArcanePageShortcuts), declarations, &owner,
        [](void* value, char const* id, char const* target) noexcept -> int32_t {
            try { return static_cast<Owner*>(value)->InvokeShortcut(std::string_view(id), std::string_view(target))
                    ? ARCANE_PLUGIN_OK : ARCANE_PLUGIN_FAILED; }
            catch (...) { return ARCANE_PLUGIN_FAILED; }
        }};
}

// Stateless tables must live in this module until unload. Neither borrowed ID
// nor table may point to an entry-local buffer.
inline int32_t Publish(ArcaneHostApi const* host, ArcanePluginApi* plugin,
    char const* id, ArcanePluginQuery query) noexcept
{
    if (!ArcanePluginCompatible(host, plugin)) return ARCANE_PLUGIN_INCOMPATIBLE;
    if (!id || !query) return ARCANE_PLUGIN_FAILED;
    *plugin = {sizeof(ArcanePluginApi), ARCANE_PLUGIN_ABI, id, nullptr, query, nullptr};
    return ARCANE_PLUGIN_OK;
}

// Construct and delete T in the same module. T borrows the host until its
// destructor returns and supplies Query(char const*) returning a borrowed table.
// No allocation or exception crosses the SDK boundary.
template<class T, class... Args>
int32_t PublishInstance(ArcaneHostApi const* host, ArcanePluginApi* plugin, char const* id, Args&&... args) noexcept
{
    if (!ArcanePluginCompatible(host, plugin)) return ARCANE_PLUGIN_INCOMPATIBLE;
    if (!id) return ARCANE_PLUGIN_FAILED;
    try
    {
        auto instance = std::make_unique<T>(*host, std::forward<Args>(args)...);
        *plugin = {sizeof(ArcanePluginApi), ARCANE_PLUGIN_ABI, id, instance.release(),
            [](void* value, char const* name) noexcept -> void const* {
                try { return static_cast<T*>(value)->Query(name); }
                catch (...) { return nullptr; }
            },
            [](void* value) noexcept { delete static_cast<T*>(value); }};
        return ARCANE_PLUGIN_OK;
    }
    catch (...) { return ARCANE_PLUGIN_FAILED; }
}
}
