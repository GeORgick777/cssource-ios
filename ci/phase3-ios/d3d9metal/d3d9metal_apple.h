/*
 * d3d9metal_apple.h -- what the D3D9METAL profile takes from Apple's frameworks.
 *
 * d3d9metal_apple.mm implements this with UIKit and Foundation, and is built into every image
 * that needs it (shaderapidx9 for the host of libd3d9metal, appframework for the size of the
 * screen): no image calls into another for it. The file has no engine header in it, and nothing
 * of the Win32 base: the Objective-C runtime's BOOL and the one the dx9sdk headers are compiled
 * against (win32/windows.h) are different types.
 */
#ifndef D3D9METAL_APPLE_H
#define D3D9METAL_APPLE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/*
 * Directory for the shader cache of libd3d9metal: Library/Caches/d3d9metal of the app, made on
 * the first call. A buffer that lives as long as the process; NULL when there is none, and the
 * library then keeps its cache next to the executable, which is read-only in an app bundle.
 */
const char *D3D9Metal_GetCacheDirectory( void );

/*
 * The panel of the device: width and height in pixels, long edge first (the game runs in
 * landscape), and its refresh rate in Hz. False when the screen reports no size.
 */
bool D3D9Metal_GetScreenMode( uint32_t *width, uint32_t *height, uint32_t *refreshHz );

// Metal's advisory working-set size, or zero if the device does not report it.
uint64_t D3D9Metal_GetRecommendedWorkingSetSize( void );

// Publish pending UIKit/CAMetalLayer changes on the main thread before the first present.
void D3D9Metal_CommitWindowLayer( void );

#ifdef __cplusplus
}
#endif

#endif /* D3D9METAL_APPLE_H */
