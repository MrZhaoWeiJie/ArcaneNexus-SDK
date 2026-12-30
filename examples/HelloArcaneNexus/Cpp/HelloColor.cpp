#include <ArcanePlugin.hpp>
#include <ArcaneTools.h>
#include <charconv>
#include <cstdio>
#include <mutex>
#include <string_view>

namespace
{
// The host normalizes the declared single-integer argument before invoking the tool.
int32_t Convert(arcane::sdk::LanguageSnapshot const& language, const ArcaneToolCall* call)
{
    if (!call || call->size < sizeof(*call) || !call->projectPath || !call->argumentsJson ||
        !call->cancelled || !call->progress || !call->reply) return ARCANE_PLUGIN_FAILED;
    if (call->cancelled(call->context)) return ARCANE_TOOL_CANCELLED;
    std::string_view input = call->argumentsJson;
    constexpr std::string_view prefix = R"({"rgb":)";
    auto invalid = [&] {
        call->reply(call->context, language.Text("example.hello.cpp.Invalid").c_str());
        return ARCANE_TOOL_INVALID_ARGUMENTS;
    };
    if (input.size() <= prefix.size() + 1 || input.substr(0, prefix.size()) != prefix ||
        input.back() != '}') return invalid();
    unsigned rgb{};
    const char* end = input.data() + input.size() - 1;
    auto parsed = std::from_chars(input.data() + prefix.size(), end, rgb);
    if (parsed.ec != std::errc{} || parsed.ptr != end || rgb > 0xffffff) return invalid();
    if (call->progress(call->context, language.Text("example.hello.cpp.Convert").c_str()) != ARCANE_PLUGIN_OK)
        return ARCANE_PLUGIN_FAILED;
    if (call->cancelled(call->context)) return ARCANE_TOOL_CANCELLED;
    char result[48];
    int length = std::snprintf(result, sizeof(result), R"({"rgb":%u,"hex":"#%06X"})", rgb, rgb);
    if (length <= 0 || static_cast<std::size_t>(length) >= sizeof(result)) return ARCANE_PLUGIN_FAILED;
    return call->reply(call->context, result);
}

class HelloColor final
{
    using Snapshot = arcane::sdk::LanguageSnapshot;
    std::mutex mutex_;
    std::shared_ptr<Snapshot const> current_ = std::make_shared<Snapshot>();
    ArcanePluginLanguage language_ = arcane::sdk::Language(*this);

    // Take one snapshot for this operation. Do not hold a lock while calling
    // progress, cancellation or reply, even if a language switch is pending.
    std::shared_ptr<Snapshot const> Current()
    {
        std::lock_guard<std::mutex> lock(mutex_);
        return current_;
    }

    static int32_t ARCANE_PLUGIN_CALL Invoke(void* context, const ArcaneToolCall* call) noexcept
    {
        try { return Convert(*static_cast<HelloColor*>(context)->Current(), call); }
        catch (...) { return ARCANE_PLUGIN_FAILED; }
    }

    ArcanePluginTool tool_{
        "color_hex", "Convert a 24-bit RGB integer to #RRGGBB.",
        R"({"type":"object","properties":{"rgb":{"type":"integer","minimum":0,"maximum":16777215}},"required":["rgb"],"additionalProperties":false})",
        ARCANE_TOOL_PROJECT_ONLY, this, Invoke
    };
    ArcanePluginTools table_{sizeof(ArcanePluginTools), 1, &tool_};
public:
    explicit HelloColor(ArcaneHostApi const&) {}
    void LanguageChanged(Snapshot value)
    {
        auto next = std::make_shared<Snapshot const>(std::move(value));
        std::lock_guard<std::mutex> lock(mutex_);
        current_.swap(next);
    }
    void const* Query(std::string_view key) const noexcept
    {
        if (key == ARCANE_PLUGIN_LANGUAGE_V1) return &language_;
        return key == ARCANE_PLUGIN_TOOLS_V1 ? &table_ : nullptr;
    }
};
}

ARCANE_PLUGIN_ENTRY
{
    return arcane::sdk::PublishInstance<HelloColor>(host, plugin, "example.hello.cpp");
}
