// SPDX-License-Identifier: Apache-2.0
// Foundation only: callable from the engine telemetry worker. No UIKit state.
__attribute__((visibility("default")))
int CSSourcePerformanceThermalState(void)
{
    @autoreleasepool {
        if (@available(iOS 11.0, *))
            return (int)[[NSProcessInfo processInfo] thermalState];
        return -1;
    }
}

__attribute__((visibility("default")))
void CSSourcePerformanceBundleVersion(char *app, char *build, size_t capacity)
{
    @autoreleasepool {
        NSBundle *bundle = [NSBundle mainBundle];
        const char *release = [[bundle objectForInfoDictionaryKey:@"CFBundleShortVersionString"] UTF8String];
        const char *version = [[bundle objectForInfoDictionaryKey:@"CFBundleVersion"] UTF8String];
        strlcpy(app, release ? release : "", capacity);
        strlcpy(build, version ? version : "", capacity);
    }
}
