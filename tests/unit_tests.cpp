// Minimal dependency-free unit test runner (no downloads needed to build).
#include <functional>
#include <iostream>
#include <string>
#include <vector>

#include "pump/controller.hpp"
#include "pump/protocol.hpp"
#include "pump/sim_hal.hpp"

namespace {

struct TestCase {
    const char* name;
    std::function<void()> fn;
};

std::vector<TestCase>& registry() {
    static std::vector<TestCase> r;
    return r;
}

int g_failures = 0;

}  // namespace

#define TEST(name)                                                       \
    static void name();                                                  \
    [[maybe_unused]] static const bool name##_registered =               \
        (registry().push_back({#name, name}), true);                     \
    static void name()

#define CHECK(cond)                                                      \
    do {                                                                 \
        if (!(cond)) {                                                   \
            std::cerr << "  CHECK failed: " #cond " (" << __FILE__ << ":" \
                      << __LINE__ << ")\n";                              \
            ++g_failures;                                                \
        }                                                                \
    } while (0)

using namespace pump;

TEST(parse_tenths_accepts_valid_values) {
    int v = -1;
    CHECK(parse_tenths("12", v) && v == 120);
    CHECK(parse_tenths("12.5", v) && v == 125);
    CHECK(parse_tenths("0.1", v) && v == 1);
    CHECK(parse_tenths("999.9", v) && v == 9999);
}

TEST(parse_tenths_rejects_malformed_values) {
    int v = -1;
    CHECK(!parse_tenths("", v));
    CHECK(!parse_tenths("-5", v));
    CHECK(!parse_tenths("+5", v));
    CHECK(!parse_tenths("1.25", v));
    CHECK(!parse_tenths("1.", v));
    CHECK(!parse_tenths(".5", v));
    CHECK(!parse_tenths("1e3", v));
    CHECK(!parse_tenths("abc", v));
    CHECK(!parse_tenths("123456789", v));
    CHECK(v == -1);  // output untouched on failure
}

TEST(starts_idle_with_motor_off) {
    SimHal hal;
    hal.set_motor(true);
    Controller c(hal);
    CHECK(c.state() == State::Idle);
    CHECK(!hal.motor_on());
}

TEST(ready_only_after_rate_and_vtbi) {
    SimHal hal;
    Controller c(hal);
    CHECK(c.set_rate(600) == Result::Ok);
    CHECK(c.state() == State::Idle);
    CHECK(c.start() == Result::ErrNotAllowed);
    CHECK(c.set_vtbi(10) == Result::Ok);
    CHECK(c.state() == State::Ready);
    CHECK(c.start() == Result::Ok);
    CHECK(c.state() == State::Running);
    CHECK(hal.motor_on());
}

TEST(range_limits_are_enforced) {
    SimHal hal;
    Controller c(hal);
    CHECK(c.set_rate(0) == Result::ErrRange);
    CHECK(c.set_rate(10000) == Result::ErrRange);
    CHECK(c.set_rate(1) == Result::Ok);
    CHECK(c.set_rate(9999) == Result::Ok);
    CHECK(c.set_vtbi(0) == Result::ErrRange);
    CHECK(c.set_vtbi(99991) == Result::ErrRange);
    CHECK(c.set_vtbi(99990) == Result::Ok);
}

TEST(never_delivers_more_than_vtbi) {
    SimHal hal;
    Controller c(hal);
    c.set_rate(9999);
    c.set_vtbi(5);  // 0.5 mL
    c.start();
    for (int i = 0; i < 100; ++i) {
        c.tick();
        CHECK(c.delivered_acc() <= 5 * kAccPerDml);
    }
    CHECK(c.state() == State::Complete);
    CHECK(c.delivered_acc() == 5 * kAccPerDml);
    CHECK(!hal.motor_on());
}

TEST(occlusion_stops_before_delivering) {
    SimHal hal;
    Controller c(hal);
    c.set_rate(600);
    c.set_vtbi(100);
    c.start();
    c.tick();
    const auto before = c.delivered_acc();
    hal.set_pressure(301);
    c.tick();
    CHECK(c.state() == State::Alarm);
    CHECK(c.alarm() == Alarm::Occlusion);
    CHECK(c.delivered_acc() == before);
    CHECK(!hal.motor_on());
}

TEST(pressure_at_threshold_is_not_an_alarm) {
    SimHal hal;
    Controller c(hal);
    c.set_rate(600);
    c.set_vtbi(100);
    c.start();
    hal.set_pressure(300);
    c.tick();
    CHECK(c.state() == State::Running);
}

TEST(ack_needs_cause_cleared_and_never_restarts) {
    SimHal hal;
    Controller c(hal);
    c.set_rate(600);
    c.set_vtbi(100);
    c.start();
    hal.set_air(true);
    c.tick();
    CHECK(c.alarm() == Alarm::AirInLine);
    CHECK(c.ack() == Result::ErrCauseActive);
    hal.set_air(false);
    CHECK(c.ack() == Result::Ok);
    CHECK(c.state() == State::Paused);
    CHECK(!hal.motor_on());
    CHECK(c.resume() == Result::Ok);
    CHECK(hal.motor_on());
}

TEST(battery_warning_and_critical_boundaries) {
    SimHal hal;
    Controller c(hal);
    c.set_rate(600);
    c.set_vtbi(100);
    c.start();
    hal.set_battery(20);
    CHECK(c.warning() == Warning::None);
    hal.set_battery(19);
    CHECK(c.warning() == Warning::BatteryLow);
    c.tick();
    CHECK(c.state() == State::Running);
    hal.set_battery(5);
    c.tick();
    CHECK(c.state() == State::Running);
    hal.set_battery(4);
    c.tick();
    CHECK(c.state() == State::Alarm);
    CHECK(c.alarm() == Alarm::BatteryCritical);
}

TEST(vtbi_cannot_be_set_at_or_below_delivered) {
    SimHal hal;
    Controller c(hal);
    c.set_rate(600);
    c.set_vtbi(10);
    c.start();
    for (int i = 0; i < 30; ++i) c.tick();  // 0.5 mL delivered
    c.pause();
    CHECK(c.set_vtbi(5) == Result::ErrVtbiBelowDelivered);
    CHECK(c.set_vtbi(4) == Result::ErrVtbiBelowDelivered);
    CHECK(c.set_vtbi(6) == Result::Ok);
}

TEST(sim_reset_restores_power_on_state) {
    SimHal hal;
    Controller c(hal);
    handle_command(c, hal, "SET RATE 60.0");
    handle_command(c, hal, "SET VTBI 10.0");
    handle_command(c, hal, "START");
    handle_command(c, hal, "SIM PRESSURE 400");
    handle_command(c, hal, "SIM BATT 3");
    handle_command(c, hal, "TICK 5");
    CHECK(handle_command(c, hal, "SIM RESET") == "OK");
    CHECK(format_status(c, hal) ==
          "STATE=IDLE RATE=- VTBI=- DELIVERED=0.00 ALARM=NONE WARN=NONE BATT=100 MOTOR=OFF");
}

TEST(protocol_rejects_garbage_without_state_change) {
    SimHal hal;
    Controller c(hal);
    const std::string before = format_status(c, hal);
    CHECK(handle_command(c, hal, "") == "ERR EMPTY");
    CHECK(handle_command(c, hal, "FLY") == "ERR UNKNOWN_COMMAND");
    CHECK(handle_command(c, hal, "SET RATE") == "ERR UNKNOWN_COMMAND");
    CHECK(handle_command(c, hal, "SET RATE 1.55") == "ERR FORMAT");
    CHECK(handle_command(c, hal, "SET SPEED 5") == "ERR SYNTAX");
    CHECK(handle_command(c, hal, std::string(200, 'A')) == "ERR TOO_LONG");
    CHECK(format_status(c, hal) == before);
}

int main() {
    int failed_tests = 0;
    for (const TestCase& t : registry()) {
        const int before = g_failures;
        t.fn();
        const bool ok = g_failures == before;
        std::cout << (ok ? "[ PASS ] " : "[ FAIL ] ") << t.name << '\n';
        if (!ok) ++failed_tests;
    }
    std::cout << registry().size() - failed_tests << "/" << registry().size() << " tests passed\n";
    return failed_tests == 0 ? 0 : 1;
}
