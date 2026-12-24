#include <ArcanePlugin.hpp>
#include <cstring>

// This is a Help menu command. For an Agent-callable C++ calculation see
// examples/ShotDelivery/ShotCount.cpp and the matching MCP tool schema.
// Tables and command context live until the host calls destroy. Never wait for
// I/O here: commands run on the window dispatcher.
class Hello
{
    ArcaneHostApi const& host_;
    ArcanePluginCommand command_{"example.sdk.hello.greet", "SDK Hello", this, Greet};
    ArcanePluginCommands commands_{sizeof(ArcanePluginCommands), 1, &command_};

    static int32_t ARCANE_PLUGIN_CALL Greet(void* instance) noexcept
    {
        auto const& host = static_cast<Hello*>(instance)->host_;
        if (host.log) host.log(host.context, ARCANE_PLUGIN_INFO, "example.greet", "ok");
        return ARCANE_PLUGIN_OK;
    }
public:
    explicit Hello(ArcaneHostApi const& host) : host_(host) {}
    void const* Query(char const* key) const noexcept
    {
        return key && std::strcmp(key, ARCANE_PLUGIN_COMMANDS_V1) == 0 ? &commands_ : nullptr;
    }
};

ARCANE_PLUGIN_ENTRY
{
    return arcane::sdk::PublishInstance<Hello>(host, plugin, "example.sdk.hello");
}
