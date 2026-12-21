/*
 * winutils.cpp -- the Win32 calls of the engine's D3D9 path, for the D3D9METAL profile.
 *
 * materialsystem/shaderapidx9/winutils.h declares six functions for the branches the engine's
 * D3D9 code takes after #ifdef _WIN32's #else. The ToGL build gets by with placeholders (its
 * winutils.cpp, which the profile does not compile): Sleep and ClientToScreen break into the
 * debugger when called, and IsIconic and GetCurrentThread answer fixed values. These are the real
 * ones for a window that is an SDL_Window (d3d9metal_view.h), plus GetClientRect, which the
 * profile shares with the Windows build (d3d9metal_win32.h).
 *
 * The code is what POSIX and iOS have of it. iOS has no thread affinity, and a window that is
 * the whole screen has no position of its own to report.
 */
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#if defined( __APPLE__ )
#include <mach/mach.h>
#endif

#include "winutils.h"
#include "d3d9metal/d3d9metal_win32.h"
#include "d3d9metal/d3d9metal_view.h"

// The client rectangle of the window: the size of its Metal view, at the origin. The D3D9 code
// asks for the default viewport, for the viewport it clamps while the window resizes, and for
// the destination rectangle of a present made during a resize.
BOOL GetClientRect( HWND hWnd, LPRECT lpRect )
{
	int width = 0;
	int height = 0;

	if ( !D3D9Metal_GetWindowDrawableSize( (SDL_Window *)hWnd, &width, &height ) )
	{
		return FALSE;
	}

	lpRect->left = 0;
	lpRect->top = 0;
	lpRect->right = width;
	lpRect->bottom = height;
	return TRUE;
}

// Sleep( 0 ) gives the rest of the time slice to a ready thread of equal priority, as on Windows
// (d3d_async.cpp, the engine's optional asynchronous D3D call replay, asks for exactly that).
void Sleep( unsigned int ms )
{
	if ( ms == 0 )
	{
		sched_yield();
		return;
	}

	timespec interval;
	interval.tv_sec = ms / 1000;
	interval.tv_nsec = ( ms % 1000 ) * 1000000L;
	nanosleep( &interval, NULL );
}

// Whether the window is minimized: CShaderDeviceDx8 asks before it presents. A window of iOS
// never is.
bool IsIconic( VD3DHWND hWnd )
{
	return ( SDL_GetWindowFlags( (SDL_Window *)hWnd ) & SDL_WINDOW_MINIMIZED ) != 0;
}

// Where the window's client area begins on the screen, added to the point: the one use is
// CShaderAPIDx8::GetFrontBufferImage, which cuts the window's rectangle out of the front buffer.
BOOL ClientToScreen( VD3DHWND hWnd, LPPOINT pPoint )
{
	int x = 0;
	int y = 0;

	SDL_GetWindowPosition( (SDL_Window *)hWnd, &x, &y );
	pPoint->x += x;
	pPoint->y += y;
	return TRUE;
}

// pthread_t is a pointer on Darwin and an integer on Linux; the engine only passes it back
// (to SetThreadAffinityMask).
void* GetCurrentThread()
{
	return (void *)(uintptr_t)pthread_self();
}

// iOS has no thread affinity: nothing to pin a thread to. No target of the tree builds the one
// caller (d3d_async.cpp); the definition is here because winutils.h declares the function.
void SetThreadAffinityMask( void *hThread, int nMask )
{
}

// The device's physical memory. The engine takes the amount of memory it may use from
// dwTotalPhys (CShaderDeviceBase, GetRam); the other fields are what iOS can tell.
void GlobalMemoryStatus( MEMORYSTATUS *pOut )
{
	memset( pOut, 0, sizeof( *pOut ) );
	pOut->dwLength = sizeof( *pOut );

	// The page count times the page size: the figure the ToGL build's winutils.cpp reads from
	// /proc/meminfo on Linux.
	const long pages = sysconf( _SC_PHYS_PAGES );
	const long pageSize = sysconf( _SC_PAGESIZE );
	const uint64_t total = pages > 0 && pageSize > 0 ? (uint64_t)pages * (uint64_t)pageSize : 0;
	uint64_t available = 0;
	bool availableRead = false;

#if defined( __APPLE__ )
	// What the kernel can hand out without writing anything away: the free, inactive and
	// purgeable pages. iOS has no page file, so the page-file fields stay at 0.
	vm_statistics64_data_t statistics;
	mach_msg_type_number_t count = HOST_VM_INFO64_COUNT;
	vm_size_t bytesPerPage = 0;
	if ( host_statistics64( mach_host_self(), HOST_VM_INFO64, (host_info64_t)&statistics, &count ) == KERN_SUCCESS
		&& host_page_size( mach_host_self(), &bytesPerPage ) == KERN_SUCCESS )
	{
		available = ( (uint64_t)statistics.free_count + statistics.inactive_count + statistics.purgeable_count )
			* (uint64_t)bytesPerPage;
		availableRead = true;
	}
#endif

	if ( total == 0 )
	{
		// Not read. Reported as unknown, not replaced by a figure of someone's choosing.
		return;
	}

	pOut->dwTotalPhys = (SIZE_T)total;
	if ( availableRead )
	{
		pOut->dwAvailPhys = (SIZE_T)( available < total ? available : total );
		pOut->dwMemoryLoad = (DWORD)( 100 - ( pOut->dwAvailPhys * 100 ) / total );
	}
}
