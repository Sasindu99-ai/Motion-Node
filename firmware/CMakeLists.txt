cmake_minimum_required(VERSION 3.16)

# Expose reusable production code under firmware/src/ as an ESP-IDF component.
set(EXTRA_COMPONENT_DIRS "${CMAKE_CURRENT_LIST_DIR}/src")

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(motionnode_firmware)
