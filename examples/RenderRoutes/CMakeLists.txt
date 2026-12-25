cmake_minimum_required(VERSION 3.21)
project(ArcaneRenderRoutes LANGUAGES CXX)
find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)

add_library(RenderRoutes MODULE RenderRoutes.cpp)
target_compile_features(RenderRoutes PRIVATE cxx_std_17)
target_link_libraries(RenderRoutes PRIVATE ArcaneNexus::PluginSDK)
if(MSVC)
    target_compile_options(RenderRoutes PRIVATE /utf-8)
endif()
set_target_properties(RenderRoutes PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>")
option(ARCANE_ISOLATED "Run this example in the Windows C++ worker" OFF)
set(ARCANE_RUNTIME native)
set(ARCANE_PLATFORMS [["Windows", "HarmonyOS"]])
if(ARCANE_ISOLATED)
    set(ARCANE_RUNTIME native-process)
    set(ARCANE_PLATFORMS [["Windows"]])
endif()
configure_file(plugin.arcanenexus.in package.in @ONLY)
file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>/plugin.arcanenexus"
    INPUT "${CMAKE_CURRENT_BINARY_DIR}/package.in")
foreach(tag IN ITEMS en-US zh-CN)
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>/Locales/${tag}.json"
        INPUT "${CMAKE_CURRENT_SOURCE_DIR}/Locales/${tag}.json")
endforeach()
