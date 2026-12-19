// Serial-style command line front end. Reads one command per line on stdin and
// writes one response per line on stdout, like a device on a UART.
#include <iostream>
#include <string>

#include "pump/controller.hpp"
#include "pump/protocol.hpp"
#include "pump/sim_hal.hpp"

int main() {
    pump::SimHal hal;
    pump::Controller controller(hal);

    std::cout << "PUMP-SIM 1.0 READY\n" << std::flush;

    std::string line;
    while (std::getline(std::cin, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line == "QUIT") break;
        std::cout << pump::handle_command(controller, hal, line) << '\n' << std::flush;
    }
    return 0;
}
