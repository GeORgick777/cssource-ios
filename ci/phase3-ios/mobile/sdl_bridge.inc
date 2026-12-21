// SPDX-License-Identifier: Apache-2.0
namespace {
cssource::TouchBuffer cssourceTouchBuffer;
cssource::FingerSlots<TOUCH_FINGER_MAX_COUNT> cssourceFingerSlots;
std::mutex cssourceTouchMutex;
Uint32 cssourceResetEvent = 0;

void CSSourceConfigureResetEvent()
{
    using SetEvent = void (*)(Uint32);
    const auto set = reinterpret_cast<SetEvent>(dlsym(RTLD_DEFAULT, "CSSourceSetTouchResetEvent"));
    if (set)
    {
        const Uint32 type = SDL_RegisterEvents(1);
        cssourceResetEvent = type == Uint32(-1) ? 0 : type;
        set(cssourceResetEvent);
    }
}

int CSSourceTouchWatch(void *, SDL_Event *event)
{
    using cssource::TouchKind;
    cssource::TouchSample sample{};
    switch (event->type)
    {
        case SDL_FINGERDOWN:
        case SDL_FINGERMOTION:
        case SDL_FINGERUP:
            sample = {
                event->type == SDL_FINGERDOWN ? TouchKind::Begin :
                    event->type == SDL_FINGERUP ? TouchKind::End : TouchKind::Move,
                event->tfinger.touchId, event->tfinger.fingerId,
                event->tfinger.x, event->tfinger.y
            };
            break;
        case SDL_APP_WILLENTERBACKGROUND:
        case SDL_APP_TERMINATING:
            sample.kind = TouchKind::Suspend;
            break;
        case SDL_APP_DIDENTERFOREGROUND:
            sample.kind = TouchKind::Resume;
            break;
        case SDL_WINDOWEVENT:
            if (event->window.event == SDL_WINDOWEVENT_FOCUS_LOST)
                sample.kind = TouchKind::Suspend;
            else if (event->window.event == SDL_WINDOWEVENT_FOCUS_GAINED)
                sample.kind = TouchKind::Resume;
            else if (event->window.event == SDL_WINDOWEVENT_SIZE_CHANGED)
                sample.kind = TouchKind::Reset;
            else
                return 1;
            break;
        default:
            if (!cssourceResetEvent || event->type != cssourceResetEvent)
                return 1;
            sample.kind = TouchKind::Reset;
            break;
    }
    const std::lock_guard<std::mutex> lock(cssourceTouchMutex);
    cssourceTouchBuffer.push(sample);
    return 1;
}
} // namespace

void CInputSystem::PollCSSourceTouch()
{
    if (!m_bTouchInitialized)
        return;

    using cssource::TouchKind;
    cssource::TouchSample batch[cssource::TouchBuffer::capacity];
    unsigned count;
    {
        const std::lock_guard<std::mutex> lock(cssourceTouchMutex);
        count = cssourceTouchBuffer.drain(batch);
    }
    for (unsigned i = 0; i < count; ++i)
    {
        const auto &sample = batch[i];
        if (sample.kind == TouchKind::Reset)
        {
            cssourceFingerSlots.reset();
            memset(m_touchAccumX, 0, sizeof(m_touchAccumX));
            memset(m_touchAccumY, 0, sizeof(m_touchAccumY));
            PostEvent(IE_CSSourceTouchReset, m_nLastSampleTick);
            continue;
        }
        const int slot = cssourceFingerSlots.route(sample);
        if (slot < 0)
            continue;
        const int type = sample.kind == TouchKind::Begin ? IE_FingerDown :
                         sample.kind == TouchKind::End ? IE_FingerUp : IE_FingerMotion;
        FingerEvent(type, slot, sample.x, sample.y, 0, 0);
    }
}
