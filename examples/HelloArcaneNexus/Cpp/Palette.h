#pragma once
#include <ArcaneNativePages.hpp>
#include <ArcanePageControl.h>
#include <ArcanePlugin.hpp>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>

namespace hello
{
// Shared by both native samples. No UI or C++ object is passed to the host.
inline constexpr char Pages[] = R"([
  {"id":"palette","label":"Hello ArcaneNexus · Native",
   "launch":{"description":"Select a swatch and annotate its RGB value."},
   "menus":[{"command":"toggle","label":"切换颜色"},{"command":"annotate","label":"批注这个颜色"}]},
  {"id":"text","label":"Hello ArcaneNexus · Text"}
])";

class Palette
{
    template<class Page> friend ArcanePageControl const* Control();
    ArcaneNativePageHost const& host_;
    bool announced_{};
protected:
    bool file_, warm_{}, active_{};
    explicit Palette(ArcaneNativePageHost const& host,ArcaneNativePageOpen const& input)
        : host_(host),file_(*input.handler!=0)
    {
        if (!file_ && input.payload_version!=1) throw std::invalid_argument("Unknown palette version");
    }
    char const* Hex() const noexcept { return warm_ ? "#FF8844" : "#3366FF"; }
    bool Post(std::string const& request) const
    { return host_.post(host_.context,request.c_str())==ARCANE_PLUGIN_OK; }
    bool Publish() const
    {
        std::string hex=Hex();
        return Post(R"({"op":"metadata","args":{"hex":")"+hex+R"("}})") &&
            Post(R"({"op":"references","args":[{"kind":"hello.color","title":"Hello ArcaneNexus","location":")"+hex+R"("}]})");
    }
    bool State(bool active)
    {
        active_=active;
        if (!announced_) {
            announced_=file_ ?
                Post(R"({"op":"file.document","id":"source","args":{"op":"read","encoding":"utf8"}})") : Publish();
            // The page remains usable on a host without optional Agent support.
            if (announced_ && !file_) Post(R"({"op":"page.agent","args":{"op":"agent","enabled":true}})");
        }
        return announced_;
    }
    bool Annotate() const
    {
        std::string hex=Hex();
        return active_ && !file_ &&
            Post(R"({"op":"selection","id":"color","args":{"anchor":"RGB","excerpt":")"+hex+
                R"(","payload":{"version":1,"hex":")"+hex+R"("}}})");
    }
    virtual void Draw()=0;
    bool Select(bool warm)
    {
        if (file_) return false;
        warm_=warm;
        Draw();
        return Publish() && Post(warm_ ? R"({"op":"restore","args":{"version":1,"payload":{"warm":true}}})" :
            R"({"op":"restore","args":{"version":1,"payload":{"warm":false}}})");
    }
    bool Locate(std::string_view anchor, double version, std::string_view hex)
    {
        return anchor=="RGB" && version==1 && (hex=="#3366FF" || hex=="#FF8844") && Select(hex=="#FF8844");
    }
    // Hosts without the companion table still send the original agent event.
    bool Agent(std::uint64_t request, std::string_view operation, std::string_view hex,
        ArcanePageGrant const* grant=nullptr)
    {
        if (file_) return false;
        std::string result;
        if (operation=="select") {
            if (hex!="#3366FF" && hex!="#FF8844") result=R"({"ok":false,"error":"unknown_swatch"})";
            else if (grant && (!grant->writes || grant->dispatch(grant->context)!=ARCANE_PLUGIN_OK))
                return false;
            else if (!Select(hex=="#FF8844")) result=R"({"ok":false,"error":"selection_failed"})";
        } else if (operation!="inspect") result=R"({"ok":false,"error":"unknown_operation"})";
        if (result.empty()) result=std::string(R"({"ok":true,"hex":")")+Hex()+
            R"(","operations":{"select":"{hex} selects #3366FF or #FF8844"}})";
        if (grant) return grant->complete(grant->context,result.c_str())==ARCANE_PLUGIN_OK;
        return Post(R"({"op":"page.agent","args":{"op":"agentResult","request":)"+
            std::to_string(request)+R"(,"result":)"+result+"}}");
    }
    bool Invoke(std::string_view command)
    {
        if (command=="toggle") return Select(!warm_);
        return command=="annotate" && Annotate();
    }
};

template<class Page>
ArcanePageControl const* Control()
{
    static ArcanePageControl const api{sizeof(ArcanePageControl),ARCANE_PAGE_CONTROL_ABI,nullptr,
        [](void*,void* page,ArcanePageIdentity const*,uint32_t event,char const*) noexcept {
            if (page && (event==ARCANE_PAGE_CLOSED || event==ARCANE_PAGE_UNMOUNTED || event==ARCANE_PAGE_REVOKED))
                static_cast<Page*>(page)->State(false);
        },
        [](void*,void* page,ArcanePageIdentity const*,ArcanePageGrant const* grant,
            char const* operation,char const* payload) noexcept -> int32_t {
            try {
                if (!page || !grant || grant->size<sizeof(*grant) || grant->abi!=ARCANE_PAGE_CONTROL_ABI ||
                    !grant->valid(grant->context)) return ARCANE_PLUGIN_FAILED;
                auto hex=Page::HexArgument(payload);
                return static_cast<Page*>(page)->Agent(grant->request,operation,hex,grant)
                    ? ARCANE_PLUGIN_OK : ARCANE_PLUGIN_FAILED;
            } catch (...) { return ARCANE_PLUGIN_FAILED; }
        }};
    return &api;
}
}
