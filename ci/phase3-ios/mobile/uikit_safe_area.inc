// SPDX-License-Identifier: Apache-2.0
// The UIView callbacks publish a normalized rectangle. Engine consumers never
// call UIKit; a single atomic word keeps all four edges from the same layout.
static _Atomic(uint64_t) cssourceSafeArea;

static uint64_t CSSourceSafeAreaEdge(CGFloat value)
{
    return (uint64_t)(MIN(1, MAX(0, value)) * 65535);
}

__attribute__((visibility("default")))
void CSSourceReadSafeArea(float *edges)
{
    const uint64_t value = atomic_load_explicit(&cssourceSafeArea, memory_order_relaxed);
    if (value)
        for (unsigned i = 0; i < 4; ++i)
            edges[i] = (float)((value >> (i * 16)) & 65535) / 65535.0f;
}

static void CSSourceUpdateSafeArea(UIView *view)
{
    const CGSize size = view.bounds.size;
    if (size.width <= 0 || size.height <= 0)
        return;
    const UIEdgeInsets insets = view.safeAreaInsets;
    const uint64_t left = CSSourceSafeAreaEdge(insets.left / size.width);
    const uint64_t top = CSSourceSafeAreaEdge(insets.top / size.height);
    const uint64_t right = CSSourceSafeAreaEdge(1 - insets.right / size.width);
    const uint64_t bottom = CSSourceSafeAreaEdge(1 - insets.bottom / size.height);
    atomic_store_explicit(&cssourceSafeArea, left | top << 16 | right << 32 | bottom << 48, memory_order_relaxed);
}
