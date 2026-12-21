#!/usr/bin/env python3
"""Enable the D3D9METAL profile of the engine: the real D3D9 path of shaderapidx9 on libd3d9metal.

The pinned tree has two ways to draw: the Windows one, where ``materialsystem/shaderapidx9`` talks
to Direct3D 9 through the ``dx9sdk`` headers (``public/togl/rendermechanism.h``, the
``USE_ACTUAL_DX`` branch under ``WIN32``), and the POSIX one, where the same code is compiled with
``DX_TO_GL_ABSTRACTION`` against ToGL (``togl``/``togles``), a C++ re-implementation of the D3D9
interfaces on top of OpenGL ES. The second one is what the iOS build used so far: GLES3 through
ANGLE on Metal.

The D3D9METAL profile takes the first path off Windows. ``libd3d9metal.a`` (mtld3d, Zlib) is a
Direct3D 9 implementation on Metal with the Win32 ABI of ``d3d9.h``: ``shaderapidx9`` includes the
real ``dx9sdk`` headers, links the library into itself and calls it through the ordinary vtables.
The profile needs no ToGL, no GL, no ANGLE and no translation layers between the engine and Metal.
The decision for this backend is ADR 0008 (``docs/ADR``); until the ADR is written,
See ``docs/ADR/0008-device-d3d9metal.md`` for the renderer decision.

What the transformation does to the tree:

* installs ``ci/phase3-ios/d3d9metal`` as ``materialsystem/shaderapidx9/d3d9metal``: the Win32
  base the ``dx9sdk`` headers are compiled against (``win32/``, wrapped by ``d3d9metal_d3d9.h``,
  with ``GetClientRect`` declared by ``d3d9metal_win32.h``); the host of the library: its
  contract (``d3d9metal.h``, byte-identical to mtld3d), ``d3d9metal_host.h`` and ``host.cpp``;
  the Metal view of the game window (``d3d9metal_view.h``); what needs Apple's frameworks, the
  screen and the cache directory (``d3d9metal_apple.h``, ``d3d9metal_apple.mm``, built into
  ``shaderapidx9`` and into ``appframework``); the D3D9/D3DX calls the engine makes and the
  library does not export (``d3dx.cpp``, ``winutils.cpp``); and the ABI checks (``abi/``);
* ``public/togl/rendermechanism.h``: a ``D3D9METAL`` branch next to the Windows one;
* ``public/tier0/platform.h``, ``public/tier0/basetypes.h``, ``public/bitmap/imageformat.*``: the
  three places outside the D3D9 code that decide between the Windows and the POSIX variants of
  the D3D types (``IsPlatformOpenGL``, the width of ``ULONG``, the fake ``_D3DFORMAT`` enum);
* ``materialsystem/shaderapidx9``: the eleven ``#if POSIX`` blocks that mean "ToGL's AddRef and
  Release take extra arguments", ``GetClientRect`` where the ToGL variant was taken on POSIX,
  a debugger trap of Mac OS 9 left in the path (``meshdx8.cpp``), and the table of host callbacks
  libd3d9metal reads, installed before ``Direct3DCreate9`` and kept for the life of the process;
* ``appframework``: the game window is created usable for a Metal view and carries one;
  ``sdlmgr.cpp`` includes the EGL headers for the ToGL build only (the edit anchors on lines that
  ``ci/phase3-ios/patch_ios_angle_bundle_load.py`` leaves alone: the two compose in either order);
* ``engine/sys_getmodes.cpp``: the Win32 types the file names away from Windows come from the
  profile's Win32 base;
* the build files: ``--d3d9metal`` and ``--d3d9metal-lib``, resolved into ``conf.env.D3D9METAL``
  at the top of ``configure()``, before the load that reaches xcompile, and checked there against
  what the compilers reported; the include paths, the library and the frameworks of the one target
  that links them;
* ``scripts/waifulib/xcompile.py`` and ``scripts/ios/package-ipa.sh``: the profile is built and
  packaged for iOS 16.0, the version ``libd3d9metal.a`` is built for (every other build keeps
  12.0); ``RENDERER=d3d9metal`` selects it at packaging.

Builds without ``--d3d9metal`` compile exactly what they compiled before: every change is behind
``D3D9METAL`` (C++) or ``conf.env.D3D9METAL`` (waf). ``ci/phase3-ios/test_d3d9metal_profile.py``
checks the transformation against the pinned commit; ``ci/phase3-ios/check_d3d9metal_profile.py``
compiles the result.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULE_SOURCE = HERE / "d3d9metal"
MODULE_TARGET = "materialsystem/shaderapidx9/d3d9metal"

# The host contract is the library's file, unmodified: mtld3d at the commit below (Zlib). The
# blob id is what git stores for native/include/d3d9metal.h at that commit; the hash is of the
# LF content. ci/phase3-ios/build_d3d9metal.sh builds the library from the same commit.
MTLD3D_COMMIT = "101f37d3d45c760e95e20176f758b9d309c23885"
D3D9METAL_H_BLOB = "f1936c77fd6489a81d4ce716e5def2958dcaf7f4"
D3D9METAL_H_SHA256 = "c45f02357dc4d36a218e3b88fdca67c43ccc6bba1e6f306123a0dc1360d19a89"


def git_blob_id(data: bytes) -> str:
    """The id git gives to a blob with these bytes (a SHA-1 repository)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# (path, original, replacement, text that proves the replacement is already present)
