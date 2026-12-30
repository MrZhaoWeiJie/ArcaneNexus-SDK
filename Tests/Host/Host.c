#include <ArcanePlugin.h>
#include <ArcaneNativePages.h>
#include <ArcaneResources.h>
#include <ArcaneServices.h>
#include <ArcaneObjects.h>
#include <ArcaneMediaApi.h>
#include <ArcaneTools.h>
// Frozen 64-bit V1 layout. Additional capabilities get their own query.
#if UINTPTR_MAX == UINT64_MAX
_Static_assert(sizeof(ArcaneToolCall)==80 && offsetof(ArcaneToolCallWithQueries,query)==80, "tool prefix ABI");
_Static_assert(sizeof(ArcaneResources)==32 && offsetof(ArcaneResources,read)==24, "resource ABI");
_Static_assert(sizeof(ArcaneNativePageHost)==24 && offsetof(ArcaneNativePageHost,post)==16, "page host ABI");
_Static_assert(sizeof(ArcaneNativePageOpen)==64 && offsetof(ArcaneNativePageOpen,payload_json)==56, "open ABI");
_Static_assert(sizeof(ArcaneNativePage)==40 && offsetof(ArcaneNativePage,root)==16 &&
    offsetof(ArcaneNativePage,destroy)==32, "instance ABI");
_Static_assert(sizeof(ArcaneNativePages)==48 && offsetof(ArcaneNativePages,open)==32 &&
    offsetof(ArcaneNativePages,idle)==40, "provider ABI");
#endif
#include <stdio.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "Failed: %s\n", #expr); return 1; } } while (0)

static void ARCANE_PLUGIN_CALL Log(void* context, int32_t level, const char* event, const char* result)
{
    if (level == ARCANE_PLUGIN_INFO && strcmp(event, "example.greet") == 0 && strcmp(result, "ok") == 0)
        ++*(int*)context;
}

typedef struct Receipt {
    int cancelled;
    int updates;
    char body[512];
    char progress[128];
} Receipt;

static int32_t ARCANE_PLUGIN_CALL Cancelled(void* context)
{
    return ((Receipt*)context)->cancelled;
}

static int32_t ARCANE_PLUGIN_CALL Progress(void* context, const char* text)
{
    if (!text || !*text || strlen(text) >= sizeof(((Receipt*)context)->progress)) return ARCANE_PLUGIN_FAILED;
    memcpy(((Receipt*)context)->progress, text, strlen(text) + 1);
    ++((Receipt*)context)->updates;
    return ARCANE_PLUGIN_OK;
}

static int32_t ARCANE_PLUGIN_CALL Reply(void* context, const char* text)
{
    Receipt* receipt = (Receipt*)context;
    if (receipt->body[0] || !text || !*text || strlen(text) >= sizeof(receipt->body))
        return ARCANE_PLUGIN_FAILED;
    memcpy(receipt->body, text, strlen(text) + 1);
    return ARCANE_PLUGIN_OK;
}

