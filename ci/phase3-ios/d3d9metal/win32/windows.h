/*
 * windows.h -- the Win32 base the dx9sdk headers need, for the D3D9METAL profile of CSSource-iOS.
 *
 * The pinned tree builds its real D3D9 path (shaderapidx9) only on Windows, where <windows.h>
 * comes from the Platform SDK. On iOS the engine's own headers already carry the POSIX variants of
 * a few Win32 scalar types (public/tier0/platform.h: DWORD, WORD, HWND, HINSTANCE, HANDLE), and the
 * dx9sdk headers need the rest. This file is that rest and nothing else: types, a handful of
 * macros and the COM foundations (see objbase.h). It declares no function: everything the D3D9
 * path calls outside the D3D API is implemented by the profile
 * (materialsystem/shaderapidx9/d3d9metal), and the one it calls on every platform of the profile,
 * GetClientRect, is declared there (d3d9metal_win32.h).
 *
 * Every type here is 32 bits wide where Win32 is 32 bits wide, independently of the LP64 data
 * model: DWORD, LONG, ULONG, BOOL and HRESULT are int-sized, LARGE_INTEGER is an 8-byte union.
 * libd3d9metal (mtld3d) is an arm64 library built from the Win32 structure definitions under
 * natural alignment, so the engine and the library only agree on a structure when the engine's
 * copy uses exactly these scalar widths. Where the engine's headers define the same type, this
 * file repeats the identical definition (a C++ typedef may be restated, not changed).
 *
 * Types the engine's headers own are not restated here with another width: ULONG is the one case
 * where they disagree (public/tier0/basetypes.h has `unsigned long`, 64 bits on LP64); the profile
 * builds basetypes.h with its ULONG as `unsigned int` (D3D9METAL is defined for the whole build).
 */
#ifndef D3D9METAL_WINDOWS_H
#define D3D9METAL_WINDOWS_H

#include <stddef.h>
#include <stdint.h>
#include <string.h>

/* d3d9.h declares HMONITOR itself only for WINVER < 0x0500; from 0x0500 on it expects the header. */
#ifndef WINVER
#define WINVER 0x0501
#endif

#ifndef WINAPI
#define WINAPI
#endif
#ifndef CALLBACK
#define CALLBACK
#endif
#ifndef STDMETHODCALLTYPE
#define STDMETHODCALLTYPE
#endif
#ifndef DECLSPEC_NOVTABLE
#define DECLSPEC_NOVTABLE
#endif
#ifndef DECLSPEC_UUID
#define DECLSPEC_UUID(x)
#endif
#ifndef DECLSPEC_SELECTANY
#define DECLSPEC_SELECTANY
#endif
#ifndef EXTERN_C
#ifdef __cplusplus
#define EXTERN_C extern "C"
#else
#define EXTERN_C extern
#endif
#endif
#ifndef DECLARE_HANDLE
#define DECLARE_HANDLE(name) typedef void *name
#endif

/* Scalars. Same definitions as public/tier0/platform.h and public/tier0/basetypes.h where they have one. */
typedef int BOOL;
typedef unsigned char BYTE;
typedef unsigned short WORD;
typedef unsigned int DWORD;
typedef unsigned int UINT;
typedef int INT;
typedef int LONG;
typedef unsigned int ULONG;
typedef long long LONGLONG;
typedef unsigned long long ULONGLONG;
typedef float FLOAT;
typedef char CHAR;
typedef int32_t HRESULT;
typedef short SHORT;
typedef unsigned short USHORT;
/*
 * No INT32 here. dx9sdk names none (it names UINT32 once, in IDirect3DDevice9::CheckResourceResidency),
 * and public/jpeglib/jmorecfg.h declares INT32 itself, as long: engine/sys_getmodes.cpp is the one
 * unit where that header and this one meet, and two widths of one typedef do not compile.
 */
typedef uint32_t UINT32;
typedef int64_t INT64;
typedef uint64_t UINT64;

/* Handles are opaque pointers; HWND is the SDL_Window* of the window that presents. */
typedef void *HANDLE;
typedef void *HWND;
typedef void *HINSTANCE;
typedef void *HDC;
typedef void *HMONITOR;
typedef void *HFONT;
typedef void *HBITMAP;
typedef void *HBRUSH;
typedef void *HPEN;
typedef void *HGDIOBJ;
typedef void *HMENU;
/*
 * HMODULE is the one handle the engine's own headers typedef differently (public/tier0/platform.h
 * makes it a uintp). The dx9sdk headers only pass it through to functions this profile never calls
 * (D3DXCreateEffectFromResource, the .x file parser), so the shim restates the engine's width
 * when platform.h is already in, and otherwise declares the same 64-bit integer the engine will:
 * a C++ typedef may be repeated only with the same type.
 */
#ifndef PLATFORM_H
typedef unsigned long long uintp;
#endif
typedef uintp HMODULE;

