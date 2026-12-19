#pragma once
#include <cstdint>

#include "pump/hal.hpp"
#include "pump/types.hpp"

namespace pump {

enum class Result {
    Ok,
    ErrNotAllowed,
    ErrRange,
    ErrCauseActive,
    ErrPrecondition,
    ErrVtbiBelowDelivered,
};

// Infusion controller state machine.
//
//   IDLE --(rate+VTBI set)--> READY --START--> RUNNING <--RESUME-- PAUSED
//   RUNNING --PAUSE--> PAUSED          RUNNING --fault--> ALARM --ACK--> PAUSED
//   RUNNING --VTBI delivered--> COMPLETE        any --STOP--> IDLE
class Controller {
public:
    explicit Controller(IHal& hal);

    Result set_rate(int rate_dmlh);
    Result set_vtbi(int vtbi_dml);
    Result start();
    Result pause();
    Result resume();
    Result stop();
    Result ack();

    // Simulation/test hook: return to the power-on state from any state.
    void reset();

    // Advance the control loop by one second.
    void tick();

    State state() const { return state_; }
    Alarm alarm() const { return alarm_; }
    Warning warning() const;
    int rate_dmlh() const { return rate_; }
    int vtbi_dml() const { return vtbi_; }
    std::int64_t delivered_acc() const { return acc_; }

private:
    Alarm active_fault() const;
    void raise(Alarm a);
    std::int64_t target_acc() const { return static_cast<std::int64_t>(vtbi_) * kAccPerDml; }

    IHal& hal_;
    State state_ = State::Idle;
    Alarm alarm_ = Alarm::None;
    int rate_ = 0;
    int vtbi_ = 0;
    std::int64_t acc_ = 0;
};

}  // namespace pump
