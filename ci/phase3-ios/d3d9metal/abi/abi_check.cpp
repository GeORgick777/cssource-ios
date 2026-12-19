/*
 * abi_check.cpp -- pins the engine side of the libd3d9metal ABI.
 *
 * The engine (shaderapidx9) and libd3d9metal (mtld3d) exchange the D3D9 structures through the
 * ordinary d3d9.h interfaces: the engine declares a D3DPRESENT_PARAMETERS, a D3DADAPTER_IDENTIFIER9,
 * a D3DCAPS9, a D3DLOCKED_RECT on its stack and hands the address to a method; the library reads and
 * writes the fields at the offsets of *its* definition. The library is Rust, built for
 * aarch64-apple-ios from the Win32 structure definitions under natural alignment
 * (windows/types/src/*.rs of mtld3d). This translation unit is compiled with the engine's own
 * headers and the profile's shim, and refuses to compile when a layout differs.
 *
 * The expected values come from the Rust definitions of the fork at 101f37d3:
 *   - D3DPRESENT_PARAMETERS (device.rs), D3DADAPTER_IDENTIFIER9 (direct3d9.rs:365-383),
 *     D3DCAPS9 (device.rs:812-882), D3DPRESENTSTATS (device.rs:1673-1689, with its own
 *     size_of/offset_of asserts), D3DLOCKED_RECT / D3DLOCKED_BOX / D3DDEVICE_CREATION_PARAMETERS /
 *     D3DSURFACE_DESC / D3DDISPLAYMODE / D3DGAMMARAMP (device.rs), D3DVIEWPORT9, D3DBOX, D3DRECT
 *     (device.rs), D3DMATERIAL9, D3DCOLORVALUE, D3DVECTOR, D3DMATRIX (lib.rs), the buffer
 *     descriptors (vertex_buffer.rs, index_buffer.rs), D3DVERTEXELEMENT9 (vertex_decl.rs),
 *     D3DLIGHT9 (ff.rs);
 *   - D3D9MetalHost and D3D9MetalDisplayMode (native/include/d3d9metal.h), the host table
 *     d3d9metal_init copies.
 *
 * One difference is deliberate and asserted as such: D3DADAPTER_IDENTIFIER9. The library's
 * struct is 1100 bytes with an alignment of 4 (driver_version is [u32; 2] so that a 4-aligned
 * caller's stack copy stays valid on i686); the engine's is 1104 bytes with an alignment of 8,
 * because DriverVersion is a Win32 LARGE_INTEGER. Every field is at the same offset in both; the
 * library only ever touches the first 1100 bytes.
 *
 * ci/phase3-ios/check_d3d9metal_profile.py compiles this file, as a unit of shaderapidx9 in
 * each pass on the profile. On a host whose data model is not LP64 the pointer-bearing checks
 * fail on purpose: the file documents the arm64 iOS ABI.
 */
#include "tier0/platform.h"
#include "basetypes.h"
#include "d3d9metal/d3d9metal.h"
#include "d3d9metal/d3d9metal_d3d9.h"

#include <cstddef>

#define D3D9METAL_SIZE(type, size) static_assert( sizeof( type ) == ( size ), "sizeof(" #type ") != " #size )
#define D3D9METAL_OFFSET(type, member, offset) static_assert( offsetof( type, member ) == ( offset ), "offsetof(" #type ", " #member ") != " #offset )

// The checks below are written for the LP64 data model of arm64 iOS.
static_assert( sizeof( void * ) == 8, "the D3D9METAL ABI checks assume a 64-bit target" );
static_assert( sizeof( long ) == 8, "the D3D9METAL ABI checks assume an LP64 target" );

// Win32 scalar widths the library structures are built from (win32/windows.h).
D3D9METAL_SIZE( DWORD, 4 );
D3D9METAL_SIZE( LONG, 4 );
D3D9METAL_SIZE( ULONG, 4 );
D3D9METAL_SIZE( BOOL, 4 );
D3D9METAL_SIZE( HRESULT, 4 );
D3D9METAL_SIZE( GUID, 16 );
D3D9METAL_OFFSET( GUID, Data2, 4 );
D3D9METAL_OFFSET( GUID, Data4, 8 );
D3D9METAL_SIZE( LARGE_INTEGER, 8 );
D3D9METAL_OFFSET( LARGE_INTEGER, QuadPart, 0 );
D3D9METAL_OFFSET( LARGE_INTEGER, LowPart, 0 );
D3D9METAL_OFFSET( LARGE_INTEGER, HighPart, 4 );