typedef size_t SIZE_T;
/* Strings: narrow for the ANSI side of the headers, UTF-16 code units for the wide one. */
typedef uint16_t WCHAR;
typedef WCHAR *LPWSTR;
typedef const WCHAR *LPCWSTR;
typedef char *LPSTR;
typedef const char *LPCSTR;
typedef void *LPVOID;
typedef const void *LPCVOID;
typedef void VOID;
#define CONST const
typedef BOOL *LPBOOL;
typedef DWORD *LPDWORD;
typedef UINT *LPUINT;
typedef LONG *LPLONG;
typedef int *LPINT;

/* Structures the D3D9 and D3DX headers name. */
typedef struct tagPOINT
{
	LONG x;
	LONG y;
} POINT, *LPPOINT;

typedef struct tagRECT
{
	LONG left;
	LONG top;
	LONG right;
	LONG bottom;
} RECT, *LPRECT;

typedef struct tagSIZE
{
	LONG cx;
	LONG cy;
} SIZE, *LPSIZE;

/* 8 bytes, aligned to 8, with the Win32 member names the engine reads (DriverVersion.QuadPart). */
typedef union _LARGE_INTEGER
{
	struct
	{
		DWORD LowPart;
		LONG HighPart;
	};
	LONGLONG QuadPart;
} LARGE_INTEGER, *PLARGE_INTEGER;

typedef union _ULARGE_INTEGER
{
	struct
	{
		DWORD LowPart;
		DWORD HighPart;
	};
	ULONGLONG QuadPart;
} ULARGE_INTEGER, *PULARGE_INTEGER;

typedef struct _MEMORYSTATUS
{
	DWORD dwLength;
	DWORD dwMemoryLoad;
	SIZE_T dwTotalPhys;
	SIZE_T dwAvailPhys;
	SIZE_T dwTotalPageFile;
	SIZE_T dwAvailPageFile;
	SIZE_T dwTotalVirtual;
	SIZE_T dwAvailVirtual;
	SIZE_T dwAvailExtendedVirtual;
} MEMORYSTATUS, *LPMEMORYSTATUS;

typedef struct _SECURITY_ATTRIBUTES
{
	DWORD nLength;
	LPVOID lpSecurityDescriptor;
	BOOL bInheritHandle;
} SECURITY_ATTRIBUTES, *LPSECURITY_ATTRIBUTES;

typedef size_t ULONG_PTR;
typedef ULONG_PTR DWORD_PTR;
typedef ULONG_PTR UINT_PTR;
typedef intptr_t INT_PTR;
typedef intptr_t LONG_PTR;
typedef BYTE *LPBYTE;

typedef struct _OVERLAPPED
{
	ULONG_PTR Internal;
	ULONG_PTR InternalHigh;
	DWORD Offset;
	DWORD OffsetHigh;
	HANDLE hEvent;
} OVERLAPPED, *LPOVERLAPPED;

/* GUID is 16 bytes aligned to 4, as on every Windows ABI: libd3d9metal reads DeviceIdentifier there. */
typedef struct _GUID
{
	uint32_t Data1;
	uint16_t Data2;
	uint16_t Data3;
	uint8_t Data4[8];
} GUID;

typedef GUID IID;
typedef GUID CLSID;

/* The LUID of D3D9Ex and the two GDI shapes the device interface names. */
typedef struct _LUID
{
	DWORD LowPart;
	LONG HighPart;
} LUID;

typedef struct tagPALETTEENTRY
{
	BYTE peRed;
	BYTE peGreen;
	BYTE peBlue;
	BYTE peFlags;
} PALETTEENTRY;

typedef struct _RGNDATAHEADER
{
	DWORD dwSize;
	DWORD iType;
	DWORD nCount;
	DWORD nRgnSize;
	RECT rcBound;
} RGNDATAHEADER;

typedef struct _RGNDATA
{
	RGNDATAHEADER rdh;
	char Buffer[1];
} RGNDATA;

/* GDI text shapes the D3DX font and text helpers name; the profile calls none of them. */
#define LF_FACESIZE 32

typedef struct tagLOGFONTA
{
	LONG lfHeight;
	LONG lfWidth;
	LONG lfEscapement;
	LONG lfOrientation;
	LONG lfWeight;
	BYTE lfItalic;
	BYTE lfUnderline;
	BYTE lfStrikeOut;
	BYTE lfCharSet;
	BYTE lfOutPrecision;
	BYTE lfClipPrecision;
	BYTE lfQuality;
	BYTE lfPitchAndFamily;
	CHAR lfFaceName[LF_FACESIZE];
} LOGFONTA, *LPLOGFONTA;

typedef struct tagTEXTMETRICA
{
	LONG tmHeight;
	LONG tmAscent;
	LONG tmDescent;
	LONG tmInternalLeading;
	LONG tmExternalLeading;
	LONG tmAveCharWidth;
	LONG tmMaxCharWidth;
	LONG tmWeight;
	LONG tmOverhang;
	LONG tmDigitizedAspectX;
	LONG tmDigitizedAspectY;
	BYTE tmFirstChar;
	BYTE tmLastChar;
	BYTE tmDefaultChar;
	BYTE tmBreakChar;
	BYTE tmItalic;
	BYTE tmUnderlined;
	BYTE tmStruckOut;
	BYTE tmPitchAndFamily;
	BYTE tmCharSet;
} TEXTMETRICA, *LPTEXTMETRICA;

