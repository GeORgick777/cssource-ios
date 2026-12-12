#include "EngineHost.h"

#include "appframework/IAppSystemGroup.h"
#include "filesystem.h"
#include "filesystem_init.h"
#include "tier0/icommandline.h"
#include "vstdlib/cvar.h"

#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <os/log.h>
#include <string>

CreateInterfaceFn VStdLib_GetICVarFactory();

namespace
{
class CEngineAppSystemGroup final : public CAppSystemGroup
{
public:
  explicit CEngineAppSystemGroup( const char *gameDataPath )
      : m_gameDataPath( gameDataPath ? gameDataPath : "" ),
        m_pFileSystem( nullptr ),
        m_started( false )
  {
  }

  bool Create() override
  {
    std::fprintf( stderr, "[cssource] AppSystem stage=CREATION\n" );
    AppModule_t cvarModule = LoadModule( VStdLib_GetICVarFactory() );
    if ( cvarModule == APP_MODULE_INVALID || !AddSystem( cvarModule, CVAR_INTERFACE_VERSION ) )
    {
      SetError( "CVar interface creation failed" );
      return false;
    }

    AppModule_t filesystemModule = LoadModule( Sys_GetFactoryThis() );
    m_pFileSystem = static_cast<IFileSystem *>( AddSystem( filesystemModule, FILESYSTEM_INTERFACE_VERSION ) );
    if ( !m_pFileSystem )
    {
      SetError( "IFileSystem interface creation failed" );
      return false;
    }
    os_log( OS_LOG_DEFAULT, "SOURCE_APPSYSTEM_CREATE_OK" );
    return true;
  }

  bool PreInit() override
  {
    std::fprintf( stderr, "[cssource] AppSystem stage=PREINITIALIZATION\n" );
    if ( m_gameDataPath.empty() )
    {
      SetError( "GameData path is empty" );
      return false;
    }

    setenv( "VALVE_GAME_PATH", m_gameDataPath.c_str(), 1 );
    setenv( "APP_LIB_PATH", m_gameDataPath.c_str(), 1 );
    if ( FileSystem_SetBasePaths( m_pFileSystem ) != FS_OK )
    {
      SetError( FileSystem_GetLastErrorString() );
      return false;
    }

    m_pFileSystem->AddSearchPath( m_gameDataPath.c_str(), "GAME", PATH_ADD_TO_HEAD );
    m_pFileSystem->PrintSearchPaths();
    return true;
  }

  int Main() override { return 0; }
  void PostShutdown() override {}
  void Destroy() override { m_pFileSystem = nullptr; }

  bool Start()
  {
    std::fprintf( stderr, "[cssource] AppSystem stage=STARTUP\n" );
    m_started = Startup() == INIT_OK && GetErrorStage() == NONE;
    std::fprintf( stderr, "[cssource] AppSystem stage=%s\n", m_started ? "RUNNING" : "FAILED" );
    if ( !m_started && m_lastError[0] == '\0' )
      SetError( "Source AppSystem startup failed" );
    return m_started;
  }

  void Stop()
  {
    std::fprintf( stderr, "[cssource] AppSystem stage=SHUTDOWN\n" );
    if ( m_started || GetErrorStage() != NONE )
      Shutdown();
    m_started = false;
  }

private:
  void SetError( const char *message )
  {
    std::strncpy( m_lastError, message ? message : "Unknown Source Engine error", sizeof( m_lastError ) - 1 );
    m_lastError[sizeof( m_lastError ) - 1] = '\0';
  }

public:
  const char *LastError() const { return m_lastError; }

private:
  std::string m_gameDataPath;
  IFileSystem *m_pFileSystem;
  bool m_started;
  char m_lastError[256] = {};
};

CEngineAppSystemGroup *g_group = nullptr;
char g_lastError[256] = {};
}

extern "C" int CSSEngineHostStart( const char *gameDataPath )
{
  if ( g_group )
    return 1;

  g_group = new CEngineAppSystemGroup( gameDataPath );
  os_log( OS_LOG_DEFAULT, "ENGINE_HOST_CREATED" );
  os_log( OS_LOG_DEFAULT, "SOURCE_BOOTSTRAP_BEGIN" );
  if ( !g_group->Start() )
  {
    std::strncpy( g_lastError, g_group->LastError(), sizeof( g_lastError ) - 1 );
    g_lastError[sizeof( g_lastError ) - 1] = '\0';
    g_group->Stop();
    delete g_group;
    g_group = nullptr;
    return 0;
  }
  g_lastError[0] = '\0';
  return 1;
}

extern "C" void CSSEngineHostStop( void )
{
  if ( !g_group )
    return;
  g_group->Stop();
  delete g_group;
  g_group = nullptr;
}

extern "C" const char *CSSEngineHostLastError( void )
{
  return g_lastError;
}
