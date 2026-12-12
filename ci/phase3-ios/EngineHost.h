#ifndef CSSOURCE_IOS_ENGINE_HOST_H
#define CSSOURCE_IOS_ENGINE_HOST_H

#ifdef __cplusplus
extern "C" {
#endif

int CSSEngineHostStart( const char *gameDataPath );
void CSSEngineHostStop( void );
const char *CSSEngineHostLastError( void );

#ifdef __cplusplus
}
#endif

#endif
