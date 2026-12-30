#include "../Cpp/Palette.h"
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Microsoft.UI.Xaml.Controls.Primitives.h>
#include <winrt/Microsoft.UI.Composition.h>
#include <winrt/Microsoft.UI.Xaml.Controls.h>
#include <winrt/Microsoft.UI.Xaml.Hosting.h>
#include <winrt/Windows.Data.Json.h>
#include <winrt/Windows.UI.h>

namespace
{
using namespace winrt;
using namespace Microsoft::UI::Xaml;
using namespace Microsoft::UI::Xaml::Controls;
using Windows::Data::Json::JsonObject;
constexpr char Id[] = "example.hello.native";

// A borrowed COM identity is the only platform object sent across the ABI.
// Keep our reference until the host has removed the element from its parent.
class ColorPage final : public hello::Palette
{
    Grid root_;
    Windows::Foundation::IInspectable identity_{root_.as<Windows::Foundation::IInspectable>()};
    TextBlock title_, status_;
    Microsoft::UI::Composition::CompositionColorBrush brush_{nullptr};
    Button::Click_revoker toggle_, annotate_;
    void Draw() override
    {
        brush_.Color(warm_ ? Windows::UI::Color{255,255,136,68} : Windows::UI::Color{255,51,102,255});
        title_.Text(L"Hello ArcaneNexus   "+to_hstring(Hex()));
        status_.Text(L"");
    }
public:
    ColorPage(ArcaneNativePageHost const& host, ArcaneNativePageOpen const& input) : Palette(host,input)
    {
        StackPanel column;
        column.Spacing(16);
        column.HorizontalAlignment(HorizontalAlignment::Center);
        column.VerticalAlignment(VerticalAlignment::Center);
        root_.Children().Append(column);
        title_.FontSize(24);
        column.Children().Append(title_);
        if (file_) return;
        warm_=JsonObject::Parse(to_hstring(input.payload_json)).GetNamedBoolean(L"warm",false);
        Grid surface;
        surface.Width(300);
        surface.Height(152);
        column.Children().Append(surface);
        using Hosting::ElementCompositionPreview;
        auto compositor=ElementCompositionPreview::GetElementVisual(surface).Compositor();
        auto swatch=compositor.CreateSpriteVisual();
        swatch.RelativeSizeAdjustment({1,1});
        brush_=compositor.CreateColorBrush();
        swatch.Brush(brush_);
        ElementCompositionPreview::SetElementChildVisual(surface,swatch);
        StackPanel actions;
        actions.Orientation(Orientation::Horizontal);
        actions.Spacing(10);
        Button toggle, annotate;
        toggle.Content(box_value(L"切换颜色"));
        annotate.Content(box_value(L"批注这个颜色"));
        toggle_=toggle.Click(auto_revoke,[this](auto const&,auto const&) {
            if (!Select(!warm_)) status_.Text(L"页面已失效");
        });
        annotate_=annotate.Click(auto_revoke,[this](auto const&,auto const&) {
            if (!Annotate()) status_.Text(L"请先选择会话");
        });
        actions.Children().Append(toggle);
        actions.Children().Append(annotate);
        column.Children().Append(actions);
        column.Children().Append(status_);
        Draw();
    }
    void* Root() const { return get_abi(identity_); }
    static std::string HexArgument(char const* json)
    {
        JsonObject value{nullptr};
        if (!JsonObject::TryParse(to_hstring(json),value)) return {};
        return to_string(value.GetNamedString(L"hex",L""));
    }
    bool Event(char const* json)
    {
        auto event=JsonObject::Parse(to_hstring(json));
        auto type=event.GetNamedString(L"type");
        if (type==L"state") return State(event.GetNamedBoolean(L"active"));
        if (type==L"agent") {
            auto args=event.GetNamedObject(L"payload",nullptr);
            return Agent(static_cast<std::uint64_t>(event.GetNamedNumber(L"request")),
                to_string(event.GetNamedString(L"operation")),args ? to_string(args.GetNamedString(L"hex",L"")) : "");
        }
        if (type==L"invoke") return Invoke(to_string(event.GetNamedString(L"command")));
        if (type==L"locate") {
            auto note=event.GetNamedObject(L"selection");
            auto value=note.GetNamedObject(L"payload");
            return Locate(to_string(note.GetNamedString(L"anchor")),value.GetNamedNumber(L"version"),
                to_string(value.GetNamedString(L"hex")));
        }
        if (type==L"reply") {
            if (file_) title_.Text(event.HasKey(L"error") ? event.GetNamedString(L"error") :
                event.GetNamedObject(L"result").GetNamedString(L"data"));
            else status_.Text(event.HasKey(L"error") ? L"批注未送达" : L"已加入会话草稿");
        }
        return true;
    }
};

void const* ARCANE_PLUGIN_CALL Query(void*,char const* name) noexcept
{
    if (name && std::string_view(name)==ARCANE_PLUGIN_PAGE_CONTROL_V1) return hello::Control<ColorPage>();
    static ArcaneNativePages const table{sizeof(ArcaneNativePages),ARCANE_NATIVE_PAGE_ABI,
        ARCANE_NATIVE_WINUI,hello::Pages,nullptr,arcane::sdk::OpenNativePage<ColorPage>,
        [](void*) noexcept -> int32_t { clear_factory_cache(); return !get_module_lock(); }};
    return name && std::string_view(name)==ARCANE_PLUGIN_NATIVE_PAGES_V1 ? &table : nullptr;
}
}
ARCANE_PLUGIN_ENTRY
{
    return arcane::sdk::Publish(host,plugin,Id,Query);
}
