// Реальный compile/link probe для Tier1 + Tier0/platform + vstdlib.

#include "tier0/icommandline.h"
#include "tier0/platform.h"
#include "tier0/threadtools.h"
#include "tier1/utlbuffer.h"
#include "tier1/utlstring.h"
#include "vstdlib/random.h"

int main( int argc, char **argv )
{
	CommandLine()->CreateCmdLine( argc, argv );

	CUtlBuffer buffer( 0, 128, CUtlBuffer::TEXT_BUFFER );
	buffer.PutString( "phase2-tier1-tier0-link" );
	CUtlString label( "ios-arm64" );
	RandomSeed( 0x1234 );

	const bool commandLineReady = CommandLine()->GetCmdLine() != 0;
	const bool bufferReady = buffer.IsValid() && buffer.TellPut() > 0;
	const bool labelReady = label.Get() != 0;
	const bool threadReady = ThreadGetCurrentId() != 0;
	const bool clockReady = Plat_FloatTime() >= 0.0;

	return ( commandLineReady && bufferReady && labelReady && threadReady && clockReady ) ? 0 : 1;
}
