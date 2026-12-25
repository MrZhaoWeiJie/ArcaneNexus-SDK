#include <ArcanePlugin.hpp>
#include <ArcaneTools.h>
#include <charconv>
#include <cstdio>
#include <mutex>
#include <string_view>

namespace
{
struct Route { int batch; const char* queue; const char* receipt; };
constexpr Route Routes[] = {
    {7319, "Orchid-7", "RX-4PT9"},
    {2064, "Cobalt-2", "RV-2QN6"}
};

// The host validates and compacts this single-integer object. For richer
// arguments and nonliteral output strings use your application's JSON library.
bool ReadBatch(std::string_view input, int& batch) noexcept
{
    constexpr std::string_view prefix = R"({"batch":)";
    if (input.size() != prefix.size() + 5 || input.substr(0, prefix.size()) != prefix ||
        input.back() != '}') return false;
    const char* end = input.data() + input.size() - 1;
    auto parsed = std::from_chars(input.data() + prefix.size(), end, batch);
    return parsed.ec == std::errc{} && parsed.ptr == end && batch >= 1000;
}

int32_t Lookup(arcane::sdk::LanguageSnapshot const& language, const ArcaneToolCall* call)
{
    if (!call || call->size < sizeof(*call) || !call->projectPath || !call->argumentsJson ||
        !call->cancelled || !call->progress || !call->reply) return ARCANE_PLUGIN_FAILED;
    if (call->cancelled(call->context)) return ARCANE_TOOL_CANCELLED;
    int batch{};
    if (!ReadBatch(call->argumentsJson, batch))
    {
        call->reply(call->context, language.Text("example.render.routes.Invalid").c_str());
        return ARCANE_TOOL_INVALID_ARGUMENTS;
    }
    if (call->progress(call->context, language.Text("example.render.routes.Lookup").c_str()) != ARCANE_PLUGIN_OK)
        return ARCANE_PLUGIN_FAILED;
    for (auto const& row : Routes)
    {
        if (call->cancelled(call->context)) return ARCANE_TOOL_CANCELLED;
        if (row.batch != batch) continue;
        char result[128];
        int length = std::snprintf(result, sizeof(result),
            R"({"batch":%d,"queue":"%s","receipt":"%s"})", row.batch, row.queue, row.receipt);
        if (length <= 0 || static_cast<std::size_t>(length) >= sizeof(result))
        {
            call->reply(call->context, language.Text("example.render.routes.Receipt").c_str());
            return ARCANE_PLUGIN_FAILED;
        }
        return call->reply(call->context, result);
    }
    call->reply(call->context, language.Text("example.render.routes.Missing").c_str());
    return ARCANE_PLUGIN_FAILED;
}

class RenderRoutes final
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
        try { return Lookup(*static_cast<RenderRoutes*>(context)->Current(), call); }
        catch (...) { return ARCANE_PLUGIN_FAILED; }
    }

    // The first sentence is visible to an Agent searching by task. Keep units
    // and constraints in the schema. Never put a receipt in the description.
    ArcanePluginTool tool_{
        "lookup_render_queue",
        "按渲染批次查询渲染队列和签收码。只查本地示例台账，不提交或更改渲染任务。",
        R"({"type":"object","properties":{"batch":{"type":"integer","description":"四位渲染批次号","minimum":1000,"maximum":9999}},"required":["batch"],"additionalProperties":false})",
        ARCANE_TOOL_PROJECT_ONLY, this, Invoke
    };
    ArcanePluginTools table_{sizeof(ArcanePluginTools), 1, &tool_};
public:
    explicit RenderRoutes(ArcaneHostApi const&) {}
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
    return arcane::sdk::PublishInstance<RenderRoutes>(host, plugin, "example.render.routes");
}