static int CheckTools(const ArcanePluginApi* plugin)
{
    CHECK(!strcmp(plugin->id, "example.hello.cpp"));
    CHECK(!plugin->query(plugin->instance, ARCANE_PLUGIN_COMMANDS_V1));
    const ArcanePluginLanguage* language = plugin->query(plugin->instance, ARCANE_PLUGIN_LANGUAGE_V1);
    CHECK(language && language->size >= sizeof(*language) && language->changed);
    const char* supported[] = {"en-US", "zh-CN"};
    char progress[] = "Converting RGB";
    ArcaneLanguageText strings[] = {
        {"example.hello.cpp.Convert", progress},
        {"example.hello.cpp.Invalid", "Out of range"}
    };
    ArcaneLanguageView state = {sizeof(state), "en-US", "en-US", 2, supported, 2, strings};
    CHECK(language->changed(language->context, &state) == ARCANE_PLUGIN_OK);
    progress[0] = '!'; /* The SDK must not retain a pointer from a previous notification. */
    CHECK(language->changed(language->context, NULL) == ARCANE_PLUGIN_FAILED);
    state.size--;
    CHECK(language->changed(language->context, &state) == ARCANE_PLUGIN_FAILED);
    state.size++;
    const ArcanePluginTools* table = plugin->query(plugin->instance, ARCANE_PLUGIN_TOOLS_V1);
    CHECK(table && table->size >= sizeof(*table) && table->count == 1 && table->tools);
    const ArcanePluginTool* tool = table->tools;
    CHECK(tool->invoke && tool->flags == ARCANE_TOOL_PROJECT_ONLY);
    CHECK(!strcmp(tool->name, "color_hex") && tool->description[0]);
    CHECK(strstr(tool->inputSchema, "\"rgb\"") && !strstr(tool->description, "#0000FF"));

    Receipt receipt = {0};
    ArcaneToolCall call = {sizeof(call), "test", "/demo", "session", "request", "{\"rgb\":255}",
        &receipt, Cancelled, Progress, Reply};
    CHECK(arcane_tool_resources(&call)==NULL);
    CHECK(tool->invoke(tool->context, &call) == ARCANE_PLUGIN_OK);
    CHECK(!strcmp(receipt.progress, "Converting RGB"));
    CHECK(receipt.updates == 1 && !strcmp(receipt.body,
        "{\"rgb\":255,\"hex\":\"#0000FF\"}"));
    receipt.cancelled = 1;
    receipt.body[0] = 0;
    CHECK(tool->invoke(tool->context, &call) == ARCANE_TOOL_CANCELLED);
    CHECK(!receipt.body[0] && receipt.updates == 1);
    receipt.cancelled = 0;
    state.language = state.locale = "zh-CN";
    strings[0].value = "Check (zh-CN)";
    strings[1].value = "Out of range (zh-CN)";
    CHECK(language->changed(language->context, &state) == ARCANE_PLUGIN_OK);
    strings[0].value = "Should not publish";
    strings[1].key = strings[0].key;
    CHECK(language->changed(language->context, &state) == ARCANE_PLUGIN_FAILED);
    call.argumentsJson = "{\"rgb\":16777216}";
    CHECK(tool->invoke(tool->context, &call) == ARCANE_TOOL_INVALID_ARGUMENTS);
    CHECK(!strcmp(receipt.progress, "Converting RGB") && !strcmp(receipt.body, "Out of range (zh-CN)"));
    receipt.body[0] = 0;
    call.argumentsJson = "{\"rgb\":null}";
    CHECK(tool->invoke(tool->context, &call) == ARCANE_TOOL_INVALID_ARGUMENTS && !strcmp(receipt.body, "Out of range (zh-CN)"));
    receipt.body[0] = 0;
    call.argumentsJson = "{\"rgb\":0}";
    CHECK(tool->invoke(tool->context, &call) == ARCANE_PLUGIN_OK);
    CHECK(!strcmp(receipt.progress, "Check (zh-CN)") && receipt.updates == 2);
    call.size--;
    CHECK(tool->invoke(tool->context, &call) == ARCANE_PLUGIN_FAILED);
    return 0;
}

struct SettingProbe { const char* expected; int calls; int matched; };
static void ARCANE_PLUGIN_CALL OnSetting(void* sink, const char* value, const char* error)
{
    struct SettingProbe* probe = sink;
    ++probe->calls;
    probe->matched = probe->expected ? (value && !error && strcmp(value, probe->expected) == 0) :
        (!value && error && *error);
}

static int CheckSetting(const ArcanePluginSettings* table, const char* request, const char* expected)
{
    struct SettingProbe probe = {expected, 0, 0};
    table->call(table->context, request, "{}", &probe, OnSetting);
    return probe.calls == 1 && probe.matched;
}

