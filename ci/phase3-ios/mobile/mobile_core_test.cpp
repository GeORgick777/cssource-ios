// SPDX-License-Identifier: Apache-2.0
#include "mobile_input.h"
#include <cassert>
#include <limits>

using namespace cssource;

int main() {
    TouchBuffer queue;
    FingerSlots<2> fingers;
    TouchSample batch[TouchBuffer::capacity];
    const TouchSample first{TouchKind::Begin, 10, 1, .1f, .2f};
    const TouchSample second{TouchKind::Begin, 20, 1, .8f, .3f};
    const TouchSample firstEnd{TouchKind::End, 10, 1, .1f, .2f};
    queue.push(first);
    queue.push(second);
    queue.push(firstEnd);
    assert(queue.drain(batch) == 3);
    assert(fingers.route(batch[0]) == 0);
    assert(fingers.route(batch[0]) == -1);
    assert(fingers.route(batch[1]) == 1);
    assert(fingers.route(batch[2]) == 0);
    assert(fingers.route(batch[2]) == -1);

    queue.push(first);
    queue.push({TouchKind::Suspend, 0, 0, 0, 0});
    queue.push(second);
    assert(queue.drain(batch) == 1 && batch[0].kind == TouchKind::Reset);
    fingers.reset();
    assert(fingers.route(firstEnd) == -1);
    queue.push({TouchKind::Resume, 0, 0, 0, 0});
    queue.push(first);
    assert(queue.drain(batch) == 2 && batch[0].kind == TouchKind::Reset);
    assert(fingers.route(batch[1]) == 0);
    for (unsigned i = 0; i <= TouchBuffer::capacity; ++i)
        queue.push(first);
    assert(queue.drain(batch) == 1 && batch[0].kind == TouchKind::Reset);

    const auto center = radialStick(.04f, -.04f);
    assert(center.side == 0 && center.forward == 0);
    const auto diagonal = radialStick(1, -1);
    assert(diagonal.side > 0 && diagonal.forward < 0);
    assert(std::abs(std::hypot(diagonal.side, diagonal.forward) - 1) < 1e-6f);
    const auto partial = radialStick(-.5f, 0);
    assert(partial.side > -.5f && partial.side < -.4f && partial.forward == 0);
    assert(radialStick(std::numeric_limits<float>::infinity(), 0).side == 0);
    const auto area = normalizedSafeArea(.08f, .02f, .96f, .9f);
    assert(area.left == .08f && std::abs(area.width - .88f) < .001f);
    assert(normalizedSafeArea(1, 0, 0, 1).width == 1);

    CrouchLatch crouch;
    assert(crouch.pressed());
    assert(!crouch.pressed());
    assert(crouch.pressed());
    assert(crouch.reset());
    assert(!crouch.reset());
}
