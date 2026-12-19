// Bare-metal STM32F4 entry point. Runs the same controller and protocol code as
// the desktop build, with a polled USART2 as the serial console.
#include <cstdint>
#include <string>

#include "pump/controller.hpp"
#include "pump/protocol.hpp"
#include "pump/sim_hal.hpp"

namespace {

// USART2 register map (STM32F4). Word offsets from the peripheral base.
volatile std::uint32_t* const kUsart2 = reinterpret_cast<volatile std::uint32_t*>(0x40004400);
volatile std::uint32_t* const kRccApb1Enr = reinterpret_cast<volatile std::uint32_t*>(0x40023840);
constexpr int kSr = 0, kDr = 1, kBrr = 2, kCr1 = 3;
constexpr std::uint32_t kSrRxne = 1u << 5;
constexpr std::uint32_t kSrTxe = 1u << 7;
constexpr std::uint32_t kCr1Re = 1u << 2, kCr1Te = 1u << 3, kCr1Ue = 1u << 13;

constexpr std::size_t kMaxLine = 256;

void uart_init() {
    *kRccApb1Enr |= (1u << 17);  // clock for USART2
    kUsart2[kBrr] = 139;         // 16 MHz / 115200
    kUsart2[kCr1] = kCr1Ue | kCr1Te | kCr1Re;
}

void uart_putc(char c) {
    while ((kUsart2[kSr] & kSrTxe) == 0) {
    }
    kUsart2[kDr] = static_cast<std::uint32_t>(static_cast<unsigned char>(c));
}

char uart_getc() {
    while ((kUsart2[kSr] & kSrRxne) == 0) {
    }
    return static_cast<char>(kUsart2[kDr] & 0xFF);
}

void uart_puts(const std::string& s) {
    for (char c : s) uart_putc(c);
    uart_putc('\n');
}

}  // namespace

extern "C" int firmware_main() {
    uart_init();

    pump::SimHal hal;
    pump::Controller controller(hal);

    uart_puts("PUMP-SIM 1.0 READY");

    std::string line;
    bool overflow = false;
    for (;;) {
        const char c = uart_getc();
        if (c == '\r') continue;
        if (c != '\n') {
            if (line.size() < kMaxLine) {
                line.push_back(c);
            } else {
                overflow = true;  // keep draining until end of line
            }
            continue;
        }
        if (overflow) {
            uart_puts("ERR TOO_LONG");
        } else if (line != "QUIT") {
            uart_puts(pump::handle_command(controller, hal, line));
        }
        line.clear();
        overflow = false;
    }
}
