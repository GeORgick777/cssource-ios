# Отчёт B — nillerusr/source-engine: графическая цепочка, ToGL/ToGLES, шейдеры, D3D9, ARM64/Apple

Дата: 2026-12-19. Роль: Research Agent B (read-only исследование одного источника). Статусы: **VERIFIED** — видно непосредственно в исходнике, в `git log` или в ответе GitHub API (в скобках путь и строки; пути относительно корня клона, если не сказано иного); **LIKELY** — вывод из подтверждённых фактов; **UNKNOWN** — установить не удалось.

Прочитанные клоны и точки отсчёта:
- `research/upstream/nillerusr-source-engine` — ветка `master`, HEAD `9f9a2053b7a449ec8389c3eeaad693aa113396ec` (`git log`, `git rev-parse`, VERIFIED); совпадает с головой `nillerusr/source-engine#master` в GitHub API (VERIFIED, ответ API 2026-12-19). Субмодули `thirdparty/`, `lib/`, `ivp/` не инициализированы (0 записей в каждом, VERIFIED).
- `research/upstream/source-engine-ios-render-build` (репозиторий `IHateNumber3/source-engine-ios-render-build`) — detached HEAD `efda7d36c57215bcb0f1e676341e77c448b91a90`, 1097 коммитов достижимо (`git rev-parse`, `git rev-list --count`, VERIFIED); это голова ветки `portal2` — ветки по умолчанию (gh api). Ссылки вида «форк:путь:строки» даны по этому клону.
- По сети (только GET через `gh api`): issues и PR `nillerusr/source-engine`, содержимое `nillerusr/source-thirdparty` и `nillerusr/source-engine-libs`, коммиты и файлы `IHateNumber3/source-engine-ios-render-build`.

Изменений в `<project-root>`, в клонах и во внешних репозиториях не вносилось; сборки, тесты, установка пакетов и клонирование не выполнялись. Факты о других движках и библиотеках (mtld3d, DXVK, MoltenVK) здесь не устанавливались — см. отчёты A, C1, C2.

## 1. Резюме

