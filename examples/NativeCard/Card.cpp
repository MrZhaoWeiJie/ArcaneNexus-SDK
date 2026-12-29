#include "Harmony/WorkbenchModule.h"
#include "WorkbenchSystem.h"
#include "WorkbenchViewModel.h"
#include <arkui/native_interface.h>
#include <arkui/native_node.h>

namespace arcane::harmony
{
namespace
{
// The application owns the slot. Each tab owns just its own native node.
struct Card final
{
    ArkUI_NativeNodeAPI_1* api{};
    ArkUI_NodeHandle root{};
    bool compact{},active{};
    std::string scope,instance;
    void Show(std::string const& text)
    {
        ArkUI_AttributeItem title{};
        title.string=text.c_str();
        if (api->setAttribute(root,NODE_TEXT_CONTENT,&title)!=0)
            throw std::runtime_error("Cannot display card");
    }
    void Refresh() { Show("工作区  "+scope+(compact ? "" : "\n页面  "+instance)); }

    Card() = default;
    Card(Card const&) = delete;
    Card& operator=(Card const&) = delete;
    ~Card() { if (root) api->disposeNode(root); }
};

NativePage OpenCard(NativePageContext const& page)
{
    auto card=std::make_shared<Card>();
    OH_ArkUI_GetModuleInterface(ARKUI_NATIVE_NODE,ArkUI_NativeNodeAPI_1,card->api);
    if (!card->api) throw std::runtime_error("ArkUI node API unavailable");
    card->root=card->api->createNode(ARKUI_NODE_TEXT);
    if (!card->root) throw std::runtime_error("Cannot create native card");
    using Json=nlohmann::json;
    NativePage result{card->root,card};
    if (!page.handler.empty())
    {
        // No path access. Ask the mounted byte channel for one UTF-8 snapshot.
        result.event=[card,post=page.post,requested=false](Json const& event) mutable {
            if (event.at("type")=="state" && !requested)
                requested=post({{"op","file.document"},{"id","source"},{"args",{{"op","read"},{"encoding","utf8"}}}});
            if (event.at("type")=="reply" && event.at("id")=="source")
                card->Show(event.contains("error") ? event.at("error").get<std::string>() :
                    event.at("result").at("data").get<std::string>());
        };
        return result;
    }
    if (page.payloadVersion!=1) throw std::runtime_error("Unknown card version");
    card->scope=page.scope;
    card->instance=page.instance;
    card->compact=Json::parse(page.payload).value("compact",false);
    card->Refresh();
    result.event=[card](Json const& event) {
        if (event.at("type")=="state") card->active=event.at("active").get<bool>();
    };
    result.title=[card]() -> std::string { return card->compact ? "工作区" : "工作区卡片"; };
    result.save=[card] { return NativeRestore{1,{{"compact",card->compact}}}; };
    result.references=[card] {
        return std::vector<NativeReference>{{"workspace.card","工作区卡片",card->scope}};
    };
    result.locate=[card](Json const& selection) {
        if (selection.at("anchor")!="scope" || selection.at("payload").at("scope")!=card->scope) return false;
        card->Show("工作区  "+card->scope);
        return true;
    };
    result.tabMenus={{"Workbench.Tab.Menu.Toggle","toggle","切换简略显示",10},
        {"Workbench.Tab.Menu.Annotate","annotate","批注工作区",20}};
    result.resolve=[card,post=page.post](std::string const& command) -> std::function<void()> {
        if (command=="toggle") return [card,post] {
            card->compact=!card->compact;
            card->Refresh();
            if (!post({{"op","changed"}})) throw std::runtime_error("Card is no longer available");
        };
        if (command=="annotate" && card->active) return [card,post] {
            if (!post({{"op","selection"},{"args",{{"anchor","scope"},{"excerpt",card->scope},
                {"payload",{{"scope",card->scope}}}}}})) throw std::runtime_error("Card is no longer available");
        };
        return {};
    };
    return result;
}
}

WorkbenchModule CardModule(WorkbenchScopeHost&,StageEndpoint const&,Languages const&)
{
    WorkbenchModule module;
    module.definition.id=ARCANE_PACKAGE_ID;
    module.definition.platforms={"HarmonyOS"};
    module.definition.entry="ArcanePluginEntry";
    std::string type=module.definition.id+".home";
    std::string viewer=module.definition.id+".text";
    module.definition.prepare=[type,viewer](WorkbenchScopeHost& host,Plugin* owner) {
        host.WithManagementSystem<WorkbenchSystem>([&](auto& system) {
            system.RegisterViews(owner,{{type,"工作区卡片",WorkbenchViewContainer::Native,{}},
                {viewer,"卡片文本",WorkbenchViewContainer::Native,{}}});
        });
    };
    PageEntry entry{"home","工作区卡片","native","code",false,type};
    entry.create=OpenCard;
    module.pages.push_back(std::move(entry));
    FileEntry file{{"text","卡片文本",viewer,{".anxcard"},true,false,true},FileEntry::Content::Bytes,"native"};
    file.create=OpenCard;
    module.files.push_back(std::move(file));
    return module;
}
}
