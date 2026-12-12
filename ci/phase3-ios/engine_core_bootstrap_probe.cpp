// Реальный Phase 3 static AppSystem bootstrap probe.

#include "appframework/IAppSystemGroup.h"
#include "filesystem.h"
#include "filesystem_init.h"
#include "tier0/icommandline.h"
#include "tier0/platform.h"
#include "tier0/threadtools.h"
#include "vstdlib/cvar.h"

#include <cstdlib>

CreateInterfaceFn VStdLib_GetICVarFactory();

class CBootstrapGroup final : public CAppSystemGroup
{
public:
  CBootstrapGroup() : m_pFileSystem( nullptr ), m_started( false ) {}

  bool Create() override
  {
    AppModule_t cvarModule = LoadModule( VStdLib_GetICVarFactory() );
    if ( cvarModule == APP_MODULE_INVALID || !AddSystem( cvarModule, CVAR_INTERFACE_VERSION ) )
      return false;

    AppModule_t filesystemModule = LoadModule( Sys_GetFactoryThis() );
    m_pFileSystem = static_cast<IFileSystem *>( AddSystem( filesystemModule, FILESYSTEM_INTERFACE_VERSION ) );
    return m_pFileSystem != nullptr;
  }

  bool PreInit() override
  {
    const char *gameData = std::getenv( "VALVE_GAME_PATH" );
    if ( !gameData || !*gameData )
      return false;

    if ( FileSystem_SetBasePaths( m_pFileSystem ) != FS_OK )
      return false;

    m_pFileSystem->AddSearchPath( gameData, "GAME", PATH_ADD_TO_HEAD );
    return true;
  }

  int Main() override { return 0; }
  void PostShutdown() override {}
  void Destroy() override { m_pFileSystem = nullptr; }

  bool Start()
  {
    m_started = Startup() == INIT_OK && GetErrorStage() == NONE;
    return m_started;
  }

  void Stop()
  {
    if ( m_started || GetErrorStage() != NONE )
      Shutdown();
    m_started = false;
  }

private:
  IFileSystem *m_pFileSystem;
  bool m_started;
};

int main( int argc, char **argv )
{
  CommandLine()->CreateCmdLine( argc, argv );
  if ( argc < 2 || !argv[1] || !*argv[1] )
    return 2;

  setenv( "VALVE_GAME_PATH", argv[1], 1 );
  setenv( "APP_LIB_PATH", argv[1], 1 );

  CBootstrapGroup group;
  if ( !group.Start() )
  {
    group.Stop();
    return 1;
  }
  group.Stop();
  return 0;
}
