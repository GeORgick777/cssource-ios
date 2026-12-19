/*
 * d3d9metal_d3d9.h -- the engine's D3D9 types for the D3D9METAL profile.
 *
 * Included from public/togl/rendermechanism.h instead of ToGL. It includes the dx9sdk headers of
 * the pinned tree (Microsoft DirectX 9 headers) plus the profile's own Win32 base, and gives the
 * engine the same names and layouts its Windows build has: IDirect3D9, IDirect3DDevice9, the
 * D3D* structures and enums, D3DX math and shader helpers.
 *
 * _WIN32 is defined for the duration of the include only. Two declarations in d3d9types.h take a
 * different shape without it: D3DADAPTER_IDENTIFIER9 gets a 64-bit DriverVersion as a Win32
 * LARGE_INTEGER with LowPart/HighPart/QuadPart, which is what the engine reads
 * (materialsystem/shaderapidx9/shaderdevicedx8.cpp, GetAdapterInfo) and what libd3d9metal writes
 * (two 32-bit halves at offset 1056), and D3DPRESENTSTATS takes the Win64 field set. The macro
 * is restored afterwards: the rest of the engine keeps compiling as POSIX code.
 *
 * d3d9metal_win32.h is included at the end, outside the push and the pop: it declares
 * GetClientRect, which the engine's D3D9 code calls wherever this header's types are.
 *
 * Nothing here packs structures. The pack(4) lines of d3d9types.h and d3d9caps.h apply to
 * _X86_/_IA64_ only, which this profile never defines, so every structure is laid out under the
 * arm64 natural alignment the library uses. ci/phase3-ios/d3d9metal/abi/abi_check.cpp pins the
 * result.
 */
#ifndef D3D9METAL_D3D9_H
#define D3D9METAL_D3D9_H

#pragma push_macro("_WIN32")
#pragma push_macro("WIN32")
#ifndef _WIN32
#define _WIN32 1
#endif
#ifndef WIN32
#define WIN32 1
#endif

#define COM_NO_WINDOWS_H
#include <objbase.h>
#include <windows.h>
#include "d3d9.h"
#include "d3dx9.h"

#pragma pop_macro("WIN32")
#pragma pop_macro("_WIN32")

// After the Win32 base: the profile's declaration of the one Win32 call the engine's D3D9 path
// makes on every platform of the profile, GetClientRect (materialsystem/shaderapidx9/winutils.h
// declares the other six itself).
#include "d3d9metal/d3d9metal_win32.h"

#endif /* D3D9METAL_D3D9_H */
