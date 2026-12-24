cmake_minimum_required(VERSION 3.21)
project(ArcaneHello LANGUAGES CXX)
find_package(ArcaneNexusPluginSDK 1.0 CONFIG REQUIRED)

add_library(Hello MODULE Hello.cpp)
target_compile_features(Hello PRIVATE cxx_std_17)
target_link_libraries(Hello PRIVATE ArcaneNexus::PluginSDK)
set_target_properties(Hello PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>")
file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/package/$<CONFIG>/plugin.arcanenexus"
    INPUT "${CMAKE_CURRENT_SOURCE_DIR}/plugin.arcanenexus.in")
