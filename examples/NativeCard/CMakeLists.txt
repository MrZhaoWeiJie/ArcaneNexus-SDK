cmake_minimum_required(VERSION 3.22)
project(NativeCard LANGUAGES C CXX)
find_package(ArcaneNexusHarmonySDK CONFIG REQUIRED HINTS "${CMAKE_CURRENT_LIST_DIR}/../.." NO_CMAKE_FIND_ROOT_PATH)
arcane_harmony_plugin(NativeCard MANIFEST plugin.arcanenexus FACTORY CardModule SOURCES Card.cpp)
