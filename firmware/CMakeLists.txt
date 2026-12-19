add_executable(pump_fw.elf main.cpp startup.cpp)
target_link_libraries(pump_fw.elf PRIVATE pump_core)
target_link_options(pump_fw.elf PRIVATE
  -T${CMAKE_CURRENT_SOURCE_DIR}/stm32f4.ld
  -nostartfiles
  -Wl,--gc-sections
  -Wl,-Map=${CMAKE_BINARY_DIR}/pump_fw.map)
add_custom_command(TARGET pump_fw.elf POST_BUILD
  COMMAND arm-none-eabi-size $<TARGET_FILE:pump_fw.elf>)
