/*
 * host.cpp -- the host of libd3d9metal in the D3D9METAL profile.
 *
 * libd3d9metal (mtld3d) draws Direct3D 9 with Metal in the process, without Wine. For what it
 * cannot do alone it asks its host through one table per process
 * (native/include/d3d9metal.h of mtld3d; ci/phase3-ios/d3d9metal/d3d9metal.h is that file). This
 * is the table of CSSource-iOS:
 *
 * - metal_layer: the CAMetalLayer of the game window's Metal view (d3d9metal_view.h) and its
 *   size in pixels, the size of a back buffer the library presents 1:1;
 * - alloc_app, free_app: posix_memalign and free at the alignment the library asks for, with
 *   NULL for a request posix_memalign refuses, as the library's own headless test host answers
 *   (native/d3d9metal/tests/headless.rs). The library's threads read and write this memory, so
 *   it stays mapped until free_app;
 * - blocking_begin, blocking_end: none. They are for a host that has something to do while one
 *   of its threads waits inside the library; this one has not;
 * - vendor_id: NVIDIA (0x10DE), device_id: the library's own. The engine's D3D9 code keys
 *   vendor-specific paths on the id (materialsystem/shaderapidx9/shaderdevicedx8.cpp,
 *   GetCaps). With any other vendor it reports no shadow depth textures ("Other vendor or old
 *   hardware"); with NVIDIA it asks the library for the NVIDIA depth formats, which the
 *   library's caps list, and takes its NVIDIA paths for fog colour and alpha-to-coverage, each
 *   decided by what the library answers to a format probe. source-recomp hands Source the same
 *   id for the same reason (docs/d3d9-bridge.md);
 * - cache_dir: Library/Caches/d3d9metal of the app, for the library's shader cache. The default,
 *   the executable's directory, is inside the app bundle and read-only on a device;
 * - modes: the panel of the device alone, in pixels and at its refresh rate (d3d9metal_apple.h).
 *   The library reads the refresh rate of the first mode to pace presenting.
 *
 * The table is installed before Direct3DCreate9 (CShaderDeviceMgrDx8::Connect) and never removed.
 */
#include <stdlib.h>
#include <string.h>

#include "tier0/dbg.h"

#include "d3d9metal/d3d9metal.h"
#include "d3d9metal/d3d9metal_apple.h"
#include "d3d9metal/d3d9metal_host.h"
#include "d3d9metal/d3d9metal_view.h"

// The PCI id of NVIDIA, which the engine's D3D9 code keys on (VENDORID_NVIDIA in
// materialsystem/shaderapidx9/hardwareconfig.h); see the top of the file.
const uint16_t D3D9METAL_VENDOR_ID_NVIDIA = 0x10DE;

static D3D9MetalHost s_Host;
static bool s_HostInstalled;
// The library keeps the pointer: the mode lives as long as the process.
static D3D9MetalDisplayMode s_DisplayMode;

// The callbacks are declared with C linkage, the linkage of the table's function pointer types.
extern "C" {

// The layer of the window's Metal view and its size in pixels, or NULL without a view. The
// library retains the layer; the pointer is SDL's, borrowed.
static void *D3D9Metal_MetalLayer( void *user, void *hwnd, uint32_t *width, uint32_t *height )
{
	SDL_Window *window = (SDL_Window *)hwnd;
	void *layer = D3D9Metal_GetWindowLayer( window );

	if ( layer == NULL )
	{
		return NULL;
	}

	int pixelWidth = 0;
	int pixelHeight = 0;
	D3D9Metal_GetWindowDrawableSize( window, &pixelWidth, &pixelHeight );
	*width = pixelWidth > 0 ? (uint32_t)pixelWidth : 0;
	*height = pixelHeight > 0 ? (uint32_t)pixelHeight : 0;
	return layer;
}

// posix_memalign refuses an alignment that is not a power of two or smaller than a pointer, and
// reports it through its result: NULL is then the answer. The library never asks for zero bytes.
static void *D3D9Metal_AllocApp( void *user, size_t size, size_t align )
{
	void *block = NULL;

	return posix_memalign( &block, align, size ) == 0 ? block : NULL;
}

static void D3D9Metal_FreeApp( void *user, void *ptr, size_t size )
{
	free( ptr );
}

} // extern "C"

bool D3D9Metal_InitHost( void )
{
	if ( s_HostInstalled )
	{
		return true;
	}

	memset( &s_Host, 0, sizeof( s_Host ) );
	s_Host.size = (uint32_t)sizeof( D3D9MetalHost );
	s_Host.metal_layer = D3D9Metal_MetalLayer;
	s_Host.alloc_app = D3D9Metal_AllocApp;
	s_Host.free_app = D3D9Metal_FreeApp;
	s_Host.vendor_id = D3D9METAL_VENDOR_ID_NVIDIA;

	s_Host.cache_dir = D3D9Metal_GetCacheDirectory();
	if ( s_Host.cache_dir == NULL )
	{
		// The library then keeps its cache next to the executable, which is read-only in an app
		// bundle: nothing of the cache survives a launch.
		Warning( "D3D9METAL: no directory for the shader cache of libd3d9metal.\n" );
	}

	if ( D3D9Metal_GetScreenMode( &s_DisplayMode.width, &s_DisplayMode.height, &s_DisplayMode.refresh_hz ) )
	{
		s_Host.modes = &s_DisplayMode;
		s_Host.mode_count = 1;
	}
	else
	{
		Warning( "D3D9METAL: the screen reports no size; libd3d9metal reports 1920x1080 at 60 Hz as the display mode.\n" );
	}

	const int status = d3d9metal_init( &s_Host );
	if ( status == D3D9METAL_OK )
	{
		s_HostInstalled = true;
		return true;
	}
	if ( status == D3D9METAL_E_ALREADY )
	{
		// A second copy of the library in the process answers this. The profile links it into
		// shaderapidx9 and no other image; the copy that has a table keeps the one installed first.
		Warning( "D3D9METAL: libd3d9metal has a host table already; this one is not installed.\n" );
		return true;
	}

	Warning( "D3D9METAL: libd3d9metal refused the host table (error %d); Direct3DCreate9 answers NULL.\n", status );
	return false;
}
