// Cortex-M4 start-up: vector table, RAM initialisation and Reset_Handler.
#include <cstdint>

extern "C" {

extern std::uint32_t _estack;
extern std::uint32_t _sidata, _sdata, _edata, _sbss, _ebss;

void __libc_init_array();
int firmware_main();  // not 'main': calling main() is ill-formed C++

// Required by __libc_init_array when -nostartfiles is used.
void _init() {}
void _fini() {}

void Default_Handler() {
    for (;;) {
    }
}

void Reset_Handler() {
    // Copy initialised data from flash to RAM, then zero .bss.
    std::uint32_t* src = &_sidata;
    for (std::uint32_t* dst = &_sdata; dst < &_edata;) *dst++ = *src++;
    for (std::uint32_t* dst = &_sbss; dst < &_ebss;) *dst++ = 0;

    __libc_init_array();  // static constructors
    firmware_main();
    for (;;) {
    }
}

using Vector = void (*)();

// Core exceptions plus 82 device interrupts. No interrupts are enabled by this
// firmware (polled UART), so every entry points at Default_Handler.
__attribute__((section(".isr_vector"), used)) const Vector g_vectors[16 + 82] = {
    reinterpret_cast<Vector>(&_estack),  // initial stack pointer
    Reset_Handler,
    Default_Handler,  // NMI
    Default_Handler,  // HardFault
    Default_Handler,  // MemManage
    Default_Handler,  // BusFault
    Default_Handler,  // UsageFault
    nullptr, nullptr, nullptr, nullptr,
    Default_Handler,  // SVC
    Default_Handler,  // DebugMon
    nullptr,
    Default_Handler,  // PendSV
    Default_Handler,  // SysTick
};

}  // extern "C"
