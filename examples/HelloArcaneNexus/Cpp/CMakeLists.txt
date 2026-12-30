cmake_minimum_required(VERSION 3.21)
project(ArcaneHelloColor LANGUAGES CXX)
find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)

add_library(HelloColor MODULE HelloColor.cpp)
target_compile_features(HelloColor PRIVATE cxx_std_17)
target_link_libraries(HelloColor PRIVATE ArcaneNexus::PluginSDK)
if(MSVC)
    target_compile_options(HelloColor PRIVATE /utf-8)
endif()
set_target_properties(HelloColor PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>")
option(ARCANE_ISOLATED "Run this example in a C++ worker" OFF)
set(ARCANE_RUNTIME native)
set(ARCANE_PLATFORMS [["Windows"]])
if(ARCANE_ISOLATED)
    set(ARCANE_RUNTIME native-process)
endif()
if(CMAKE_SYSTEM_NAME STREQUAL "OHOS")
    set(ARCANE_PLATFORMS [["HarmonyOS"]])
endif()
configure_file(plugin.arcanenexus.in package.in @ONLY)
file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>/plugin.arcanenexus"
    INPUT "${CMAKE_CURRENT_BINARY_DIR}/package.in")
foreach(tag IN ITEMS en-US zh-CN)
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>/Locales/${tag}.json"
        INPUT "${CMAKE_CURRENT_SOURCE_DIR}/Locales/${tag}.json")
endforeach()
