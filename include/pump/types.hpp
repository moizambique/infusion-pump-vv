#pragma once
#include <cstdint>

namespace pump {

enum class State { Idle, Ready, Running, Paused, Alarm, Complete };
enum class Alarm { None, AirInLine, Occlusion, BatteryCritical };
enum class Warning { None, BatteryLow };

// Rates are stored in tenths of mL/h and volumes in tenths of mL, so all
// delivery arithmetic is exact integer math (no floating-point drift).
constexpr int kMinRateDmlh = 1;     // 0.1 mL/h
constexpr int kMaxRateDmlh = 9999;  // 999.9 mL/h
constexpr int kMinVtbiDml = 1;      // 0.1 mL
constexpr int kMaxVtbiDml = 99990;  // 9999.0 mL

constexpr int kOcclusionThresholdMmHg = 300;  // alarm when pressure > 300
constexpr int kBatteryLowPct = 20;            // warning when battery < 20
constexpr int kBatteryCriticalPct = 5;        // alarm when battery < 5

// Delivery accumulator: rate[0.1 mL/h] * elapsed seconds.
// One tenth of a millilitre equals 3600 accumulator units.
constexpr std::int64_t kAccPerDml = 3600;

const char* to_string(State s);
const char* to_string(Alarm a);
const char* to_string(Warning w);

}  // namespace pump
