#include "../Cpp/Palette.h"
#include <arkui/native_interface.h>
#include <arkui/native_node.h>
#include <nlohmann/json.hpp>

namespace
{
using Json=nlohmann::json;
struct Node
{
    ArkUI_NativeNodeAPI_1* api{};
    ArkUI_NodeHandle handle{};
    Node() {
        OH_ArkUI_GetModuleInterface(ARKUI_NATIVE_NODE,ArkUI_NativeNodeAPI_1,api);
        if (!api || !(handle=api->createNode(ARKUI_NODE_TEXT))) throw std::runtime_error("ArkUI is unavailable");
    }
    Node(Node const&)=delete;
    Node& operator=(Node const&)=delete;
    ~Node() { api->disposeNode(handle); }
    void Text(std::string const& text)
    {
        ArkUI_AttributeItem item{};
        item.string=text.c_str();
        if (api->setAttribute(handle,NODE_TEXT_CONTENT,&item)) throw std::runtime_error("Cannot show text");
    }
    void Color(ArkUI_NodeAttributeType field, uint32_t argb)
    {
        ArkUI_NumberValue value{};
        value.u32=argb;
        ArkUI_AttributeItem item{&value,1};
        if (api->setAttribute(handle,field,&item)) throw std::runtime_error("Cannot draw color");
    }
};

class ColorPage final : public hello::Palette
{
    Node node_;
    void Draw() override
    {
        node_.Color(NODE_BACKGROUND_COLOR,warm_ ? 0xFFFF8844u : 0xFF3366FFu);
        node_.Color(NODE_FONT_COLOR,warm_ ? 0xFF151515u : 0xFFFFFFFFu);
        node_.Text(std::string("\n      Hello ArcaneNexus   ")+Hex()+"      \n\n      右键标签切换颜色或批注      \n");
    }
public:
    ColorPage(ArcaneNativePageHost const& host,ArcaneNativePageOpen const& input) : Palette(host,input)
    {
        if (file_) return;
        warm_=Json::parse(input.payload_json).value("warm",false);
        Draw();
    }
    void* Root() const { return node_.handle; }
    static std::string HexArgument(char const* json)
    {
        auto value=Json::parse(json);
        return value.is_object()?value.value("hex",""):std::string{};
    }
    bool Event(char const* json)
    {
        auto event=Json::parse(json);
        auto const& type=event.at("type");
        if (type=="state") return State(event.at("active").get<bool>());
        if (type=="agent") {
            auto const& args=event.at("payload");
            return Agent(event.at("request").get<std::uint64_t>(),event.at("operation").get<std::string>(),
                args.contains("hex") && args.at("hex").is_string() ? args.at("hex").get<std::string>() : "");
        }
        if (type=="invoke") return Invoke(event.at("command").get<std::string>());
        if (type=="locate") {
            auto const& note=event.at("selection");
            auto const& value=note.at("payload");
            return Locate(note.at("anchor").get<std::string>(),value.at("version").get<double>(),
                value.at("hex").get<std::string>());
        }
        if (type=="reply") {
            if (file_) node_.Text(event.contains("error") ? event.at("error").get<std::string>() :
                event.at("result").at("data").get<std::string>());
            else if (event.contains("error")) node_.Text(event.at("error").get<std::string>());
            else node_.Text(std::string("\n      Hello ArcaneNexus   ")+Hex()+"      \n\n      已加入会话草稿      \n");
        }
        return true;
    }
};

void const* ARCANE_PLUGIN_CALL Query(void*,char const* name) noexcept
{
    if (name && std::string_view(name)==ARCANE_PLUGIN_PAGE_CONTROL_V1) return hello::Control<ColorPage>();
    static ArcaneNativePages const table{sizeof(ArcaneNativePages),ARCANE_NATIVE_PAGE_ABI,
        ARCANE_NATIVE_ARKUI,hello::Pages,nullptr,arcane::sdk::OpenNativePage<ColorPage>,
        [](void*) noexcept -> int32_t { return 1; }}; // no deferred callbacks
    return name && std::string_view(name)==ARCANE_PLUGIN_NATIVE_PAGES_V1 ? &table : nullptr;
}
}
ARCANE_PLUGIN_ENTRY
{
    return arcane::sdk::Publish(host,plugin,ARCANE_PACKAGE_ID,Query);
}
