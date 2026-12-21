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
#include "tier0/icommandline.h"
#include "tier1/strtools.h"

#include "d3d9metal/d3d9metal.h"
#include "d3d9metal/d3d9metal_apple.h"
#include "d3d9metal/d3d9metal_d3d9.h"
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

// ps_2_0: def c0, 1, 1, 0, 1; mov oC0, c0. No texture or external constant.
static const DWORD s_ProbePS[] = {
	0xffff0200, 0x05000051, 0xa00f0000, 0x3f800000, 0x3f800000, 0, 0x3f800000,
	0x02000001, 0x800f0800, 0xa0e40000, 0x0000ffff
};

bool D3D9Metal_IsShaderProbeMaterial( const char *name )
{
	static const bool enabled = CommandLine()->FindParm( "-cssource-metal-present-trace" ) &&
	                            CommandLine()->FindParm( "-cssource-metal-vgui-probe" );
	return enabled && !Q_stricmp( name, "vgui_white_shader_probe" );
}

// Draws and Present update the same counter under the Source shader API lock.
static unsigned int s_PresentAttempts;

unsigned int D3D9Metal_RecordPresentAttempt()
{
	return ++s_PresentAttempts;
}

bool D3D9Metal_IsReadbackAttempt( unsigned int attempt )
{
	return attempt == 8 || attempt == 120 || attempt == 360;
}

unsigned int D3D9Metal_PendingReadbackAttempt()
{
	const unsigned int attempt = s_PresentAttempts + 1;
	return D3D9Metal_IsReadbackAttempt( attempt ) ? attempt : 0;
}

void D3D9Metal_DrawShaderProbe( IDirect3DDevice9 *device, D3DPRIMITIVETYPE mode, int baseVertex,
                              UINT minVertex, UINT vertices, UINT firstIndex, UINT primitives, unsigned int attempt )
{
	IDirect3DPixelShader9 *previous = NULL;
	IDirect3DPixelShader9 *constant = NULL;
	HRESULT setup = device->GetPixelShader( &previous );
	if ( SUCCEEDED( setup ) )
		setup = device->CreatePixelShader( s_ProbePS, &constant );
	if ( SUCCEEDED( setup ) )
		setup = device->SetPixelShader( constant );

	HRESULT draw = setup;
	HRESULT restore = S_OK;
	if ( SUCCEEDED( setup ) )
	{
		draw = device->DrawIndexedPrimitive( mode, baseVertex, minVertex, vertices, firstIndex, primitives );
		restore = device->SetPixelShader( previous );
	}
	if ( previous )
		previous->Release();
	if ( constant )
		constant->Release();

	const D3DRENDERSTATETYPE states[] = { D3DRS_COLORWRITEENABLE, D3DRS_ZENABLE, D3DRS_CULLMODE,
		D3DRS_SCISSORTESTENABLE, D3DRS_STENCILENABLE, D3DRS_ALPHATESTENABLE, D3DRS_ALPHABLENDENABLE };
	DWORD values[ ARRAYSIZE( states ) ];
	for ( unsigned int i = 0; i < ARRAYSIZE( states ); ++i )
	{
		if ( FAILED( device->GetRenderState( states[i], &values[i] ) ) )
			values[i] = ~DWORD( 0 );
	}
	IDirect3DVertexBuffer9 *stream = NULL;
	UINT offset = 0, stride = 0;
	const HRESULT streamResult = device->GetStreamSource( 0, &stream, &offset, &stride );
	Msg( "CSSOURCE_VGUI_SHADER attempt=%u setup=0x%08x draw=0x%08x restore=0x%08x base=%d min=%u verts=%u start=%u prims=%u stream=0x%08x:%d,%u,%u mask=%x z=%u cull=%u scissor=%u stencil=%u atest=%u blend=%u\n",
	     attempt, (unsigned int)setup, (unsigned int)draw, (unsigned int)restore, baseVertex, minVertex,
	     vertices, firstIndex, primitives, (unsigned int)streamResult, stream != NULL, offset, stride,
	     values[0], values[1], values[2], values[3], values[4], values[5], values[6] );
	if ( stream )
		stream->Release();

	float mvp[16] = {};
	RECT scissor = {};
	const HRESULT matrixResult = device->GetVertexShaderConstantF( 4, mvp, 4 ); // Source model/view/projection.
	const HRESULT scissorResult = device->GetScissorRect( &scissor );
	Msg( "CSSOURCE_VGUI_TRANSFORM attempt=%u mvp=0x%08x:%g,%g,%g,%g;%g,%g,%g,%g;%g,%g,%g,%g;%g,%g,%g,%g rect=0x%08x:%d,%d,%d,%d\n",
	     attempt, (unsigned int)matrixResult, mvp[0], mvp[1], mvp[2], mvp[3], mvp[4], mvp[5], mvp[6], mvp[7],
	     mvp[8], mvp[9], mvp[10], mvp[11], mvp[12], mvp[13], mvp[14], mvp[15],
	     (unsigned int)scissorResult, scissor.left, scissor.top, scissor.right, scissor.bottom );
}

