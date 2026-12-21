/*
 * d3d9metal_host.h -- the host table of libd3d9metal, for the D3D9METAL profile.
 *
 * libd3d9metal (mtld3d) draws Direct3D 9 with Metal in the process, and asks its host, through one
 * table per process, for what it cannot do alone: the CAMetalLayer to present into and the memory
 * the engine may dereference (native/include/d3d9metal.h of mtld3d; the same file is
 * ci/phase3-ios/d3d9metal/d3d9metal.h). The table is installed with d3d9metal_init, copied by the
 * library, and never removed.
 *
 * host.cpp builds it. materialsystem/shaderapidx9/shaderdevicedx8.cpp installs it in
 * CShaderDeviceMgrDx8::Connect, before Direct3DCreate9, which answers NULL until it is in.
 */
#ifndef D3D9METAL_HOST_H
#define D3D9METAL_HOST_H

/* True when the library has a host table: this one, or one installed before. False when the
 * library refused this one, after reporting why; Direct3DCreate9 then answers NULL. A call after
 * a successful one does nothing. */
bool D3D9Metal_InitHost( void );

struct IDirect3DDevice9;
// Included after the profile's D3D9 types by the draw and present callers.
bool D3D9Metal_IsShaderProbeMaterial( const char *name );
unsigned int D3D9Metal_RecordPresentAttempt();
unsigned int D3D9Metal_PendingReadbackAttempt();
bool D3D9Metal_IsReadbackAttempt( unsigned int attempt );
void D3D9Metal_DrawShaderProbe( IDirect3DDevice9 *device, D3DPRIMITIVETYPE mode, int baseVertex,
                              UINT minVertex, UINT vertices, UINT firstIndex, UINT primitives, unsigned int attempt );
// Read the completed back buffer at a few diagnostic Present calls, before handing it off.
void D3D9Metal_TraceBackBuffer( IDirect3DDevice9 *device, unsigned int attempt, bool colorProbe );

#endif /* D3D9METAL_HOST_H */