typedef struct _POINTFLOAT
{
	FLOAT x;
	FLOAT y;
} POINTFLOAT;

typedef struct _GLYPHMETRICSFLOAT
{
	UINT gmBlackBoxX;
	UINT gmBlackBoxY;
	POINTFLOAT gmptGlyphOrigin;
	FLOAT gmCellIncX;
	FLOAT gmCellIncY;
} GLYPHMETRICSFLOAT, *LPGLYPHMETRICSFLOAT;

typedef unsigned char UCHAR;
typedef double DOUBLE;
typedef DWORD *PDWORD;
typedef void *PVOID;
typedef GUID *LPGUID;
typedef struct IStream IStream;

/* The wide twins differ from the narrow ones in FaceName only. */
typedef struct tagLOGFONTW
{
	LONG lfHeight;
	LONG lfWidth;
	LONG lfEscapement;
	LONG lfOrientation;
	LONG lfWeight;
	BYTE lfItalic;
	BYTE lfUnderline;
	BYTE lfStrikeOut;
	BYTE lfCharSet;
	BYTE lfOutPrecision;
	BYTE lfClipPrecision;
	BYTE lfQuality;
	BYTE lfPitchAndFamily;
	WCHAR lfFaceName[LF_FACESIZE];
} LOGFONTW, *LPLOGFONTW;

typedef TEXTMETRICA TEXTMETRICW;
typedef TEXTMETRICA *LPTEXTMETRICW;
typedef LOGFONTA LOGFONT;
typedef LPLOGFONTA LPLOGFONT;
typedef TEXTMETRICA TEXTMETRIC;
typedef LPTEXTMETRICA LPTEXTMETRIC;

#define STDAPI EXTERN_C HRESULT STDMETHODCALLTYPE

/* Status codes the D3D9 and D3DX headers are written against. */
#ifndef S_OK
#define S_OK ((HRESULT)0L)
#endif
#ifndef S_FALSE
#define S_FALSE ((HRESULT)1L)
#endif
#ifndef E_NOINTERFACE
#define E_NOINTERFACE ((HRESULT)0x80004002L)
#endif
#ifndef E_POINTER
#define E_POINTER ((HRESULT)0x80004003L)
#endif
#ifndef E_ABORT
#define E_ABORT ((HRESULT)0x80004004L)
#endif
#ifndef E_FAIL
#define E_FAIL ((HRESULT)0x80004005L)
#endif
#ifndef E_NOTIMPL
#define E_NOTIMPL ((HRESULT)0x80004001L)
#endif
#ifndef E_OUTOFMEMORY
#define E_OUTOFMEMORY ((HRESULT)0x8007000EL)
#endif
#ifndef E_INVALIDARG
#define E_INVALIDARG ((HRESULT)0x80070057L)
#endif
#ifndef E_PENDING
#define E_PENDING ((HRESULT)0x8000000AL)
#endif
#ifndef MAKE_HRESULT
#define MAKE_HRESULT(sev, fac, code) ((HRESULT)(((uint32_t)(sev) << 31) | ((uint32_t)(fac) << 16) | ((uint32_t)(code))))
#endif

/* The two tests every caller of the D3D9 and D3DX interfaces makes. */
#ifndef SUCCEEDED
#define SUCCEEDED(hr) ((HRESULT)(hr) >= 0)
#endif
#ifndef FAILED
#define FAILED(hr) ((HRESULT)(hr) < 0)
#endif

/* TRUE and FALSE as windef.h has them. public/tier0/basetypes.h defines the pair under one
 * #ifndef FALSE, so the pair is defined here together or not at all. */
#ifndef FALSE
#define FALSE 0
#define TRUE 1
#endif

/* The GDI colour type and macro, in the bit order of Win32 (red lowest). The D3D9 path has one
 * use, D3DSAMP_BORDERCOLOR in materialsystem/shaderapidx9/shaderapidx8.cpp, with black; the
 * Windows build passes it the same macro. */
typedef DWORD COLORREF;
#define RGB(r, g, b) ((COLORREF)(((BYTE)(r) | ((WORD)((BYTE)(g)) << 8)) | (((DWORD)(BYTE)(b)) << 16)))

/* The one Win32 memory macro the D3D9 path uses outside its Windows-only code
 * (CShaderDeviceDx8::SetPresentParameters). Linux has a tier0 function of the name instead,
 * declared in public/tier0/mem.h under _LINUX; the profile has no Linux build, and there the
 * macro is left out, so that the declaration stays a declaration. */
#define RtlZeroMemory(destination, length) memset((destination), 0, (length))
#ifndef _LINUX
#define ZeroMemory(destination, length) memset((destination), 0, (length))
#endif

#endif /* D3D9METAL_WINDOWS_H */
