/*
 * objbase.h -- the COM foundation the dx9sdk headers are written against, for the D3D9METAL
 * profile of CSSource-iOS.
 *
 * d3d9.h includes <objbase.h> and <windows.h> unconditionally (dx9sdk/include/d3d9.h:39-42) and
 * then declares IDirect3D9, IDirect3DDevice9 and their satellites with the Microsoft interface
 * macros. This file defines those macros the way the C++ branch of the Platform SDK does, and
 * IUnknown with its three methods; every D3D9 interface is a C++ struct whose first members are
 * the three IUnknown methods, so the object pointer is the vtable pointer of the C function
 * pointer table libd3d9metal builds (native/include/d3d9metal.h of mtld3d: "Every COM method is
 * a C function pointer in the object's vtable, taking the object first; on arm64 the D3D9 calling
 * convention is the C one").
 *
 * IID_* symbols are declared, never defined: the engine's live code passes no interface ID
 * (the only mention is a comment in materialsystem/shaderapidx9/dx9hook.h), so no definition
 * is ever referenced.
 */
#ifndef D3D9METAL_OBJBASE_H
#define D3D9METAL_OBJBASE_H

#include <windows.h>

#ifdef __cplusplus

#define interface struct
#define THIS_
#define THIS void
#define STDMETHOD(method) virtual HRESULT STDMETHODCALLTYPE method
#define STDMETHOD_(type, method) virtual type STDMETHODCALLTYPE method
#define PURE = 0
#define DECLARE_INTERFACE(iface) interface DECLSPEC_NOVTABLE iface
#define DECLARE_INTERFACE_(iface, baseiface) interface DECLSPEC_NOVTABLE iface : public baseiface
#define DECLARE_INTERFACE_IID(iface, iid) interface DECLSPEC_NOVTABLE iface
#define REFIID const IID &
#define REFGUID const GUID &
#define REFCLSID const CLSID &

DECLARE_INTERFACE(IUnknown)
{
	STDMETHOD(QueryInterface)(THIS_ REFIID riid, void **ppvObject) PURE;
	STDMETHOD_(ULONG, AddRef)(THIS) PURE;
	STDMETHOD_(ULONG, Release)(THIS) PURE;
};

#else

#define interface struct
/* C: d3d9.h sets INTERFACE to the name of each interface before DECLARE_INTERFACE_. */
#define THIS_ INTERFACE *This,
#define THIS INTERFACE *This
#define STDMETHOD(method) HRESULT(STDMETHODCALLTYPE *method)
#define STDMETHOD_(type, method) type(STDMETHODCALLTYPE *method)
#define PURE
#define DECLARE_INTERFACE(iface) typedef struct iface iface; typedef struct iface##Vtbl iface##Vtbl; struct iface { const iface##Vtbl *lpVtbl; }; struct iface##Vtbl
#define DECLARE_INTERFACE_(iface, baseiface) DECLARE_INTERFACE(iface)
#define DECLARE_INTERFACE_IID(iface, iid) DECLARE_INTERFACE(iface)
#define REFIID const IID *
#define REFGUID const GUID *
#define REFCLSID const CLSID *

#define INTERFACE IUnknown
DECLARE_INTERFACE(IUnknown)
{
	STDMETHOD(QueryInterface)(THIS_ REFIID riid, void **ppvObject) PURE;
	STDMETHOD_(ULONG, AddRef)(THIS) PURE;
	STDMETHOD_(ULONG, Release)(THIS) PURE;
};
#undef INTERFACE

#endif /* __cplusplus */

#ifndef DEFINE_GUID
#ifdef INITGUID
#define DEFINE_GUID(name, l, w1, w2, b1, b2, b3, b4, b5, b6, b7, b8) \
	EXTERN_C const GUID DECLSPEC_SELECTANY name = {l, w1, w2, {b1, b2, b3, b4, b5, b6, b7, b8}}
#else
#define DEFINE_GUID(name, l, w1, w2, b1, b2, b3, b4, b5, b6, b7, b8) \
	EXTERN_C const GUID name
#endif
#endif

#ifndef __IID_DEFINED__
#define __IID_DEFINED__
#endif

#endif /* D3D9METAL_OBJBASE_H */