// The host table, as native/include/d3d9metal.h of mtld3d lays it out.
D3D9METAL_SIZE( D3D9MetalDisplayMode, 12 );
D3D9METAL_OFFSET( D3D9MetalDisplayMode, refresh_hz, 8 );
D3D9METAL_SIZE( D3D9MetalHost, 88 );
D3D9METAL_OFFSET( D3D9MetalHost, size, 0 );
D3D9METAL_OFFSET( D3D9MetalHost, user, 8 );
D3D9METAL_OFFSET( D3D9MetalHost, metal_layer, 16 );
D3D9METAL_OFFSET( D3D9MetalHost, alloc_app, 24 );
D3D9METAL_OFFSET( D3D9MetalHost, free_app, 32 );
D3D9METAL_OFFSET( D3D9MetalHost, blocking_begin, 40 );
D3D9METAL_OFFSET( D3D9MetalHost, blocking_end, 48 );
D3D9METAL_OFFSET( D3D9MetalHost, vendor_id, 56 );
D3D9METAL_OFFSET( D3D9MetalHost, device_id, 58 );
D3D9METAL_OFFSET( D3D9MetalHost, cache_dir, 64 );
D3D9METAL_OFFSET( D3D9MetalHost, modes, 72 );
D3D9METAL_OFFSET( D3D9MetalHost, mode_count, 80 );

// Device creation and presentation.
D3D9METAL_SIZE( D3DPRESENT_PARAMETERS, 64 );
D3D9METAL_OFFSET( D3DPRESENT_PARAMETERS, BackBufferFormat, 8 );
D3D9METAL_OFFSET( D3DPRESENT_PARAMETERS, SwapEffect, 24 );
D3D9METAL_OFFSET( D3DPRESENT_PARAMETERS, hDeviceWindow, 32 );
D3D9METAL_OFFSET( D3DPRESENT_PARAMETERS, Windowed, 40 );
D3D9METAL_OFFSET( D3DPRESENT_PARAMETERS, Flags, 52 );
D3D9METAL_OFFSET( D3DPRESENT_PARAMETERS, FullScreen_RefreshRateInHz, 56 );
D3D9METAL_OFFSET( D3DPRESENT_PARAMETERS, PresentationInterval, 60 );

D3D9METAL_SIZE( D3DDEVICE_CREATION_PARAMETERS, 24 );
D3D9METAL_OFFSET( D3DDEVICE_CREATION_PARAMETERS, DeviceType, 4 );
D3D9METAL_OFFSET( D3DDEVICE_CREATION_PARAMETERS, hFocusWindow, 8 );
D3D9METAL_OFFSET( D3DDEVICE_CREATION_PARAMETERS, BehaviorFlags, 16 );

D3D9METAL_SIZE( D3DPRESENTSTATS, 32 );
D3D9METAL_OFFSET( D3DPRESENTSTATS, SyncQPCTime, 16 );
D3D9METAL_OFFSET( D3DPRESENTSTATS, SyncGPUTime, 24 );

// Adapter identity and capabilities.
D3D9METAL_SIZE( D3DADAPTER_IDENTIFIER9, 1104 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, Description, 512 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, DeviceName, 1024 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, DriverVersion, 1056 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, VendorId, 1064 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, DeviceId, 1068 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, SubSysId, 1072 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, Revision, 1076 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, DeviceIdentifier, 1080 );
D3D9METAL_OFFSET( D3DADAPTER_IDENTIFIER9, WHQLLevel, 1096 );
// WHQLLevel is the last field: the engine's copy has no byte the library's 1100-byte one lacks.
static_assert( offsetof( D3DADAPTER_IDENTIFIER9, WHQLLevel ) + sizeof( DWORD ) == 1100, "D3DADAPTER_IDENTIFIER9 must end at byte 1100 for libd3d9metal" );

