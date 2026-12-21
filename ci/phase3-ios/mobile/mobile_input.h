// SPDX-License-Identifier: Apache-2.0
#ifndef CSSOURCE_MOBILE_INPUT_H
#define CSSOURCE_MOBILE_INPUT_H

#include <cmath>

namespace cssource {

enum class TouchKind { Begin, Move, End, Reset, Suspend, Resume };

struct TouchSample {
    TouchKind kind;
    long long device;
    long long finger;
    float x, y;
};

// The SDL watcher and the game poller exchange whole batches under a short
// lock. If the producer overruns the buffer, release everything and require
// new gestures instead of dropping an arbitrary button-up.
class TouchBuffer {
public:
    static constexpr unsigned capacity = 128;

    void push(TouchSample sample) {
        if (sample.kind == TouchKind::Suspend || sample.kind == TouchKind::Resume) {
            active_ = sample.kind == TouchKind::Resume;
            sample.kind = TouchKind::Reset;
        }
        if (sample.kind == TouchKind::Reset || count_ == capacity) {
            count_ = 0;
            samples_[count_++] = {TouchKind::Reset, 0, 0, 0, 0};
            return;
        }
        if (active_)
            samples_[count_++] = sample;
    }

    unsigned drain(TouchSample (&batch)[capacity]) {
        for (unsigned i = 0; i < count_; ++i)
            batch[i] = samples_[i];
        const unsigned count = count_;
        count_ = 0;
        return count;
    }

private:
    TouchSample samples_[capacity]{};
    unsigned count_ = 0;
    bool active_ = true;
};

template <int Count>
class FingerSlots {
public:
    int route(const TouchSample &sample) {
        int vacant = -1;
        for (int i = 0; i < Count; ++i) {
            auto &slot = slots_[i];
            if (!slot.active) {
                if (vacant < 0)
                    vacant = i;
            } else if (slot.device == sample.device && slot.finger == sample.finger) {
                if (sample.kind == TouchKind::Begin)
                    return -1;
                if (sample.kind == TouchKind::End)
                    slot.active = false;
                return i;
            }
        }
        if (vacant >= 0 && sample.kind == TouchKind::Begin) {
            slots_[vacant] = {sample.device, sample.finger, true};
            return vacant;
        }
        return -1;
    }

    void reset() {
        for (auto &slot : slots_)
            slot.active = false;
    }

private:
    struct Slot {
        long long device, finger;
        bool active;
    };
    Slot slots_[Count]{};
};

struct Stick {
    float side, forward;
};

struct SafeArea {
    float left, top, width, height;
};

inline SafeArea normalizedSafeArea(float left, float top, float right, float bottom) {
    if (!(left >= 0 && top >= 0 && right <= 1 && bottom <= 1 && right > left && bottom > top))
        return {0, 0, 1, 1};
    return {left, top, right - left, bottom - top};
}

constexpr int mobileButtonSource = -2;

class CrouchLatch {
public:
    bool pressed() { return held_ = !held_; }
    bool reset() {
        const bool wasHeld = held_;
        held_ = false;
        return wasHeld;
    }

private:
    bool held_ = false;
};

inline Stick radialStick(float side, float forward) {
    if (!std::isfinite(side) || !std::isfinite(forward))
        return {0, 0};
    const float length = std::hypot(side, forward);
    constexpr float deadZone = 0.12f;
    if (length <= deadZone)
        return {0, 0};
    const float magnitude = length < 1 ? (length - deadZone) / (1 - deadZone) : 1;
    return {side / length * magnitude, forward / length * magnitude};
}

} // namespace cssource
#endif
