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
``docs/M2_1_HANDOFF.md`` holds its evidence and its state.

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
	conf.env.FRAMEWORK_D3D9METAL_PLATFORM = ['Metal']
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