D3D9METAL_SIZE( D3DCAPS9, 304 );
D3D9METAL_OFFSET( D3DCAPS9, MaxVertexW, 112 );
D3D9METAL_OFFSET( D3DCAPS9, StencilCaps, 136 );
D3D9METAL_OFFSET( D3DCAPS9, MaxPointSize, 176 );
D3D9METAL_OFFSET( D3DCAPS9, StretchRectFilterCaps, 244 );
D3D9METAL_OFFSET( D3DCAPS9, VS20Caps, 248 );
D3D9METAL_OFFSET( D3DCAPS9, PS20Caps, 264 );
D3D9METAL_OFFSET( D3DCAPS9, VertexTextureFilterCaps, 284 );
D3D9METAL_OFFSET( D3DCAPS9, MaxPixelShader30InstructionSlots, 300 );
D3D9METAL_SIZE( D3DVSHADERCAPS2_0, 16 );
D3D9METAL_SIZE( D3DPSHADERCAPS2_0, 20 );

// Resource locking and description.
D3D9METAL_SIZE( D3DLOCKED_RECT, 16 );
D3D9METAL_OFFSET( D3DLOCKED_RECT, pBits, 8 );
D3D9METAL_SIZE( D3DLOCKED_BOX, 16 );
D3D9METAL_OFFSET( D3DLOCKED_BOX, pBits, 8 );
D3D9METAL_SIZE( D3DBOX, 24 );
D3D9METAL_SIZE( D3DSURFACE_DESC, 32 );
D3D9METAL_OFFSET( D3DSURFACE_DESC, Width, 24 );
D3D9METAL_SIZE( D3DVERTEXBUFFER_DESC, 24 );
D3D9METAL_SIZE( D3DINDEXBUFFER_DESC, 20 );
D3D9METAL_SIZE( D3DVERTEXELEMENT9, 8 );
D3D9METAL_OFFSET( D3DVERTEXELEMENT9, Type, 4 );

// Fixed-function state and output.
D3D9METAL_SIZE( D3DCOLORVALUE, 16 );
D3D9METAL_SIZE( D3DVECTOR, 12 );
D3D9METAL_SIZE( D3DMATRIX, 64 );
D3D9METAL_SIZE( D3DMATERIAL9, 68 );
D3D9METAL_OFFSET( D3DMATERIAL9, Power, 64 );
D3D9METAL_SIZE( D3DLIGHT9, 104 );
D3D9METAL_OFFSET( D3DLIGHT9, Position, 52 );
D3D9METAL_OFFSET( D3DLIGHT9, Direction, 64 );
D3D9METAL_OFFSET( D3DLIGHT9, Phi, 100 );
D3D9METAL_SIZE( D3DVIEWPORT9, 24 );
D3D9METAL_OFFSET( D3DVIEWPORT9, MinZ, 16 );
D3D9METAL_SIZE( D3DRECT, 16 );
D3D9METAL_SIZE( D3DDISPLAYMODE, 16 );
D3D9METAL_SIZE( D3DGAMMARAMP, 1536 );
D3D9METAL_OFFSET( D3DGAMMARAMP, green, 512 );
D3D9METAL_OFFSET( D3DGAMMARAMP, blue, 1024 );

// D3DFORMAT: the engine's bitmap module converts D3DFORMAT to ImageFormat by value.
D3D9METAL_SIZE( D3DFORMAT, 4 );
static_assert( D3DFMT_A8R8G8B8 == 21 && D3DFMT_X8R8G8B8 == 22 && D3DFMT_R5G6B5 == 23 && D3DFMT_A8 == 28 && D3DFMT_DXT1 == 0x31545844 && D3DFMT_DXT5 == 0x35545844 && D3DFMT_UNKNOWN == 0, "D3DFORMAT values must be the Win32 ones libd3d9metal and the game data assume" );

// The entry points the engine links against are C symbols with the Win32 D3D9 signatures.
extern "C" IDirect3D9 *Direct3DCreate9( UINT SDKVersion );
static_assert( sizeof( D3D_SDK_VERSION ) == sizeof( int ), "D3D_SDK_VERSION" );
