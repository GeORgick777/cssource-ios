/*
 * d3d9metal_view.h -- the Metal view of the game window, for the D3D9METAL profile.
 *
 * libd3d9metal presents into a CAMetalLayer that the host provides: for the window handle the
 * engine passes around (the SDL_Window* of the game window), the host table's metal_layer callback
 * answers the layer and its size in pixels (native/include/d3d9metal.h of mtld3d). The library
 * takes its own reference to the layer when a device attaches it and holds it to the device's
 * last Release; it sets the layer's drawableSize itself, to the layer's bounds times its
 * contentsScale, and a back buffer of another size is resampled into it.
 *
 * SDL makes such a layer. A window created with SDL_WINDOW_METAL carries a Metal view
 * (thirdparty/SDL/SDL_metal.h): a view whose backing layer is a CAMetalLayer, sized with the
 * view. SDL_Metal_GetLayer returns that layer.
 *
 * The view is made on the main thread right after the window (CSDLMgr::CreateGameWindow in
 * appframework/sdlmgr.cpp) and destroyed right before the window (CSDLMgr::DestroyGameWindow).
 * It is kept in the window's own data (SDL_GetWindowData), so the two images that need it work on
 * the same view without a symbol shared between them: appframework makes it, and the host of
 * shaderapidx9 (d3d9metal/host.cpp) hands its layer to the library. Each includes this header and
 * gets its own copy of the functions.
 *
 * Only the SDL API is used here, so the header compiles wherever SDL's headers do.
 */
#ifndef D3D9METAL_VIEW_H
#define D3D9METAL_VIEW_H

#include "SDL_metal.h"

#define D3D9METAL_VIEW_DATA "D3D9METAL.view"

/* Gives the window a Metal view. False when the window has one already or SDL made none, in
 * which case SDL_GetError() says why. */
inline bool D3D9Metal_CreateWindowView( SDL_Window *window )
{
	if ( window == NULL || SDL_GetWindowData( window, D3D9METAL_VIEW_DATA ) != NULL )
	{
		return false;
	}

	SDL_MetalView view = SDL_Metal_CreateView( window );
	if ( view == NULL )
	{
		return false;
	}

	SDL_SetWindowData( window, D3D9METAL_VIEW_DATA, view );
	return true;
}

/* Takes the window's Metal view away. Nothing to do for a window without one. */
inline void D3D9Metal_DestroyWindowView( SDL_Window *window )
{
	if ( window == NULL )
	{
		return;
	}

	SDL_MetalView view = (SDL_MetalView)SDL_GetWindowData( window, D3D9METAL_VIEW_DATA );
	if ( view != NULL )
	{
		SDL_Metal_DestroyView( view );
	}

	SDL_SetWindowData( window, D3D9METAL_VIEW_DATA, NULL );
}

/* The CAMetalLayer of the window's view. The library retains it; the caller keeps no reference.
 * NULL for a window without a view. */
inline void *D3D9Metal_GetWindowLayer( SDL_Window *window )
{
	SDL_MetalView view = window != NULL ? (SDL_MetalView)SDL_GetWindowData( window, D3D9METAL_VIEW_DATA ) : NULL;
	return view != NULL ? SDL_Metal_GetLayer( view ) : NULL;
}

/* The size in pixels of what the view draws (SDL_Metal_GetDrawableSize): the size of a back
 * buffer the library presents 1:1. False for a window without a view. */
inline bool D3D9Metal_GetWindowDrawableSize( SDL_Window *window, int *width, int *height )
{
	SDL_MetalView view = window != NULL ? (SDL_MetalView)SDL_GetWindowData( window, D3D9METAL_VIEW_DATA ) : NULL;
	if ( view == NULL )
	{
		return false;
	}

	SDL_Metal_GetDrawableSize( window, width, height );
	return true;
}

#endif /* D3D9METAL_VIEW_H */
