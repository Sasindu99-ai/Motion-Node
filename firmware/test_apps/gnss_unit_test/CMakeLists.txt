cmake_minimum_required(VERSION 3.16)

# Reuse the exact production firmware component under firmware/src/.
set(EXTRA_COMPONENT_DIRS "${CMAKE_CURRENT_LIST_DIR}/../../src")

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(gnss_unit_test)