1. **iOS в upstream нет.** VERIFIED: в корневом `wscript` нет `DEST_OS == 'ios'` (есть linux 219, android 230, win32 240, darwin 252-259, BSD 261-267); в дереве 0 упоминаний `EAGL*`/`CAEAGLLayer` и 0 упоминаний `SDL_Metal_*`/`CAMetalLayer`/`MTLCreateSystemDefaultDevice`/`<Metal/` (grep по `*.cpp`, `*.h`, `*.mm`, `*.m`, `*.inl`, `*.c`).
2. **Вся графика вне Windows идёт через `DX_TO_GL_ABSTRACTION`.** VERIFIED: `--use-togl` по умолчанию включён не на win32 (wscript:303); `USE_ACTUAL_DX` определяется только при `DEST_OS == 'win32' and not GL` (materialsystem/shaderapidx9/wscript:23-26).
3. **Шейдеры — готовый байткод D3D9 из `.vcs`, который транслируется в GLSL в рантайме внутри togl.** VERIFIED: чтение `shaders\fxc\%s.vcs` (materialsystem/shaderapidx9/vertexshaderdx8.cpp:2554-2577), передача байткода в `CreateVertexShader`/`CreatePixelShader` (294-343, 407-452), `g_D3DToOpenGLTranslatorGLSL.TranslateShader` и `NewProgram` (togl/linuxwin/dxabstract.cpp:3906, 3927, 4190, 4209). Компиляции HLSL в рантайме вне X360 нет: единственный вызов `D3DXCompileShader` в shaderapidx9 лежит внутри `#if defined( _X360 )` (shaderapidx8.cpp:2148-2223).
4. **Нативный путь D3D9 собирается на POSIX небольшим патчем.** VERIFIED (PR #492, открыт с 2026-11-07, не смержен): `--use-dxvk`, 20 файлов, +627/−16, из них `shaderapidx9/dxvk_d3dx9.cpp` (372 строки) и `public/togl/dxvk_d3d9.h`. Это прямое доказательство осуществимости вариантов B и C без переписывания shaderapidx9.
5. **ARM64 поддержан на уровне платформенного слоя, но не для iOS.** VERIFIED: `sse2neon.h` (mathlib/sse.cpp:14-16), `PLATFORM_64BITS` с `__aarch64__` (public/tier0/platform.h:12), `-fsigned-char` для arm/aarch64 (wscript:526-527), ветка Android aarch64 в check_deps (407-418). Скрипта сборки для macOS arm64 в репозитории нет — есть только `scripts/build-macos-amd64.sh`.
6. **Известные проблемы Apple Silicon в master не исправлены.** VERIFIED: #475 (SIGTRAP из-за `DXABSTRACT_BREAK_ON_ERROR()` и ложного `IsOSX()` в модулях game-кода), #480 (артефакты на macOS 26, «Centroid masks differ at link time»), #481 (`alloca` в IVP на ARM) — все open на 2026-12-19.
7. **iOS-порт существует только в стороннем репозитории IHateNumber3** (не GitHub-fork, default branch `portal2`, 546 коммитов поверх nillerusr@`29985681`; VERIFIED, gh api compare). Формула порта: `DEST_OS=darwin` + `--ios` + `--togles` + `--angle`, то есть D3D9 → GLSL ES 300 (ToGLES) → ANGLE с бэкендом Metal через EGL поверх `CAMetalLayer`.
8. **Форк — единственный в этом семействе путь, рассчитанный на запуск на iPhone, но отработанный только для Portal/Portal 2.** Свидетельства запуска на устройстве — заявления авторов (LIKELY): комментарий «confirmed on-device: engine boots fully, render loop presents at 60fps via eglSwapBuffers into this window's CAMetalLayer, screen stays permanently black» описывает наблюдавшийся на устройстве дефект скрытого окна, который этим же изменением исправлен (форк:appframework/sdlmgr.cpp:898-908); сообщения коммитов V0ID — исправления гаммы, чёрного кадра и растянутой картинки (вопрос 7, п. 9). В README форка про iOS нет ни слова (grep); независимых подтверждений нет (UNKNOWN). CI собирает `portal` и `portal2` (форк:.github/workflows/ios-build.yml:10-17). Сборка и запуск `cstrike` на iOS там не проверялись (UNKNOWN). В нашем проекте сборка `cstrike` по этому пути зафиксирована в ADR 0006 (docs/ADR/0006-ios-renderer-backend.md:7-9; здесь не перепроверялась), а кадр Source на устройстве — ещё нет (там же, строки 5-6).
9. **Графическая часть форка отличается от upstream незначительно** (VERIFIED, `git diff --no-index --stat`): `togles/linuxwin` — 7 файлов +111/−19, `public/togles` — +21/−11, `appframework/sdlmgr.cpp` — +313/−17, `materialsystem/shaderapidx9` — +28/−7, корневой `wscript` — +78/−17, `public/tier0/platform.h` — +14/−5.
10. **Ключевые исправления форка**, каждое привязано в коде к наблюдавшемуся дефекту (VERIFIED): fake-sRGB через uniform `flSRGBWrite` (форк:appframework/glmrendererinfo_ios.mm:99-116; togles/linuxwin/glmgr_flush.inl:257-288), NaN-safe суффикс sRGB (dx9asmtogl2.cpp:3929-3937), эмуляция base-vertex для ANGLE (glmgr_flush.inl:610-629; glmgr.cpp:5023-5028), размер поверхности показа через `eglQuerySurface` (sdlmgr.cpp:2402-2418).
11. **ANGLE берётся готовым**: релизы `kivy/angle-builder`, тег `chromium-7151_rev1`, архив `angle-iphoneos-arm64.tar.gz` (форк:scripts/ios/fetch-angle.sh:16-18, VERIFIED). Исходников ANGLE и его сборки в репозитории нет.
12. **В upstream есть свежая попытка iOS — PR #503 «Engine port»** (2026-12-15, +869/−10, 19 файлов, тело пустое, VERIFIED gh api): Xcode-проект с `MetalView.swift`, мост ввода и workflow-проба, где шаг `waf configure` явно помечен как ожидаемо падающий. Как основа порта не годится (LIKELY), как справочник структуры Xcode-проекта — возможно.
13. **VPK/filesystem, звук и физика глубоко не исследовались** (UNKNOWN) — сделан только подсчёт Win32-зависимостей (раздел 3, вопрос 5, VERIFIED); по IVP есть только issue #481 (gh api).
14. **Сравнение вариантов A-E** (раздел 4) без предрешения: A (togl на desktop OpenGL) для iOS непригоден по коду самого источника (LIKELY); путь форка (ToGLES поверх ANGLE/Metal, относится к E) заявлен как работающий на iPhone (LIKELY), но содержит двойную трансляцию шейдеров; B и C опираются на доказанную PR #492 собираемость нативного пути D3D9 на POSIX, но требуют набора заголовков D3D9, совместимого с `rendermechanism.h` (UNKNOWN, вне этого источника); D (нативный Metal) в источнике отсутствует полностью (VERIFIED, grep).
15. Рекомендации (раздел 4, для каждого решения — 9 обязательных полей): ADOPT — 3, ADAPT — 5, REIMPLEMENT — 3, REJECT — 3; открытые вопросы — раздел 5.

## 2. Сводка источника

| Параметр | Значение | Статус, источник |
|---|---|---|
| Назначение | Порт Source Engine (ветка 2013) под Linux, BSD, macOS, Windows, Android; собираемые игры задаются `--build-games` (по умолчанию `hl2`), в словаре клиента есть `cstrike` | VERIFIED: wscript:219-267, 306; game/client/wscript:14-23 |
| Лицензия | GitHub: `NOASSERTION` (SPDX-идентификатор не распознан) | VERIFIED: gh api `license.spdx_id` |
| Активность | 2359 stars, 466 forks, 136 open issues, `pushed_at` 2026-11-21, не fork | VERIFIED: gh api `repos/nillerusr/source-engine` |
| Последний коммит | `9f9a2053` 2026-11-21 — merge PR #454 (выделение текста в консоли, vgui2/vgui_controls/RichText.cpp, +6/−0) | VERIFIED: git log; gh api pulls/454 |
| Более ранние коммиты | `32a81415` 2025-11-28 (RichText text selection); `ed8209cc` 2025-11-25 (clang-20 build fix); `29985681`, `53cb6738`, `f72cf388` 2023-12-30; `87150cc0` (субмодуль ivp); `c4f13f04` (RPi 32-bit); `f402495b` (bzip2, #321) | VERIFIED: git log |
| Субмодули | `thirdparty` → nillerusr/source-thirdparty; `ivp` → nillerusr/source-physics; `lib` → nillerusr/source-engine-libs | VERIFIED: .gitmodules |
| source-engine-libs | только каталоги `android` и `win32`; `pushed_at` 2022-09-17 | VERIFIED: gh api contents |
| source-thirdparty | SDL-src, SDL, android, build.sh, curl, fontconfig, freetype, libedit-3.1, libjpeg, libpng, minimp3, openal-soft, protobuf-2.6.1, stb, zlib; `pushed_at` 2023-09-14 | VERIFIED: gh api contents |
| Локальные SDK | `dx9sdk/` (include, lib, utilities) | VERIFIED: listdir |
| Система сборки | waf + waifulib (`scripts/waifulib/`); флаги `-L lib/<DEST_OS>/<DEST_CPU>/` | VERIFIED: wscript:504-530 |
| Скрипты | scripts/build-android-armv7a.sh, build-macos-amd64.sh (`brew install sdl2`; `./waf configure -T debug --disable-warns $* && ./waf build`), build-ubuntu-amd64.sh, build-ubuntu-i386.sh, deploy.sh, tests-*.sh; CI: .github/workflows/build.yml, tests.yml | VERIFIED: listdir; build-macos-amd64.sh |
| Графические API | Direct3D 9 — только win32; OpenGL через togl (linux, bsd, darwin); OpenGL ES 3 через togles (android; опция доступна всем не-win32) | VERIFIED: wscript:199-214, 300-316; public/togles/linuxwin/glmgr.h:72 |
| Отсутствует | iOS, сборка arm64-macOS, Metal, EAGL | VERIFIED: grep по дереву; listdir scripts/ |

Переключатель графического механизма — место, где по `DX_TO_GL_ABSTRACTION` выбирается набор заголовков устройства (VERIFIED: public/togl/rendermechanism.h:57-69, с точностью до пробельных символов):

```cpp
#else
	//USE_ACTUAL_DX
	#ifdef WIN32
		#ifdef _X360
			#include "d3d9.h"
			#include "d3dx9.h"
		#else
			#include <windows.h>
			#include "../../dx9sdk/include/d3d9.h"
			#include "../../dx9sdk/include/d3dx9.h"
		#endif
		typedef HWND VD3DHWND;
	#endif
```

При `DX_TO_GL_ABSTRACTION` вместо этого включаются `SDL_opengl.h` и заголовки `togl/linuxwin/glm*`, `cglm*`, `dxabstract*` (VERIFIED, там же, 33-55). Ветви «нативный D3D9 не на Windows» в nillerusr master нет (VERIFIED); в PR #492 она добавляется как `#elif defined( DXVK )` с включением `togl/dxvk_d3d9.h` (патч rendermechanism.h, gh api).

## 3. Ответы на вопросы

### Вопрос 1. Как собирается графическая подсистема по платформам

1. VERIFIED (wscript): `DEST_OS` выбирает блок определений — linux (219), android (230), win32 (240), darwin (252-259: `OSX=1`, `_OSX=1`, `POSIX=1`, `PLATFORM_POSIX=1`, `GNUC`, `NO_HOOK_MALLOC`, `_DLL_EXT=.dylib`), BSD (261-267). Ветви `ios` нет.
2. VERIFIED (wscript:199-214): при GL определяются `DX_TO_GL_ABSTRACTION`, `GL_GLEXT_PROTOTYPES`, `BINK_VIDEO`; `TOGLES` — при `--togles` (206-207); `USE_SDL` — при `--use-sdl` (212-214).
3. VERIFIED (wscript:300-316): опции `--use-sdl` (300), `--use-togl` (303, по умолчанию включён не на win32), `--build-games` (306, по умолчанию `hl2`), `--togles` (315).
4. VERIFIED (wscript:462-465, 647-650): проект `game` получает зависимость `togles`, если задан `TOGLES`, иначе `togl`, если GL. В список проектов входят `materialsystem/shaderapidx9`, `shaderlib`, `stdshaders` (68-72).
5. VERIFIED (wscript:386-402): check_deps ищет `sdl2`, `freetype2`, `fontconfig`, `libjpeg`, `libpng`, `libcurl`, `zlib`, а на darwin вместо пакета openal задаёт `FRAMEWORK_OPENAL="OpenAL"`. Для android (407-418) при `DEST_CPU != 'aarch64'` добавляются `unwind`, `crypto`, `ssl`. Для win32 (420-432) — `d3dx9`, `d3d9`.
6. VERIFIED (wscript:368-381, 504-530, 571-572): на darwin линкуются фреймворки, включая `FRAMEWORK_OPENGL`; флаги: `-L lib/<DEST_OS>/<DEST_CPU>/`, `-march=core2` только для x86 вне darwin (521), `-mfpmath=sse` для x86, `-fsigned-char` для arm/aarch64 (526-527), `-march=armv7-a -mfpu=neon-vfpv4` для arm; win32 линкует `dx9sdk/lib`.
7. VERIFIED (materialsystem/shaderapidx9/wscript): определяются `SHADERAPIDX9`, `SHADER_DLL_EXPORT`; `USE_ACTUAL_DX` — только при `DEST_OS == 'win32' and not GL` (23-26); `recording.cpp` и `wmi.cpp` — win32 без GL (50-54); `winutils.cpp` — всё, кроме win32 (56-57); `togl` присутствует в списке библиотек всегда (70).
8. VERIFIED (togl/wscript, togles/wscript): оба набора собираются из одного списка файлов, единственное отличие — в togles добавлен `linuxwin/decompress.c` (togles/wscript:34); `glmgrcocoa.mm` в обоих — только для darwin (togl/wscript:33-36, togles/wscript:37-38); `PROJECT_NAME` у обоих — `togl` (строка 8), определяется `TOGL_DLL_EXPORT` (15) и запретные псевдонимы `strncpy=use_Q_strncpy_instead`, `_snprintf=use_Q_snprintf_instead` (16-17); на darwin линкуются `OPENGL`, `CARBON` (togl/wscript:49-50, togles/wscript:51-52). Объём в строках (`Get-Content`): togl/linuxwin — dxabstract.cpp 6850, glmgr.cpp 6108, glmgrbasics.cpp 4690, dx9asmtogl2.cpp 3847, cglmtex.cpp 1990, cglmprogram.cpp 1571; togles/linuxwin — dxabstract.cpp 6849, glmgr.cpp 5921, dx9asmtogl2.cpp 3958, cglmtex.cpp 4306, cglmprogram.cpp 1389, decompress.c 397.
9. VERIFIED: materialsystem/stdshaders — единый каталог (`PROJECT_NAME 'stdshader_dx9'`, около 110 `.cpp`); `fxctmp9` — 384 файла `.inc`, `vshtmp9` — 58 файлов `.inc` (только индексные классы шейдеров, без байткода).
10. VERIFIED (public/togl/rendermechanism.h:33-74): при `DX_TO_GL_ABSTRACTION` включаются `SDL_opengl.h` и заголовки glm*/cglm*/dxabstract; иначе — только `#ifdef WIN32` с `<windows.h>`, `../../dx9sdk/include/d3d9.h`, `d3dx9.h` и `typedef HWND VD3DHWND;` (цитата в разделе 2). Ветви «нативный D3D9 не на Windows» в заголовке нет — её добавляет PR #492.
11. VERIFIED: public/togl/linuxwin/dxabstract_types.h (1749 строк) эмулирует Win-типы на POSIX: `TOGLMETHODCALLTYPE __stdcall` (75), типы Windows при `!_WINNT_` (90-121), `S_OK`/`E_FAIL`/`FAILED`/`SUCCEEDED` (170-175), `D3D_OK` (239), около 60 typedef для D3D-перечислений и структур. public/togl/linuxwin/dxabstract.h (1444 строк): `IDirect3D9` (216-233), `IDirect3DDevice9` — 85 методов (405-738), `ID3DXBuffer`, пустой `ID3DXConstantTable` (1336-1347), D3DX-заглушки (1349-1420, в том числе объявление `D3DXCompileShader` — 1410-1420; `#else //USE_ACTUAL_DX` — 1425-1427; в public/togles/linuxwin/dxabstract.h — те же строки).
12. VERIFIED (appframework/sdlmgr.cpp): создание контекста — при TOGLES `dlopen("libEGL.so")`/`dlopen("libGLESv3.so")` (604-627), на ANDROID `eglBindAPI` либо `libgl4es.so` (628-655), `SDL_CreateWindow(... SDL_WINDOW_OPENGL)` (823), `SDL_GL_CreateContext` (852), `SDL_GL_MakeCurrent` (856); получение entry points — `VoidFnPtrLookup_GlMgr` (203-229).
13. VERIFIED (togl/linuxwin/glentrypoints.cpp): допущения desktop — `<GL/glx.h>` для linux/bsd (46-48), безусловные `Error(...)` при отсутствии fence/sync-расширений (383), S3TC (470), `GL_EXT_texture_sRGB_decode` кроме OSX (484). В togles/linuxwin/glentrypoints.cpp остаётся `glx.h` (46-47), ветка расширений ограничена `!defined( OSX ) && !defined( __ANDROID__ )` (309), bindless- и pinned-память выключены на OSX (458-460), проверка sRGB закомментирована (505-508).
14. LIKELY: чтобы собрать графику для iOS из этого дерева, нужен новый `DEST_OS` либо флаг поверх darwin (как сделано в форке, вопрос 7), а также замена ветки `SDL_WINDOW_OPENGL` на создание контекста через EGL поверх Metal-слоя либо на иной бэкенд.

### Вопрос 2. Откуда берутся шейдеры и где происходит трансляция

1. VERIFIED (materialsystem/shadersystem.cpp): `LoadAllShaderDLLs` (298-357), `LoadShaderDLL` (494-564) — `g_pFullFileSystem->LoadModule(pFullPath, pPathID, bValidatedDllOnly)`, `Sys_GetFactory`, `factory(SHADER_DLL_INTERFACE_VERSION)`, `VerifyBaseShaderDLL`; `LoadModShaderDLLs` (377-414) пропускает моды Valve, включая `cstrike`. Экспорт — shaderlib/ShaderDLL.cpp:91: `EXPOSE_INTERFACE_FN(...GetShaderDLLInternal, IShaderDLLInternal, SHADER_DLL_INTERFACE_VERSION)`.
2. VERIFIED (materialsystem/shaderapidx9/vertexshaderdx8.cpp): шейдеры читаются из `.vcs` (116); поиск — сначала `shaders\vsh|%s\%s.vcs`, затем `shaders\fxc\%s.vcs` (2554-2577); `DYNAMIC_SHADER_COMPILE` закрыт макросом; код разбора D3D-байткода для GL находится в `#if 0` (2363-2409, 2422-2457).
3. VERIFIED (vertexshaderdx8.cpp:294-343, 407-452): байткод передаётся в `Dx9Device()->CreateVertexShader(pByteCode, &hShader, pShaderName, debugLabel)` и `CreatePixelShader`. На GL `Dx9Device()` — это `IDirect3DDevice9` из togl.
4. VERIFIED (togl/linuxwin/dxabstract.cpp): сама трансляция выполняется там: `IDirect3DDevice9::CreatePixelShader` (3850-3969) вызывает `g_D3DToOpenGLTranslatorGLSL.TranslateShader` (3906) и `m_ctx->NewProgram(kGLMFragmentProgram, ...)` (3927); `CreateVertexShader` (4141-4292) — `TranslateShader` с опциями `UseEnvParams|DoFixupZ|DoFixupY|DoUserClipPlanes|GenerateBoneUniformBuffer` (4190) и `NewProgram` (4209). Из текста GLSL парсятся маркеры `//GLSLvp`, `//GLSLfp`, `//HIGHWATER-`, `//HIGHWATERBONE-`, `//SAMPLERMASK-`, `//ATTRIBMAP-`; при неверной карте атрибутов срабатывает `DXABSTRACT_BREAK_ON_ERROR()`.
5. VERIFIED: версия GLSL — togl: `#version 120` (togl/linuxwin/glmgr.cpp:95-148) через `GLSL_VERSION` (dx9asmtogl2.cpp:3209, 3216); togles: `#define GLSL_VERSION "#version 300 es\n"` (public/togles/linuxwin/glmgr.h:72), `precision highp float; #define varying in` (togles/linuxwin/dx9asmtogl2.cpp:3290), в преамбуле — `precision mediump float; out vec4 _gl_FragColor;` (togles/linuxwin/glmgr.cpp:82-164). Компиляция и линковка — togles/linuxwin/cglmprogram.cpp (`glShaderSource` 349, `glCompileShader` 352, `glGetShaderiv` 355).
6. VERIFIED (togl → togles, `git diff --no-index --stat`): public — 11 файлов +221/−323; src — 18 файлов +3633/−1842; крупное — cglmtex.cpp +2445/−129 и новые decompress.c (397 строк)/decompress.h (19 строк) с программной распаковкой DXT1/DXT3/DXT5, glmgr.cpp +238/−425, glmgrbasics.cpp +2/−619, cglmprogram.cpp +111/−293, glentrypoints.cpp +85/−64, dx9asmtogl2.cpp +154/−43, dxabstract.cpp +23/−24, glmgr_flush.inl +13/−4.
7. VERIFIED (vertexshaderdx8.cpp:85-103): при `!USE_ACTUAL_DX` `BZ2_bzBuffToBuffDecompress` — заглушка, возвращающая 0; настоящее включение `../utils/bzip2/bzlib.h` — только внутри `#ifdef USE_ACTUAL_DX` (тело функции, с точностью до пробельных символов):

```cpp
int BZ2_bzBuffToBuffDecompress(
      char*         dest,
      unsigned int* destLen,
      char*         source,
      unsigned int  sourceLen,
      int           small,
      int           verbosity
    )
{
	return 0;
}
```

8. VERIFIED (vertexshaderdx8.cpp): `DoStartupShaderPreloading` (3753-3785) отключён на ANDROID; читаются конфиги `glbaseshaders.cfg`, `glbaseshaders_osx.cfg`, `glshaders.cfg`; используются `D3DXGetShaderVersion` (312, 435) и `D3DXDisassembleShader` (1972, 2124).
9. VERIFIED (materialsystem/shaderapidx9/shaderapidx8.cpp:2148-2223): единственные вызовы `D3DXCompileShader` (`vs_2_0` — строка 2212, `ps_2_0` — 2223) находятся в `CShaderAPIDx8::RestorePersistedDisplay` внутри `#if defined( _X360 )` — на остальных платформах код вырезан. `D3DXCreateFont` (9599) — в мёртвом коде `DEBUG_BOARD_STATE`; `D3DXGetShaderConstantTable`/`ID3DXConstantTable` в исходниках не используются.
10. LIKELY: для CS:S достаточно штатных `.vcs` игры (путь `shaders/fxc`, vertexshaderdx8.cpp:2554-2577); пересборка шейдеров (`fxc.exe` + `scripts/shaders/vcscompile.py`, как в `.github/workflows/shaders.yml` форка) не требуется, пока не меняется состав шейдеров.

### Вопрос 3. Насколько глубоко shaderapidx9 и соседние модули зависят от Win32 и нативного D3D9

1. VERIFIED (grep; materialsystem/shaderapidx9 — 61 файл, 47666 строк): `__stdcall` — 117 (116 из них в stubd3ddevice.h), `WINAPI` — 6, `STDMETHOD` — 213 (211 в dx9hook.h), `HWND` — 79 (shaderdevicebase.cpp 30, shaderdevicedx8.cpp 16), `HINSTANCE` — 3, `__asm` — 2, `DX_TO_GL` — 120, `USE_ACTUAL_DX` — 9, `IsOpenGL()`/`IsPlatformOpenGL()` — 22, `#if ... POSIX` — 16, `#if ... WIN32` — 60, `D3DX` — 232, `RECORD_COMMAND` — 89.
2. VERIFIED: прямых включений `<windows.h>`, `<d3d9.h>`, `<d3dx9.h>` в shaderapidx9 нет — Win-типы приходят только через `togl/rendermechanism.h` и `locald3dtypes.h` (shaderapibase.h:17, shaderdevicebase.h:17, recording.cpp:9, shaderapidx8.cpp:84 и 97, shaderdevicebase.cpp:9, texturedx8.h:16, shadershadowdx8.cpp:10 и .h:16, hardwareconfig.cpp:9, TransitionTable.cpp:10, colorformatdx8.h:13 и .cpp:10, vertexshaderdx8.cpp:25, winutils.h:9, locald3dtypes.h:130).
3. VERIFIED: `Dx9Device()->` — 94 различных метода, 291 место вызова (чаще всего `SetRenderState` — 15, `SetTexture` — 13, `CreatePixelShader` — 12, `CreateVertexShader` — 7), включая специфичные для ToGL `InvalidateGpuCache`, `IsFencePending`, `BlockOnFence`, `GetCurrentFence`, `SetMaxUsedVertexShaderConstantsHint`, `SetBlockCallback`, `LinkShaderPair`. Это фактический «интерфейс устройства», который обязан предоставить любой заменитель D3D9.
4. VERIFIED (materialsystem/shaderapidx9/wscript:50-57; winutils.cpp/.h; shaderapidx8.cpp:111-114): вне win32 `recording.cpp`/`wmi.cpp` исключены, `winutils` — заглушки с `DebuggerBreak()` (`Sleep`, `IsIconic`, `ClientToScreen`, `GetCurrentThread`, `SetThreadAffinityMask`, `GlobalMemoryStatus`, `GUID::operator==`); на OSX добавлено `typedef unsigned int DWORD`. Блок `GetParent`/`EnumChildWindows`/`SendMessage WM_COPYDATA` (shaderdevicebase.cpp:965-992) — под `USE_ACTUAL_DX`.
5. VERIFIED (public/tier0/platform.h:408-420): на POSIX объявлены `typedef unsigned int DWORD; typedef void * HINSTANCE;` и макросы `__cdecl`/`__stdcall`/`__declspec`; `IsPlatformOpenGL` — строки 147 и 176.
6. VERIFIED (подсчёт по каталогам, те же шаблоны): stdshaders — `IsOpenGL` 3, `#if POSIX` 4, `#if WIN32` 14; materialsystem целиком (865 файлов) — `HWND` 104, `__stdcall` 118, `DX_TO_GL` 13, `#if WIN32` 56, `#if POSIX` 12; public/shaderapi — `HWND` 5; public/materialsystem — `HWND` 4, `__asm` 5; shaderlib — ни одного.
7. VERIFIED (PR #492, тело и список файлов, gh api): чтобы собрать нативный путь на Linux, автор заменил 11 условий `#if POSIX` → `#if defined(DX_TO_GL_ABSTRACTION)` в shaderapidx8.cpp, реализовал `winutils` через SDL (`HWND` = `SDL_Window*`), `sys_mainwind` на окне SDL, `IsPlatformOpenGL()` = false, убрал «отравление» `strncpy`, написал D3DX-помощники (`dxvk_d3dx9.cpp`: матричная математика, `ID3DXMatrixStack`, `D3DXGetShaderVersion`; `D3DXCompileShader` возвращает `E_NOTIMPL`). Заголовок `public/togl/dxvk_d3d9.h` включает `windows.h`, `d3d9.h`, `d3dx9math.h`, `d3dx9shader.h` из DXVK, переименовывая `ULONG` и `HMODULE`, поскольку typedef движка на POSIX отличаются. Автор заявляет 1004-1347 fps против 725 на ToGL (заявление автора, нами не измерялось).
8. LIKELY: Win32-специфика самого shaderapidx9 невелика и сосредоточена в заглушках; основная работа при вариантах B/C — не shaderapidx9, а совместимый набор заголовков D3D9/D3DX (типы `HWND`, 64-битные `ULONG`/`HMODULE`) и реализация окна либо поверхности устройства.

### Вопрос 4. Связанные проблемы, обсуждения и последующие изменения

1. VERIFIED (gh api, open на 2026-12-19): issue #475 (mertcanaltin, 2026-05-02) — macOS на Apple Silicon M4 Pro: `python3 waf configure && python3 waf build` проходит, далее SIGTRAP/SIGBUS в `CreateGameWindow` → `DrawStartupGraphic`. Четыре причины по тексту issue: (1) `IsOSX()` ложно, так как waf не определяет его для модулей game-кода (platform.h:113-166), а gameui/VGuiSystemModuleLoader.cpp:178 грузит `.dll`; (2) 53 вызова `DXABSTRACT_BREAK_ON_ERROR()` в dxabstract.cpp, срабатывает `SetTransform` из `CommitPerPassStateChanges`; (3) обёртки `SetTransform`/`SetLight`/`LightEnable` в shaderapidx8.cpp:1458-1480; (4) SIGBUS в qhull (vphysics).
2. VERIFIED (сверка с кодом): `#define DXABSTRACT_BREAK_ON_ERROR() DebuggerBreak()` — public/togl/linuxwin/dxabstract_types.h:78; в dxabstract.cpp по 54 вхождения в togl и togles; заглушка `IDirect3DDevice9::SetTransform` — togles/linuxwin/dxabstract.cpp:5750-5756 (с точностью до пробельных символов):

```cpp
HRESULT IDirect3DDevice9::SetTransform(D3DTRANSFORMSTATETYPE State,CONST D3DMATRIX* pMatrix)
{
	GL_BATCH_PERF_CALL_TIMER;
	GL_PUBLIC_ENTRYPOINT_CHECKS( this );
	DXABSTRACT_BREAK_ON_ERROR();
	return S_OK;
}
```

3. VERIFIED (materialsystem/shaderapidx9/shaderapidx8.cpp:1458-1477): обёртки `CShaderAPIDx8::SetTransform`, `SetLight`, `LightEnable` безусловно вызывают `Dx9Device()->...` вне `_X360` — подтверждает пункт (3) issue #475: вызов доходит до заглушки togl.
4. VERIFIED: issue #480 — артефакты на macOS 26, «CGLMShaderPair::SetProgramPair: Centroid masks differ at link time» (open). Issue #481 — на macOS ARM `alloca` не объявлен в ivp_great_matrix.cxx:2139 и ivp_friction.cxx:823 (open; к IVP доступа нет — субмодуль не инициализирован).
5. VERIFIED: issue #374 «Support for iOS» (2024-09-12, 14 комментариев, обновлён 2026-10-15): SandieDev (2026-10-15) — цитирует VPC с условной платформой `IOS` (`SetConditional( "IOS" )`, макросы `IOS`/`_IOS`, `_DLL_EXT "_ios.dylib"`; в дереве nillerusr не проверялось — UNKNOWN); ItzVladik — «IOS dont have OpenGL Support anymore»; ironmjp — «no opengl works on ios but isnt updated. same as mac».
6. VERIFIED: открытые PR: #492 «Add DXVK-native (D3D9 on Vulkan) as an alternative to ToGL on Linux» (Opvolger, 2026-11-07, head `2ad4653761`, 20 файлов +627/−16: `--use-dxvk`, макрос `DXVK`, субмодуль dxvk v3.1.1, `public/togl/dxvk_d3d9.h`, `shaderapidx9/dxvk_d3dx9.cpp`, `SDL_WINDOW_VULKAN`, `DXVK_WSI_DRIVER=SDL2`, togl не собирается); #493 — исправление падения togl на Wayland; #503 «Engine port» (2026-12-15, 19 файлов +869/−10); #498 — форматы `_rt_Shadows`/`_rt_Resol…`; #456, #260, #249, #193, #386.
7. VERIFIED: смерженный PR #454 (2026-11-21) — правка выделения текста в консоли; автор тестировал на HL2, CSS, HL2MP, DOD (clang и gcc; MSVC не тестировался); к графике отношения не имеет.
8. VERIFIED: прочие открытые issue, релевантные портам: #472 (CS:S использует protocol version 25 против 24 у srcds — подключение к LAN-серверу невозможно; автор на macOS ARM), #466 (чёрный экран CS:S после порта на OpenBSD; движок «сильно зависит» от `malloc_usable_size`), #440 (в togles не хватает `glx.h` на webOS).
9. VERIFIED (PR #503, список файлов и патчи, gh api): `.github/workflows/ios-engine-probe.yml` (macos-15; собирает SDL `release-2.30.9` через cmake с `-DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_ARCHITECTURES=arm64`; шаг «waf configure for iOS (expected to fail, we read the log)» запускает `./waf configure -T release --togles --disable-warns`), `.github/workflows/ios.yml` (156 строк), `ios/SourceEngineIOS.xcodeproj` (`MetalView.swift` — 28 строк, `ViewController.swift` — 166, `EngineInputBridge.{h,m}`), `inputsystem/touch_sdl.cpp`, `scripts/build-ios-input.sh`. Head `13e8eedafd78771223dd1dad9bc14fad966c4168` из `kvt2xbjn59-ai/source-engine-ios`. Работоспособность не подтверждена (UNKNOWN).
10. LIKELY: после 2026-11-21 новых коммитов в master нет, поэтому ни одно из issue #475, #480, #481 в master не закрыто; существуют ли исправления в открытых PR — UNKNOWN (названия PR #456, #260, #249, #193, #386 с этими issue не сверялись).

### Вопрос 5. ARM64, macOS и Apple Silicon

1. VERIFIED (mathlib/sse.cpp:14-16): `#if defined(__arm__) || defined(__aarch64__)` подключает `sse2neon.h`; ARM-ветки в строках 183-195 (`_SSE_RSqrtAccurate`), 220, 299, 394-403 (`__sincosf` под OSX, `sincosf` под POSIX — строки 396 и 398), 610. sse2neon вендорен в common/sse2neon.h (341284 байта, лицензия MIT); public/mathlib/ssemath.h:11-12, public/mathlib/vector4d.h:26-27.
2. VERIFIED (public/mathlib/mathlib.h): `RoundFloatToInt` (1189) на ARM — `(int)(f + 0.5f)`, ветка `#elif defined (__arm__) || defined (__aarch64__)` (1204), ещё одна ARM-ветка в 1236. public/tier0/platform.h:12 — `PLATFORM_64BITS` включает `__aarch64__`; `DebuggerBreak` — 457-468; `Plat_Rdtsc` через `clock_gettime` на ARM POSIX — 1236-1241. tier0/cpu.cpp:23-26 — cpuid возвращает false на ARM; 369-382 — `GetProcessorArchName` «aarch64».
3. VERIFIED (подсчёт по каталогам, те же шаблоны): mathlib — `__asm` 27, `#if POSIX` 16, `#if WIN32` 20, aarch64/NEON 6, `_mm_` 129; public/mathlib — `__asm` 68, `#if POSIX` 6, `#if WIN32` 15, sse2neon 2; tier0 — `WINAPI` 41, `HWND` 20, `LoadLibrary` 12, `__asm` 15, `#if POSIX` 60, `#if WIN32` 98, `<windows.h>` 21, aarch64/NEON 18; public/tier0 — `__stdcall` 11, `__asm` 32, `#if POSIX` 46, `#if WIN32` 102.
4. VERIFIED (engine): макроса `PLATFORM_IOS` нет; `__APPLE__` встречается только в заголовках голосовых кодеков (speex_types.h:59, opus_types.h:93). engine (553 файлов): `__stdcall` 7, `WINAPI` 10, `HWND` 94, `LoadLibrary` 10, `CRITICAL_SECTION` 23, `DX_TO_GL` 10, `#if POSIX` 50, `#if WIN32` 359, `<windows.h>` 5.
5. VERIFIED (прочие каталоги): vgui2 (199 файлов) — `HWND` 118, `<windows.h>` 9, `#if WIN32` 39; gameui (149) — `#if WIN32` 89, `DX_TO_GL` 5; vguimatsurface (18) — `HWND` 36, `#if WIN32` 24; studiorender (18) — `__asm` 9, `#if WIN32` 17; tier1 (52) — `__asm` 16, `LoadLibrary` 6, `<windows.h>` 7; vstdlib (13) — `__asm` 8; inputsystem (11) — `HWND` 28, `#if POSIX` 12; filesystem (17) — `HWND` 3, `LoadLibrary` 1, `#if POSIX` 48, `#if WIN32` 54; vphysics (52) — `#if WIN32` 20, `#if POSIX` 2, `<windows.h>` 2; particles (15), datacache (6), bitmap (16), vtf (8) — единичные попадания. Каталога `filesystem_stdio` в дереве нет; VPK и filesystem в этом проходе не исследовались (UNKNOWN).
6. VERIFIED (grep по дереву): 52 вызова `IsOSX()` (materialsystem 26, vgui2 9, public 4, game 4, engine 3, vguimatsurface 1, video 1, tier1 1), 464 условных строки с макросом `OSX`, 187 вхождений `defined( OSX )`; `IsPosix()` — 29, `IsLinux()` — 12. Для iOS каждое место нужно отнести к «Apple в целом» либо «только macOS».
7. VERIFIED (wscript): на darwin не применяется `-march=core2` (521); скриптов сборки для arm64-macOS и для iOS в репозитории нет (список scripts/).
8. LIKELY: ARM64-поддержка в nillerusr — «класс Android aarch64» плюс «Apple Silicon фактически собирается» (issue #475: configure и build проходят); целевую iOS она не покрывает: нет макроса `IOS`, нет исправления `alloca` (#481), нет работы с ограничениями жизненного цикла iOS.
9. VERIFIED (форк): `#define IsIOS() true` и `IsMobile() true` — форк:public/tier0/platform.h:282-283 (ложные определения — 285-286; `IsMobile()` — 276), `IsOSX()` остаётся `false` вне macOS (113, 166); в mathlib/sse.cpp условие заменено на `#if defined( APPLE )` (форк:395).

### Вопрос 6. Что в источнике относится именно к CS:S

1. VERIFIED (game/client/wscript:14-23): словарь сборки содержит `'cstrike': ['client_base.vpc', 'client_cstrike.vpc']` (строка 21); `DISABLE_STEAM=1` (29). Исходники на месте: `game/client/cstrike` — 116 файлов, `game/server/cstrike` — 96 файлов (рекурсивный подсчёт).
2. VERIFIED: `--build-games` по умолчанию `hl2` (wscript:306) — CS:S собирается явным `--build-games=cstrike`; отдельного скрипта для CS:S нет (список scripts/).
3. VERIFIED: `LoadModShaderDLLs` пропускает `cstrike` (materialsystem/shadersystem.cpp:377-414) — собственные шейдеры мода не подгружаются, используются stdshaders движка.
4. VERIFIED (appframework/sdlmgr.cpp, тот же комментарий в клоне форка на строке 916): ветка движка названа «multiplayer branch (CSS / DOD / TF2)»; проверка минимальной версии macOS 10.6.7 и запрет GPU GMA950/X3100/NV G7x выполняются только под `OSX`.
5. VERIFIED (issues): #472 — CS:S в этом движке использует protocol version 25, тогда как srcds — 24, подключение к LAN-серверу невозможно (автор на macOS ARM); #466 — чёрный экран CS:S после порта на OpenBSD, движку потребовалась собственная реализация `malloc_usable_size`. Для цели «локальный матч с ботами» сетевой протокол второстепен (LIKELY); зависимость от `malloc_usable_size` на iOS не проверялась (UNKNOWN, раздел 5).
6. UNKNOWN: работает ли CS:S в iOS-форке IHateNumber3 — CI собирает только Portal/Portal 2; подтверждений сборки или запуска `cstrike` в репозитории, issues и workflow нет.
7. UNKNOWN: игровые данные CS:S в этом проходе не проверялись (набор `.vcs`, требования `dxSupportLevel`, содержимое `cstrike/pak_dir.vpk`).

### Вопрос 7. Связь с IHateNumber3/source-engine-ios-render-build и его iOS-портом

1. VERIFIED (gh api repos, compare): репозиторий самостоятельный (не GitHub-fork), license `NOASSERTION`, 2 stars, создан 2026-08-07, `pushed_at` 2026-12-02; default branch `portal2` = `efda7d36c57215bcb0f1e676341e77c448b91a90`; `master` = `718791cbd7` (ahead 1, behind 296 относительно `portal2`). `portal2` основан на nillerusr@`29985681a1` (2023-12-30): относительно этой точки — ahead 546 / behind 0 (gh api compare); три коммита nillerusr master после неё — `ed8209cc35` (2025-11-25), `32a8141504` (2025-11-27), `9f9a2053` (2026-11-21) — в репозитории форка отсутствуют (gh api commits: HTTP 422 для каждого). Авторы: 491 коммит IHateNumber3, 47 V0ID, 6 ksagameng; даты с 2025-01-31 по 2026-12-02.
2. VERIFIED (gh api, локально): `.gitmodules` совпадает с nillerusr; унаследованы `game/client/cstrike` и `game/server/cstrike` с `client/server_cstrike.vpc`; добавлены `app/legion`, `entitlements.plist`, `scripts/ios/`, `.github/workflows/ios-build.yml`, `.github/workflows/shaders.yml`.
3. VERIFIED (gh api, коммит `20292a9107` «Add iOS port», ksagameng, 2026-01-31, 120 файлов +2982/−292): корневой wscript получает `--ios` и `--angle` («build engine with ANGLE instead of native OpenGLES»), макрос `ANGLE`; на darwin всегда определяются `APPLE=1`, `_APPLE=1`, а `OSX=1`/`_OSX=1` — только если не iOS, иначе `IOS=1`/`_IOS=1`. Подтверждено в клоне (форк:wscript:266-277, с точностью до пробельных символов; в строках 259-265 — `APPLE=1`, `_APPLE=1`, `POSIX=1`, `NO_HOOK_MALLOC`, `_DLL_EXT=.dylib`):

```python
		conf.env.append_unique('INCLUDES', [
			os.path.abspath('thirdparty/angle/include'),
			#'/opt/local/include'
		])
		if not conf.env.IOS:
			conf.env.append_unique('DEFINES', [
				'OSX=1', '_OSX=1'
			])
		else:
			conf.env.append_unique('DEFINES', [
				'IOS=1', '_IOS=1'
			])
```

4. VERIFIED (форк:wscript): `conf.env.IOS`/`conf.env.ANGLE` из опций (186-187), опции `--ios`, `--simulator`, `--angle` (341-348); для iOS — фреймворки `UIKit`, `CFNetwork`, `SDL2`, `OpenGLES` либо `libEGL` при ANGLE (412-418), без `AppKit`/`Carbon`/`OpenGL` (404-410 — только вне iOS); библиотеки `freetype2`, `jpeg`, `png`, `curl`, `z` (443-447), при `!TOGLES` — `gl4es` (448-449), `FRAMEWORK_OPENAL="OpenAL"` (450), `CoreFoundation` (451).
5. VERIFIED (форк, wscript-файлы проектов): appframework/wscript — `glmrendererinfo_ios.mm` вместо `glmrendererinfo_osx.mm` (29, 31), библиотеки `FOUNDATION`, `UIKIT`, `IOKIT`, `OPENGLES` (58); togles/wscript — `glmgrcocoa.mm` и библиотеки `OPENGL`, `CARBON` исключены на iOS (36-37, 59-60), `asanstubs.cpp` не собирается на iOS (39-45); launcher_main/wscript — `SDL_uikit_main.c`, `ios/Launchdiag.m`, библиотеки `FOUNDATION`, `UIKIT`, `COREGRAPHICS`, `AVFOUNDATION`, `SDL2` (31-33).
6. VERIFIED (форк:scripts/waifulib/xcompile.py): класс `iOS` (31), sdk `iphoneos`/`iphonesimulator` (38), `--target=aarch64-apple-ios` (40), `-mios-version-min=12.0` (45, 50), линковка `-liconv -framework CoreFoundation -L lib/darwin/aarch64/` (50).
7. VERIFIED (форк:appframework/sdlmgr.cpp): при ANGLE окно создаётся с `SDL_WINDOW_METAL | SDL_WINDOW_ALLOW_HIGHDPI` (881-888); дисплей — `eglGetPlatformDisplay(EGL_PLATFORM_ANGLE_ANGLE, EGL_DEFAULT_DISPLAY, ...)` с атрибутами `EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE`, `EGL_POWER_PREFERENCE_ANGLE`, `EGL_HIGH_POWER_ANGLE` (941-948); конфиг ES3 + 8/8/8 + depth 24 + stencil 8 (963-972); контекст `EGL_CONTEXT_CLIENT_VERSION 3` (974-977, 992); `SDL_Metal_CreateView` → `SDL_Metal_GetLayer` → `eglCreateWindowSurface` (1000-1012); `eglMakeCurrent` (1016). Без ANGLE — `SDL_GL_LoadLibrary(NULL)`/`SDL_GL_CreateContext` (574-578, 933-939), системный FBO запоминается в `gGL->m_nSystemFramebufferID` (1060-1067). Библиотеки грузятся через `dlopen("libEGL.framework/libEGL")` и `dlopen("libGLESv2.framework/libGLESv2")` (654-661). Ошибки EGL на этом участке только выводятся `Msg("DIAG: ...")` и не прерывают запуск (950-960, 995-997, 1018-1021).
8. VERIFIED (форк:appframework/glmrendererinfo_ios.mm, 768 строк в HEAD): таблица возможностей рендерера для GLES/ANGLE; `m_hasGammaWrites = false` (116) с комментарием о тёмной картинке и fake-sRGB (99-115); `m_hasNativeClipVertexMode = false` (145); `m_hasOcclusionQuery`, `m_hasFramebufferBlit`, `m_hasBindableUniforms`, `m_hasUniformBuffers`, `m_hasPerfPackage1` выставляются по строке расширений (160-208).
9. VERIFIED (gh api, последующие коммиты): `a96eaf58b1` (2026-02-01, 21 файл) и `7c641372fa` (2026-02-02, 17 файлов) — чистка; V0ID: `543409993e` «Fix iOS/ANGLE rendering: dark gamma and Portal HDR flicker» (2026-07-15), `9aa8dee895` — исключение togles/asanstubs.cpp на iOS, `2b6b96372b` «Fix black screen: emulate base-vertex draws instead of relying on ANGLE ext» (2026-07-16), `5a307401fc` «Fix low gamma on iOS: enable NaN-safe fake-sRGB write path», `d495532941` «Fix stretched frame: size the render target from the real landscape screen» (2026-07-17).
10. VERIFIED (код исправлений в клоне): fake-sRGB — uniform `flSRGBWrite` выставляется в `GLMContext::FlushDrawStates` (togles/linuxwin/glmgr_flush.inl:257-288), суффикс `gl_FragData[0].xyz = mix( gl_FragData[0].xyz, sRGBFragData, flSRGBWrite );` с NaN-safe `pow()` (togles/linuxwin/dx9asmtogl2.cpp:3929-3937); эмуляция base-vertex — смещение атрибутов на `nBaseVertex * nEffectiveStride` (glmgr_flush.inl:610-629), так как `glDrawRangeElementsBaseVertexOES` на сборках ANGLE без включённого `GL_OES_draw_elements_base_vertex` молча отбрасывает все примитивы (togles/linuxwin/glmgr.cpp:5023-5028); размер поверхности — через `eglQuerySurface`, потому что SDL 2.0.17 отдаёт размеры окна в точках, а не пикселях (sdlmgr.cpp:2402-2418); прелодинг кэша шейдеров отключён `#if ANDROID || IOS // Too slow` (форк:materialsystem/shaderapidx9/vertexshaderdx8.cpp:3768-3770).
11. VERIFIED (форк:scripts/ios/fetch-angle.sh:16-18, 38-43): готовый ANGLE из релизов `kivy/angle-builder`, тег `chromium-7151_rev1`, архив `angle-iphoneos-arm64.tar.gz`; заголовки раскладываются в `thirdparty/angle/include`, фреймворки — в `Frameworks/{libEGL,libGLESv2}.framework`. Сборки ANGLE из исходников нет.
12. VERIFIED (форк:scripts/ios/build-deps.sh:3-21, 117-145): статические `libz`, `libpng`, `libjpeg`, `libfreetype2`, `libcurl` в `lib/darwin/aarch64/` через `scripts/ios/ios.toolchain.cmake` (curl 7.79.0 с SecureTransport — gh api); `SDL2.framework` собирается из `thirdparty/SDL-src` (по plist — 2.0.17, MinimumOSVersion 12.0, линкует OpenGLES и Metal — gh api).
13. VERIFIED (форк:scripts/ios/package-ipa.sh:16, 92-98): `./waf configure -T "$BUILD_VARIANT" --ios --togles --angle --sdl2="$FRAMEWORKS_DIR/SDL2.framework" --build-games="$GAME" --prefix="$APP_DIR"`; `GAME` по умолчанию `hl2`; ad-hoc codesign, `Info.plist` из `launcher_main/ios/`.
14. VERIFIED (форк:.github/workflows/ios-build.yml): `workflow_dispatch` (8), выбор игры — только `portal`/`portal2` (10-17), `runs-on: macos-15` (25); для них инжектируются VScript-файлы из `https://github.com/3kh0/portal-2.git` (44), которые комментарии называют «leaked .nut files» (50). Происхождение фиксируется как метаданные; для CS:S эти файлы не нужны.
15. VERIFIED (форк:.github/workflows/shaders.yml): полный пересбор `.vcs` — `fxc.exe` на `windows-latest` (16, 28, 36-44), `python scripts/shaders/vcscompile.py validate-inc` (24).
16. VERIFIED (`git diff --no-index --stat`, nillerusr → форк HEAD): графическая часть — см. резюме, п. 9; затронут и desktop-каталог `togl/linuxwin` — 6 файлов +28/−24.
17. LIKELY: архитектурно порт — «iOS как darwin с флагом IOS», рендер — двойная трансляция D3D9 → GLSL ES (ToGLES) → Metal (ANGLE). Нативного Metal-кода в форке нет: Metal используется только как слой `CAMetalLayer` для EGL-поверхности и как бэкенд ANGLE.
18. LIKELY: для нашей задачи (CS:S на движке того же происхождения) наработки форка — «комбинированный путь», отработанный авторами на Portal/Portal 2 (по их заявлениям — LIKELY): около 500 изменённых строк в графической части и wscript, остальное — скрипты сборки зависимостей и CI.

## 4. Применимые решения

Варианты Milestone 2.1 сопоставлены только по фактам этого источника; выбор не предрешён. Обозначения: A — ToGL на OpenGL; B — D3D9 → Metal (например, mtld3d); C — D3D9 → Vulkan (DXVK → MoltenVK); D — нативный Metal-рендерер; E — комбинированный (в частности, ToGLES поверх ANGLE/Metal — путь форка IHateNumber3). В поле «файлы проекта» перечислены предполагаемые места изменений; сами изменения в этом отчёте не вносились. Статус фактов в этом разделе: поля «Источник» и описания текущего кода в поле «Что изменить» — VERIFIED (ссылки на строки перепроверены по клонам и GitHub API), если не указано иное; поля «Задача», «Почему подходит», «Зависимости», «Риски», «Проверка», «Файлы проекта» — проектные предложения, а не факты источника; существование указанных файлов проекта проверено (VERIFIED, `Test-Path`/список каталогов).

| Вариант | Что есть в источнике | Что нужно проверить | Статус |
|---|---|---|---|
| A — togl на OpenGL | `--use-togl` по умолчанию вне win32 (wscript:303); GLSL `#version 120` (togl/linuxwin/glmgr.cpp:95-148); жёсткие `Error()` на desktop-расширения (togl/linuxwin/glentrypoints.cpp:383, 470, 484); `<GL/glx.h>` (46-48); CGL/NSOpenGL-клей (`glmgrcocoa.mm`:10-13, 30-33) | Наличие на iOS требуемого legacy OpenGL — в источнике не рассматривается | VERIFIED (факты); пригодность для iOS — LIKELY отрицательная |
| E, путь форка — togles поверх ANGLE/Metal | `--ios --togles --angle`; EGL на `CAMetalLayer`; таблица возможностей и 4 исправления рендера (вопрос 7) | Кадр Source на устройстве; актуальность ANGLE `chromium-7151_rev1`; цена двойной трансляции шейдеров | VERIFIED (существует); запуск на устройстве — заявление авторов (LIKELY, вопрос 7, п. 7); для CS:S на устройстве — UNKNOWN |
| B — D3D9 → Metal | Нативный путь D3D9 собирается на POSIX с патчем +627/−16 (PR #492); 94 метода `Dx9Device()->` (вопрос 3) | Совместимость заголовков библиотеки с `rendermechanism.h` и `locald3dtypes.h`; `HWND`, 64-битные `ULONG`/`HMODULE`; поверхность на `CAMetalLayer` | Осуществимость в принципе — VERIFIED (PR #492); на iOS — UNKNOWN (вне источника) |
| C — D3D9 → Vulkan → MoltenVK | Тот же PR #492: DXVK-native v3.1.1, WSI от SDL2 (`SDL_WINDOW_VULKAN`, `DXVK_WSI_DRIVER=SDL2`); автор заявляет 1004-1347 fps против 725 | Vulkan-загрузчик и MoltenVK на iOS; WSI SDL на iOS; PR не смержен | На Linux — VERIFIED как заявление автора; на iOS — UNKNOWN |
| D — нативный Metal | В дереве 0 упоминаний Metal API и EAGL (grep) | Всё: новый рендерер с реализацией ≥94 методов устройства и состояний конвейера | Отсутствует — VERIFIED |

### 4.1. ADOPT — схема сборки «iOS = darwin + флаг IOS» и toolchain
- Источник: форк:wscript:186-187, 258-277, 341-348, 396-418, 442-451; форк:scripts/waifulib/xcompile.py:31-50; форк:scripts/ios/package-ipa.sh:94-97.
- Файл/класс/функция: опции `--ios`, `--simulator`, `--angle`; класс `iOS` в `xcompile.py`; ветка `conf.env.IOS` в `check_deps`.
- Задача: воспроизводимая сборка движка и графических модулей (`materialsystem`, `shaderapidx9`, `stdshader_dx9`, `togl`) под iPhoneOS arm64.
- Почему подходит: это дерево — technical primary для Phase 1 iOS proof, «только как исследовательский baseline» (docs/ADR/0003-final-engine-selection.md:32-35); nillerusr master `9f9a2053` там же назначен engine fallback (36-39); docs/ADR/0006-ios-renderer-backend.md:7-9 фиксирует слинкованный графический граф для `hl2` и `cstrike` (в проекте; в этом отчёте не перепроверялось).
- Что изменить: привести к одному значению минимальную версию iOS — в форке 12.0 (xcompile.py:45, 50), в наших флагах 15.0 (ci/phase3-ios/build_engine_core.sh:30), фреймворки ANGLE заявляют 16.0 (ADR 0006:54-56); исключить `gl4es` (форк:wscript:448-449); аудит ветки darwin, из которой iOS наследует всё, кроме явно исключённого.
- Зависимости: Xcode (iPhoneOS SDK), waf, `SDL2.framework`, ANGLE (`libEGL`, `libGLESv2`), статические freetype2, jpeg, png, curl, z.
- Риски: `IOS` — флаг, а не отдельный `DEST_OS`; база отстаёт от nillerusr master на 3 коммита (вопрос 7, п. 1); `FRAMEWORK_OPENAL="OpenAL"` (форк:wscript:450) на iOS не проверен.
- Проверка: лог `waf configure` содержит `IOS`, `APPLE`, `TOGLES`, `ANGLE` и не содержит `OSX`; `lipo -info` и `vtool` показывают arm64 и целевую версию iOS; `ci/phase3-ios/verify_angle_assets.py` проходит.
- Файлы проекта: `ci/phase3-ios/build_engine_core.sh` (флаги 27-54), `.github/workflows/ios-phase3-bootstrap.yml`, `.github/workflows/ios-arm64-build.yml`, `docs/ADR/0004-ios-engine-build.md`.

### 4.2. ADOPT — контекст EGL поверх `CAMetalLayer`
- Источник: форк:appframework/sdlmgr.cpp:881-888, 940-1022, 2402-2418; загрузка библиотек — 654-661.
- Файл/класс/функция: ветка ANGLE в `CSDLMgr::CreateHiddenGameWindow`; `CSDLMgr::DisplayedSize`.
- Задача: рабочий контекст GLES3 на iOS и корректный пиксельный размер presented-кадра.
- Почему подходит: единственный путь в семействе, который авторы сообщают как работающий на устройстве (комментарий о запуске движка и цикле кадров через `eglSwapBuffers` в `CAMetalLayer` — форк:appframework/sdlmgr.cpp:903-904; LIKELY); Metal используется только как слой, движок не меняется.
- Что изменить: заменить `Msg("DIAG: ...")` на журналирование; ошибки `EGL_NO_DISPLAY`/`EGL_NO_CONTEXT` делать фатальными (сейчас только выводятся — 950-953, 958-961, 995-997, 1018-1021); порядок в начале работы проверен по коду и в изменении не нуждается: `surface` создаётся на строке 1012, а три вызова `SDL_GL_SwapWindow` (1103-1113) в ветке ANGLE заменены макросом на `eglSwapBuffers` (53-56).
- Зависимости: SDL2 с `SDL_Metal_CreateView`/`SDL_Metal_GetLayer` (в форке — 2.0.17), фреймворки ANGLE (`libEGL`, `libGLESv2`); слой `CAMetalLayer` создаёт SDL2 и отдаёт через `SDL_Metal_GetLayer` (1001-1004).
- Риски: привязка к поведению конкретной версии SDL (форк:2411-2416); создание вида должно идти на главном потоке; внешний пребилд ANGLE.
- Проверка: `eglMakeCurrent` возвращает true; в логе есть `glGetString(GL_VERSION)` и `GL_RENDERER`; `eglQuerySurface` даёт пиксельный размер landscape-экрана; кадр занимает весь экран.
- Файлы проекта: `ci/phase3-ios/EngineHost.cpp` (граница хоста: `CSSEngineHostStart`/`CSSEngineHostLastError`, EngineHost.h:9-11; 148 строк, работы с графикой нет — grep), `ci/phase3-ios/audit_togles_surface.py`, `ios/CSSourceIOS/AppDelegate.mm`, `docs/`.

### 4.3. ADOPT — таблица возможностей и исправления рендера для GLES/ANGLE
- Источник: форк:appframework/glmrendererinfo_ios.mm:99-116, 145, 160-208; форк:togles/linuxwin/glmgr_flush.inl:257-288, 610-629; форк:togles/linuxwin/glmgr.cpp:5023-5028; форк:togles/linuxwin/dx9asmtogl2.cpp:3929-3937.
- Файл/класс/функция: `GLMRendererInfoFields` (`m_hasGammaWrites`, `m_hasNativeClipVertexMode` и др.), `GLMContext::FlushDrawStates`, `GLMContext::DrawRangeElementsNonInline`, sRGB-суффикс транслятора.
- Задача: корректная гамма, отсутствие пустого кадра и правильные индексные примитивы на ANGLE.
- Почему подходит: каждое исправление привязано в коде к наблюдавшемуся дефекту с объяснением причины; для CS:S используются те же stdshaders.
- Что изменить: сверить флаги `m_hasOcclusionQuery`, `m_hasFramebufferBlit`, `m_hasBindableUniforms`, `m_hasUniformBuffers`, `m_hasPerfPackage1` (160-208) со строкой расширений конкретной сборки ANGLE.
- Зависимости: нет внешних.
- Риски: fake-sRGB — шейдерная эмуляция (цена и точность не измерялись); при обновлении ANGLE эмуляция base-vertex может стать лишней.
- Проверка: яркость скриншота тестовой сцены совпадает с desktop-рендером; нет чёрного кадра; отражения и вода (clip planes) без артефактов; замер fps.
- Файлы проекта: `ci/phase3-ios/audit_renderer_backend.py` (аудит флагов), `ci/phase3-ios/audit_togles_surface.py`, `docs/`; само дерево — `research/upstream/source-engine-ios-render-build` без изменений.

### 4.4. ADAPT — ToGLES как слой трансляции D3D9 → GLSL ES
- Источник: public/togles/linuxwin/glmgr.h:72; togles/linuxwin/dx9asmtogl2.cpp:3290; togles/linuxwin/glmgr.cpp:82-164; togles/linuxwin/glentrypoints.cpp:46-48, 309-320; togles/linuxwin/decompress.c (397 строк); materialsystem/shaderapidx9/vertexshaderdx8.cpp:3753-3785 (в форке — 3768-3770).
- Файл/класс/функция: `GLSL_VERSION`, преамбула GLSL, `GetOpenGLEntryPoints`, `DoStartupShaderPreloading`.
- Задача: перевод штатных `.vcs` CS:S в шейдеры, компилируемые на целевом GL.
- Почему подходит: транслируется готовый байткод, набор шейдеров менять не нужно; togles уже входит в наш слинкованный граф (ADR 0006:7-9).
- Что изменить: критичных для iOS мест в `glentrypoints.cpp` нет — `<GL/glx.h>` включается только под `_LINUX` без Android (46-48), glX-запрос расширений закомментирован (309-320); добавить `IOS`/`APPLE` в условия там, где ветвление идёт по `OSX`/`ANDROID`; решить, нужен ли на iOS прелодинг кэша шейдеров (в форке отключён).
- Зависимости: ANGLE либо иной провайдер GLES3, SDL2.
- Риски: двойная трансляция (D3D9 → GLSL ES → Metal) с неизвестной ценой; набор расширений ANGLE меняется от версии к версии; в `decompress.c` — код третьих лиц: исходный код Benjamin Dobell, © 2012 Matthäus G. Chajdas, в заголовке приведён текст лицензии MIT (decompress.c:4-22); при распространении сохранить уведомление.
- Проверка: журнал компиляции шейдеров без ошибок; все материалы карты CS:S отображаются; unit-тест трансляции контрольного набора `.vcs`.
- Файлы проекта: патчи в `ci/phase3-ios/` (по образцу `apply_phase3_patches.py`), `ci/phase3-ios/audit_togles_surface.py`, `docs/`.

### 4.5. ADAPT — платформенный слой: `IsIOS()`, `IsMobile()`, `APPLE` вместо `OSX`
- Источник: форк:public/tier0/platform.h:113, 166, 276, 282-286; форк:mathlib/sse.cpp:395; nillerusr: public/tier0/platform.h:112-114, 158-175, 275-277.
- Файл/класс/функция: `IsOSX()`, `IsPosix()`, `IsAndroid()`, `IsMobile()`, `IsIOS()`; выбор `__sincosf`/`sincosf` в mathlib/sse.cpp.
- Задача: единая классификация «Apple» и «iOS» для 52 вызовов `IsOSX()` и 464 условий с `OSX` в дереве (вопрос 5, п. 6).
- Почему подходит: устраняет класс ошибок из issue #475 (ложный `IsOSX()` в модулях game-кода) на iOS по построению — там `OSX` не определяется.
- Что изменить: форк меняет platform.h точечно (+14/−5); нужен полный проход по местам `OSX`/`IsOSX()` с решением по каждому.
- Зависимости: нет внешних.
- Риски: среди 26 вызовов `IsOSX()` в materialsystem могут быть ветки, нужные на iOS как «Apple», а не только как «macOS».
- Проверка: тест-аудит по образцу `ci/phase3-ios/audit_renderer_backend.py` падает при появлении `#ifdef OSX` в общем коде без явного решения; game-модули собираются с ожидаемыми макросами.
- Файлы проекта: патчи в `ci/phase3-ios/`, новый тест в `ci/phase3-ios/` (через `test_run_unit_tests.py`), `docs/`.

### 4.6. ADAPT — обработка ошибок togl: `DXABSTRACT_BREAK_ON_ERROR()` → журналируемый откат
- Источник: public/togl/linuxwin/dxabstract_types.h:78; togles/linuxwin/dxabstract.cpp:5750-5764 (54 вхождения в файле); issue #475 и PR #492 (gh api).
- Файл/класс/функция: макрос `DXABSTRACT_BREAK_ON_ERROR()`, заглушки `IDirect3DDevice9::SetTransform`, `SetTextureStageState`.
- Задача: не реализованные в togl вызовы не должны останавливать процесс на устройстве.
- Почему подходит: та же причина уже даёт SIGTRAP на Apple Silicon (#475, раздел 2: 53 вхождения по подсчёту автора, обходной путь — «Worked around it by commenting out all `DXABSTRACT_BREAK_ON_ERROR()` lines»), а PR #492 в `winutils.cpp` убирает `DebuggerBreak()` для пути D3D9, оставляя его только для ToGL (патч: `#ifndef DXVK` вокруг `DebuggerBreak()`); на устройстве без подключённого отладчика такая остановка — падение процесса.
- Что изменить: в release макрос журналирует имя метода и возвращает управление; в debug остановка сохраняется.
- Зависимости: нет внешних.
- Риски: заглушки маскируют отсутствующую функциональность — нужен счётчик вызовов в логе.
- Проверка: вызов `SetTransform` в release не останавливает процесс; счётчик заглушек выводится в лог; старт на устройстве без SIGTRAP.
- Файлы проекта: патч в `ci/phase3-ios/` (по образцу `patch_ios_fatal_error_markers.py`), тест в `ci/phase3-ios/`, `docs/`.

### 4.7. ADAPT — нативный путь D3D9 вне Windows (для вариантов B и C)
- Источник: PR #492 (gh api: 20 файлов +627/−16; `public/togl/dxvk_d3d9.h`, `shaderapidx9/dxvk_d3dx9.cpp`); public/togl/rendermechanism.h:57-69; вопрос 3.
- Файл/класс/функция: переключатель `rendermechanism.h`; `winutils` через SDL; 11 условий `#if POSIX` → `#if defined(DX_TO_GL_ABSTRACTION)` в shaderapidx8.cpp; D3DX-помощники.
- Задача: собрать `shaderapidx9` без `DX_TO_GL_ABSTRACTION` на iOS, чтобы устройство D3D9 предоставила библиотека Metal (B) либо Vulkan (C).
- Почему подходит: сборка на Linux доказала, что Win32-специфика shaderapidx9 мала (вопрос 3, п. 8); наш граф строится тем же waf.
- Что изменить: вместо заголовков DXVK — заголовки выбранной библиотеки с совместимыми typedef (`HWND`, `ULONG`, `HMODULE`); поверхность устройства — на `CAMetalLayer`; `IsPlatformOpenGL()` = false.
- Зависимости: mtld3d (`libd3d9metal.a`) либо DXVK-native + MoltenVK + загрузчик Vulkan — вне этого отчёта (отчёты A, C1, C2).
- Риски: PR не смержен (открыт 2026-11-07); расхождения типов на 64-битном POSIX подтверждены самим PR: `ULONG` и `HMODULE` из заголовков DXVK переименовываются при включении, потому что typedef движка отличаются (текст PR; патч `public/togl/dxvk_d3d9.h`); макросы `strncpy=use_Q_strncpy_instead` и `_snprintf=use_Q_snprintf_instead` ломают `<cstring>` из заголовков DXVK — PR удаляет их в `materialsystem/wscript` и `materialsystem/shaderapidx9/wscript` (для другой библиотеки D3D9 — UNKNOWN); 11 условий `#if POSIX` → `#if defined(DX_TO_GL_ABSTRACTION)` в shaderapidx8.cpp относятся к `AddRef`/`Release` с дополнительными аргументами dxabstract; среди 94 методов `Dx9Device()->` есть ToGL-специфичные — проверить, что они закрыты `DX_TO_GL_ABSTRACTION` (на Windows путь собирается — LIKELY закрыты).
- Проверка: аналог `waf configure --use-dxvk` для iOS проходит; `shaderapidx9` линкуется без `togl`; smoke-тест устройства (отчёт A, п. 4.7).
- Файлы проекта: патчи в `ci/phase3-ios/`, `ci/phase3-ios/build_engine_core.sh` (набор макросов), `.github/workflows/`, `docs/ADR/0006-ios-renderer-backend.md` (пересмотр решения).

### 4.8. ADAPT — touch-ввод из исходников движка
- Источник: game/client/touch.cpp (1231 строк), game/client/touch.h (249 строк), inputsystem/touch_sdl.cpp (98 строк); PR #503 правит touch.cpp (+4/−1) и touch_sdl.cpp (+8/−2).
- Файл/класс/функция: `ETouchButtonType`, `CTouchButton`, `CTouchPanel`, `CTouchControls` (touch.h:32-160).
- Задача: виртуальные кнопки и джойстики для CS:S (приоритет проекта 9).
- Почему подходит: уже встроено в клиент движка и VGUI, отдельный оверлей не нужен.
- Что изменить: раскладка под CS:S (покупка, смена оружия, прицел), пользовательская настройка, учёт safe area, связь с `ios/CSSourceIOS` и `EngineHost`.
- Зависимости: SDL2 (touch-события), VGUI.
- Риски: содержимое файлов в этом проходе не читалось (только размеры и объявления классов) — рассчитаны ли они на landscape и Retina, UNKNOWN; PR #503 не смержен.
- Проверка: unit-тест конфигурации раскладки; на устройстве — матч с ботами полностью через touch.
- Файлы проекта: `ios/CSSourceIOS/AppDelegate.mm`, `ci/phase3-ios/EngineHost.cpp`, `docs/`.

### 4.9. ADAPT — сборка зависимостей и упаковка
- Источник: форк:scripts/ios/build-deps.sh:3-21, 117-145; форк:scripts/ios/fetch-angle.sh:16-18, 38-43; форк:scripts/ios/package-ipa.sh:16, 92-98.
- Файл/класс/функция: `scripts/ios/ios.toolchain.cmake`, статические библиотеки в `lib/darwin/aarch64/`, ad-hoc codesign.
- Задача: воспроизводимые зависимости (SDL2, freetype2, libpng, libjpeg, libcurl, zlib, ANGLE) и пакет `.app`.
- Почему подходит: всё, кроме ANGLE, собирается из закреплённых исходников `thirdparty`; архивы ANGLE уже проверяются в проекте (ADR 0006:78-84).
- Что изменить: обновить curl 7.79.0 и SDL 2.0.17; заменить `FRAMEWORK_OPENAL="OpenAL"` на поддерживаемый аудиопуть; закрепить хеши архивов ANGLE.
- Зависимости: cmake, `ios.toolchain.cmake`, исходники thirdparty, доступ к релизам `kivy/angle-builder`.
- Риски: внешний пребилд ANGLE без исходников; minimum iOS 16.0 у фреймворков против 12.0 у флагов (ADR 0006:54-56); ad-hoc подпись годится только для устройства разработчика.
- Проверка: `ci/phase3-ios/verify_angle_assets.py` и `test_ios_angle_bundle_load.py` проходят; пакет собирается в CI на runner macOS (в форке — `macos-15`, ios-build.yml:25).
- Файлы проекта: `ci/phase3-ios/` (скрипты зависимостей), `.github/workflows/ios-phase3-bootstrap.yml`, `ios/CSSourceIOS/Info.plist`, `ios/CSSourceIOS.xcodeproj/project.pbxproj`.

### 4.10. REIMPLEMENT — хост-приложение и владелец графического контекста
- Источник: форк:appframework/sdlmgr.cpp:897-909, 654-661; форк:launcher_main/wscript:31-33 (`SDL_uikit_main.c`, `ios/Launchdiag.m`).
- Файл/класс/функция: точка входа `SDL_uikit_main.c`, `CSDLMgr`; наш `ios/CSSourceIOS/AppDelegate.mm` (`CSSEngineHostStart`, строка 34) и `ci/phase3-ios/EngineHost.cpp` (граница хоста — ADR 0006:57-58; 148 строк, окно и слой не создаёт — grep).
- Задача: жизненный цикл iOS (фон, ориентация, safe area, memory warning) и единый владелец `CAMetalLayer`/устройства независимо от выбранного варианта.
- Почему подходит: в форке контекст создаётся внутри движка через `dlopen` и глобальное состояние; переносить это не нужно — нужен собственный контракт «хост даёт слой и устройство» (также отчёт A, п. 4.2 и 4.5).
- Что изменить: вынести создание слоя и показ кадра из `sdlmgr.cpp` в хост; для ToGLES передавать EGL-поверхность, для B и D — `CAMetalLayer`.
- Зависимости: UIKit, CoreAnimation, Metal (для B и D), SDL2.
- Риски: ADR 0006:85-86 — работа штатного `CSDLMgr` с UIKit lifecycle не подтверждена; создание вида вне главного потока.
- Проверка: возврат из фона без потери контекста; смена ориентации; `ci/phase3-ios/test_ios_unattended.py` и ручной прогон на устройстве.
- Файлы проекта: `ios/CSSourceIOS/AppDelegate.h`, `ios/CSSourceIOS/AppDelegate.mm`, `ios/CSSourceIOS/main.mm`, `ios/CSSourceIOS/Info.plist`, `ci/phase3-ios/EngineHost.cpp`, `ci/phase3-ios/EngineHost.h`.

### 4.11. REIMPLEMENT — диагностика, smoke-тест и замеры производительности
- Источник: `Msg("DIAG: ...")` в форк:appframework/sdlmgr.cpp:889-1118; вывод возможностей в glmrendererinfo_ios.mm:118; сообщения об ошибках из issues #475, #480; заявление о fps в PR #492.
- Файл/класс/функция: этапы `CreateHiddenGameWindow`; лог флагов рендерера.
- Задача: сравнимые между вариантами A-E данные — версия GL или Metal, расширения, таблица возможностей, ошибки компиляции шейдеров, fps.
- Почему подходит: измерений для iOS в источнике нет; диагностика форка — неотструктурированные `Msg`.
- Что изменить: структурированный журнал рендера; тест «цвет пикселя после Clear и тестового треугольника»; сценарий замера (карта CS:S, фиксированный маршрут).
- Зависимости: нет внешних; устройство iPhone.
- Риски: соответствие конкретному GLES profile/extension set симулятора не доказано (ADR 0006:36-38); для симулятора нужна отдельная сборка `--ios --simulator` (ADR 0006:95-96).
- Проверка: один лог-файл отвечает на все вопросы сравнения; два прогона замера укладываются в заданный разброс.
- Файлы проекта: `ci/phase3-ios/audit_renderer_backend.py`, `ci/phase3-ios/audit_togles_surface.py`, `ci/phase3-ios/check_simulator_runtime.py`, новый тест в `ci/phase3-ios/`, `.github/workflows/ios-milestone1b-renderer.yml`, `docs/MILESTONE_1B_RENDERER_BRINGUP.md`.

### 4.12. REIMPLEMENT — ограничения iOS: память и `alloca` в IVP
- Источник: wscript:252-259 (`NO_HOOK_MALLOC`); issue #466 (gh api: зависимость от `malloc_usable_size`), #481 (gh api: в комментарии LP222222 — ошибки «use of undeclared identifier 'alloca'» в ivp_great_matrix.cxx:2139 и ivp_friction.cxx:823), #475 (раздел 4 — «SIGBUS in vphysics qhull during BSP collision (still stuck)»).
- Файл/класс/функция: аллокатор tier0; субмодуль `ivp` (nillerusr/source-physics).
- Задача: стабильность на устройстве — отсутствие падений в физике на ARM64 и убийства процесса по памяти при загрузке карт CS:S.
- Почему подходит: в источнике нет ни исправления, ни лимитов для iOS — переносить нечего, нужен собственный патч субмодуля и бюджет памяти.
- Что изменить: заменить `alloca` в двух файлах IVP на безопасный для ARM вариант (по мотивам gist 0blu, ссылка в комментарии к #481; содержимое gist не проверялось — UNKNOWN); проверить реализацию `malloc_usable_size` для iOS; задать бюджет текстур и звука под лимиты jetsam.
- Зависимости: субмодуль `ivp` (сейчас не инициализирован).
- Риски: изменение физики без тестов регрессии; сторонний gist.
- Проверка: сборка `vphysics` для arm64-ios без ошибки «alloca undeclared»; тест на SIGBUS в qhull (issue #475, п. 4); длительная сессия на устройстве.
- Файлы проекта: патч субмодуля в `ci/phase3-ios/` (по образцу `patch_*.py`), тест в `ci/phase3-ios/`, `docs/`.

### 4.13. REJECT — desktop-`togl` (вариант A) и `--togles` без ANGLE как основной путь
- Причина (VERIFIED): togl рассчитан на desktop OpenGL 2.1 — `#version 120` (togl/linuxwin/glmgr.cpp:95-148), безусловные `Error()` на fence/sync, S3TC и sRGB-расширения (togl/linuxwin/glentrypoints.cpp:383, 470, 484), `<GL/glx.h>` (46-48), CGL/NSOpenGL-клей `GetCGLContextFromNSGL` (togl/linuxwin/glmgrcocoa.mm:10-13, 30-33); в дереве нет ни EAGL, ни Metal (grep). Ветка «системный OpenGL ES» в форке (sdlmgr.cpp:574-578, 933-939) — вторая и менее проверенная: все исправления V0ID описаны для ANGLE (glmrendererinfo_ios.mm:99-115).
- Что сохранить как справку: desktop-путь togl — эталон картинки для сравнения; PR #503 использует `--togles` без ANGLE, и его проба ожидает падения конфигурации — подтверждение, что эта конфигурация в upstream не собирается.

### 4.14. REJECT — gl4es и компиляция HLSL в рантайме
- Причина (VERIFIED): gl4es — ветка ANDROID (appframework/sdlmgr.cpp:628-655) и `conf.check(lib='gl4es')` при `!TOGLES` (форк:wscript:448-449), лишний слой трансляции; отчёт A фиксирует «слишком тёмный образ» на этом пути (report-A.md, раздел 1, п. 11-12). `D3DXCompileShader` (объявление public/togl/linuxwin/dxabstract.h:1410-1420, в togles — те же строки) вне X360 не вызывается (вопрос 2, п. 9), в PR #492 возвращает `E_NOTIMPL` после `Warning()` (патч dxvk_d3dx9.cpp) — в рантайме он не нужен.
- Что сохранить как справку: `DYNAMIC_SHADER_COMPILE` и `REMOTE_DYNAMIC_SHADER_COMPILE` — только как инструмент отладки шейдеров.

### 4.15. REJECT — PR #503 и PR #492 в неизменном виде; готовые бинарные библиотеки
- Причина (VERIFIED): PR #503 — тело пустое, шаг `waf configure` помечен «expected to fail», из графического только `MetalView.swift` (28 строк); PR #492 нацелен на Linux и Vulkan (сборка DXVK через meson в `dxvk-x86_64/`), не смержен; `nillerusr/source-engine-libs` содержит только `android` и `win32` (`pushed_at` 2022-09-17).
- Что сохранить как справку: структуру `ios/SourceEngineIOS.xcodeproj` и мост ввода из #503; `dxvk_d3dx9.cpp` и приём с 11 условиями из #492 (см. 4.7).

## 5. Открытые вопросы

1. UNKNOWN: работает ли CS:S на устройстве по пути форка. Сборка `cstrike` в нашем проекте зафиксирована документацией (docs/ADR/0006-ios-renderer-backend.md:7-9, run `50280717009`), но кадр, отрисованный Source, там же назван неподтверждённым (строки 5-6); в самом форке CI собирает только `portal`/`portal2` (ios-build.yml:10-17).
2. UNKNOWN: какой коммит ANGLE скрывается за тегом `chromium-7151_rev1` и каков набор возможностей его Metal-бэкенда на iOS; исходников и сборки ANGLE в форке нет (fetch-angle.sh:16-18); расхождение минимальной версии iOS (16.0 против 12.0 — ADR 0006:54-56) требует решения.
3. UNKNOWN: совместимость заголовочного набора mtld3d (вариант B) с `rendermechanism.h`, `locald3dtypes.h` и 94 методами `Dx9Device()->`, а также с POSIX-typedef движка (`HWND`, `ULONG`, `HMODULE`) — вне этого источника (отчёты A, C1, C2).
4. UNKNOWN: работоспособность DXVK-native + MoltenVK на iOS (вариант C) и поддержка Vulkan-WSI в SDL на iOS; PR #492 проверялся только на Linux.
5. UNKNOWN: состояние IVP на ARM64 (issue #481, `alloca`); субмодуль `ivp` локально не инициализирован, исправлений в master не найдено.
6. UNKNOWN: существуют ли исправления issue #475, #480 в открытых PR — их названия с этими issue не сверялись; последний коммит nillerusr master — `9f9a2053` от 2026-11-21 (`git log`), более поздних нет.
7. UNKNOWN: аудио на iOS — nillerusr и форк задают `FRAMEWORK_OPENAL="OpenAL"` для darwin (wscript:386-402; форк:wscript:450); доступность OpenAL на iOS не проверялась.
8. UNKNOWN: зависимость движка от `malloc_usable_size` (issue #466, наблюдение на OpenBSD) и поведение аллокатора с `NO_HOOK_MALLOC` на iOS.
9. UNKNOWN: VPK, filesystem, datacache и потоковый ввод-вывод для iOS не исследовались — сделан только подсчёт Win32-зависимостей (вопрос 5, п. 5); содержимое `game/client/touch.cpp` не читалось (п. 4.8).
10. UNKNOWN: производительность на iPhone для всех вариантов — измерений для iOS в источнике нет; единственные числа (725 против 1004-1347 fps) — заявление автора PR #492 по Linux.
11. Метаданные (VERIFIED, не препятствие для технического анализа): форк IHateNumber3 — самостоятельный репозиторий с license `NOASSERTION`; его CI инжектирует VScript-файлы, названные в комментариях «leaked», из `3kh0/portal-2` (ios-build.yml:44-50). Для CS:S эти файлы не нужны и как источник кода не рассматриваются; вопрос происхождения game-кода CS:S остаётся отдельным gate проекта (docs/ADR/0003-final-engine-selection.md:49-52).
