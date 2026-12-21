/*
 * d3dx.cpp -- the D3DX functions the engine's D3D9 path links and no library serves on iOS.
 *
 * The dx9sdk headers of the pinned tree (dx9sdk/include) declare D3DX as d3dx9.dll, which the
 * Windows build links through d3dx9.lib. The D3D9METAL profile has libd3d9metal, which serves
 * Direct3D 9 and nothing of D3DX. The D3DX math the engine uses most is inline in
 * dx9sdk/include/d3dx9math.inl; the functions that are not inline are implemented here, and the
 * ones that are here are the ones the objects of shaderapidx9 ask for
 * (ci/phase3-ios/check_d3d9metal_profile.py --symbols):
 *
 *   shaderapidx8.cpp     D3DXCreateMatrixStack, D3DXMatrixInverse, D3DXMatrixMultiply,
 *                        D3DXMatrixOrthoOffCenterRH, D3DXMatrixPerspectiveOffCenterRH,
 *                        D3DXMatrixPerspectiveRH, D3DXMatrixTranslation, D3DXMatrixTranspose,
 *                        D3DXPlaneNormalize, D3DXPlaneTransform, D3DXVec4Normalize,
 *                        D3DXVec4Transform
 *   meshdx8.cpp          D3DXMatrixMultiply, D3DXVec3TransformCoord
 *   vertexshaderdx8.cpp  D3DXCompileShader, D3DXGetShaderVersion
 *
 * and the three the matrix stack below needs: D3DXMatrixRotationAxis,
 * D3DXMatrixRotationYawPitchRoll and D3DXMatrixScaling.
 *
 * The conventions are those of dx9sdk/include/d3dx9math.h: a matrix is row-major, a vector is a
 * row multiplied from the left (v * M), and every function returns pOut. Where the input has no
 * answer the function returns NULL, which is what the header says of D3DXMatrixInverse; the
 * output is then the zero of its kind, never a value with a division by zero in it. A function
 * that could be called with pOut equal to one of its inputs writes through a copy.
 */
#include <math.h>
#include <new>
#include <stdlib.h>
#include <string.h>

#include "d3d9metal/d3d9metal_d3d9.h"

// The ids the interfaces of this file answer for, as constants: the dx9sdk headers declare the
// GUID objects (DEFINE_GUID) and nothing defines them on this platform, which has no uuid.lib.
// {C7885BA7-F990-4fe7-922D-8515E477DD85}: ID3DXMatrixStack.
static const GUID s_IID_ID3DXMatrixStack =
	{ 0xc7885ba7, 0xf990, 0x4fe7, { 0x92, 0x2d, 0x85, 0x15, 0xe4, 0x77, 0xdd, 0x85 } };
// {8BA5FB08-5195-40e2-AC58-0D989C3A0102}: ID3DXBuffer.
static const GUID s_IID_ID3DXBuffer =
	{ 0x8ba5fb08, 0x5195, 0x40e2, { 0xac, 0x58, 0x0d, 0x98, 0x9c, 0x3a, 0x01, 0x02 } };
// {00000000-0000-0000-C000-000000000046}: IUnknown.
static const GUID s_IID_IUnknown =
	{ 0x00000000, 0x0000, 0x0000, { 0xc0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46 } };

static bool D3D9Metal_IsEqualGUID( const GUID &a, const GUID &b )
{
	return memcmp( &a, &b, sizeof( GUID ) ) == 0;
}

/*
 * Matrices, planes and vectors.
 */

