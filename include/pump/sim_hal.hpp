#pragma once
#include "pump/hal.hpp"

namespace pump {

// Simulated hardware with fault-injection setters used by the test suites.
class SimHal : public IHal {
public:
    int pressure_mmhg() const override { return pressure_; }
    bool air_in_line() const override { return air_; }
    int battery_pct() const override { return battery_; }
    void set_motor(bool on) override { motor_ = on; }
    bool motor_on() const override { return motor_; }

    void set_pressure(int mmhg) { pressure_ = mmhg; }
    void set_air(bool present) { air_ = present; }
    void set_battery(int pct) { battery_ = pct; }
    void reset() { *this = SimHal(); }

private:
    int pressure_ = 0;
    bool air_ = false;
    int battery_ = 100;
    bool motor_ = false;
};

}  // namespace pump
