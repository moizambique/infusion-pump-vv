#pragma once

namespace pump {

// Hardware abstraction layer. On real hardware these would wrap an ADC
// (pressure, battery), a GPIO (air sensor) and a motor driver. Here the
// controller only ever sees this interface, which is what makes the whole
// device verifiable on a laptop.
class IHal {
public:
    virtual ~IHal() = default;
    virtual int pressure_mmhg() const = 0;
    virtual bool air_in_line() const = 0;
    virtual int battery_pct() const = 0;
    virtual void set_motor(bool on) = 0;
    virtual bool motor_on() const = 0;
};

}  // namespace pump