// Out = M1 * M2: a vector transformed by the result is transformed by M2 first and M1 after.
extern "C" D3DXMATRIX *WINAPI D3DXMatrixMultiply( D3DXMATRIX *pOut, CONST D3DXMATRIX *pM1, CONST D3DXMATRIX *pM2 )
{
	D3DXMATRIX result;

	for ( int row = 0; row < 4; ++row )
	{
		for ( int column = 0; column < 4; ++column )
		{
			result.m[row][column] = pM1->m[row][0] * pM2->m[0][column]
				+ pM1->m[row][1] * pM2->m[1][column]
				+ pM1->m[row][2] * pM2->m[2][column]
				+ pM1->m[row][3] * pM2->m[3][column];
		}
	}

	*pOut = result;
	return pOut;
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixTranspose( D3DXMATRIX *pOut, CONST D3DXMATRIX *pM )
{
	D3DXMATRIX result;

	for ( int row = 0; row < 4; ++row )
	{
		for ( int column = 0; column < 4; ++column )
		{
			result.m[row][column] = pM->m[column][row];
		}
	}

	*pOut = result;
	return pOut;
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixInverse( D3DXMATRIX *pOut, FLOAT *pDeterminant, CONST D3DXMATRIX *pM )
{
	// The inverse is the transposed matrix of cofactors over the determinant.
	float cofactor[4][4];
	for ( int row = 0; row < 4; ++row )
	{
		// The three rows, and below the three columns, the minor leaves in their order.
		const int r0 = ( row + 1 ) & 3;
		const int r1 = ( row + 2 ) & 3;
		const int r2 = ( row + 3 ) & 3;
		for ( int column = 0; column < 4; ++column )
		{
			const int c0 = ( column + 1 ) & 3;
			const int c1 = ( column + 2 ) & 3;
			const int c2 = ( column + 3 ) & 3;
			const float minor = pM->m[r0][c0] * ( pM->m[r1][c1] * pM->m[r2][c2] - pM->m[r1][c2] * pM->m[r2][c1] )
				- pM->m[r0][c1] * ( pM->m[r1][c0] * pM->m[r2][c2] - pM->m[r1][c2] * pM->m[r2][c0] )
				+ pM->m[r0][c2] * ( pM->m[r1][c0] * pM->m[r2][c1] - pM->m[r1][c1] * pM->m[r2][c0] );
			cofactor[row][column] = ( row + column ) & 1 ? -minor : minor;
		}
	}

	const float determinant = pM->m[0][0] * cofactor[0][0] + pM->m[0][1] * cofactor[0][1]
		+ pM->m[0][2] * cofactor[0][2] + pM->m[0][3] * cofactor[0][3];
	if ( pDeterminant )
	{
		*pDeterminant = determinant;
	}
	if ( determinant == 0.0f )
	{
		// Nothing is written to pOut: the header leaves it to the caller to test the result.
		return NULL;
	}

	const float inverse = 1.0f / determinant;
	for ( int row = 0; row < 4; ++row )
	{
		for ( int column = 0; column < 4; ++column )
		{
			pOut->m[row][column] = cofactor[column][row] * inverse;
		}
	}
	return pOut;
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixScaling( D3DXMATRIX *pOut, FLOAT sx, FLOAT sy, FLOAT sz )
{
	memset( pOut, 0, sizeof( *pOut ) );
	pOut->_11 = sx;
	pOut->_22 = sy;
	pOut->_33 = sz;
	pOut->_44 = 1.0f;
	return pOut;
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixTranslation( D3DXMATRIX *pOut, FLOAT x, FLOAT y, FLOAT z )
{
	D3DXMatrixIdentity( pOut );
	pOut->_41 = x;
	pOut->_42 = y;
	pOut->_43 = z;
	return pOut;
}

// The rotation by angle around a unit axis (x, y, z).
static D3DXMATRIX *D3D9Metal_Rotation( D3DXMATRIX *pOut, FLOAT x, FLOAT y, FLOAT z, FLOAT angle )
{
	const float cosine = cosf( angle );
	const float sine = sinf( angle );
	const float t = 1.0f - cosine;

	pOut->_11 = t * x * x + cosine;	pOut->_12 = t * x * y + sine * z;	pOut->_13 = t * x * z - sine * y;	pOut->_14 = 0.0f;
	pOut->_21 = t * x * y - sine * z;	pOut->_22 = t * y * y + cosine;	pOut->_23 = t * y * z + sine * x;	pOut->_24 = 0.0f;
	pOut->_31 = t * x * z + sine * y;	pOut->_32 = t * y * z - sine * x;	pOut->_33 = t * z * z + cosine;	pOut->_34 = 0.0f;
	pOut->_41 = 0.0f;					pOut->_42 = 0.0f;					pOut->_43 = 0.0f;					pOut->_44 = 1.0f;
	return pOut;
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixRotationAxis( D3DXMATRIX *pOut, CONST D3DXVECTOR3 *pV, FLOAT Angle )
{
	const float length = sqrtf( pV->x * pV->x + pV->y * pV->y + pV->z * pV->z );
	if ( !( length > 0.0f ) )
	{
		// An axis without a direction turns nothing: the identity, the limit of every rotation
		// whose axis shrinks to zero.
		return D3DXMatrixIdentity( pOut );
	}

	const float inverse = 1.0f / length;
	return D3D9Metal_Rotation( pOut, pV->x * inverse, pV->y * inverse, pV->z * inverse, Angle );
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixRotationYawPitchRoll( D3DXMATRIX *pOut, FLOAT Yaw, FLOAT Pitch, FLOAT Roll )
{
	// Yaw is around y, pitch around x, roll around z (the header); with row vectors the
	// composition is roll, then pitch, then yaw.
	D3DXMATRIX roll, pitch, yaw, rollPitch;

	D3D9Metal_Rotation( &roll, 0.0f, 0.0f, 1.0f, Roll );
	D3D9Metal_Rotation( &pitch, 1.0f, 0.0f, 0.0f, Pitch );
	D3D9Metal_Rotation( &yaw, 0.0f, 1.0f, 0.0f, Yaw );
	D3DXMatrixMultiply( &rollPitch, &roll, &pitch );
	return D3DXMatrixMultiply( pOut, &rollPitch, &yaw );
}

// The right-handed projections, for the clip volume of Direct3D (z from 0 at zn to 1 at zf).
extern "C" D3DXMATRIX *WINAPI D3DXMatrixPerspectiveRH( D3DXMATRIX *pOut, FLOAT w, FLOAT h, FLOAT zn, FLOAT zf )
{
	memset( pOut, 0, sizeof( *pOut ) );
	pOut->_11 = 2.0f * zn / w;
	pOut->_22 = 2.0f * zn / h;
	pOut->_33 = zf / ( zn - zf );
	pOut->_34 = -1.0f;
	pOut->_43 = zn * zf / ( zn - zf );
	return pOut;
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixPerspectiveOffCenterRH( D3DXMATRIX *pOut, FLOAT l, FLOAT r, FLOAT b, FLOAT t, FLOAT zn, FLOAT zf )
{
	memset( pOut, 0, sizeof( *pOut ) );
	pOut->_11 = 2.0f * zn / ( r - l );
	pOut->_22 = 2.0f * zn / ( t - b );
	pOut->_31 = ( l + r ) / ( l - r );
	pOut->_32 = ( t + b ) / ( b - t );
	pOut->_33 = zf / ( zn - zf );
	pOut->_34 = -1.0f;
	pOut->_43 = zn * zf / ( zn - zf );
	return pOut;
}

extern "C" D3DXMATRIX *WINAPI D3DXMatrixOrthoOffCenterRH( D3DXMATRIX *pOut, FLOAT l, FLOAT r, FLOAT b, FLOAT t, FLOAT zn, FLOAT zf )
{
	memset( pOut, 0, sizeof( *pOut ) );
	pOut->_11 = 2.0f / ( r - l );
	pOut->_22 = 2.0f / ( t - b );
	pOut->_33 = 1.0f / ( zn - zf );
	pOut->_41 = ( l + r ) / ( l - r );
	pOut->_42 = ( t + b ) / ( b - t );
	pOut->_43 = zn / ( zn - zf );
	pOut->_44 = 1.0f;
	return pOut;
}

extern "C" D3DXPLANE *WINAPI D3DXPlaneNormalize( D3DXPLANE *pOut, CONST D3DXPLANE *pP )
{
	const float length = sqrtf( pP->a * pP->a + pP->b * pP->b + pP->c * pP->c );
	if ( !( length > 0.0f ) )
	{
		// A plane without a normal cannot be scaled to one.
		memset( pOut, 0, sizeof( *pOut ) );
		return NULL;
	}

	const float inverse = 1.0f / length;
	pOut->a = pP->a * inverse;
	pOut->b = pP->b * inverse;
	pOut->c = pP->c * inverse;
	pOut->d = pP->d * inverse;
	return pOut;
}

extern "C" D3DXPLANE *WINAPI D3DXPlaneTransform( D3DXPLANE *pOut, CONST D3DXPLANE *pP, CONST D3DXMATRIX *pM )
{
	// The plane as the row (a, b, c, d) times the matrix.
	D3DXPLANE result;

	result.a = pM->_11 * pP->a + pM->_21 * pP->b + pM->_31 * pP->c + pM->_41 * pP->d;
	result.b = pM->_12 * pP->a + pM->_22 * pP->b + pM->_32 * pP->c + pM->_42 * pP->d;
	result.c = pM->_13 * pP->a + pM->_23 * pP->b + pM->_33 * pP->c + pM->_43 * pP->d;
	result.d = pM->_14 * pP->a + pM->_24 * pP->b + pM->_34 * pP->c + pM->_44 * pP->d;

	*pOut = result;
	return pOut;
}

extern "C" D3DXVECTOR3 *WINAPI D3DXVec3TransformCoord( D3DXVECTOR3 *pOut, CONST D3DXVECTOR3 *pV, CONST D3DXMATRIX *pM )
{
	// (x, y, z, 1) times the matrix, divided by the w that comes out.
	const float w = pV->x * pM->_14 + pV->y * pM->_24 + pV->z * pM->_34 + pM->_44;
	D3DXVECTOR3 result;

	if ( w != 0.0f )
	{
		const float inverse = 1.0f / w;
		result.x = ( pV->x * pM->_11 + pV->y * pM->_21 + pV->z * pM->_31 + pM->_41 ) * inverse;
		result.y = ( pV->x * pM->_12 + pV->y * pM->_22 + pV->z * pM->_32 + pM->_42 ) * inverse;
		result.z = ( pV->x * pM->_13 + pV->y * pM->_23 + pV->z * pM->_33 + pM->_43 ) * inverse;
	}
	else
	{
		// w is 0: the point has no position in space.
		result.x = result.y = result.z = 0.0f;
	}

	*pOut = result;
	return pOut;
}

extern "C" D3DXVECTOR4 *WINAPI D3DXVec4Transform( D3DXVECTOR4 *pOut, CONST D3DXVECTOR4 *pV, CONST D3DXMATRIX *pM )
{
	D3DXVECTOR4 result;

	result.x = pV->x * pM->_11 + pV->y * pM->_21 + pV->z * pM->_31 + pV->w * pM->_41;
	result.y = pV->x * pM->_12 + pV->y * pM->_22 + pV->z * pM->_32 + pV->w * pM->_42;
	result.z = pV->x * pM->_13 + pV->y * pM->_23 + pV->z * pM->_33 + pV->w * pM->_43;
	result.w = pV->x * pM->_14 + pV->y * pM->_24 + pV->z * pM->_34 + pV->w * pM->_44;

	*pOut = result;
	return pOut;
}

extern "C" D3DXVECTOR4 *WINAPI D3DXVec4Normalize( D3DXVECTOR4 *pOut, CONST D3DXVECTOR4 *pV )
{
	const float length = sqrtf( pV->x * pV->x + pV->y * pV->y + pV->z * pV->z + pV->w * pV->w );
	if ( !( length > 0.0f ) )
	{
		memset( pOut, 0, sizeof( *pOut ) );
		return NULL;
	}

	const float inverse = 1.0f / length;
	pOut->x = pV->x * inverse;
	pOut->y = pV->y * inverse;
	pOut->z = pV->z * inverse;
	pOut->w = pV->w * inverse;
	return pOut;
}

/*
 * Shaders.
 */

// The first token of a shader function is its version, with the major number in bits 8 to 15 and
// the minor in 0 to 7; D3DVS_VERSION, D3DPS_VERSION and D3DSHADER_VERSION_MAJOR of
// dx9sdk/include/d3d9types.h all read and write it there.
extern "C" DWORD WINAPI D3DXGetShaderVersion( CONST DWORD *pFunction )
{
	return pFunction ? *pFunction : 0;
}

/*
 * ID3DXBuffer: the block of bytes D3DX hands results back in. The engine reads shader bytecode
 * and compiler messages through it, and does three things with it: GetBufferPointer,
 * GetBufferSize and Release.
 */
class CD3D9MetalBuffer : public ID3DXBuffer
{
public:
	// A buffer holding a copy of size bytes, with one reference, or NULL without the memory for
	// it. size is never 0.
	static CD3D9MetalBuffer *Create( const void *data, DWORD size );

	STDMETHOD( QueryInterface )( REFIID riid, LPVOID *ppvObj );
	STDMETHOD_( ULONG, AddRef )();
	STDMETHOD_( ULONG, Release )();
	STDMETHOD_( LPVOID, GetBufferPointer )();
	STDMETHOD_( DWORD, GetBufferSize )();

private:
	CD3D9MetalBuffer();
	~CD3D9MetalBuffer();

	void *m_pData;
	DWORD m_nSize;
	ULONG m_cReference;
};

CD3D9MetalBuffer::CD3D9MetalBuffer()
	: m_pData( NULL ), m_nSize( 0 ), m_cReference( 1 )
{
}

CD3D9MetalBuffer::~CD3D9MetalBuffer()
{
	free( m_pData );
}

CD3D9MetalBuffer *CD3D9MetalBuffer::Create( const void *data, DWORD size )
{
	CD3D9MetalBuffer *pBuffer = new ( std::nothrow ) CD3D9MetalBuffer();
	if ( pBuffer == NULL )
	{
		return NULL;
	}

	pBuffer->m_pData = malloc( size );
	if ( pBuffer->m_pData == NULL )
	{
		pBuffer->Release();
		return NULL;
	}

	memcpy( pBuffer->m_pData, data, size );
	pBuffer->m_nSize = size;
	return pBuffer;
}

HRESULT CD3D9MetalBuffer::QueryInterface( REFIID riid, LPVOID *ppvObj )
{
	if ( ppvObj == NULL )
	{
		return E_POINTER;
	}

	if ( D3D9Metal_IsEqualGUID( riid, s_IID_IUnknown ) || D3D9Metal_IsEqualGUID( riid, s_IID_ID3DXBuffer ) )
	{
		*ppvObj = static_cast<ID3DXBuffer *>( this );
		AddRef();
		return S_OK;
	}

	*ppvObj = NULL;
	return E_NOINTERFACE;
}

ULONG CD3D9MetalBuffer::AddRef()
{
	return ++m_cReference;
}

ULONG CD3D9MetalBuffer::Release()
{
	const ULONG reference = --m_cReference;
	if ( reference == 0 )
	{
		delete this;
	}
	return reference;
}

LPVOID CD3D9MetalBuffer::GetBufferPointer()
{
	return m_pData;
}

DWORD CD3D9MetalBuffer::GetBufferSize()
{
	return m_nSize;
}

extern "C" HRESULT WINAPI D3DXCompileShader( LPCSTR pSrcData, UINT SrcDataLen, CONST D3DXMACRO *pDefines,
	LPD3DXINCLUDE pInclude, LPCSTR pFunctionName, LPCSTR pProfile, DWORD Flags, LPD3DXBUFFER *ppShader,
	LPD3DXBUFFER *ppErrorMsgs, LPD3DXCONSTANTTABLE *ppConstantTable )
{
	// Every result is cleared first: the one caller of the tree reads the message buffer after a
	// failure (CShaderManager::CompileShader, materialsystem/shaderapidx9/vertexshaderdx8.cpp).
	if ( ppShader )
	{
		*ppShader = NULL;
	}
	if ( ppErrorMsgs )
	{
		*ppErrorMsgs = NULL;
	}
	if ( ppConstantTable )
	{
		*ppConstantTable = NULL;
	}

	// This profile compiles no HLSL. The shaders of the game come as bytecode in the .vcs files,
	// which libd3d9metal translates to Metal. What reaches this function in the tree is the
	// shader-tools path (IShaderDevice::CompileShader, which nothing in the tree calls) and the
	// non-interactive display of the Xbox 360, which nothing else enables. The failure is the
	// answer of D3DX to a program it cannot compile, message buffer included.
	static const char s_Message[] =
		"D3D9METAL: this build has no HLSL compiler, so D3DXCompileShader compiles nothing.\n"
		"The shaders of the game come compiled in the .vcs files. This call belongs to the\n"
		"shader tools (IShaderDevice::CompileShader) and to the non-interactive display of the\n"
		"Xbox 360 build.\n";

	if ( ppErrorMsgs )
	{
		*ppErrorMsgs = CD3D9MetalBuffer::Create( s_Message, sizeof( s_Message ) );
	}
	return E_NOTIMPL;
}

/*
 * ID3DXMatrixStack: the stack of transformations the engine keeps one of per matrix mode
 * (CShaderAPIDx8::m_pMatrixStack, materialsystem/shaderapidx9/shaderapidx8.cpp). Push duplicates
 * the top matrix, Pop drops it, and the other calls combine a matrix with the top one: MultMatrix
 * and its kin from the world side (top = top * m), MultMatrixLocal and its kin from the local
 * side (top = m * top).
 */
class CD3D9MetalMatrixStack : public ID3DXMatrixStack
{
public:
	CD3D9MetalMatrixStack();
	~CD3D9MetalMatrixStack();

	// Makes the stack with its one matrix, the identity. False when there was no memory for it.
	bool Init();

	// IUnknown
	STDMETHOD( QueryInterface )( REFIID riid, LPVOID *ppvObj );
	STDMETHOD_( ULONG, AddRef )();
	STDMETHOD_( ULONG, Release )();

	// ID3DXMatrixStack
	STDMETHOD( Pop )();
	STDMETHOD( Push )();
	STDMETHOD( LoadIdentity )();
	STDMETHOD( LoadMatrix )( const D3DXMATRIX *pMatrix );
	STDMETHOD( MultMatrix )( const D3DXMATRIX *pMatrix );
	STDMETHOD( MultMatrixLocal )( const D3DXMATRIX *pMatrix );
	STDMETHOD( RotateAxis )( const D3DXVECTOR3 *pAxis, FLOAT angle );
	STDMETHOD( RotateAxisLocal )( const D3DXVECTOR3 *pAxis, FLOAT angle );
	STDMETHOD( RotateYawPitchRoll )( FLOAT yaw, FLOAT pitch, FLOAT roll );
	STDMETHOD( RotateYawPitchRollLocal )( FLOAT yaw, FLOAT pitch, FLOAT roll );
	STDMETHOD( Scale )( FLOAT x, FLOAT y, FLOAT z );
	STDMETHOD( ScaleLocal )( FLOAT x, FLOAT y, FLOAT z );
	STDMETHOD( Translate )( FLOAT x, FLOAT y, FLOAT z );
	STDMETHOD( TranslateLocal )( FLOAT x, FLOAT y, FLOAT z );
	STDMETHOD_( D3DXMATRIX *, GetTop )();

private:
	// Room for one matrix more than the stack holds. False when there was no memory for it.
	bool Grow();

	D3DXMATRIX *m_pStack;	// m_nCapacity matrices; m_nTop + 1 of them are in use
	int m_nTop;
	int m_nCapacity;
	ULONG m_cReference;
};

CD3D9MetalMatrixStack::CD3D9MetalMatrixStack()
	: m_pStack( NULL ), m_nTop( 0 ), m_nCapacity( 0 ), m_cReference( 1 )
{
}

CD3D9MetalMatrixStack::~CD3D9MetalMatrixStack()
{
	free( m_pStack );
}

bool CD3D9MetalMatrixStack::Init()
{
	if ( !Grow() )
	{
		return false;
	}

	D3DXMatrixIdentity( &m_pStack[0] );
	return true;
}

bool CD3D9MetalMatrixStack::Grow()
{
	if ( m_nTop + 1 < m_nCapacity )
	{
		return true;
	}

	const int capacity = m_nCapacity > 0 ? m_nCapacity * 2 : 16;
	D3DXMATRIX *pStack = (D3DXMATRIX *)realloc( m_pStack, capacity * sizeof( D3DXMATRIX ) );
	if ( pStack == NULL )
	{
		return false;
	}

	m_pStack = pStack;
	m_nCapacity = capacity;
	return true;
}

HRESULT CD3D9MetalMatrixStack::QueryInterface( REFIID riid, LPVOID *ppvObj )
{
	if ( ppvObj == NULL )
	{
		return E_POINTER;
	}

	if ( D3D9Metal_IsEqualGUID( riid, s_IID_IUnknown ) || D3D9Metal_IsEqualGUID( riid, s_IID_ID3DXMatrixStack ) )
	{
		*ppvObj = static_cast<ID3DXMatrixStack *>( this );
		AddRef();
		return S_OK;
	}

	*ppvObj = NULL;
	return E_NOINTERFACE;
}

ULONG CD3D9MetalMatrixStack::AddRef()
{
	return ++m_cReference;
}

ULONG CD3D9MetalMatrixStack::Release()
{
	const ULONG reference = --m_cReference;
	if ( reference == 0 )
	{
		delete this;
	}
	return reference;
}

HRESULT CD3D9MetalMatrixStack::Pop()
{
	// The one matrix a stack cannot lose is the first.
	if ( m_nTop > 0 )
	{
		--m_nTop;
	}
	return S_OK;
}

HRESULT CD3D9MetalMatrixStack::Push()
{
	if ( !Grow() )
	{
		return E_OUTOFMEMORY;
	}

	m_pStack[m_nTop + 1] = m_pStack[m_nTop];
	++m_nTop;
	return S_OK;
}

HRESULT CD3D9MetalMatrixStack::LoadIdentity()
{
	D3DXMatrixIdentity( &m_pStack[m_nTop] );
	return S_OK;
}

HRESULT CD3D9MetalMatrixStack::LoadMatrix( const D3DXMATRIX *pMatrix )
{
	if ( pMatrix == NULL )
	{
		return E_POINTER;
	}

	m_pStack[m_nTop] = *pMatrix;
	return S_OK;
}

HRESULT CD3D9MetalMatrixStack::MultMatrix( const D3DXMATRIX *pMatrix )
{
	if ( pMatrix == NULL )
	{
		return E_POINTER;
	}

	D3DXMatrixMultiply( &m_pStack[m_nTop], &m_pStack[m_nTop], pMatrix );
	return S_OK;
}

HRESULT CD3D9MetalMatrixStack::MultMatrixLocal( const D3DXMATRIX *pMatrix )
{
	if ( pMatrix == NULL )
	{
		return E_POINTER;
	}

	D3DXMatrixMultiply( &m_pStack[m_nTop], pMatrix, &m_pStack[m_nTop] );
	return S_OK;
}

HRESULT CD3D9MetalMatrixStack::RotateAxis( const D3DXVECTOR3 *pAxis, FLOAT angle )
{
	if ( pAxis == NULL )
	{
		return E_POINTER;
	}

	D3DXMATRIX rotation;
	D3DXMatrixRotationAxis( &rotation, pAxis, angle );
	return MultMatrix( &rotation );
}

HRESULT CD3D9MetalMatrixStack::RotateAxisLocal( const D3DXVECTOR3 *pAxis, FLOAT angle )
{
	if ( pAxis == NULL )
	{
		return E_POINTER;
	}

	D3DXMATRIX rotation;
	D3DXMatrixRotationAxis( &rotation, pAxis, angle );
	return MultMatrixLocal( &rotation );
}

HRESULT CD3D9MetalMatrixStack::RotateYawPitchRoll( FLOAT yaw, FLOAT pitch, FLOAT roll )
{
	D3DXMATRIX rotation;
	D3DXMatrixRotationYawPitchRoll( &rotation, yaw, pitch, roll );
	return MultMatrix( &rotation );
}

HRESULT CD3D9MetalMatrixStack::RotateYawPitchRollLocal( FLOAT yaw, FLOAT pitch, FLOAT roll )
{
	D3DXMATRIX rotation;
	D3DXMatrixRotationYawPitchRoll( &rotation, yaw, pitch, roll );
	return MultMatrixLocal( &rotation );
}

HRESULT CD3D9MetalMatrixStack::Scale( FLOAT x, FLOAT y, FLOAT z )
{
	D3DXMATRIX scaling;
	D3DXMatrixScaling( &scaling, x, y, z );
	return MultMatrix( &scaling );
}

HRESULT CD3D9MetalMatrixStack::ScaleLocal( FLOAT x, FLOAT y, FLOAT z )
{
	D3DXMATRIX scaling;
	D3DXMatrixScaling( &scaling, x, y, z );
	return MultMatrixLocal( &scaling );
}

HRESULT CD3D9MetalMatrixStack::Translate( FLOAT x, FLOAT y, FLOAT z )
{
	D3DXMATRIX translation;
	D3DXMatrixTranslation( &translation, x, y, z );
	return MultMatrix( &translation );
}

HRESULT CD3D9MetalMatrixStack::TranslateLocal( FLOAT x, FLOAT y, FLOAT z )
{
	D3DXMATRIX translation;
	D3DXMatrixTranslation( &translation, x, y, z );
	return MultMatrixLocal( &translation );
}

D3DXMATRIX *CD3D9MetalMatrixStack::GetTop()
{
	return &m_pStack[m_nTop];
}

// Declared by dx9sdk/include/d3dx9math.h, with C linkage. Flags is unused, as in D3DX.
extern "C" HRESULT D3DXCreateMatrixStack( DWORD Flags, LPD3DXMATRIXSTACK *ppStack )
{
	if ( ppStack == NULL )
	{
		return E_POINTER;
	}

	*ppStack = NULL;

	CD3D9MetalMatrixStack *pStack = new ( std::nothrow ) CD3D9MetalMatrixStack();
	if ( pStack == NULL )
	{
		return E_OUTOFMEMORY;
	}
	if ( !pStack->Init() )
	{
		pStack->Release();
		return E_OUTOFMEMORY;
	}

	*ppStack = pStack;
	return S_OK;
}