static HRESULT DrawImmediateProbe( IDirect3DDevice9 *device, IDirect3DSurface9 *backBuffer,
                                   UINT width, UINT height, unsigned int attempt )
{
	// vs_2_0: dcl_position v0; mov oPos, v0. Supply homogeneous clip coordinates.
	static const DWORD vs[] = {
		0xfffe0200, 0x0200001f, 0x80000000, 0x900f0000,
		0x02000001, 0xc00f0000, 0x90e40000, 0x0000ffff
	};
	IDirect3DSurface9 *target = NULL;
	HRESULT hr = device->GetRenderTarget( 0, &target );
	if ( SUCCEEDED( hr ) && target != backBuffer )
		hr = D3DERR_INVALIDCALL;
	if ( target )
		target->Release();
	if ( FAILED( hr ) )
		return hr;

	IDirect3DStateBlock9 *saved = NULL;
	hr = device->CreateStateBlock( D3DSBT_ALL, &saved );
	if ( FAILED( hr ) )
		return hr;

	IDirect3DVertexShader9 *vertexShader = NULL;
	IDirect3DPixelShader9 *pixelShader = NULL;
	hr = device->CreateVertexShader( vs, &vertexShader );
	if ( SUCCEEDED( hr ) )
		hr = device->CreatePixelShader( s_ProbePS, &pixelShader );
	if ( SUCCEEDED( hr ) )
		hr = device->SetFVF( D3DFVF_XYZW );
	if ( SUCCEEDED( hr ) )
		hr = device->SetVertexShader( vertexShader );
	if ( SUCCEEDED( hr ) )
		hr = device->SetPixelShader( pixelShader );

	const D3DVIEWPORT9 viewport = { 0, 0, width, height, 0.0f, 1.0f };
	if ( SUCCEEDED( hr ) )
		hr = device->SetViewport( &viewport );
	const struct { D3DRENDERSTATETYPE state; DWORD value; } states[] = {
		{ D3DRS_ZENABLE, D3DZB_FALSE }, { D3DRS_ZWRITEENABLE, FALSE }, { D3DRS_CULLMODE, D3DCULL_NONE },
		{ D3DRS_SCISSORTESTENABLE, FALSE }, { D3DRS_STENCILENABLE, FALSE }, { D3DRS_CLIPPLANEENABLE, 0 },
		{ D3DRS_ALPHATESTENABLE, FALSE }, { D3DRS_ALPHABLENDENABLE, FALSE }, { D3DRS_SRGBWRITEENABLE, FALSE },
		{ D3DRS_COLORWRITEENABLE, 0xf }, { D3DRS_FILLMODE, D3DFILL_SOLID },
		{ D3DRS_MULTISAMPLEMASK, 0xffffffff }
	};
	for ( unsigned int i = 0; i < ARRAYSIZE( states ) && SUCCEEDED( hr ); ++i )
		hr = device->SetRenderState( states[i].state, states[i].value );

	const char *stage = "setup";
	if ( SUCCEEDED( hr ) )
	{
		stage = "draw";
		const float left = 432.0f / width - 1.0f;
		const float right = 496.0f / width - 1.0f;
		const float top = 1.0f - 32.0f / height;
		const float bottom = 1.0f - 96.0f / height;
		const float quad[4][4] = {
			{ left, top, 0.5f, 1.0f }, { right, top, 0.5f, 1.0f },
			{ left, bottom, 0.5f, 1.0f }, { right, bottom, 0.5f, 1.0f }
		};
		// Present has already ended Source's scene.
		hr = device->BeginScene();
		if ( SUCCEEDED( hr ) )
		{
			hr = device->DrawPrimitiveUP( D3DPT_TRIANGLESTRIP, 2, quad, sizeof( quad[0] ) );
			const HRESULT end = device->EndScene();
			if ( SUCCEEDED( hr ) )
				hr = end;
		}
	}

	const HRESULT restore = saved->Apply();
	saved->Release();
	if ( vertexShader )
		vertexShader->Release();
	if ( pixelShader )
		pixelShader->Release();
	Msg( "CSSOURCE_VGUI_UP attempt=%u stage=%s hr=0x%08x restore=0x%08x\n",
	     attempt, stage, (unsigned int)hr, (unsigned int)restore );
	return FAILED( hr ) ? hr : restore;
}

