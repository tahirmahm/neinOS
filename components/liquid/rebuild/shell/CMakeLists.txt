cmake_minimum_required(VERSION 3.20)
project(neinos-shell-native LANGUAGES CXX)

find_package(Qt6 REQUIRED COMPONENTS Gui)
find_package(LayerShellQt REQUIRED)

add_library(neinos-shell-layers SHARED layers.cpp)
target_compile_features(neinos-shell-layers PRIVATE cxx_std_17)
target_link_libraries(neinos-shell-layers PRIVATE Qt6::Gui LayerShellQt::Interface)