static int CheckPageKeys(const ArcanePluginApi* plugin)
{
    const ArcanePluginSettings* settings = plugin->query(plugin->instance, ARCANE_PLUGIN_SETTINGS_V1);
    CHECK(settings && settings->size >= sizeof(*settings) && settings->call);
    CHECK(settings->declarations_json && strstr(settings->declarations_json, "int64"));
    CHECK(CheckSetting(settings, "{\"op\":\"read\",\"key\":\"n\"}",
        "{\"value\":\"9223372036854775807\",\"revision\":\"v1\"}"));
    CHECK(CheckSetting(settings,
        "{\"op\":\"write\",\"key\":\"n\",\"value\":\"-9223372036854775808\",\"expectedRevision\":\"v1\"}",
        "{\"value\":\"-9223372036854775808\",\"revision\":\"v2\"}"));
    CHECK(CheckSetting(settings,
        "{\"op\":\"reset\",\"key\":\"n\",\"default\":\"9223372036854775807\",\"expectedRevision\":\"v2\"}",
        "{\"value\":\"9223372036854775807\",\"revision\":\"v3\"}"));
    CHECK(CheckSetting(settings,
        "{\"op\":\"write\",\"key\":\"n\",\"value\":\"-9223372036854775808\",\"expectedRevision\":\"stale\"}", NULL));
    CHECK(CheckSetting(settings, "throws", NULL));
    const ArcanePageShortcuts* table = plugin->query(plugin->instance, ARCANE_PLUGIN_SHORTCUTS_V1);
    CHECK(table && table->size >= sizeof(*table) && table->commands_json && table->invoke);
    CHECK(strstr(table->commands_json, "\"page\":\"inspection.details\""));
    const char* target = "{\"instance\":\"tab.2\",\"mode\":\"read\"}";
    CHECK(table->invoke(table->context, "next", target) == ARCANE_PLUGIN_OK);
    CHECK(table->invoke(table->context, "next", "{}") == ARCANE_PLUGIN_FAILED);
    CHECK(table->invoke(table->context, "throws", target) == ARCANE_PLUGIN_FAILED);
    return 0;
}

static int CheckCommands(const ArcanePluginApi* plugin, const int* count)
{
    CHECK(plugin->instance && plugin->destroy && !strcmp(plugin->id, "example.sdk.hello"));
    CHECK(!plugin->query(plugin->instance, ARCANE_PLUGIN_TOOLS_V1));
    const ArcanePluginCommands* table = plugin->query(plugin->instance, ARCANE_PLUGIN_COMMANDS_V1);
    CHECK(table && table->size >= sizeof(*table) && table->count == 1 && table->commands);
    const ArcanePluginCommand* command = table->commands;
    CHECK(strcmp(command->id, "example.sdk.hello.greet") == 0);
    CHECK(command->invoke(command->context) == ARCANE_PLUGIN_OK && *count == 1);
    return 0;
}

#ifdef _WIN32
int wmain(int argc, wchar_t** argv)
{
    CHECK(argc == 2 || argc == 3);
    HMODULE library = LoadLibraryW(argv[1]);
    CHECK(library);
    ArcanePluginEntryFn entry = (ArcanePluginEntryFn)GetProcAddress(library, ARCANE_PLUGIN_ENTRY_NAME);
#else
int main(int argc, char** argv)
{
    CHECK(argc == 2 || argc == 3);
    void* library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    CHECK(library);
    ArcanePluginEntryFn entry = (ArcanePluginEntryFn)dlsym(library, ARCANE_PLUGIN_ENTRY_NAME);
#endif
    CHECK(entry);
    int count = 0;
    ArcaneHostApi host = {sizeof(host), ARCANE_PLUGIN_ABI, &count, NULL, Log};
    ArcanePluginApi plugin = {sizeof(plugin), ARCANE_PLUGIN_ABI + 1};
    CHECK(entry(&host, &plugin) == ARCANE_PLUGIN_INCOMPATIBLE && !plugin.instance);
    plugin.abi = ARCANE_PLUGIN_ABI;
    host.size--;
    CHECK(entry(&host, &plugin) == ARCANE_PLUGIN_INCOMPATIBLE && !plugin.instance);
    host.size++;
    CHECK(entry(&host, &plugin) == ARCANE_PLUGIN_OK);
    CHECK(plugin.query && plugin.id);
    CHECK(!plugin.query(plugin.instance, "arcane.unknown/1"));
    if (argc == 3 && argv[2][0] == 'k') CHECK(CheckPageKeys(&plugin) == 0);
    else CHECK((argc == 3 ? CheckTools(&plugin) : CheckCommands(&plugin, &count)) == 0);
    if (plugin.destroy) plugin.destroy(plugin.instance);
#ifdef _WIN32
    CHECK(FreeLibrary(library));
#else
    CHECK(dlclose(library) == 0);
#endif
    return 0;
}