void D3D9Metal_TraceBackBuffer( IDirect3DDevice9 *device, unsigned int attempt, bool colorProbe )
{
	IDirect3DSurface9 *backBuffer = NULL;
	HRESULT hr = device->GetBackBuffer( 0, 0, D3DBACKBUFFER_TYPE_MONO, &backBuffer );
	if ( FAILED( hr ) )
	{
		Msg( "CSSOURCE_PRESENT pixels attempt=%u stage=backbuffer hr=0x%08x\n", attempt, (unsigned int)hr );
		return;
	}

	D3DSURFACE_DESC desc;
	hr = backBuffer->GetDesc( &desc );
	if ( FAILED( hr ) || ( desc.Format != D3DFMT_A8R8G8B8 && desc.Format != D3DFMT_X8R8G8B8 ) ||
	     desc.MultiSampleType != D3DMULTISAMPLE_NONE )
	{
		Msg( "CSSOURCE_PRESENT pixels attempt=%u stage=descriptor hr=0x%08x format=%u samples=%u\n",
		     attempt, (unsigned int)hr, FAILED( hr ) ? 0u : (unsigned int)desc.Format,
		     FAILED( hr ) ? 0u : (unsigned int)desc.MultiSampleType );
		backBuffer->Release();
		return;
	}

	const bool sampleMarkers = colorProbe && desc.Width >= 248 && desc.Height >= 48;
	HRESULT fillResult = S_OK;
	HRESULT upResult = S_OK;
	if ( sampleMarkers )
	{
		upResult = DrawImmediateProbe( device, backBuffer, desc.Width, desc.Height, attempt );
		// Independent of the VGUI material, stencil and vertex projection.
		const RECT rect = { 136, 16, 168, 48 };
		fillResult = device->ColorFill( backBuffer, &rect, D3DCOLOR_XRGB( 255, 0, 255 ) );
	}

	IDirect3DSurface9 *staging = NULL;
	hr = device->CreateOffscreenPlainSurface( desc.Width, desc.Height, desc.Format, D3DPOOL_SYSTEMMEM, &staging, NULL );
	const char *stage = "staging";
	if ( SUCCEEDED( hr ) )
	{
		stage = "readback";
		hr = device->GetRenderTargetData( backBuffer, staging );
	}
	backBuffer->Release();

	D3DLOCKED_RECT locked;
	if ( SUCCEEDED( hr ) )
	{
		stage = "lock";
		hr = staging->LockRect( &locked, NULL, D3DLOCK_READONLY );
	}
	if ( SUCCEEDED( hr ) )
	{
		unsigned int nonBlack = 0;
		unsigned int peak = 0;
		const unsigned char *row = static_cast<const unsigned char *>( locked.pBits );
		for ( UINT y = 0; y < desc.Height; ++y, row += locked.Pitch )
		{
			const unsigned char *pixel = row;
			for ( UINT x = 0; x < desc.Width; ++x, pixel += 4 )
			{
				nonBlack += ( pixel[0] | pixel[1] | pixel[2] ) != 0;
				for ( unsigned int channel = 0; channel < 3; ++channel )
					if ( pixel[channel] > peak )
						peak = pixel[channel];
			}
		}
		Msg( "CSSOURCE_PRESENT pixels attempt=%u size=%ux%u nonblack=%u peak=%u\n",
		     attempt, desc.Width, desc.Height, nonBlack, peak );
		if ( sampleMarkers )
		{
			const unsigned char *samples = static_cast<const unsigned char *>( locked.pBits ) + 32 * locked.Pitch;
			unsigned int rgb[6];
			for ( unsigned int i = 0; i < ARRAYSIZE( rgb ); ++i )
			{
				const unsigned char *pixel = samples + 4 * (32 + 40 * i);
				rgb[i] = ( (unsigned int)pixel[2] << 16 ) | ( (unsigned int)pixel[1] << 8 ) | pixel[0];
			}
			Msg( "CSSOURCE_VGUI_PROBE attempt=%u stencil_rgb=%06x ortho_rgb=%06x clip_rgb=%06x fill_rgb=%06x fill_hr=0x%08x\n",
			     attempt, rgb[0], rgb[1], rgb[2], rgb[3], (unsigned int)fillResult );
			Msg( "CSSOURCE_VGUI_ISOLATE attempt=%u constant_rgb=%06x up_rgb=%06x up_hr=0x%08x\n",
			     attempt, rgb[4], rgb[5], (unsigned int)upResult );
		}
		staging->UnlockRect();
	}
	else
	{
		Msg( "CSSOURCE_PRESENT pixels attempt=%u stage=%s hr=0x%08x\n", attempt, stage, (unsigned int)hr );
	}
	if ( staging )
		staging->Release();
}