SIMPLE_EDITS: tuple[tuple[str, bytes, bytes, bytes], ...] = (
    (
        "game/client/touch.cpp",
        b'#include "vgui/ISurface.h"\n',
        b'''#include "vgui/ISurface.h"
#if defined( IOS ) && defined( D3D9METAL )
#include "vgui/IScheme.h"
#include "materialsystem/imaterial.h"
#endif
''',
        b'#include "vgui/IScheme.h"',
    ),
    (
        "game/client/touch.cpp",
        b"\t\t\t\tm_pMesh = pRenderContext->GetDynamicMesh( true, NULL, NULL, g_pMatSystemSurface->DrawGetTextureMaterial(t->textureID) );\n",
        b'''#if defined( IOS ) && defined( D3D9METAL )
				IMaterial *pTouchMaterial = g_pMatSystemSurface->DrawGetTextureMaterial( t->textureID );
				if ( IsErrorMaterial( pTouchMaterial ) )
				{
					// Keep the configured hit region and command without drawing the error texture.
					const int x0 = btn->x1 * screen_w, y0 = btn->y1 * screen_h;
					const int x1 = btn->x2 * screen_w, y1 = btn->y2 * screen_h;
					const int alpha = btn->color.a > MIN_ALPHA_IN_CUTSCENE
						? max( MIN_ALPHA_IN_CUTSCENE, btn->color.a - m_AlphaDiff ) : btn->color.a;
					vgui::ISurface *surface = vgui::surface();
					surface->DrawSetColor( 16, 16, 16, alpha / 2 );
					surface->DrawFilledRect( x0, y0, x1, y1 );
					surface->DrawSetColor( btn->color.r, btn->color.g, btn->color.b, alpha );
					surface->DrawOutlinedRect( x0, y0, x1, y1 );
					vgui::IScheme *scheme = vgui::scheme()->GetIScheme( vgui::scheme()->GetDefaultScheme() );
					const vgui::HFont font = scheme ? scheme->GetFont( "Default" ) : vgui::INVALID_FONT;
					if ( font != vgui::INVALID_FONT )
					{
						const int wide = g_pMatSystemSurface->DrawTextLen( font, "%s", btn->name );
						const int tall = surface->GetFontTall( font );
						if ( wide + 4 <= x1 - x0 && tall + 4 <= y1 - y0 )
						{
							g_pMatSystemSurface->DrawColoredText( font, x0 + (x1 - x0 - wide) / 2,
								y0 + (y1 - y0 - tall) / 2, btn->color.r, btn->color.g, btn->color.b, alpha, "%s", btn->name );
							surface->DrawFlushText();
						}
					}
					continue;
				}
				m_pMesh = pRenderContext->GetDynamicMesh( true, NULL, NULL, pTouchMaterial );
#else
				m_pMesh = pRenderContext->GetDynamicMesh( true, NULL, NULL, g_pMatSystemSurface->DrawGetTextureMaterial(t->textureID) );
#endif
''',
        b"if ( IsErrorMaterial( pTouchMaterial ) )",
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b"\t\tpCaps->m_SupportsSRGB = ( D3D()->CheckDeviceFormat( nAdapter, DX8_DEVTYPE, D3DFMT_X8R8G8B8, D3DUSAGE_QUERY_SRGBREAD, D3DRTYPE_TEXTURE, D3DFMT_DXT1 ) == S_OK);\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
		// VTFs use BGRA8 on iPhones without BC. Query sRGB independently of compression.
		pCaps->m_SupportsSRGB = ( D3D()->CheckDeviceFormat( nAdapter, DX8_DEVTYPE, D3DFMT_X8R8G8B8, D3DUSAGE_QUERY_SRGBREAD, D3DRTYPE_TEXTURE, D3DFMT_A8R8G8B8 ) == S_OK );
#else
		pCaps->m_SupportsSRGB = ( D3D()->CheckDeviceFormat( nAdapter, DX8_DEVTYPE, D3DFMT_X8R8G8B8, D3DUSAGE_QUERY_SRGBREAD, D3DRTYPE_TEXTURE, D3DFMT_DXT1 ) == S_OK);
#endif
""",
        b"// VTFs use BGRA8 on iPhones without BC.",
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b'\tpCaps->m_bSupportsVertexTextures = ( D3D()->CheckDeviceFormat( nAdapter, DX8_DEVTYPE, D3DFMT_X8R8G8B8,\n',
        b'''#if defined( D3D9METAL ) && defined( IOS )
	if ( CommandLine()->FindParm( "-cssource-metal-present-trace" ) )
		Msg( "CSSOURCE_PRESENT caps bgra8_srgb=%d\\n", pCaps->m_SupportsSRGB );
#endif
	pCaps->m_bSupportsVertexTextures = ( D3D()->CheckDeviceFormat( nAdapter, DX8_DEVTYPE, D3DFMT_X8R8G8B8,
''',
        b"CSSOURCE_PRESENT caps bgra8_srgb=",
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b"\t// Check to see if query is supported\n\tDetectQuerySupport( pD3DDevice );\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	// CreateDevice has attached and configured the CAMetalLayer, but has not presented.
	D3D9Metal_CommitWindowLayer();
#endif
	// Check to see if query is supported
	DetectQuerySupport( pD3DDevice );
""",
        b"D3D9Metal_CommitWindowLayer();",
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b"""	// If we're not iconified, try to present (without this check, we can flicker when Alt-Tabbed away)
#ifdef _WIN32
	if ( IsX360() || (IsIconic( ( HWND )m_hWnd ) == 0 && bValidPresent) )
#else
	if ( IsX360() || (IsIconic( (VD3DHWND)m_hWnd ) == 0 && bValidPresent) )
#endif
""",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	const bool tracePresent = CommandLine()->FindParm( "-cssource-metal-present-trace" ) != 0;
	const unsigned int attempt = tracePresent ? D3D9Metal_RecordPresentAttempt() : 0;
	const bool logPresent = attempt != 0 && ( attempt <= 8 || attempt % 120 == 0 );
	const int iconic = IsIconic( (VD3DHWND)m_hWnd );
	if ( logPresent )
		Msg( "CSSOURCE_PRESENT before attempt=%u iconic=%d valid=%d device=%d\\n", attempt, iconic, bValidPresent, m_DeviceState );
	const bool presentRequested = !iconic && bValidPresent;
	// GetRenderTargetData splits a Metal submission. Leave both one-shot startup frames intact.
	if ( presentRequested && D3D9Metal_IsReadbackAttempt( attempt ) )
		D3D9Metal_TraceBackBuffer( Dx9Device(), attempt,
		                          CommandLine()->FindParm( "-cssource-metal-vgui-probe" ) != 0 );
	if ( presentRequested )
#else
	// If we're not iconified, try to present (without this check, we can flicker when Alt-Tabbed away)
#ifdef _WIN32
	if ( IsX360() || (IsIconic( ( HWND )m_hWnd ) == 0 && bValidPresent) )
#else
	if ( IsX360() || (IsIconic( (VD3DHWND)m_hWnd ) == 0 && bValidPresent) )
#endif
#endif
""",
        b"CSSOURCE_PRESENT before attempt=",
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b"\tUpdatePresentStats();\n\n\tif ( IsWindows() )\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	if ( logPresent )
		Msg( "CSSOURCE_PRESENT return attempt=%u called=%d hr=0x%08x\\n", attempt, presentRequested, (unsigned int)hr );
#endif
	UpdatePresentStats();

	if ( IsWindows() )
""",
        b"CSSOURCE_PRESENT return attempt=",
    ),
    (
        "engine/vgui_baseui_interface.cpp",
        b"\t\tpanel->SetBounds(0, 0, w, h); // ignore x and y here because the viewport takes care of that\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
		static unsigned int s_uiPaints = 0;
		if ( (mode & PAINT_UIPANELS) && CommandLine()->FindParm( "-cssource-metal-present-trace" ) )
		{
			const unsigned int paint = ++s_uiPaints;
			if ( paint <= 8 || paint == 120 || paint == 360 )
			{
				int uiWidth = 0, uiHeight = 0;
				if ( staticGameUIPanel )
					staticGameUIPanel->GetSize( uiWidth, uiHeight );
				Msg( "CSSOURCE_PAINT frame=%u viewport=%d,%d+%dx%d embedded_visible=%d gameui_visible=%d gameui_size=%dx%d\\n",
				     paint, x, y, w, h, vgui::ipanel()->IsVisible( pVPanel ),
				     staticGameUIPanel && staticGameUIPanel->IsVisible(), uiWidth, uiHeight );
			}
		}
#endif
		panel->SetBounds(0, 0, w, h); // ignore x and y here because the viewport takes care of that
""",
        b"CSSOURCE_PAINT frame=",
    ),
    (
        "vguimatsurface/MatSystemSurface.h",
        b"\tCMaterialReference m_pWhite;\n",
        b"""	CMaterialReference m_pWhite;
#if defined( D3D9METAL ) && defined( IOS )
	CMaterialReference m_pShaderProbe;
#endif
""",
        b"CMaterialReference m_pShaderProbe;",
    ),
    (
        "vguimatsurface/MatSystemSurface.cpp",
        b'\tm_pWhite.Init( "VGUI_White", TEXTURE_GROUP_OTHER, pVMTKeyValues );\n',
        b'''#if defined( D3D9METAL ) && defined( IOS )
	if ( CommandLine()->FindParm( "-cssource-metal-present-trace" ) &&
	     CommandLine()->FindParm( "-cssource-metal-vgui-probe" ) )
		m_pShaderProbe.Init( "VGUI_White_Shader_Probe", TEXTURE_GROUP_OTHER, pVMTKeyValues->MakeCopy() );
#endif
	m_pWhite.Init( "VGUI_White", TEXTURE_GROUP_OTHER, pVMTKeyValues );
''',
        b'm_pShaderProbe.Init( "VGUI_White_Shader_Probe",',
    ),
    (
        "vguimatsurface/MatSystemSurface.cpp",
        b"\tm_pWhite.Shutdown();\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	m_pShaderProbe.Shutdown();
#endif
	m_pWhite.Shutdown();
""",
        b"m_pShaderProbe.Shutdown();",
    ),
    (
        "vguimatsurface/MatSystemSurface.cpp",
        b"\t\t// Reset stencil to normal state\n\t\tpRenderContext->SetStencilEnable( false );\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
		if ( panel == GetEmbeddedPanel() && paintPopups && m_pShaderProbe.IsValid() )
		{
			int x, y, width, height;
			pRenderContext->GetViewport( x, y, width, height );
			if ( x == 0 && y == 0 && width >= 248 && height >= 48 )
			{
				// Draw after the panels so none of them can cover the test regions.
				// Red and green differ only by the stencil test. Blue is already in clip space.
				pRenderContext->Flush();
				pRenderContext->ClearStencilBufferRectangle( 16, 16, 48, 48, 0 );
				pRenderContext->SetStencilReferenceValue( 0 );
				m_flZPos = 0.0f;
				unsigned char red[] = { 255, 0, 0, 255 };
				unsigned char green[] = { 0, 255, 0, 255 };
				unsigned char blue[] = { 0, 0, 255, 255 };
				InternalSetMaterial(); // VGUI_White samples the procedural TEXTURE_WHITE.
				DrawQuad( Vertex_t( Vector2D( 16, 16 ) ), Vertex_t( Vector2D( 48, 48 ) ), red );
				pRenderContext->SetStencilEnable( false );
				InternalSetMaterial();
				DrawQuad( Vertex_t( Vector2D( 56, 16 ) ), Vertex_t( Vector2D( 88, 48 ) ), green );
				pRenderContext->Flush();
				// Identical material parameters and geometry to green, with only the PS overridden at draw.
				InternalSetMaterial( m_pShaderProbe );
				DrawQuad( Vertex_t( Vector2D( 176, 16 ) ), Vertex_t( Vector2D( 208, 48 ) ), green );
				pRenderContext->Flush();

				pRenderContext->MatrixMode( MATERIAL_PROJECTION );
				pRenderContext->LoadIdentity(); // FinishDrawing pops the original stack entry.
				m_flZPos = 0.5f;
				InternalSetMaterial();
				DrawQuad( Vertex_t( Vector2D( 192.0f / width - 1.0f, 1.0f - 32.0f / height ) ),
				          Vertex_t( Vector2D( 256.0f / width - 1.0f, 1.0f - 96.0f / height ) ), blue );
				pRenderContext->Flush();
				m_flZPos = flOldZPos;
			}
		}
#endif
		// Reset stencil to normal state
		pRenderContext->SetStencilEnable( false );
""",
        b"InternalSetMaterial( m_pShaderProbe );",
    ),
    (
        "materialsystem/ctexture.cpp",
        b"\tif ( g_config.bCompressedTextures && HardwareConfig()->SupportsCompressedTextures() && bIsCompressed )\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	// DXT support does not imply ATI1N/ATI2N support in the D3D9 backend.
	if ( g_config.bCompressedTextures && HardwareConfig()->SupportsCompressedTextures() && bIsCompressed &&
	     srcFormat != IMAGE_FORMAT_ATI1N && srcFormat != IMAGE_FORMAT_ATI2N )
#else
	if ( g_config.bCompressedTextures && HardwareConfig()->SupportsCompressedTextures() && bIsCompressed )
#endif
""",
        b"// DXT support does not imply ATI1N/ATI2N support in the D3D9 backend.",
    ),
    (
        "materialsystem/ctexture.cpp",
        b"\t// NOTE: Below this piece of code is only called when compressed textures are\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	// Keep the alpha channel when the renderer cannot sample the VTF's BC data.
	switch ( srcFormat )
	{
	case IMAGE_FORMAT_DXT1:
	case IMAGE_FORMAT_DXT1_ONEBITALPHA:
	case IMAGE_FORMAT_DXT1_RUNTIME:
	case IMAGE_FORMAT_DXT3:
	case IMAGE_FORMAT_DXT5:
	case IMAGE_FORMAT_DXT5_RUNTIME:
	case IMAGE_FORMAT_ATI1N:
	case IMAGE_FORMAT_ATI2N:
		return g_pShaderAPI->GetNearestSupportedFormat( IMAGE_FORMAT_BGRA8888 );
	default:
		break;
	}
#endif
	// NOTE: Below this piece of code is only called when compressed textures are
""",
        b"// Keep the alpha channel when the renderer cannot sample the VTF's BC data.",
    ),
    (
        "materialsystem/ctexturecompositor.cpp",
        b'#include "ctexturecompositor.h"\n',
        b'''#include "ctexturecompositor.h"
#if defined( D3D9METAL ) && defined( IOS )
#include "IHardwareConfigInternal.h"
#endif
''',
        b'#if defined( D3D9METAL ) && defined( IOS )\n#include "IHardwareConfigInternal.h"',
    ),
    (
        "materialsystem/ctexturecompositor.cpp",
        b"\t\tbool bGenMipmaps = !( _comp->GetCreateFlags() & TEX_COMPOSITE_CREATE_FLAGS_NO_MIPMAPS );\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
		if ( !HardwareConfig()->SupportsCompressedTextures() )
			fmt = IMAGE_FORMAT_RGBA8888;
#endif
		bool bGenMipmaps = !( _comp->GetCreateFlags() & TEX_COMPOSITE_CREATE_FLAGS_NO_MIPMAPS );
""",
        b"if ( !HardwareConfig()->SupportsCompressedTextures() )\n\t\t\tfmt = IMAGE_FORMAT_RGBA8888;",
    ),
    (
        "bitmap/colorconversion.cpp",
        b"\t// Fast path for just copying a compressed texture\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	if ( dstImageFormat == IMAGE_FORMAT_BGRA8888 && srcStride == 0 && dstStride == 0 )
	{
		srcImageFormat = GetTrueImageFormat( srcImageFormat );
		if ( srcImageFormat == IMAGE_FORMAT_DXT1_ONEBITALPHA )
			srcImageFormat = IMAGE_FORMAT_DXT1;
		if ( srcImageFormat == IMAGE_FORMAT_DXT3 )
		{
			ConvertFromDXT5<BGRA8888_t, true>( src, (BGRA8888_t *)dst, width, height );
			return true;
		}
	}
#endif
	// Fast path for just copying a compressed texture
""",
        b"ConvertFromDXT5<BGRA8888_t, true>",
    ),
    (
        "bitmap/colorconversion.cpp",
        b"BGRA8888_t *col_3, WORD & wrd  )\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
												BGRA8888_t *col_3, WORD & wrd, bool forceFourColors = false )
#else
												BGRA8888_t *col_3, WORD & wrd  )
#endif
""",
        b"WORD & wrd, bool forceFourColors = false",
    ),
    (
        "bitmap/colorconversion.cpp",
        b"\tif ( color0 > color1 )\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	if ( forceFourColors || color0 > color1 )
#else
	if ( color0 > color1 )
#endif
""",
        b"if ( forceFourColors || color0 > color1 )",
    ),
    (
        "bitmap/colorconversion.cpp",
        b"template <class CDestPixel> \nstatic void ConvertFromDXT5(",
        b"""#if defined( D3D9METAL ) && defined( IOS )
template <class CDestPixel, bool explicitAlpha = false>
#else
template <class CDestPixel>
#endif
static void ConvertFromDXT5(""",
        b"template <class CDestPixel, bool explicitAlpha = false>",
    ),
    (
        "bitmap/colorconversion.cpp",
        b"\t\t\tpAlphaBlock = (DXTAlphaBlock3BitLinear*) pBlock;\n\n\t\t\t// inline func:\n\t\t\t// Get color block & colors\n\t\t\tpBlock++;\n\n\t\t\tGetColorBlockColorsBGRA8888( pBlock, &col_0, &col_1, &col_2, &col_3, wrd );\n",
        b"""			pAlphaBlock = (DXTAlphaBlock3BitLinear*) pBlock;

			// inline func:
			// Get color block & colors
			pBlock++;

#if defined( D3D9METAL ) && defined( IOS )
			// BC2 and BC3 always use four colors, regardless of endpoint order.
			GetColorBlockColorsBGRA8888( pBlock, &col_0, &col_1, &col_2, &col_3, wrd, true );
#else
			GetColorBlockColorsBGRA8888( pBlock, &col_0, &col_1, &col_2, &col_3, wrd );
#endif
""",
        b"// BC2 and BC3 always use four colors, regardless of endpoint order.",
    ),
    (
        "bitmap/colorconversion.cpp",
        b"\t\t\tDecodeAlpha3BitLinear( pDstScan, pAlphaBlock, width );\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
			if ( explicitAlpha )
			{
				// BC2 stores one explicit four-bit alpha per pixel.
				const uint8 *alpha = reinterpret_cast<const uint8 *>( pAlphaBlock );
				for ( int pixel = 0; pixel < 16; ++pixel )
				{
					const int nibble = ( alpha[pixel / 2] >> ( 4 * ( pixel % 2 ) ) ) & 15;
					pDstScan[( pixel / 4 ) * width + pixel % 4].a = nibble * 17;
				}
			}
			else
#endif
				DecodeAlpha3BitLinear( pDstScan, pAlphaBlock, width );
""",
        b"// BC2 stores one explicit four-bit alpha per pixel.",
    ),
    (
        "bitmap/colorconversion.cpp",
        b"\tstatic BYTE\t\tgBits[4][4];\n\tstatic WORD\t\tgAlphas[8];\n\tstatic BGRA8888_t\tgACol[4][4];\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	// The material system can decode several VTFs on different threads.
	BYTE gBits[4][4];
	WORD gAlphas[8];
	BGRA8888_t gACol[4][4] = {};
#else
	static BYTE		gBits[4][4];
	static WORD		gAlphas[8];
	static BGRA8888_t	gACol[4][4];
#endif
""",
        b"// The material system can decode several VTFs on different threads.",
    ),
    (
        "bitmap/imageformat.cpp",
        b"\t\t\tcase IMAGE_FORMAT_DXT1_RUNTIME:\n\t\t\tcase IMAGE_FORMAT_ATI1N:",
        b"""#if defined( D3D9METAL ) && defined( IOS )
			case IMAGE_FORMAT_DXT1_ONEBITALPHA:
#endif
			case IMAGE_FORMAT_DXT1_RUNTIME:
			case IMAGE_FORMAT_ATI1N:""",
        b"#if defined( D3D9METAL ) && defined( IOS )\n\t\t\tcase IMAGE_FORMAT_DXT1_ONEBITALPHA:",
    ),
    # ---- the D3D9 types: three decisions outside the D3D9 code ----
    (
        "public/togl/rendermechanism.h",
        b"#else\n\t//USE_ACTUAL_DX\n\t#ifdef WIN32\n",
        b"""#else
	//USE_ACTUAL_DX
	#if defined( D3D9METAL )
		// The D3D9METAL profile: the engine's D3D9 path on libd3d9metal (ADR 0008). The same
		// dx9sdk headers as the Windows branch below, through the profile's Win32 base; see
		// materialsystem/shaderapidx9/d3d9metal/d3d9metal_d3d9.h.
		#include "d3d9metal/d3d9metal_d3d9.h"
		typedef HWND VD3DHWND;
		#if defined( IMAGEFORMAT_H )
		// bitmap/imageformat.h declares ImageLoader's D3DFORMAT conversions only once D3DFORMAT
		// is declared: clang does not take the forward reference to an enum of the _WIN32 build. A
		// translation unit that included that header before this one gets the two declarations
		// here, with the same signatures.
		namespace ImageLoader
		{
			ImageFormat D3DFormatToImageFormat( D3DFORMAT format );
			D3DFORMAT ImageFormatToD3DFormat( ImageFormat format );
		}
		#endif
	#elif defined( WIN32 )
""",
        b'#include "d3d9metal/d3d9metal_d3d9.h"\n\t\ttypedef HWND VD3DHWND;\n\t\t#if defined( IMAGEFORMAT_H )\n',
    ),
    (
        "public/tier0/platform.h",
        b"\t#define IsPosix() true\n\t#define IsPlatformOpenGL() true\n#else\n\t#error\n#endif\n",
        b"""	#define IsPosix() true
#if defined( D3D9METAL )
	// The D3D9METAL profile draws through Direct3D 9 on Metal; the ToGL build is the OpenGL one.
	#define IsPlatformOpenGL() false
#else
	#define IsPlatformOpenGL() true
#endif
#else
	#error
#endif
""",
        b"\t#define IsPlatformOpenGL() false\n#else\n\t#define IsPlatformOpenGL() true\n#endif\n#else\n\t#error\n#endif\n",
    ),
    (
        "public/tier0/basetypes.h",
        b"typedef unsigned long ULONG;\n",
        b"""#if defined( D3D9METAL )
// Win32 width: the D3D9 interfaces return ULONG and libd3d9metal returns 32 bits there.
typedef unsigned int ULONG;
#else
typedef unsigned long ULONG;
#endif
""",
        b"typedef unsigned int ULONG;\n#else\ntypedef unsigned long ULONG;\n#endif\n",
    ),
    (
        "public/bitmap/imageformat.h",
        b"#ifdef _WIN32\ntypedef enum _D3DFORMAT D3DFORMAT;\n#endif\n",
        b"""#if defined( _WIN32 ) || ( defined( D3D9METAL ) && defined( _d3d9TYPES_H_ ) )
// The forward reference to the enum is MSVC's. The D3D9METAL profile passes the real D3DFORMAT
// of dx9sdk/include/d3d9types.h, and clang takes the reference only once that header is in;
// before that D3DFORMAT stays undeclared (the ToGL build defined its own enum further down).
typedef enum _D3DFORMAT D3DFORMAT;
#endif
""",
        b"#if defined( _WIN32 ) || ( defined( D3D9METAL ) && defined( _d3d9TYPES_H_ ) )\n",
    ),
    (
        "public/bitmap/imageformat.h",
        b"\tImageFormat D3DFormatToImageFormat( D3DFORMAT format );\n\tD3DFORMAT ImageFormatToD3DFormat( ImageFormat format );\n",
        b"""#if defined( D3D9METAL ) && !defined( _d3d9TYPES_H_ )
	// D3D9METAL: D3DFORMAT is not declared yet (see the top of this file). togl/rendermechanism.h
	// declares these two for the translation units that include the D3D headers after this file.
#else
	ImageFormat D3DFormatToImageFormat( D3DFORMAT format );
	D3DFORMAT ImageFormatToD3DFormat( ImageFormat format );
#endif
""",
        b"#if defined( D3D9METAL ) && !defined( _d3d9TYPES_H_ )\n",
    ),
    (
        "public/bitmap/imageformat.h",
        b"#if defined( POSIX  ) || defined( DX_TO_GL_ABSTRACTION )\ntypedef enum _D3DFORMAT\n",
        b"#if ( defined( POSIX  ) || defined( DX_TO_GL_ABSTRACTION ) ) && !defined( D3D9METAL )\ntypedef enum _D3DFORMAT\n",
        b"#if ( defined( POSIX  ) || defined( DX_TO_GL_ABSTRACTION ) ) && !defined( D3D9METAL )\ntypedef enum _D3DFORMAT\n",
    ),
    (
        "bitmap/imageformat.cpp",
        b"""#if defined( _WIN32 ) && !defined( _X360 ) && !defined( DX_TO_GL_ABSTRACTION )
#include <windows.h>
#include "../dx9sdk/include/d3d9types.h"
#endif
""",
        b"""#if defined( D3D9METAL )
// The D3D9METAL profile converts with the real D3DFORMAT values (the Windows branch below).
#include "d3d9metal/d3d9metal_d3d9.h"
#elif defined( _WIN32 ) && !defined( _X360 ) && !defined( DX_TO_GL_ABSTRACTION )
#include <windows.h>
#include "../dx9sdk/include/d3d9types.h"
#endif
""",
        b'#if defined( D3D9METAL )\n// The D3D9METAL profile converts with the real D3DFORMAT values (the Windows branch below).\n#include "d3d9metal/d3d9metal_d3d9.h"\n#elif defined( _WIN32 ) && !defined( _X360 ) && !defined( DX_TO_GL_ABSTRACTION )\n',
    ),
    # ---- materialsystem/shaderapidx9 ----
    (
        "materialsystem/shaderapidx9/shaderdevicebase.cpp",
        b"""#ifdef _WIN32
		GetClientRect( ( HWND )m_ViewHWnd, &rect );
#else
		toglGetClientRect( (VD3DHWND)m_ViewHWnd, &rect );
#endif
""",
        b"""#if defined( _WIN32 ) || defined( D3D9METAL )
		GetClientRect( ( HWND )m_ViewHWnd, &rect );
#else
		toglGetClientRect( (VD3DHWND)m_ViewHWnd, &rect );
#endif
""",
        b"#if defined( _WIN32 ) || defined( D3D9METAL )\n\t\tGetClientRect( ( HWND )m_ViewHWnd, &rect );\n",
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b'#include "winutils.h"\n',
        b"""#include "winutils.h"
#if defined( D3D9METAL )
	#include "d3d9metal/d3d9metal_host.h"
#endif
""",
        b'#include "winutils.h"\n#if defined( D3D9METAL )\n\t#include "d3d9metal/d3d9metal_host.h"\n#endif\n',
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b"""	#if defined( DO_DX9_HOOK )
		m_pD3D = Direct3DCreate9Hook(D3D_SDK_VERSION);
""",
        b"""	#if defined( D3D9METAL )
		// libd3d9metal serves Direct3DCreate9 only once its host table is installed. D3D9Metal_InitHost
		// reports when it cannot be; Direct3DCreate9 then answers NULL, and the check below reports that.
		// The table is taken once per process and never removed, so a later Connect finds it installed.
		D3D9Metal_InitHost();
	#endif
	#if defined( DO_DX9_HOOK )
		m_pD3D = Direct3DCreate9Hook(D3D_SDK_VERSION);
""",
        b"\t#if defined( D3D9METAL )\n\t\t// libd3d9metal serves Direct3DCreate9 only once its host table is installed. D3D9Metal_InitHost\n",
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b'#include "wmi.h"\n',
        b'''#include "wmi.h"
#if defined( D3D9METAL )
	#include "d3d9metal/d3d9metal_apple.h"
#endif
''',
        b'#include "wmi.h"\n#if defined( D3D9METAL )\n',
    ),
    (
        "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
        b"\tuint64 nBytes = ::GetVidMemBytes();\n",
        b'''#if defined( D3D9METAL )
	uint64 nBytes = D3D9Metal_GetRecommendedWorkingSetSize();
#else
	uint64 nBytes = ::GetVidMemBytes();
#endif
''',
        b"\tuint64 nBytes = D3D9Metal_GetRecommendedWorkingSetSize();\n",
    ),
    (
        "materialsystem/stdshaders/wscript",
        b"\tlibs = ['tier0','shaderlib','tier1','mathlib']\n",
        b'''	libs = ['tier0','shaderlib','tier1','mathlib']
	if bld.env.D3D9METAL:
		libs += ['D3D9METAL_API']
''',
        b"\tif bld.env.D3D9METAL:\n\t\tlibs += ['D3D9METAL_API']\n",
    ),
    # ---- appframework ----
    (
        "appframework/sdlmgr.cpp",
        b'#include "togl/rendermechanism.h"\n',
        b"""#include "togl/rendermechanism.h"
#if defined( D3D9METAL )
	#include "d3d9metal/d3d9metal_view.h"
#endif
""",
        b'#include "togl/rendermechanism.h"\n#if defined( D3D9METAL )\n\t#include "d3d9metal/d3d9metal_view.h"\n#endif\n',
    ),
    (
        "appframework/sdlmgr.cpp",
        b"""#endif
	Msg( "DIAG: about to call SDL_CreateWindow\\n" );
""",
        b"""#endif
#if defined( D3D9METAL )
	// The D3D9METAL profile presents into a CAMetalLayer: the window has to be created usable
	// for a Metal view. The view itself is made right after the window (D3D9Metal_CreateWindowView).
	flags |= SDL_WINDOW_METAL;
	flags |= SDL_WINDOW_ALLOW_HIGHDPI;
#endif
	Msg( "DIAG: about to call SDL_CreateWindow\\n" );
""",
        b"#if defined( D3D9METAL )\n\t// The D3D9METAL profile presents into a CAMetalLayer: the window has to be created usable\n",
    ),
    (
        "appframework/sdlmgr.cpp",
        b"""	SetAssertDialogParent( m_Window );

#ifdef IOS
	// The SDL_WINDOW_HIDDEN flag + deferred SDL_ShowWindow dance exists so desktop
""",
        b"""	SetAssertDialogParent( m_Window );

#if defined( D3D9METAL )
	// The Metal view the D3D9 device presents into. SDL_Metal_CreateView adds a subview, which is
	// main-thread work, and this is the main thread: the window is created here and only replaced
	// after it is destroyed.
	if ( !D3D9Metal_CreateWindowView( m_Window ) )
	{
		Error( "Failed to create the Metal view of the game window: %s", SDL_GetError() );
	}
#endif

#ifdef IOS
	// The SDL_WINDOW_HIDDEN flag + deferred SDL_ShowWindow dance exists so desktop
""",
        b"#if defined( D3D9METAL )\n\t// The Metal view the D3D9 device presents into. SDL_Metal_CreateView adds a subview, which is\n",
    ),
    (
        "appframework/sdlmgr.cpp",
        b"""		SDL_SetWindowFullscreen(m_Window, SDL_FALSE);  // just in case.
""",
        b"""#if defined( D3D9METAL )
		// Before the window: the view is a subview of it, and its record is the window's data.
		D3D9Metal_DestroyWindowView( m_Window );
#endif
		SDL_SetWindowFullscreen(m_Window, SDL_FALSE);  // just in case.
""",
        b"#if defined( D3D9METAL )\n\t\t// Before the window: the view is a subview of it, and its record is the window's data.\n",
    ),
    (
        "appframework/sdlmgr.cpp",
        b"""	if (gGL && m_readFBO)
#ifdef TOGLES
		gGL->glDeleteFramebuffers(1, &m_readFBO);
#else
		gGL->glDeleteFramebuffersEXT(1, &m_readFBO);
#endif
	m_readFBO = 0;
""",
        b"""#if defined( DX_TO_GL_ABSTRACTION )
	// gGL is ToGL's entry point table: without DX_TO_GL_ABSTRACTION there is nothing to delete.
	if (gGL && m_readFBO)
#ifdef TOGLES
		gGL->glDeleteFramebuffers(1, &m_readFBO);
#else
		gGL->glDeleteFramebuffersEXT(1, &m_readFBO);
#endif
	m_readFBO = 0;
#endif
""",
        b"#if defined( DX_TO_GL_ABSTRACTION )\n\t// gGL is ToGL's entry point table: without DX_TO_GL_ABSTRACTION there is nothing to delete.\n",
    ),
    (
        "appframework/sdlmgr.cpp",
        b'''#include "EGL/egl.h"
#include "EGL/eglext.h"
#include "EGL/eglext_angle.h"
#include "SDL2/SDL_rect.h"
#include "SDL2/sdl_video.h"
#include "SDL2/SDL_syswm.h"
#endif
''',
        b'''#if defined( D3D9METAL )
// D3D9METAL: the profile has no EGL (its draws go through Direct3D 9 on Metal) and is built
// without thirdparty/angle. It takes the three SDL headers of the ToGL branch below by the names
// they have in the tree: the SDL2/ prefix is how the ToGL build reaches them inside the SDL2
// framework of the SDK. The anchor of this edit is the block from its EGL includes to its end,
// not its first lines: patch_ios_angle_bundle_load.py adds two includes behind <dlfcn.h> there,
// and the two transformations compose in either order.
#include "SDL_rect.h"
#include "SDL_video.h"
#include "SDL_syswm.h"
#else
#include "EGL/egl.h"
#include "EGL/eglext.h"
#include "EGL/eglext_angle.h"
#include "SDL2/SDL_rect.h"
#include "SDL2/sdl_video.h"
#include "SDL2/SDL_syswm.h"
#endif
#endif
''',
        b"#if defined( D3D9METAL )\n// D3D9METAL: the profile has no EGL",
    ),
    (
        "materialsystem/shaderapidx9/meshdx8.cpp",
        b"bool CIndexBufferDx8::Allocate()\n{\n#ifdef APPLE\n\tDebugger();\n#endif\n\tAssert( !m_pIndexBuffer );\n",
        b"""bool CIndexBufferDx8::Allocate()
{
#if defined( APPLE ) && !defined( D3D9METAL )
	// D3D9METAL: Debugger() is the debugger trap of Mac OS 9 (common/quicktime_win32/Debugging.h),
	// a leftover of that path; the profile does not reach that header and has no use for the trap.
	Debugger();
#endif
	Assert( !m_pIndexBuffer );
""",
        b"#if defined( APPLE ) && !defined( D3D9METAL )\n\t// D3D9METAL: Debugger()",
    ),
    (
        "materialsystem/shaderapidx9/meshdx8.cpp",
        b'#include "locald3dtypes.h"\n',
        b'''#include "locald3dtypes.h"
#if defined( D3D9METAL ) && defined( IOS )
#include "d3d9metal/d3d9metal_host.h"
#endif
''',
        b'#include "locald3dtypes.h"\n#if defined( D3D9METAL ) && defined( IOS )',
    ),
    (
        "materialsystem/shaderapidx9/meshdx8.cpp",
        b"void CDynamicMeshDX8::UnlockMesh( int nVertexCount, int nIndexCount, MeshDesc_t& desc )\n{\n",
        b'''void CDynamicMeshDX8::UnlockMesh( int nVertexCount, int nIndexCount, MeshDesc_t& desc )
{
#if defined( D3D9METAL ) && defined( IOS )
	if ( nVertexCount == 4 && nIndexCount == 6 && desc.m_nIndexSize == 1 && desc.m_VertexSize_Position > 0 &&
	     D3D9Metal_PendingReadbackAttempt() && ShaderAPI()->GetBoundMaterial() &&
	     D3D9Metal_IsShaderProbeMaterial( ShaderAPI()->GetBoundMaterial()->GetName() ) )
	{
		const float *first = desc.m_pPosition;
		const float *opposite = OffsetFloatPointer( first, 2, desc.m_VertexSize_Position );
		Msg( "CSSOURCE_VGUI_MESH attempt=%u first=%d pos=%g,%g,%g opposite=%g,%g,%g stride=%d format=%llx indices=%u,%u,%u,%u,%u,%u\\n",
		     D3D9Metal_PendingReadbackAttempt(), desc.m_nFirstVertex, first[0], first[1], first[2], opposite[0], opposite[1], opposite[2],
		     desc.m_VertexSize_Position, (unsigned long long)GetVertexFormat(),
		     (unsigned int)desc.m_pIndices[0], (unsigned int)desc.m_pIndices[1], (unsigned int)desc.m_pIndices[2],
		     (unsigned int)desc.m_pIndices[3], (unsigned int)desc.m_pIndices[4], (unsigned int)desc.m_pIndices[5] );
	}
#endif
''',
        b"CSSOURCE_VGUI_MESH attempt=",
    ),
    (
        "materialsystem/shaderapidx9/meshdx8.cpp",
        b"void CMeshDX8::SetIndexStreamState( int firstVertexIdx )\n{\n#ifdef _X360\n",
        b"""void CMeshDX8::SetIndexStreamState( int firstVertexIdx )
{
#if defined( D3D9METAL ) && defined( IOS )
	// This is a per-mesh draw argument, even when the device's IB binding is already correct.
	m_FirstIndex = firstVertexIdx;
#endif
#ifdef _X360
""",
        b"// This is a per-mesh draw argument,",
    ),
    (
        "materialsystem/shaderapidx9/meshdx8.cpp",
        b"\t\tm_pIndexBuffer->HandlePerFrameTextureStats( ShaderAPI()->GetCurrentFrameCounter() );\n\t\tm_FirstIndex = firstVertexIdx;\n",
        b"""		m_pIndexBuffer->HandlePerFrameTextureStats( ShaderAPI()->GetCurrentFrameCounter() );
#if !defined( D3D9METAL ) || !defined( IOS )
		m_FirstIndex = firstVertexIdx;
#endif
""",
        b"#if !defined( D3D9METAL ) || !defined( IOS )\n\t\tm_FirstIndex = firstVertexIdx;",
    ),
    (
        "materialsystem/shaderapidx9/meshdx8.cpp",
        b"\t\t\t\tDx9Device()->DrawIndexedPrimitive( \n\t\t\t\t\tm_Mode,",
        b'''#if defined( D3D9METAL ) && defined( IOS )
				if ( D3D9Metal_IsShaderProbeMaterial( ShaderAPI()->GetBoundMaterial()->GetName() ) )
				{
					const unsigned int attempt = D3D9Metal_PendingReadbackAttempt();
					if ( attempt )
						D3D9Metal_DrawShaderProbe( Dx9Device(), m_Mode, m_FirstIndex, s_FirstVertex,
						                          s_NumVertices, pPrim->m_FirstIndex, numPrimitives, attempt );
					continue;
				}
#endif
				Dx9Device()->DrawIndexedPrimitive(
					m_Mode,''',
        b"D3D9Metal_DrawShaderProbe( Dx9Device(),",
    ),
    # ---- engine ----
    (
        "engine/sys_getmodes.cpp",
        b'#if defined( _WIN32 ) && !defined( _X360 )\n#include "winlite.h"\n#elif defined(POSIX)\ntypedef void *HDC;\n#endif\n',
        b'''#if defined( _WIN32 ) && !defined( _X360 )
#include "winlite.h"
#elif defined( D3D9METAL )
// The D3D9METAL profile: the Win32 types this file names away from Windows (GUID, RECT, DWORD),
// which the ToGL build took from dxabstract.h, included by appframework/ilaunchermgr.h under
// DX_TO_GL_ABSTRACTION only. The profile's Win32 base is included by its path in the tree: the
// engine's include paths reach neither the module nor dx9sdk, and this file needs neither.
#include "../materialsystem/shaderapidx9/d3d9metal/win32/windows.h"
#elif defined(POSIX)
typedef void *HDC;
#endif
''',
        b'#elif defined( D3D9METAL )\n// The D3D9METAL profile: the Win32 types this file names away from Windows (GUID, RECT, DWORD),\n',
    ),
    (
        "engine/sys_getmodes.cpp",
        b"#ifndef _WIN32\n\ntypedef unsigned char BYTE;\ntypedef signed long LONG;\ntypedef unsigned long ULONG;\n",
        b"""#if !defined( _WIN32 ) && !defined( D3D9METAL )
// The D3D9METAL profile takes these types from its Win32 base, included at the top of this file:
// compiled here as well, LONG would be declared twice and with two widths.

typedef unsigned char BYTE;
typedef signed long LONG;
typedef unsigned long ULONG;
""",
        b"#if !defined( _WIN32 ) && !defined( D3D9METAL )\n",
    ),
    (
        "engine/sys_mainwind.cpp",
        b"#if defined( DX_TO_GL_ABSTRACTION ) && defined( USE_SDL )\n\treturn (void*)m_pSDLWindow;\n",
        b"#if ( defined( DX_TO_GL_ABSTRACTION ) || defined( D3D9METAL ) ) && defined( USE_SDL )\n\treturn (void*)m_pSDLWindow;\n",
        b"#if ( defined( DX_TO_GL_ABSTRACTION ) || defined( D3D9METAL ) ) && defined( USE_SDL )\n\treturn (void*)m_pSDLWindow;\n",
    ),
    (
        "materialsystem/shaderapidx9/vertexshaderdx8.cpp",
        b"""// It currently includes windows.h and we don't want that.
#ifdef USE_ACTUAL_DX

#include "../utils/bzip2/bzlib.h"
""",
        b"""// It currently includes windows.h and we don't want that.
#if defined( USE_ACTUAL_DX ) || defined( D3D9METAL )

#include "../utils/bzip2/bzlib.h"
""",
        b"// It currently includes windows.h and we don't want that.\n#if defined( USE_ACTUAL_DX ) || defined( D3D9METAL )\n",
    ),
    (
        "materialsystem/shaderapidx9/vertexshaderdx8.cpp",
        b"class CShaderManager : public IShaderManager\n",
        b'''#if defined( D3D9METAL ) && defined( IOS )
// Source's generated indices describe its own .fxc files. Recognize the layouts
// in the cstrike depot's HL2 VPK before translating to that file's index space.
enum CSSourceComboLayout
{
	CSSOURCE_COMBOS_NATIVE,
	CSSOURCE_COMBOS_VS20_384,
	CSSOURCE_COMBOS_VS30_256,
	CSSOURCE_COMBOS_PS2B_72,
	CSSOURCE_COMBOS_PS30_72,
	CSSOURCE_COMBOS_BUMP_PS_60,
	CSSOURCE_COMBOS_LIGHTMAPPED_PS2B_288,
	CSSOURCE_COMBOS_WATER_PS2B_6,
	CSSOURCE_COMBOS_WATER_CHEAP_PS2B_6,
};

static CSSourceComboLayout CSSourceFindComboLayout( const char *name, const ShaderHeader_t &header )
{
	if ( header.m_nVersion != 6 )
		return CSSOURCE_COMBOS_NATIVE;
	const uint32 total = static_cast<uint32>( header.m_nTotalCombos );
	const int dynamic = header.m_nDynamicCombos;
	if ( dynamic == 384 && total == 589824 && !Q_stricmp( name, "vertexlit_and_unlit_generic_vs20" ) )
		return CSSOURCE_COMBOS_VS20_384;
	if ( dynamic == 256 && total == 393216 && !Q_stricmp( name, "vertexlit_and_unlit_generic_vs30" ) )
		return CSSOURCE_COMBOS_VS30_256;
	if ( dynamic == 72 && total == 2264924160u && !Q_stricmp( name, "vertexlit_and_unlit_generic_ps20b" ) )
		return CSSOURCE_COMBOS_PS2B_72;
	if ( dynamic == 72 && total == 1132462080u && !Q_stricmp( name, "vertexlit_and_unlit_generic_ps30" ) )
		return CSSOURCE_COMBOS_PS30_72;
	if ( dynamic == 60 && total == 1290240u &&
	     ( !Q_stricmp( name, "vertexlit_and_unlit_generic_bump_ps20b" ) ||
	       !Q_stricmp( name, "vertexlit_and_unlit_generic_bump_ps30" ) ) )
		return CSSOURCE_COMBOS_BUMP_PS_60;
	if ( dynamic == 288 && total == 2717908992u && !Q_stricmp( name, "lightmappedgeneric_ps20b" ) )
		return CSSOURCE_COMBOS_LIGHTMAPPED_PS2B_288;
	if ( dynamic == 6 && total == 768 && !Q_stricmp( name, "water_ps20b" ) )
		return CSSOURCE_COMBOS_WATER_PS2B_6;
	if ( dynamic == 6 && total == 576 && !Q_stricmp( name, "watercheap_ps20b" ) )
		return CSSOURCE_COMBOS_WATER_CHEAP_PS2B_6;
	return CSSOURCE_COMBOS_NATIVE;
}

static int CSSourceStaticCombo( CSSourceComboLayout layout, int engineIndex, int fileDynamicCount )
{
	switch ( layout )
	{
	case CSSOURCE_COMBOS_VS20_384: return engineIndex / 192;
	case CSSOURCE_COMBOS_VS30_256: return engineIndex / 128;
	case CSSOURCE_COMBOS_PS2B_72:
	case CSSOURCE_COMBOS_PS30_72: return engineIndex / 6;
	case CSSOURCE_COMBOS_BUMP_PS_60: return engineIndex / 20;
	case CSSOURCE_COMBOS_LIGHTMAPPED_PS2B_288: return engineIndex / 96;
	case CSSOURCE_COMBOS_WATER_PS2B_6:
	case CSSOURCE_COMBOS_WATER_CHEAP_PS2B_6: return engineIndex / 4;
	default: return engineIndex / fileDynamicCount;
	}
}

static int CSSourceDynamicCombo( CSSourceComboLayout layout, int engineIndex, int fog )
{
	switch ( layout )
	{
	// The depot inserts STATIC_LIGHT_LIGHTMAP above STATIC_LIGHT_VERTEX.
	case CSSOURCE_COMBOS_VS20_384:
	case CSSOURCE_COMBOS_VS30_256: return ( engineIndex & 7 ) + 2 * ( engineIndex & ~7 );
	// The depot's lowest radix is PIXELFOGTYPE (range, water, radial).
	case CSSOURCE_COMBOS_PS2B_72:
	case CSSOURCE_COMBOS_PS30_72:
	case CSSOURCE_COMBOS_BUMP_PS_60: return 3 * engineIndex + fog;
	case CSSOURCE_COMBOS_LIGHTMAPPED_PS2B_288:
		// Keep the three low flags and explicit fog selected by the material.
		// Expand fog from two to three values, leaving BICUBIC_LIGHTMAP off.
		return engineIndex % 16 + 24 * ( engineIndex / 16 );
	case CSSOURCE_COMBOS_WATER_PS2B_6:
		// Fog occupies the low digit; the depot adds a third mode before depth-to-alpha.
		return engineIndex % 2 + 3 * ( engineIndex / 2 );
	case CSSOURCE_COMBOS_WATER_CHEAP_PS2B_6:
		// Fog is the high digit here, so adding a mode leaves existing indices intact.
		return engineIndex;
	default: return engineIndex;
	}
}
#endif

class CShaderManager : public IShaderManager
''',
        b"enum CSSourceComboLayout",
    ),
    (
        "materialsystem/shaderapidx9/vertexshaderdx8.cpp",
        b"\t\tShaderStaticCombos_t\tm_ShaderStaticCombos;\n",
        b"""		ShaderStaticCombos_t	m_ShaderStaticCombos;
#if defined( D3D9METAL ) && defined( IOS )
		CSSourceComboLayout m_ComboLayout = CSSOURCE_COMBOS_NATIVE;
#endif
""",
        b"CSSourceComboLayout m_ComboLayout = CSSOURCE_COMBOS_NATIVE;",
    ),
    (
        "materialsystem/shaderapidx9/vertexshaderdx8.cpp",
        b"\t\tint nStaticComboIdx = pFileCache->FindCombo( lookup.m_nStaticIndex / pFileCache->m_Header.m_nDynamicCombos );\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
		const char *name = m_ShaderSymbolTable.String( lookup.m_Name );
		lookup.m_ComboLayout = CSSourceFindComboLayout( name, *pHeader );
		const int fileStaticCombo = CSSourceStaticCombo( lookup.m_ComboLayout, lookup.m_nStaticIndex, pHeader->m_nDynamicCombos );
		int nStaticComboIdx = pFileCache->FindCombo( fileStaticCombo );
		if ( lookup.m_ComboLayout != CSSOURCE_COMBOS_NATIVE )
		{
			if ( nStaticComboIdx == -1 )
			{
				g_pFullFileSystem->Close( hFile );
				lookup.m_Flags |= SHADER_FAILED_LOAD;
				Warning( "CSSOURCE_SHADER_COMBO missing %s static=%d\\n", name, fileStaticCombo );
				return false;
			}
			if ( CommandLine()->FindParm( "-cssource-metal-present-trace" ) )
				Msg( "CSSOURCE_SHADER_COMBO %s engine_static=%d file_static=%d file_dynamic_count=%d\\n",
				     name, lookup.m_nStaticIndex, fileStaticCombo, pHeader->m_nDynamicCombos );
		}
#else
		int nStaticComboIdx = pFileCache->FindCombo( lookup.m_nStaticIndex / pFileCache->m_Header.m_nDynamicCombos );
#endif
""",
        b"CSSOURCE_SHADER_COMBO missing",
    ),
    (
        "materialsystem/shaderapidx9/vertexshaderdx8.cpp",
        b"\t\t\tint iIndex = nCombo_ID;\n\t\t\tif ( iIndex >= pLookup->m_nStaticIndex )\n",
        b"""			int iIndex = nCombo_ID;
#if defined( D3D9METAL ) && defined( IOS )
			// v6 records are local to the static block; v5 stores the full index.
			if ( !pFileCache->IsVersion6() )
#endif
			if ( iIndex >= pLookup->m_nStaticIndex )
""",
        b"// v6 records are local to the static block; v5 stores the full index.",
    ),
    (
        "materialsystem/shaderapidx9/vertexshaderdx8.cpp",
        b"\tAssert( vshIndex < vshLookup.m_ShaderStaticCombos.m_nCount );\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	vshIndex = CSSourceDynamicCombo( vshLookup.m_ComboLayout, vshIndex, 0 );
#endif
	Assert( vshIndex < vshLookup.m_ShaderStaticCombos.m_nCount );
""",
        b"vshIndex = CSSourceDynamicCombo(",
    ),
    (
        "materialsystem/shaderapidx9/vertexshaderdx8.cpp",
        b"\tHardwareShader_t dxshader = pshLookup.m_ShaderStaticCombos.m_pHardwareShaders[pshIndex];\n",
        b"""#if defined( D3D9METAL ) && defined( IOS )
	if ( pshLookup.m_ComboLayout != CSSOURCE_COMBOS_NATIVE )
		pshIndex = CSSourceDynamicCombo( pshLookup.m_ComboLayout, pshIndex, ShaderAPI()->GetPixelFogCombo() );
#endif
	HardwareShader_t dxshader = pshLookup.m_ShaderStaticCombos.m_pHardwareShaders[pshIndex];
""",
        b"pshIndex = CSSourceDynamicCombo(",
    ),
    (
        "public/basehandle.h",
        b"\treturn m_Index & ENT_ENTRY_MASK;\n",
        b"""#if defined( IOS ) && defined( D3D9METAL )
	// The serial starts at bit NUM_ENT_ENTRY_BITS, not at bit NUM_SERIAL_NUM_BITS.
	return m_Index & ( IsValid() ? NUM_ENT_ENTRIES - 1 : ENT_ENTRY_MASK );
#else
	return m_Index & ENT_ENTRY_MASK;
#endif
""",
        b"return m_Index & ( IsValid() ? NUM_ENT_ENTRIES - 1 : ENT_ENTRY_MASK );",
    ),
    (
        "engine/staticpropmgr.cpp",
        b"\tm_EntHandle.Init(index, STATICPROP_EHANDLE_MASK >> NUM_ENT_ENTRY_BITS);\n",
        b"""#if defined( IOS ) && defined( D3D9METAL )
	// Static props have their own index space above the entity-slot limit.
	m_EntHandle = CBaseHandle( static_cast<uintp>( STATICPROP_EHANDLE_MASK | index ) );
#else
	m_EntHandle.Init(index, STATICPROP_EHANDLE_MASK >> NUM_ENT_ENTRY_BITS);
#endif
""",
        b"m_EntHandle = CBaseHandle( static_cast<uintp>( STATICPROP_EHANDLE_MASK | index ) );",
    ),
    (
        "engine/staticpropmgr.cpp",
        b"\treturn pHandleEntity->GetRefEHandle().GetEntryIndex();\n",
        b"""#if defined( IOS ) && defined( D3D9METAL )
	return pHandleEntity->GetRefEHandle().ToInt() & ~STATICPROP_EHANDLE_MASK;
#else
	return pHandleEntity->GetRefEHandle().GetEntryIndex();
#endif
""",
        b"return pHandleEntity->GetRefEHandle().ToInt() & ~STATICPROP_EHANDLE_MASK;",
    ),
    (
        "engine/staticpropmgr.cpp",
        b"\tint nIndex = pHandleEntity ? pHandleEntity->GetRefEHandle().GetEntryIndex() : -1;\n\tif ( nIndex < 0 || nIndex > m_StaticProps.Count() )\n",
        b"""#if defined( IOS ) && defined( D3D9METAL )
	const int nIndex = pHandleEntity ? HandleEntityToIndex( pHandleEntity ) : -1;
	if ( nIndex < 0 || nIndex >= m_StaticProps.Count() )
#else
	int nIndex = pHandleEntity ? pHandleEntity->GetRefEHandle().GetEntryIndex() : -1;
	if ( nIndex < 0 || nIndex > m_StaticProps.Count() )
#endif
""",
        b"const int nIndex = pHandleEntity ? HandleEntityToIndex( pHandleEntity ) : -1;",
    ),
    (
        "engine/staticpropmgr.cpp",
        b"\treturn (handle.GetSerialNumber() == (STATICPROP_EHANDLE_MASK >> NUM_ENT_ENTRY_BITS));\n",
        b"""#if defined( IOS ) && defined( D3D9METAL )
	// The tag lies outside the range of a normal entity handle (13 + 16 bits).
	return ( handle.ToInt() & ~ENT_ENTRY_MASK ) == STATICPROP_EHANDLE_MASK;
#else
	return (handle.GetSerialNumber() == (STATICPROP_EHANDLE_MASK >> NUM_ENT_ENTRY_BITS));
#endif
""",
        b"return ( handle.ToInt() & ~ENT_ENTRY_MASK ) == STATICPROP_EHANDLE_MASK;",
    ),
    (
        "engine/staticpropmgr.cpp",
        b"\treturn (!pHandleEntity) || ( (pHandleEntity->GetRefEHandle().GetSerialNumber() == (STATICPROP_EHANDLE_MASK >> NUM_ENT_ENTRY_BITS) ) != 0 );\n",
        b"""#if defined( IOS ) && defined( D3D9METAL )
	return !pHandleEntity || IsStaticProp( pHandleEntity->GetRefEHandle() );
#else
	return (!pHandleEntity) || ( (pHandleEntity->GetRefEHandle().GetSerialNumber() == (STATICPROP_EHANDLE_MASK >> NUM_ENT_ENTRY_BITS) ) != 0 );
#endif
""",
        b"return !pHandleEntity || IsStaticProp( pHandleEntity->GetRefEHandle() );",
    ),
    (
        "game/shared/entitylist_base.cpp",
        b"void CBaseEntityList::RemoveEntity( CBaseHandle handle )\n{\n\tRemoveEntityAtSlot( handle.GetEntryIndex() );\n}",
        b"""void CBaseEntityList::RemoveEntity( CBaseHandle handle )
{
#if defined( IOS ) && defined( D3D9METAL )
	// Precache can construct players without an edict or an entity-list slot.
	if ( !handle.IsValid() )
		return;
#endif
	RemoveEntityAtSlot( handle.GetEntryIndex() );
}""",
        b"// Precache can construct players without an edict or an entity-list slot.",
    ),
    # ---- build files ----
    (
        "materialsystem/shaderapidx9/wscript",
        b"\tif bld.env.DEST_OS != 'win32':\n\t\tsource += ['winutils.cpp']\n",
        b"""	if bld.env.D3D9METAL:
		# The D3D9METAL profile (ci/phase3-ios/patch_d3d9metal_profile.py). winutils.cpp is the ToGL
		# placeholder set; the profile brings its own implementations of those calls, the host table
		# of libd3d9metal, the D3DX functions the engine calls, and its Apple file: the screen and
		# the cache directory (appframework builds the same file; each image its own copy).
		source += [
			'd3d9metal/winutils.cpp',
			'd3d9metal/host.cpp',
			'd3d9metal/d3dx.cpp',
			'd3d9metal/d3d9metal_apple.mm',
		]
	elif bld.env.DEST_OS != 'win32':
		source += ['winutils.cpp']
""",
        b"'d3d9metal/host.cpp',\n",
    ),
    (
        "materialsystem/shaderapidx9/wscript",
        b"\tlibs = ['tier0','tier1','tier2','vstdlib','togl','bitmap','mathlib']\n",
        b"""	libs = ['tier0','tier1','tier2','vstdlib','bitmap','mathlib']

	if bld.env.D3D9METAL:
		# The D3D9METAL profile (ci/phase3-ios/patch_d3d9metal_profile.py). libd3d9metal is linked
		# into this library and no other one; its uselib brings the include paths of the profile's
		# directory, of its Win32 base and of dx9sdk (configure_d3d9metal in the root wscript).
		# SDL2 is for the host's access to the game window; UIKIT and FOUNDATION are what the
		# module's d3d9metal_apple.mm is written against. bzip2 (utils/bzip2, as on Windows)
		# decompresses the shader blocks of .vcs files, which the ToGL build left to a stub in
		# vertexshaderdx8.cpp that returned 0.
		libs += ['D3D9METAL', 'SDL2', 'bzip2', 'UIKIT', 'FOUNDATION']
	else:
		libs += ['togl']
""",
        b"\t\tlibs += ['D3D9METAL', 'SDL2', 'bzip2', 'UIKIT', 'FOUNDATION']\n",
    ),
    (
        "materialsystem/wscript",
        b"\tlibs = ['tier0','tier1','tier2','vstdlib','mathlib','bitmap','shaderlib','vtf']\n",
        b"""	libs = ['tier0','tier1','tier2','vstdlib','mathlib','bitmap','shaderlib','vtf']

	if bld.env.D3D9METAL:
		# cmatrendercontext.cpp includes rendermechanism.h: the dx9sdk headers and their Win32 base.
		libs += ['D3D9METAL_API']
""",
        b"\t\t# cmatrendercontext.cpp includes rendermechanism.h: the dx9sdk headers and their Win32 base.\n\t\tlibs += ['D3D9METAL_API']\n",
    ),
    (
        "appframework/wscript",
        b"\tif bld.env.IOS:\n\t\tsource += ['glmrendererinfo_ios.mm']\n",
        b"""	if bld.env.IOS:
		if bld.env.D3D9METAL:
			# The D3D9METAL profile has no GLMDisplayDB. The one function sdlmgr.cpp takes from the
			# ToGL file, IOS_GetScreenPixelSize, comes from the profile's own file.
			source += ['../materialsystem/shaderapidx9/d3d9metal/d3d9metal_apple.mm']
		else:
			source += ['glmrendererinfo_ios.mm']
""",
        b"\t\t\tsource += ['../materialsystem/shaderapidx9/d3d9metal/d3d9metal_apple.mm']\n",
    ),
    (
        "appframework/wscript",
        b"\t\tlibs += ['FOUNDATION', 'UIKIT', 'IOKIT', 'OPENGLES']\n",
        b"""		libs += ['FOUNDATION', 'UIKIT', 'IOKIT']
		if bld.env.D3D9METAL:
			# The Apple helper also queries the Metal device.
			libs += ['D3D9METAL_API', 'D3D9METAL_PLATFORM']
		else:
			libs += ['OPENGLES']
""",
        b"\t\t\tlibs += ['D3D9METAL_API', 'D3D9METAL_PLATFORM']\n",
    ),
    (
        "bitmap/wscript",
        b"\t#	libs += ['NVTC', 'ATI_COMPRESS_MT_VC10']\n",
        b"""	#	libs += ['NVTC', 'ATI_COMPRESS_MT_VC10']

	if bld.env.D3D9METAL:
		# imageformat.cpp converts between ImageFormat and the real D3DFORMAT (dx9sdk/include).
		libs += ['D3D9METAL_API']
""",
        b"\t\t# imageformat.cpp converts between ImageFormat and the real D3DFORMAT (dx9sdk/include).\n\t\tlibs += ['D3D9METAL_API']\n",
    ),
    (
        "wscript",
        b"""	grp.add_option('--angle', action = 'store_true', dest = 'ANGLE', default = False,
		help = 'build engine with ANGLE instead of native OpenGLES [default: %default]')
""",
        b"""	grp.add_option('--angle', action = 'store_true', dest = 'ANGLE', default = False,
		help = 'build engine with ANGLE instead of native OpenGLES [default: %default]')

	# The D3D9METAL profile: the real D3D9 path of shaderapidx9 on libd3d9metal (mtld3d).
	grp.add_option('--d3d9metal', action = 'store_true', dest = 'D3D9METAL', default = False,
		help = 'build engine with Direct3D 9 on Metal (libd3d9metal) instead of ToGL [default: %default]')

	grp.add_option('--d3d9metal-lib', action = 'store', dest = 'D3D9METAL_LIB', default = 'lib/darwin/aarch64/libd3d9metal.a',
		help = 'path to libd3d9metal.a, for --d3d9metal [default: %default]')
""",
        b"\tgrp.add_option('--d3d9metal', action = 'store_true', dest = 'D3D9METAL', default = False,\n",
    ),
    (
        "wscript",
        b"\tconf.env.ANGLE = conf.options.ANGLE\n",
        b"""	conf.env.ANGLE = conf.options.ANGLE

	if conf.options.D3D9METAL:
		# The D3D9METAL profile builds the Windows D3D9 path of shaderapidx9 against libd3d9metal
		# (ADR 0008) and is the only renderer of its build. conf.env.D3D9METAL was set from
		# --d3d9metal at the top of configure(); here, where what the compilers reported is known,
		# everything that would make that value wrong stops the configuration instead of quietly
		# building something else.
		if conf.options.TOGLES or conf.options.ANGLE:
			conf.fatal('--d3d9metal excludes --togles and --angle: the profile does not use ToGL')
		if conf.env.DEST_OS != 'darwin':
			conf.fatal('--d3d9metal needs an Apple target: libd3d9metal is a Metal library')
		if conf.options.IOSSIM:
			conf.fatal('--d3d9metal excludes --simulator: libd3d9metal is built for devices (ADR 0008)')
		if not conf.options.IOS:
			conf.fatal('--d3d9metal needs --ios: the profile is the iOS one (ADR 0008)')
		if conf.options.TESTS or conf.options.DEDICATED:
			conf.fatal('--d3d9metal is the renderer of the build: it is not dropped for --tests or --dedicated')
""",
        b"\t\tif conf.options.TOGLES or conf.options.ANGLE:\n\t\t\tconf.fatal('--d3d9metal excludes --togles and --angle",
    ),
    (
        "wscript",
        b"\tconf.env.GL = conf.options.GL and not conf.options.TESTS and not conf.options.DEDICATED\n",
        b"\tconf.env.GL = conf.options.GL and not conf.options.TESTS and not conf.options.DEDICATED and not conf.options.D3D9METAL\n",
        b"and not conf.options.DEDICATED and not conf.options.D3D9METAL\n",
    ),
    (
        "wscript",
        b"\tif arch64:\n\t\tconf.define('PLATFORM_64BITS', 1)\n",
        b"""	if arch64:
		conf.define('PLATFORM_64BITS', 1)

	if conf.env.D3D9METAL:
		conf.env.append_unique('DEFINES', ['D3D9METAL'])
""",
        b"\tif conf.env.D3D9METAL:\n\t\tconf.env.append_unique('DEFINES', ['D3D9METAL'])\n",
    ),
    (
        "wscript",
        b"\t\tif not conf.env.TOGLES:\n\t\t\tconf.check(lib='gl4es', uselib_store='GL')\n",
        b"\t\tif not conf.env.TOGLES and not conf.env.D3D9METAL:\n\t\t\tconf.check(lib='gl4es', uselib_store='GL')\n",
        b"\t\tif not conf.env.TOGLES and not conf.env.D3D9METAL:\n",
    ),
    (
        "wscript",
        b"\t\tprojects['dedicated'] += ['utils/bzip2']\n\tif conf.options.OPUS or conf.env.DEST_OS == 'android':\n",
        b"""		projects['dedicated'] += ['utils/bzip2']
	if conf.env.D3D9METAL:
		# The D3D9METAL profile's shaderapidx9 decompresses shader blocks with the tree's bzip2.
		projects['game'] += ['utils/bzip2']
	if conf.options.OPUS or conf.env.DEST_OS == 'android':
""",
        b"\t\tprojects['game'] += ['utils/bzip2']\n\tif conf.options.OPUS or",
    ),
    (
        "wscript",
        b"\t\tprojects['dedicated'] += ['utils/bzip2']\n\n\tif bld.env.OPUS or bld.env.DEST_OS == 'android':\n",
        b"""		projects['dedicated'] += ['utils/bzip2']

	if bld.env.D3D9METAL:
		projects['game'] += ['utils/bzip2']

	if bld.env.OPUS or bld.env.DEST_OS == 'android':
""",
        b"\t\tprojects['game'] += ['utils/bzip2']\n\n\tif bld.env.OPUS or",
    ),
    (
        "wscript",
        b"def configure(conf):\n\tconf.load('fwgslib reconfigure compiler_optimizations')\n",
        b"""def configure_d3d9metal(conf):
	# The D3D9METAL profile is installed by ci/phase3-ios/patch_d3d9metal_profile.py into
	# materialsystem/shaderapidx9/d3d9metal: the Win32 base and the wrapper through which the
	# engine's D3D9 path includes the dx9sdk headers, the host of libd3d9metal, and the
	# replacements for the D3D9/D3DX calls of shaderapidx9 that the library does not export.
	module = os.path.abspath('materialsystem/shaderapidx9/d3d9metal')
	if not os.path.isfile(os.path.join(module, 'd3d9metal_d3d9.h')):
		conf.fatal('--d3d9metal: %s is not installed, apply ci/phase3-ios/patch_d3d9metal_profile.py' % module)
	lib = os.path.abspath(conf.options.D3D9METAL_LIB)
	if not os.path.isfile(lib):
		conf.fatal('--d3d9metal: %s does not exist, build it with ci/phase3-ios/build_d3d9metal.sh' % lib)
	# The include paths for every target that includes rendermechanism.h. The engine includes the
	# module as "d3d9metal/...", so the path is the directory that holds it, not the module itself.
	conf.env.INCLUDES_D3D9METAL_API = [
		os.path.dirname(module),
		os.path.join(module, 'win32'),
		os.path.abspath('dx9sdk/include'),
	]
	# shaderapidx9 alone links the library: it has to live in exactly one image of the process.
	conf.env.INCLUDES_D3D9METAL = list(conf.env.INCLUDES_D3D9METAL_API)
	conf.env.LIBPATH_D3D9METAL = [os.path.dirname(lib)]
	conf.env.STLIB_D3D9METAL = [os.path.splitext(os.path.basename(lib))[0][3:]]
	# What libd3d9metal.a is written against. Metal, QuartzCore and Foundation are the Metal runtime,
	# CAMetalLayer and the Objective-C runtime; MetalFX, CoreVideo and CoreFoundation are what
	# source-recomp's iOS build adds for the library (its tools/build_ios.py). The link of
	# shaderapidx9 on macOS is the check: a framework the library needs and this list lacks fails it.
	conf.env.FRAMEWORK_D3D9METAL_PLATFORM = ['Metal', 'QuartzCore']
	conf.env.FRAMEWORK_D3D9METAL = ['Metal', 'QuartzCore', 'Foundation', 'MetalFX', 'CoreVideo', 'CoreFoundation']

def configure(conf):
	conf.load('fwgslib reconfigure compiler_optimizations')

	# --d3d9metal goes into the environment before anything else is loaded. The load of xcompile
	# below builds the flags of the iOS target, and for the D3D9METAL profile they name the minimum
	# iOS version of libd3d9metal (scripts/waifulib/xcompile.py, iOS.version_min); define_platform,
	# which checks the flag against what the compilers reported, runs after that load.
	conf.env.D3D9METAL = conf.options.D3D9METAL
""",
        b"def configure_d3d9metal(conf):\n",
    ),
    (
        "wscript",
        b"\telse:\n\t\tconf.env.append_unique('INCLUDES', conf.env.INCLUDES_SDL2)\n",
        b"""	else:
		conf.env.append_unique('INCLUDES', conf.env.INCLUDES_SDL2)

	if conf.env.D3D9METAL:
		configure_d3d9metal(conf)
""",
        b"\tif conf.env.D3D9METAL:\n\t\tconfigure_d3d9metal(conf)\n",
    ),
    (
        "launcher/wscript",
        b"\tlibs = ['tier0','tier1','tier2','tier3','vstdlib','steam_api','appframework','SDL2','togl', 'UNWIND']\n",
        b"""	libs = ['tier0','tier1','tier2','tier3','vstdlib','steam_api','appframework','SDL2','togl', 'UNWIND']

	if bld.env.D3D9METAL:
		# The D3D9METAL profile has no togl project: configure() and build() add none, and no
		# source of the launcher takes from it.
		libs = [name for name in libs if name != 'togl']
""",
        b"\t\tlibs = [name for name in libs if name != 'togl']\n",
    ),
    (
        "scripts/waifulib/xcompile.py",
        b"\tdef cflags(self, cxx = False):\n\t\n\t\tcflags = [ '-isysroot' + self.sdkpath, self.target, '-mios-version-min=12.0' ]\n",
        b"""	def version_min(self):

		# The D3D9METAL profile links libd3d9metal.a, which mtld3d builds for iOS 16.0
		# (IPHONEOS_DEPLOYMENT_TARGET in its native/.cargo/config.toml: Metal 3 and the CAMetalLayer
		# properties of its native host build; its unix crate links MetalFX as well, an iOS 16 API).
		# Every image of that build is built for the same minimum, so that the devices the bundle
		# installs on are the ones that can load it. The flag is conf.env.D3D9METAL, which the root
		# wscript sets from --d3d9metal at the top of configure(), before its conf.load() reaches
		# this tool. A --d3d9metal that did not arrive is a broken order of configuration: it stops
		# the configuration, it does not build for the default version.
		if self.ctx.options.D3D9METAL and not self.ctx.env.D3D9METAL:
			self.ctx.fatal('--d3d9metal did not reach conf.env.D3D9METAL before xcompile was configured')
		if self.ctx.env.D3D9METAL:
			return '-mios-version-min=16.0'
		return '-mios-version-min=12.0'

	def cflags(self, cxx = False):
"""
        b"\t\n"
        b"""		cflags = [ '-isysroot' + self.sdkpath, self.target, self.version_min() ]
""",
        b"\t\tcflags = [ '-isysroot' + self.sdkpath, self.target, self.version_min() ]\n",
    ),
    (
        "scripts/waifulib/xcompile.py",
        b"\t\tlinkflags = [ '-isysroot' + self.sdkpath, self.target, '-mios-version-min=12.0', '-liconv', '-framework', 'CoreFoundation', '-L'+os.path.abspath('.')+'/lib/darwin/aarch64/' ]\n",
        b"\t\tlinkflags = [ '-isysroot' + self.sdkpath, self.target, self.version_min(), '-liconv', '-framework', 'CoreFoundation', '-L'+os.path.abspath('.')+'/lib/darwin/aarch64/' ]\n",
        b"\t\tlinkflags = [ '-isysroot' + self.sdkpath, self.target, self.version_min(), '-liconv',",
    ),
    # ---- scripts/ios/package-ipa.sh: RENDERER=d3d9metal builds and ships the profile ----
    (
        "scripts/ios/package-ipa.sh",
        b"# Builds the engine for iOS (device, arm64, togles+ANGLE) via waf, assembles it into\n# a .app bundle, ad-hoc codesigns it, and zips it into an unsigned .ipa.\n",
        b"""# Builds the engine for iOS (device, arm64) via waf, the ToGL renderer on ANGLE by default or
# the D3D9METAL profile with RENDERER=d3d9metal, assembles it into
# a .app bundle, ad-hoc codesigns it, and zips it into an unsigned .ipa.
""",
        b"# the D3D9METAL profile with RENDERER=d3d9metal, assembles it into\n",
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'BUILD_VARIANT="${BUILD_VARIANT:-release}"\n\nFRAMEWORKS_DIR="$ROOT_DIR/Frameworks"\n',
        b"""BUILD_VARIANT="${BUILD_VARIANT:-release}"

# The D3D9METAL profile (ci/phase3-ios/patch_d3d9metal_profile.py, ADR 0008): RENDERER=d3d9metal
# builds the engine's D3D9 path on libd3d9metal and ships no ANGLE. It needs build-deps.sh and
# ci/phase3-ios/build_d3d9metal.sh, not fetch-angle.sh, and iOS 16.0, which libd3d9metal.a is
# built for. The default is the ToGL build.
RENDERER="${RENDERER:-togles}"

FRAMEWORKS_DIR="$ROOT_DIR/Frameworks"
""",
        b'RENDERER="${RENDERER:-togles}"\n',
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'for f in "$FRAMEWORKS_DIR/SDL2.framework/SDL2" "$FRAMEWORKS_DIR/libEGL.framework/libEGL" "$FRAMEWORKS_DIR/libGLESv2.framework/libGLESv2" "$ROOT_DIR/lib/darwin/aarch64/libz.a"; do\n',
        b"""REQUIRED_FILES=( "$FRAMEWORKS_DIR/SDL2.framework/SDL2" "$ROOT_DIR/lib/darwin/aarch64/libz.a" )
if [ "$RENDERER" = d3d9metal ]; then
	# libd3d9metal.a is built by ci/phase3-ios/build_d3d9metal.sh
	REQUIRED_FILES+=( "$ROOT_DIR/lib/darwin/aarch64/libd3d9metal.a" )
else
	REQUIRED_FILES+=( "$FRAMEWORKS_DIR/libEGL.framework/libEGL" "$FRAMEWORKS_DIR/libGLESv2.framework/libGLESv2" )
fi
for f in "${REQUIRED_FILES[@]}"; do
""",
        b'REQUIRED_FILES+=( "$ROOT_DIR/lib/darwin/aarch64/libd3d9metal.a" )\n',
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'echo "error: missing $f -- run fetch-angle.sh and build-deps.sh first" >&2\n',
        b'echo "error: missing $f -- run fetch-angle.sh and build-deps.sh first (build_d3d9metal.sh for the D3D9METAL profile)" >&2\n',
        b"run fetch-angle.sh and build-deps.sh first (build_d3d9metal.sh for the D3D9METAL profile)",
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'echo "=== Installing ANGLE frameworks into SDK ($SDK_FRAMEWORKS_DIR) ==="\nsudo cp -R "$FRAMEWORKS_DIR/libEGL.framework" "$SDK_FRAMEWORKS_DIR/"\nsudo cp -R "$FRAMEWORKS_DIR/libGLESv2.framework" "$SDK_FRAMEWORKS_DIR/"\n',
        b"""if [ "$RENDERER" != d3d9metal ]; then
echo "=== Installing ANGLE frameworks into SDK ($SDK_FRAMEWORKS_DIR) ==="
sudo cp -R "$FRAMEWORKS_DIR/libEGL.framework" "$SDK_FRAMEWORKS_DIR/"
sudo cp -R "$FRAMEWORKS_DIR/libGLESv2.framework" "$SDK_FRAMEWORKS_DIR/"
fi
""",
        b'if [ "$RENDERER" != d3d9metal ]; then\necho "=== Installing ANGLE frameworks into SDK',
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'./waf configure -T "$BUILD_VARIANT" \\\n\t--ios --togles --angle \\\n',
        b"""if [ "$RENDERER" = d3d9metal ]; then
	RENDERER_FLAGS="--d3d9metal"
else
	RENDERER_FLAGS="--togles --angle"
fi
./waf configure -T "$BUILD_VARIANT" \\
	--ios $RENDERER_FLAGS \\
""",
        b"\t--ios $RENDERER_FLAGS \\\n",
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'sed -e "s/__BUNDLE_ID__/$BUNDLE_ID/g" -e "s/__BUNDLE_NAME__/$BUNDLE_NAME/g" \\\n\t"$ROOT_DIR/launcher_main/ios/Info.plist" > "$APP_DIR/Info.plist"\n',
        b"""PLIST_SED=( -e "s/__BUNDLE_ID__/$BUNDLE_ID/g" -e "s/__BUNDLE_NAME__/$BUNDLE_NAME/g" )
if [ "$RENDERER" = d3d9metal ]; then
	# libd3d9metal.a is built for iOS 16.0: the bundle requires that version.
	PLIST_SED+=( -e '/<key>MinimumOSVersion<\\/key>/{n;s/<string>.*<\\/string>/<string>16.0<\\/string>/;}' )
fi
sed "${PLIST_SED[@]}" "$ROOT_DIR/launcher_main/ios/Info.plist" > "$APP_DIR/Info.plist"
""",
        b"PLIST_SED+=( -e '/<key>MinimumOSVersion<\\/key>",
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'cp -R "$FRAMEWORKS_DIR/SDL2.framework" "$APP_DIR/Frameworks/"\ncp -R "$FRAMEWORKS_DIR/libEGL.framework" "$APP_DIR/Frameworks/"\ncp -R "$FRAMEWORKS_DIR/libGLESv2.framework" "$APP_DIR/Frameworks/"\n',
        b"""cp -R "$FRAMEWORKS_DIR/SDL2.framework" "$APP_DIR/Frameworks/"
if [ "$RENDERER" != d3d9metal ]; then
cp -R "$FRAMEWORKS_DIR/libEGL.framework" "$APP_DIR/Frameworks/"
cp -R "$FRAMEWORKS_DIR/libGLESv2.framework" "$APP_DIR/Frameworks/"
fi
""",
        b'if [ "$RENDERER" != d3d9metal ]; then\ncp -R "$FRAMEWORKS_DIR/libEGL.framework" "$APP_DIR/Frameworks/"\n',
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'\tbase="$(basename "$extra")"\n\tif [ ! -d "$APP_DIR/Frameworks/$base" ]; then\n',
        b"""\tbase="$(basename "$extra")"
	if [ "$RENDERER" = d3d9metal ]; then
		# The D3D9METAL profile ships SDL2 alone: ANGLE frameworks left by fetch-angle.sh stay out.
		continue
	fi
	if [ ! -d "$APP_DIR/Frameworks/$base" ]; then
""",
        b"\t\t# The D3D9METAL profile ships SDL2 alone: ANGLE frameworks left by fetch-angle.sh stay out.\n",
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'codesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/SDL2.framework/SDL2"\ncodesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/libEGL.framework/libEGL"\ncodesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/libGLESv2.framework/libGLESv2"\n',
        b"""codesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/SDL2.framework/SDL2"
if [ "$RENDERER" != d3d9metal ]; then
codesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/libEGL.framework/libEGL"
codesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/libGLESv2.framework/libGLESv2"
fi
""",
        b'if [ "$RENDERER" != d3d9metal ]; then\ncodesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/libEGL.framework/libEGL"\n',
    ),
)

# shaderapidx8.cpp: "#if POSIX" used to mean "ToGL's AddRef/Release take the tracking arguments".
# Seven of the eleven blocks carry the dxabstract comment on their next line, four do not; all
# eleven call AddRef or Release with the tracking arguments on the line after that.
DXABSTRACT_TRACKING_CALL = rb"(?=(?:[ \t]*//[^\n]*\r?\n)?[ \t]*[^\n]*->(?:AddRef|Release)\( 0, )"
DXABSTRACT_IF_POSIX = re.compile(rb"#if POSIX(\r?\n)" + DXABSTRACT_TRACKING_CALL)
DXABSTRACT_IF_TOGL_SITE = re.compile(rb"#if defined\( DX_TO_GL_ABSTRACTION \)(\r?\n)" + DXABSTRACT_TRACKING_CALL)
DXABSTRACT_IF_TOGL = rb"#if defined( DX_TO_GL_ABSTRACTION )\1"
DXABSTRACT_SITES = 11


def replace_once(source: Path, original: bytes, replacement: bytes, marker: bytes) -> bool:
    """Apply one exact replacement. True when the file was rewritten."""
    data = source.read_bytes()
    if marker in data:
        if data.count(replacement) != 1:
            raise RuntimeError(f"expected exactly one patched block for {marker[:48]!r} in {source}")
        return False
    if data.count(original) != 1:
        raise RuntimeError(f"expected exactly one occurrence of {original[:64]!r} in {source}")
    source.write_bytes(data.replace(original, replacement, 1))
    return True


def module_files() -> list[tuple[str, bytes]]:
    """Every file of ci/phase3-ios/d3d9metal with its LF content, sorted by path."""
    files = []
    for path in sorted(MODULE_SOURCE.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        files.append((path.relative_to(MODULE_SOURCE).as_posix(), path.read_bytes().replace(b"\r\n", b"\n")))
    if not files:
        raise RuntimeError(f"{MODULE_SOURCE} is empty")
    return files


def check_contract(files: list[tuple[str, bytes]]) -> None:
    """The host contract has to be the library's own file, unmodified.

    d3d9metal.h is native/include/d3d9metal.h of mtld3d at MTLD3D_COMMIT: a local edit to it would make
    the host disagree with the library it talks to, so its id is checked against the commit it was
    taken from (the blob id is the one git stores for that path there; the hash is of the content).
    """
    contract = dict(files).get("d3d9metal.h")
    if contract is None:
        raise RuntimeError("d3d9metal.h is missing from ci/phase3-ios/d3d9metal")
    if hashlib.sha256(contract).hexdigest() != D3D9METAL_H_SHA256 or git_blob_id(contract) != D3D9METAL_H_BLOB:
        raise RuntimeError(f"d3d9metal.h is not the unmodified native/include/d3d9metal.h of mtld3d at {MTLD3D_COMMIT[:9]}")


def install_module(root: Path, files: list[tuple[str, bytes]]) -> bool:
    """Write the module into the tree. True when any file differed."""
    changed = False
    for name, data in files:
        target = root / MODULE_TARGET / name
        if target.is_file() and target.read_bytes() == data:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        changed = True
    return changed


def count_dxabstract_sites(data: bytes) -> tuple[int, int]:
    """The dxabstract AddRef/Release blocks of shaderapidx8.cpp: (still on #if POSIX, retargeted)."""
    unpatched = len(DXABSTRACT_IF_POSIX.findall(data))
    patched = len(DXABSTRACT_IF_TOGL_SITE.findall(data))
    return unpatched, patched


def patch_shaderapidx8(source: Path) -> bool:
    """Retarget the eleven ToGL-only AddRef/Release blocks. True when the file was rewritten."""
    data = source.read_bytes()
    unpatched, patched = count_dxabstract_sites(data)
    if unpatched == DXABSTRACT_SITES and patched == 0:
        source.write_bytes(DXABSTRACT_IF_POSIX.sub(DXABSTRACT_IF_TOGL, data))
        return True
    if unpatched == 0 and patched == DXABSTRACT_SITES:
        return False
    raise RuntimeError(
        f"expected {DXABSTRACT_SITES} dxabstract AddRef/Release blocks in {source}, "
        f"found {unpatched + patched} ({patched} already retargeted)"
    )


def patch_tree(root: Path) -> bool:
    """Apply the whole transformation. True when anything in the tree was rewritten."""
    files = module_files()
    check_contract(files)
    rewritten = install_module(root, files)
    for path, original, replacement, marker in SIMPLE_EDITS:
        rewritten |= replace_once(root / path, original, replacement, marker)
    rewritten |= patch_shaderapidx8(root / "materialsystem/shaderapidx9/shaderapidx8.cpp")
    return rewritten


def main() -> int:
    arguments = sys.argv[1:]
    if len(arguments) != 1 or arguments[0].startswith("-"):
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2
    root = Path(arguments[0])
    # The module is installed before the first anchor is read, and installing it makes the
    # directories of its target: a path that is not a directory is refused before anything is
    # written, whatever its name (an option given for the tree, a tree not exported yet).
    if not root.is_dir():
        print(f"ERROR: {root} is not a directory: the profile is applied to an exported tree of the pinned commit", file=sys.stderr)
        return 1
    try:
        changed = patch_tree(root)
    except (RuntimeError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("D3D9METAL profile: " + ("installed; shaderapidx9 builds its D3D9 path on libd3d9metal." if changed else "already installed."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
