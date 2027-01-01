cmake_minimum_required(VERSION 3.16)
project(motionnode_firmware_host_tests C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

enable_testing()

add_executable(test_nmea_parser
    test_nmea_parser.c
    ${CMAKE_CURRENT_LIST_DIR}/../../src/services/gnss/nmea_parser.c
)

target_include_directories(test_nmea_parser PRIVATE
    ${CMAKE_CURRENT_LIST_DIR}/../../src/services/gnss
)

if (MSVC)
    target_compile_options(test_nmea_parser PRIVATE /W4 /WX)
else()
    target_compile_options(test_nmea_parser PRIVATE -Wall -Wextra -Werror -Wpedantic)
endif()

add_test(NAME test_nmea_parser COMMAND test_nmea_parser)
