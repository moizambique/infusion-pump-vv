#pragma once
#include <string>

#include "pump/controller.hpp"
#include "pump/sim_hal.hpp"

namespace pump {

// Parse a decimal with at most one fractional digit ("12", "12.5") into
// tenths (125). Rejects signs, exponents, junk and anything over 8 chars.
bool parse_tenths(const std::string& text, int& tenths);

// Parse an unsigned integer of at most max_digits digits.
bool parse_uint(const std::string& text, std::size_t max_digits, int& value);

std::string format_status(const Controller& c, const SimHal& hal);

// Handle one line of the serial-style text protocol and return one response
// line (without newline). Unknown or malformed input never changes state.
std::string handle_command(Controller& c, SimHal& hal, const std::string& line);

}  // namespace pump
