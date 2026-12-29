#include <Windows/WorkbenchModule.h>
#include <WindowsPluginHost.h>
#include <WorkbenchText.h>
#include <SessionSystem.h>
#include <MediaFileType.h>
#include <limits>

namespace
{
using namespace arcane;
constexpr char Id[] = "example.sdk.shots";
constexpr char Tool[] = "example_count_shot_frames";

std::string CountFrames(ReadToolContext const&, std::uint64_t const& first, std::uint64_t const& last)
{
    if (last < first || last - first == std::numeric_limits<std::uint64_t>::max())
        throw std::invalid_argument("Invalid inclusive frame range");
    return std::to_string(last - first + 1);
}

// One factory per scope. The host supplies the source, generation and effective
// project identity. The tool only computes a value and never opens a file.
void Prepare(WorkbenchScopeHost& host, Plugin* owner)
{
    host.WithManagementSystem<SessionSystem>([&](SessionSystem& sessions) {
        sessions.RegisterTools(owner, [](ToolRegistry& tools, SessionToolContext const&) {
            // Search can show the description before the parameter schema.
            // Name the task and the counting rule in the first sentence.
            tools.RegisterRead({Tool, "计算镜头帧数（frame count），首尾帧都计入。按帧号返回十进制总帧数，不读取素材文件。",
                ToolCategory::Asset, ToolAccess::ReadOnly}, CountFrames,
                ToolField<std::uint64_t>{"first", "起始帧号，非负整数，例如 1001"},
                ToolField<std::uint64_t>{"last", "结束帧号，须大于或等于 first，例如 1024"});
        });
    });
}

class ShotCards final : public WindowsPluginInstance
{
    void Bind(WorkbenchExtensions& ui, PluginManagerSystem::Published const& owner) override
    {
        // The dispatcher only matches the filename and renders passive artwork.
        ui.RegisterAttachmentPreviews(owner, {{
            owner.source + ".attachment.shot", 100,
            [](std::string_view name, std::string_view) { return file_types::Extension(name) == ".shot"; },
            "M1 3 H23 V21 H1 Z M4 6 H20 V18 H4 Z M10 8 L16 12 L10 16 Z",
            L"status.info.icon"
        }});
    }
};

windows::NativePlan Initialize(windows::NativeContext const&)
{
    windows::NativePlan plan{};
    plan.definition.id = Id;
    plan.definition.prepare = Prepare;
    plan.definition.tools = {Tool};
    plan.adapter.id = Id;
    // The host resolves this menu path again when its language changes.
    // Resolve notice text at invocation on the window thread as well.
    plan.adapter.menus.push_back({"Workbench.Menu.Help.ExampleShotCards", "example.sdk.shots.usage",
        "How to count shot frames", 20, "example.sdk.shots.usage", true, [](WindowsPluginHost& host) {
            host.SetNotice(workbench_text::Text("Workbench.Plugin.ExampleShots.Usage"));
        }});
    plan.adapter.create = [](WindowsPluginServices) { return std::make_shared<ShotCards>(); };
    return plan;
}
}

ARCANE_PLUGIN_ENTRY
{
    return arcane::sdk::Publish(host, plugin, Id, arcane::windows::QueryWorkbench<Initialize>);
}
