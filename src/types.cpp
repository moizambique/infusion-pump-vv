#include "pump/types.hpp"

namespace pump {

const char* to_string(State s) {
    switch (s) {
        case State::Idle: return "IDLE";
        case State::Ready: return "READY";
        case State::Running: return "RUNNING";
        case State::Paused: return "PAUSED";
        case State::Alarm: return "ALARM";
        case State::Complete: return "COMPLETE";
    }
    return "UNKNOWN";
}

const char* to_string(Alarm a) {
    switch (a) {
        case Alarm::None: return "NONE";
        case Alarm::AirInLine: return "AIR_IN_LINE";
        case Alarm::Occlusion: return "OCCLUSION";
        case Alarm::BatteryCritical: return "BATTERY_CRITICAL";
    }
    return "UNKNOWN";
}

const char* to_string(Warning w) {
    switch (w) {
        case Warning::None: return "NONE";
        case Warning::BatteryLow: return "BATTERY_LOW";
    }
    return "UNKNOWN";
}

}  // namespace pump
