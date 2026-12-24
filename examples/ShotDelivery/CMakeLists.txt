cmake_minimum_required(VERSION 3.21)
project(ShotCount LANGUAGES CXX)
add_library(ShotCount SHARED ShotCount.cpp)
target_compile_features(ShotCount PRIVATE cxx_std_17)
