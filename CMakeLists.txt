cmake_minimum_required(VERSION 3.16)
project(infusion_pump_vv LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR})

option(PUMP_SANITIZE "Build with AddressSanitizer and UBSan" OFF)

add_library(pump_core STATIC src/types.cpp src/controller.cpp src/protocol.cpp)
target_include_directories(pump_core PUBLIC include)
if(NOT MSVC)
  target_compile_options(pump_core PUBLIC -Wall -Wextra -Wpedantic -Werror)
  if(PUMP_SANITIZE)
    target_compile_options(pump_core PUBLIC -fsanitize=address,undefined -fno-omit-frame-pointer)
    target_link_options(pump_core PUBLIC -fsanitize=address,undefined)
  endif()
endif()

if(CMAKE_SYSTEM_NAME STREQUAL "Generic")
  # Bare-metal ARM build (see cmake/arm-none-eabi.cmake): firmware only.
  add_subdirectory(firmware)
else()
  add_executable(pump_cli src/main.cpp)
  target_link_libraries(pump_cli PRIVATE pump_core)

  enable_testing()
  add_executable(unit_tests tests/unit_tests.cpp)
  target_link_libraries(unit_tests PRIVATE pump_core)
  add_test(NAME unit_tests COMMAND unit_tests)
endif()
