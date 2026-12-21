/*
 * d3d9metal_apple.mm -- what the D3D9METAL profile takes from Apple's frameworks.
 *
 * Two things need UIKit and Foundation, and nothing else of the profile does: the physical
 * screen, which libd3d9metal reports as the adapter's one display mode (d3d9metal/host.cpp) and
 * which the engine builds its render target from (IOS_GetScreenPixelSize, for
 * appframework/sdlmgr.cpp), and a directory the app may write to, for the library's shader cache.
 *
 * The size comes from UIScreen.nativeBounds and not from SDL. SDL's desktop mode is the screen's
 * bounds in points, oriented as the status bar was when SDL enumerated the displays
 * (thirdparty/SDL-src/src/video/uikit/SDL_uikitmodes.m, UIKit_AddDisplay). nativeBounds is the
 * screen in pixels, "based on the device in a portrait-up orientation", and "does not change as
 * the device rotates" (Apple's documentation of UIScreen). The game runs in landscape, so the
 * screen is reported long edge first.
 *
 * This file is built into shaderapidx9 and into appframework (see d3d9metal_apple.h). It includes
 * no engine header and nothing of the profile's Win32 base.
 */
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <QuartzCore/CATransaction.h>
#import <UIKit/UIKit.h>

#include <stdio.h>

#include "d3d9metal/d3d9metal_apple.h"

// The screen in pixels, long edge first. Both zero when there is no screen.
static void D3D9Metal_ScreenPixels( uint32_t *pWidth, uint32_t *pHeight )
{
	CGSize size = [UIScreen mainScreen].nativeBounds.size;
	CGFloat width = size.width;
	CGFloat height = size.height;
	if ( !( width > 0 ) || !( height > 0 ) )
	{
		*pWidth = 0;
		*pHeight = 0;
	}
	else if ( width >= height )
	{
		*pWidth = (uint32_t)width;
		*pHeight = (uint32_t)height;
	}
	else
	{
		*pWidth = (uint32_t)height;
		*pHeight = (uint32_t)width;
	}
}

/*
 * The size of the screen for the engine, in pixels and in landscape. appframework/sdlmgr.cpp
 * declares it (extern "C", with `uint` of public/tier0/platform.h, which is unsigned int) and
 * reads it in CSDLMgr::GetDesktopResolution; the ToGL build took it from its
 * glmrendererinfo_ios.mm, which the profile does not build.
 */
extern "C" void IOS_GetScreenPixelSize( unsigned int *pWidth, unsigned int *pHeight )
{
	uint32_t width = 0;
	uint32_t height = 0;

	D3D9Metal_ScreenPixels( &width, &height );
	if ( width == 0 || height == 0 )
	{
		// The engine sizes its render target from this: zeros will be seen in what it makes of
		// them, and this line says where they came from. No figure is put in their place.
		NSLog( @"D3D9METAL: UIKit reports no size for the screen; IOS_GetScreenPixelSize answers 0x0." );
	}
	*pWidth = width;
	*pHeight = height;
}

static char s_CacheDirectory[1024];

const char *D3D9Metal_GetCacheDirectory( void )
{
	if ( s_CacheDirectory[0] != '\0' )
	{
		return s_CacheDirectory;
	}

	// ~/Library/Caches/<app>: the place of what iOS may purge and a launch may rebuild.
	NSArray *caches = NSSearchPathForDirectoriesInDomains( NSCachesDirectory, NSUserDomainMask, YES );
	NSString *directory = [[caches firstObject] stringByAppendingPathComponent:@"d3d9metal"];
	NSError *error = nil;
	if ( ![NSFileManager.defaultManager createDirectoryAtPath:directory
												   withIntermediateDirectories:YES
																	attributes:nil
																		 error:&error] )
	{
		NSLog( @"D3D9METAL: no directory for the shader cache of libd3d9metal (%@)", error );
		return NULL;
	}

	snprintf( s_CacheDirectory, sizeof( s_CacheDirectory ), "%s", directory.fileSystemRepresentation );
	return s_CacheDirectory;
}

bool D3D9Metal_GetScreenMode( uint32_t *width, uint32_t *height, uint32_t *refreshHz )
{
	D3D9Metal_ScreenPixels( width, height );
	// The most frames the panel draws in a second: 60, or 120 on ProMotion (Apple's
	// documentation of UIScreen.maximumFramesPerSecond). The library reads 0 as 60.
	*refreshHz = (uint32_t)[UIScreen mainScreen].maximumFramesPerSecond;
	return *width > 0 && *height > 0;
}

uint64_t D3D9Metal_GetRecommendedWorkingSetSize( void )
{
	id<MTLDevice> device = MTLCreateSystemDefaultDevice();
	uint64_t bytes = device ? (uint64_t)device.recommendedMaxWorkingSetSize : 0;
#if !__has_feature(objc_arc)
	[device release];
#endif
	return bytes;
}

void D3D9Metal_CommitWindowLayer( void )
{
	if ( [NSThread isMainThread] )
	{
		// Source remains inside SDL_main and pumps UIKit with brief nested run loops.
		// Submit the startup layer changes before mtld3d's presenter asks for a drawable.
		[CATransaction flush];
	}
}
