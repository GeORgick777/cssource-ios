/*
 * d3d9metal_win32.h -- the Win32 calls the engine's D3D9 path makes, for the D3D9METAL profile.
 *
 * The Windows build gets them from <windows.h>. Off Windows, materialsystem/shaderapidx9/winutils.h
 * declares six of them (Sleep, IsIconic, ClientToScreen, GetCurrentThread, SetThreadAffinityMask,
 * GlobalMemoryStatus) for the branches after #ifdef _WIN32; the ToGL build replaced the seventh,
 * GetClientRect, with toglGetClientRect. The D3D9METAL profile compiles what the Windows build
 * compiles (#if !defined( DX_TO_GL_ABSTRACTION )), so GetClientRect is back, and all seven are the
 * profile's own code in d3d9metal/winutils.cpp: winutils.h keeps its six declarations, and the
 * ToGL winutils.cpp is not compiled.
 *
 * HWND is the SDL_Window* of the game window: engine/sys_getmodes.cpp hands it to the material
 * system as the device window, and materialsystem/shaderapidx9/shaderdevicedx8.cpp keeps it as
 * m_hWnd and m_ViewHWnd. The size the calls report is the Metal view of that window
 * (d3d9metal_view.h), which is what the device presents into.
 *
 * Included from d3d9metal_d3d9.h once the dx9sdk headers and their Win32 base are in.
 */
#ifndef D3D9METAL_WIN32_H
#define D3D9METAL_WIN32_H

/* The client rectangle of the window in pixels, left and top at 0. Nonzero when the window has a
 * Metal view; the rectangle is left alone otherwise. */
BOOL GetClientRect( HWND hWnd, LPRECT lpRect );

#endif /* D3D9METAL_WIN32_H */
