#include "pump/protocol.hpp"

#include <cctype>
#include <cstdio>
#include <vector>

namespace pump {

namespace {

constexpr std::size_t kMaxLineLength = 64;
constexpr int kMaxTickSeconds = 86400;

const char* result_text(Result r) {
    switch (r) {
        case Result::Ok: return "OK";
        case Result::ErrNotAllowed: return "ERR NOT_ALLOWED";
        case Result::ErrRange: return "ERR RANGE";
        case Result::ErrCauseActive: return "ERR CAUSE_ACTIVE";
        case Result::ErrPrecondition: return "ERR PRECONDITION";
        case Result::ErrVtbiBelowDelivered: return "ERR VTBI_BELOW_DELIVERED";
    }
    return "ERR INTERNAL";
}

// Split on whitespace and upper-case each token. Deliberately avoids
// <sstream>/<iostream> so the same code links on a small microcontroller.
std::vector<std::string> tokenize(const std::string& line) {
    std::vector<std::string> tokens;
    std::string current;
    for (char ch : line) {
        if (std::isspace(static_cast<unsigned char>(ch))) {
            if (!current.empty()) {
                tokens.push_back(current);
                current.clear();
            }
        } else {
            current.push_back(static_cast<char>(std::toupper(static_cast<unsigned char>(ch))));
        }
    }
    if (!current.empty()) tokens.push_back(current);
    return tokens;
}

std::string tenths_text(int tenths) {
    if (tenths <= 0) return "-";
    char buf[32];
    std::snprintf(buf, sizeof buf, "%d.%d", tenths / 10, tenths % 10);
    return buf;
}

}  // namespace

bool parse_uint(const std::string& text, std::size_t max_digits, int& value) {
    if (text.empty() || text.size() > max_digits) return false;
    int v = 0;
    for (char ch : text) {
        if (ch < '0' || ch > '9') return false;
        v = v * 10 + (ch - '0');
    }
    value = v;
    return true;
}

bool parse_tenths(const std::string& text, int& tenths) {
    if (text.empty() || text.size() > 8) return false;
    const std::size_t dot = text.find('.');
    std::string whole = text.substr(0, dot);
    std::string frac = dot == std::string::npos ? "0" : text.substr(dot + 1);
    if (whole.empty() || frac.size() != 1) return false;
    int w = 0;
    int f = 0;
    if (!parse_uint(whole, 7, w) || !parse_uint(frac, 1, f)) return false;
    tenths = w * 10 + f;
    return true;
}

std::string format_status(const Controller& c, const SimHal& hal) {
    // Delivered volume in hundredths of a mL: acc / 360 (floor). Plain int is enough
    // (max 999900) and avoids %lld, which newlib-nano's printf does not support.
    const int hundredths = static_cast<int>(c.delivered_acc() / 360);
    char buf[256];
    std::snprintf(buf, sizeof buf,
                  "STATE=%s RATE=%s VTBI=%s DELIVERED=%d.%02d ALARM=%s WARN=%s BATT=%d MOTOR=%s",
                  to_string(c.state()), tenths_text(c.rate_dmlh()).c_str(),
                  tenths_text(c.vtbi_dml()).c_str(), hundredths / 100, hundredths % 100,
                  to_string(c.alarm()), to_string(c.warning()), hal.battery_pct(),
                  hal.motor_on() ? "ON" : "OFF");
    return buf;
}

std::string handle_command(Controller& c, SimHal& hal, const std::string& line) {
    if (line.size() > kMaxLineLength) return "ERR TOO_LONG";
    const std::vector<std::string> t = tokenize(line);
    if (t.empty()) return "ERR EMPTY";
    const std::string& cmd = t[0];

    if (cmd == "STATUS" && t.size() == 1) return format_status(c, hal);
    if (cmd == "START" && t.size() == 1) return result_text(c.start());
    if (cmd == "PAUSE" && t.size() == 1) return result_text(c.pause());
    if (cmd == "RESUME" && t.size() == 1) return result_text(c.resume());
    if (cmd == "STOP" && t.size() == 1) return result_text(c.stop());
    if (cmd == "ACK" && t.size() == 1) return result_text(c.ack());

    if (cmd == "SET" && t.size() == 3) {
        int tenths = 0;
        if (t[1] != "RATE" && t[1] != "VTBI") return "ERR SYNTAX";
        if (!parse_tenths(t[2], tenths)) return "ERR FORMAT";
        return result_text(t[1] == "RATE" ? c.set_rate(tenths) : c.set_vtbi(tenths));
    }

    if (cmd == "TICK" && t.size() <= 2) {
        int n = 1;
        if (t.size() == 2 && !parse_uint(t[1], 6, n)) return "ERR FORMAT";
        if (n < 1 || n > kMaxTickSeconds) return "ERR RANGE";
        for (int i = 0; i < n; ++i) c.tick();
        return "OK";
    }

    if (cmd == "SIM" && t.size() == 2 && t[1] == "RESET") {
        hal.reset();
        c.reset();
        return "OK";
    }

    if (cmd == "SIM" && t.size() == 3) {
        int v = 0;
        if (!parse_uint(t[2], 5, v)) return "ERR FORMAT";
        if (t[1] == "PRESSURE") {
            hal.set_pressure(v);
            return "OK";
        }
        if (t[1] == "AIR") {
            if (v > 1) return "ERR RANGE";
            hal.set_air(v == 1);
            return "OK";
        }
        if (t[1] == "BATT") {
            if (v > 100) return "ERR RANGE";
            hal.set_battery(v);
            return "OK";
        }
        return "ERR SYNTAX";
    }

    return "ERR UNKNOWN_COMMAND";
}

}  // namespace pump
