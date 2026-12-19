#include "pump/controller.hpp"

#include <algorithm>

namespace pump {

Controller::Controller(IHal& hal) : hal_(hal) { hal_.set_motor(false); }

Warning Controller::warning() const {
    return hal_.battery_pct() < kBatteryLowPct ? Warning::BatteryLow : Warning::None;
}

Alarm Controller::active_fault() const {
    // Most severe first.
    if (hal_.air_in_line()) return Alarm::AirInLine;
    if (hal_.pressure_mmhg() > kOcclusionThresholdMmHg) return Alarm::Occlusion;
    if (hal_.battery_pct() < kBatteryCriticalPct) return Alarm::BatteryCritical;
    return Alarm::None;
}

void Controller::raise(Alarm a) {
    alarm_ = a;
    state_ = State::Alarm;
    hal_.set_motor(false);  // fail-safe: motor off before anything else
}

Result Controller::set_rate(int rate_dmlh) {
    if (state_ != State::Idle && state_ != State::Ready && state_ != State::Paused) {
        return Result::ErrNotAllowed;
    }
    if (rate_dmlh < kMinRateDmlh || rate_dmlh > kMaxRateDmlh) return Result::ErrRange;
    rate_ = rate_dmlh;
    if (state_ == State::Idle && vtbi_ > 0) state_ = State::Ready;
    return Result::Ok;
}

Result Controller::set_vtbi(int vtbi_dml) {
    if (state_ != State::Idle && state_ != State::Ready && state_ != State::Paused) {
        return Result::ErrNotAllowed;
    }
    if (vtbi_dml < kMinVtbiDml || vtbi_dml > kMaxVtbiDml) return Result::ErrRange;
    // Never accept a target that has already been reached.
    if (acc_ > 0 && static_cast<std::int64_t>(vtbi_dml) * kAccPerDml <= acc_) {
        return Result::ErrVtbiBelowDelivered;
    }
    vtbi_ = vtbi_dml;
    if (state_ == State::Idle && rate_ > 0) state_ = State::Ready;
    return Result::Ok;
}

Result Controller::start() {
    if (state_ != State::Ready) return Result::ErrNotAllowed;
    if (active_fault() != Alarm::None) return Result::ErrPrecondition;
    state_ = State::Running;
    hal_.set_motor(true);
    return Result::Ok;
}

Result Controller::pause() {
    if (state_ != State::Running) return Result::ErrNotAllowed;
    hal_.set_motor(false);
    state_ = State::Paused;
    return Result::Ok;
}

Result Controller::resume() {
    if (state_ != State::Paused) return Result::ErrNotAllowed;
    if (active_fault() != Alarm::None) return Result::ErrPrecondition;
    state_ = State::Running;
    hal_.set_motor(true);
    return Result::Ok;
}

Result Controller::stop() {
    if (state_ == State::Idle) return Result::ErrNotAllowed;
    hal_.set_motor(false);
    state_ = State::Idle;
    alarm_ = Alarm::None;
    rate_ = 0;
    vtbi_ = 0;
    acc_ = 0;
    return Result::Ok;
}

void Controller::reset() {
    hal_.set_motor(false);
    state_ = State::Idle;
    alarm_ = Alarm::None;
    rate_ = 0;
    vtbi_ = 0;
    acc_ = 0;
}

Result Controller::ack() {
    if (state_ != State::Alarm) return Result::ErrNotAllowed;
    if (active_fault() != Alarm::None) return Result::ErrCauseActive;
    alarm_ = Alarm::None;
    state_ = State::Paused;  // never restarts by itself: the user must RESUME
    return Result::Ok;
}

void Controller::tick() {
    if (state_ != State::Running) return;

    // Safety checks always run before any volume is delivered.
    const Alarm fault = active_fault();
    if (fault != Alarm::None) {
        raise(fault);
        return;
    }

    const std::int64_t remaining = target_acc() - acc_;
    acc_ += std::min<std::int64_t>(rate_, remaining);  // can never overshoot VTBI
    if (acc_ >= target_acc()) {
        state_ = State::Complete;
        hal_.set_motor(false);
    }
}

}  // namespace pump
