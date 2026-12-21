# Отчёт D — независимый аудит графической подсистемы CS:S iOS (read-only)

Дата: 2026-12-19.
Роль: «Research D», только чтение. Сборок, тестов, установок, клонов и state-changing git-команд не выполнялось.

| Объект | Ревизия |
|---|---|
| Наш репозиторий `<project-root>` | HEAD `af93129cba049e81e915587db03190cfe111cd37` (2026-12-19) |
| Pinned upstream `research/upstream/source-engine-ios-render-build` (IHateNumber3/source-engine-ios-render-build) | HEAD `efda7d36c57215bcb0f1e676341e77c448b91a90`, ветка `portal2`, detached, 1097 коммитов |
| Клон сравнения `research/upstream/nillerusr-source-engine` | HEAD `9f9a2053b7a449ec8389c3eeaad693aa113396ec` |

Состояние рабочего дерева pinned-клона (VERIFIED, `git status`): не чистое — ` M game/shared/baseentity_shared.cpp` (след `patch_vscript_guard.py`) и `?? game/server/spawn_helper_nut.h` (след `generate_spawn_helper_header.py`). Остальные CI-патчи, включая `patch_ios_angle_bundle_load.py`, НЕ применены; нижеприведённые номера строк `sdlmgr.cpp` относятся к нетронутому upstream-файлу.

Обозначения путей: `UP/…` — `research/upstream/source-engine-ios-render-build/…` (pinned); `CI/…` — `ci/phase3-ios/…`; `WF/…` — `.github/workflows/…`; `docs/…` — `docs/…` нашего репозитория.
Статусы фактов: VERIFIED (прочитано, с путём и строками) / LIKELY / UNKNOWN. Идентификаторы run взяты из `docs/` и независимо не проверялись — помечены как «заявлено в docs».

## 1. Резюме

1. На iOS собирается вариант A («ToGL / OpenGL compatibility»): desktop-путь DX8/DX9 `materialsystem/shaderapidx9` плюс транслятор ToGLES (`togles/linuxwin`), который эмулирует `IDirect3D9`/`IDirect3DDevice9` поверх OpenGL ES 3 через ANGLE с Metal-бэкендом. VERIFIED: `UP/wscript:46-98`, `:508-511`; `UP/scripts/ios/package-ipa.sh:94-98` (`--ios --togles --angle`).
2. Код цепочки present полностью присутствует и компилируется на iOS: `SetMode → CreateDevice → GLMContext` и `SwapBuffers → CShaderDeviceDx8::Present → IDirect3DDevice9::Present → GLMContext::Present → CSDLMgr::ShowPixels → eglSwapBuffers` (VERIFIED, раздел Q3).
3. Реально реализованы для iOS: окно/EGL-контекст в `CSDLMgr` (`sdlmgr.cpp`, IOS/ANGLE-ветки) и `GLMDisplayDB` (`glmrendererinfo_ios.mm`, 768 строк, 12 методов). VERIFIED.
4. Ни один кадр Source не отрисован. Заявлено в docs: в Simulator (run `50409997806`) `materials->SetMode()` вернул `true`, далее `Error()` в `SetupStartupGraphic()` на отсутствии фоновой картинки; `CEngineAPI::MainLoop()` не достигнут; физическое устройство BLOCKED. Код точки останова VERIFIED: `UP/engine/sys_getmodes.cpp:815`, `:828`.
5. Заглушки в составе iOS-сборки: `UP/materialsystem/shaderapidx9/winutils.cpp` — `IsIconic` всегда `false`, `GetInstalledRAM` всегда 2047 MB, `ClientToScreen`/`GetCurrentThread`/`SetThreadAffinityMask` — пустышки с `DebuggerBreak()`. VERIFIED: `winutils.cpp:14-86`. Вне сборки: `asanstubs.cpp`, `shaderapiempty`, `stubd3ddevice.h`.
6. Desktop-унаследованное: весь dx8-набор `shaderapidx9` (ветки `IsX360()`/`IsWindows()`/`_WIN32` мертвы), `InvokeCreateDevice` с ретраем `Sleep(1000)` и fallback на `D3DSWAPEFFECT_COPY`, `CheckDeviceLost`, blit-блок `#ifdef OSX` в `ShowPixels`, desktop-ToGL `togl/` (не собирается), `glmgrcocoa.mm` (исключён). VERIFIED.
7. Форк против nillerusr: с общей базы `29985681` (2023-12-30) nillerusr не изменил ни одного файла в графических путях, все 53 изменённых файла графических путей — работа форка (VERIFIED, `git diff --numstat 29985681..HEAD` в обоих клонах).
8. CI-скрипты аудита статические: `audit_renderer_backend.py` и `audit_togles_surface.py` проверяют ревизии, наличие файлов и строки; в их JSON жёстко зашиты `runtime_build_verified=False` и `indirect_virtual_calls_fully_audited=False`. VERIFIED. Это согласуется с историческое задание M2.1–M3 (вне публичного дерева).
9. Главные неизвестные до первого кадра: трансляция DX9-шейдеров (`dx9asmtogl2.cpp`) в GLSL ES 3.0 на ANGLE, sRGB/HDR/MSAA, поведение `m_nSystemFramebufferID`, производительность эмуляции, корректность drawable на устройстве (ориентация, Retina, `CAMetalLayer`).
10. Все run-результаты (47 целей, 282 теста, Simulator-стадии) — «заявлено в docs», локально не воспроизводились; код, с которым они соотносятся, подтверждает только возможность сборки и линковки.

## 2. Сводка аудита — классификация компонентов

Классы: РЕАЛЬНАЯ реализация / ЗАГЛУШКА / ТОЛЬКО РАДИ ЛИНКОВКИ / DESKTOP-УНАСЛЕДОВАНО / НЕСОВМЕСТИМО С iOS. Пути — относительно `UP/`, если не указано иное.

| Компонент | Файлы | Класс | Доказательство | Что делать при реворке |
|---|---|---|---|---|
| Выбор ShaderAPI | `launcher/launcher.cpp:803-810`, `:1327-1332`; `wscript:46-98`, `:508-511` | РЕАЛЬНАЯ | грузится `shaderapidx9`; при `-noshaderapi` — `shaderapiempty`, которого нет в `projects['game']` (`wscript:69`); POSIX вырезает `-dxlevel`, `+mat_hdr_level`, `+mat_dxlevel` | сделать выбор бэкенда явной опцией iOS-профиля, а не флагами командной строки |
| Окно/EGL/контекст `CSDLMgr` (IOS+ANGLE) | `appframework/sdlmgr.cpp:859-1113`, `:880-886`, `:941-1013` | РЕАЛЬНАЯ | флаги `SDL_WINDOW_HIDDEN`, `SDL_WINDOW_METAL`, `SDL_WINDOW_ALLOW_HIGHDPI`, `SDL_WINDOW_OPENGL`; `EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE`; ES3-конфиг и контекст; `SDL_Metal_CreateView` → `eglCreateWindowSurface` | проверить на устройстве размеры drawable, ориентацию, потери контекста |
| Present через SDL-макрос | `appframework/sdlmgr.cpp:53-56`, `:1415-1703` (`:1483`, `:1681`) | РЕАЛЬНАЯ | `SDL_GL_SwapWindow(x)` → `eglSwapBuffers(native_display, surface)`; blit-блок `#ifdef OSX` (`:1494-1668`) не компилируется | измерить интервал свопа; контролировать `eglSwapInterval` |
| Размеры экрана | `appframework/sdlmgr.cpp:2369-2382`, `:2406-2418` | РЕАЛЬНАЯ | `IOS_GetScreenPixelSize` вместо портретного ответа SDL; `eglQuerySurface` как источник размера `CAMetalLayer` | авто-тест «1:1 blit» на Retina |
| `GLMDisplayDB` iOS | `appframework/glmrendererinfo_ios.mm:431-654`; `appframework/wscript:30-31` | РЕАЛЬНАЯ | 12 методов `GLMDisplayDB::` (`PopulateRenderers` … `Dump`) | сверить список режимов с реальным устройством |
| `asanstubs.cpp` | `togles/linuxwin/asanstubs.cpp`; `togles/wscript:39-40` | ЗАГЛУШКА (в iOS-сборке отсутствует) | комментарий: пустые тела `GLMDisplayDB::`; на iOS заменены `glmrendererinfo_ios.mm` | не трогать |
| ToGLES: эмуляция D3D9 | `togles/linuxwin/dxabstract.cpp:195`→`:6795`, `:1733-1808`, `:2320-2399`, `:2932-2958` | РЕАЛЬНАЯ / DESKTOP-УНАСЛЕДОВАНО | `Direct3DCreate9` → `IDirect3D9`; `CreateDevice` → `GLMContext`; `Present` → `m_ctx->Present` | профилировать; собирать статистику unsupported-путей |
| ToGLES: транслятор шейдеров | `togles/linuxwin/dx9asmtogl2.cpp` (+10/−6 от форка) | РЕАЛЬНАЯ / DESKTOP-УНАСЛЕДОВАНО | компилируется (`togles/wscript:21`); выполнение на iOS UNKNOWN | тест на реальных `.vcs` CS:S |
| ToGLES: GLM-ресурсы | `glmgr.cpp`, `glmgrbasics.cpp`, `cglm*.cpp`, `glmgr_flush.inl` (+62/−3) | РЕАЛЬНАЯ / DESKTOP-УНАСЛЕДОВАНО | `m_nSystemFramebufferID` (`glmgr.cpp:2831,2851,2868`); base-vertex эмуляция ANGLE (`glmgr.cpp:5022-5030`) | ревизия допущений desktop GL (FBO/PBO/sync) |
| `glmgrcocoa.mm` | `togles/wscript:36-37` | НЕСОВМЕСТИМО С iOS (исключён) | условие `darwin and not IOS` | — |
| Desktop ToGL `togl/` | `wscript:508-511`, `:705-708` | DESKTOP-УНАСЛЕДОВАНО (не собирается при TOGLES) | `--use-togl` даёт `togles` на не-Windows; оба дают `libtogl` (`PROJECT_NAME='togl'`) | только референс для вариантов C/D |
| `shaderapidx9` dx8-набор | `materialsystem/shaderapidx9/wscript:30-48`, `:56-57`, `:70` | РЕАЛЬНАЯ / DESKTOP-УНАСЛЕДОВАНО | 15 cpp + `memoverride.cpp` + `winutils.cpp`; ветки X360/Win32 мертвы; линкуется с `togl` | слой, заменяемый в вариантах B/D |
| `winutils.cpp` | `materialsystem/shaderapidx9/winutils.cpp:14-86` | ЗАГЛУШКА / ТОЛЬКО РАДИ ЛИНКОВКИ | `GetInstalledRAM`=2047 (`:16`, `:38`), `IsIconic`=false (`:64-69`), `Sleep`→`DebuggerBreak` (`:58-62`) | заменить на iOS-реализации (`NSProcessInfo`/`UIScreen`) |
| dx10/async/wmi/recording/textureheap/xbox | `materialsystem/shaderapidx9/{meshdx10,shaderapidx10,shaderdevicedx10,shadershadowdx10,inputlayoutdx10,gpubufferallocator,d3d_async,wmi,recording,textureheap}.cpp`, `xbox/` | НЕСОВМЕСТИМО / не участвует | вне списка `wscript`; `wmi.cpp`, `recording.cpp` только `win32 and not GL` (`:50-54`) | `d3d_async.cpp` — кандидат для варианта B |
| `stubd3ddevice.h`, `ENABLE_NULLREF_DEVICE_SUPPORT` | `materialsystem/shaderapidx9/shaderapidx8.cpp:100-103`, `:1802`, `:1956`, `:2071` | ЗАГЛУШКА (не активна) | `#define STUBD3D` закомментирован; define не задаётся ни одним wscript | `-nulldevice` как headless-режим для CI |
| `shaderapiempty` | `wscript:69` (закомментирован), `:136` | ЗАГЛУШКА (не собирается в game) | присутствует только в `projects['dedicated']` | кандидат для headless-тестов |
| Ядро `materialsystem` | `cmaterialsystem.cpp:580-597`, `:4203-4208`; `cmatrendercontext.cpp:1551-1555`; `shadersystem.cpp:298-357`, `:494-545` | РЕАЛЬНАЯ (платформо-независимая) | `CreateShaderAPI`, `SwapBuffers`, `LoadAllShaderDLLs` | сохранить |
| `stdshader_dx9` | `materialsystem/stdshaders/wscript` | РЕАЛЬНАЯ; выполнение UNKNOWN | загружается только через `gameinfo.txt`; fixture `CI/fixtures/hl2/gameinfo.txt` без shader-записей | нужен реальный `gameinfo.txt` CS:S |
| `engine/gl_*.cpp` (11 единиц) | `engine/wscript:50-52`, `:266-273`; `gl_screen.cpp:212-315`, `gl_shader.cpp:100-104` | РЕАЛЬНАЯ / DESKTOP-УНАСЛЕДОВАНО (имена GL-эпохи, вызывают materialsystem) | набор идентичен nillerusr (11 файлов) | — |
| Стартовый фон | `engine/sys_getmodes.cpp:782-831`, `:856-866` | РЕАЛЬНАЯ (требует контент) | `Error("Can't find background image …")` (`:815`, `:828`) | fallback-фон без контента |
| `video_services` (`video/`) | `wscript:46-98` (включён дважды) | UNKNOWN | вне объёма данного аудита | проверить отдельно |
| CI-аудиты | `CI/audit_renderer_backend.py`, `CI/audit_togles_surface.py`, `CI/verify_angle_assets.py`, `CI/check_simulator_runtime.py` | РЕАЛЬНАЯ (статические и маркерные проверки) | `runtime_build_verified=False`, `indirect_virtual_calls_fully_audited=False` зашиты в вывод | дополнить pixel-readback gate |

## 3. Ответы на вопросы

### Q1. Состав iOS-сборки

Цели и опции waf (VERIFIED, `UP/wscript`):
- `projects['game']` (`:46-98`): `appframework`, `materialsystem`, `shaderapidx9`, `shaderlib`, `stdshaders`, `studiorender`, `vguimatsurface`, `vgui2/matsys_controls`, `vgui_surfacelib`, `video` (дважды), `vscript` (`:97`, безусловно — удаляется `patch_waf_missing_vscript.py`).
- `:508-511` и `:705-708`: при `TOGLES` добавляется `togles`, иначе `togl`. Опции: `--use-togl` (по умолчанию на не-win32), `--build-games` (по умолчанию `hl2`, `:325`), `--togles` (`:334`), `--ios` (`:341`), `--simulator` (`:344`), `--angle` (`:347`).
- iOS-configure: `:411-418` (UIKit, CFNetwork, SDL2, `FRAMEWORK_OPENGLES="libEGL"` при ANGLE, иначе `"OpenGLES"`), `:442-451` (freetype2/jpeg/png/curl/z, проверка `gl4es` только когда не TOGLES, OpenAL, CoreFoundation), `:668-669` (`LIBDIR=BINDIR=PREFIX` на iOS).
- Toolchain: `UP/scripts/waifulib/xcompile.py:31-57` — `--target=aarch64-apple-ios[-simulator]`, `-mios-version-min=12.0`, SDK `iphoneos`/`iphonesimulator`.
- Defines iOS-профиля: `DX_TO_GL_ABSTRACTION`, `GL_GLEXT_PROTOTYPES`, `TOGLES`, `ANGLE`, `USE_SDL`, `IOS`, `APPLE`, `POSIX`; `OSX` не определяется (VERIFIED по configure-блокам `wscript`, `togles/wscript:15-17`, `materialsystem/shaderapidx9/wscript:15-26`; `USE_ACTUAL_DX` — только `win32 and not GL`).

Профили игр (VERIFIED): `UP/game/client/wscript:14-24` и `UP/game/server/wscript:12-19` — `cstrike`: `client_base.vpc` + `client_cstrike.vpc`; `server_base.vpc` + `server_cstrike.vpc` + `nav_mesh.vpc`. Client-defines берутся из vpc минус `PROTECTED_THINGS_ENABLE`, плюс `DISABLE_STEAM=1`; `in_touch.cpp` всегда.

Графические единицы в iOS-сборке:
- `togles/wscript:20-40`: 11 единиц (`dx9asmtogl2.cpp`, `dxabstract.cpp`, `glentrypoints.cpp`, `glmgr.cpp`, `glmgrbasics.cpp`, `cglmtex.cpp`, `cglmfbo.cpp`, `cglmprogram.cpp`, `cglmbuffer.cpp`, `cglmquery.cpp`, `decompress.c`); `glmgrcocoa.mm` — только `darwin and not IOS` (`:36-37`); `asanstubs.cpp` на iOS исключён (`:39-40`). Оба каталога `togl/` и `togles/` именуют продукт `togl` (`PROJECT_NAME='togl'`, `togles/wscript:8`).
- `materialsystem/shaderapidx9/wscript:30-48`: `colorformatdx8`, `hardwareconfig`, `meshbase`, `meshdx8`, `shaderapidx8`, `shaderdevicebase`, `shaderapibase`, `shaderdevicedx8`, `shadershadowdx8`, `texturedx8`, `TransitionTable`, `cvballoctracker`, `vertexdecl`, `vertexshaderdx8`, `public/filesystem_helpers.cpp`, `public/tier0/memoverride.cpp`; на не-win32 добавляется `winutils.cpp` (`:56-57`); `recording.cpp` и `wmi.cpp` — только win32 без GL (`:50-54`); линкуется с `['tier0','tier1','tier2','vstdlib','togl','bitmap','mathlib']` (`:70`). Файлы `meshdx10.cpp`, `shaderapidx10.cpp`, `shaderdevicedx10.cpp`, `shadershadowdx10.cpp`, `inputlayoutdx10.cpp`, `gpubufferallocator.cpp`, `d3d_async.cpp`, `textureheap.cpp`, `xbox/` есть в дереве, но в сборке не участвуют (VERIFIED, `git ls-tree` + wscript).
- `appframework/wscript:18-31`: `AppSystemGroup.cpp`, `public/filesystem_init.cpp`, `sdlmgr.cpp` (при SDL), `glmrendererinfo_ios.mm` при `IOS` (вместо `glmrendererinfo_osx.mm`).
- `engine/wscript:50-52`, `:266-273`: 11 единиц `gl_*.cpp`.
- `materialsystem/stdshaders/wscript`: один shlib `stdshader_dx9` в `bld.env.LIBDIR`, libs `tier0/shaderlib/tier1/mathlib`, шейдеры эпохи Portal 2 (`pbr_dx9`, `cloak`, `volume_clouds`, `sfm_*`, `vr_distort`).

Упаковка (VERIFIED, `UP/scripts/ios/`):
- `package-ipa.sh:94-98`: `./waf configure -T … --ios --togles --angle --sdl2=… --build-games="$GAME" --prefix="$APP_DIR"`; `:106` ожидает `hl2_launcher`; `:142-167` — правка install-name на `@rpath` + `@loader_path`; `:173-222` — встраивание `SDL2.framework`, `libEGL.framework`, `libGLESv2.framework` с `@executable_path/Frameworks`; `:224-240` — ad-hoc codesign; `:37-39` — копирование ANGLE-фреймворков в SDK через `sudo`.
- `fetch-angle.sh:16-18`: `ANGLE_RELEASE_TAG="chromium-7151_rev1"` (kivy/angle-builder, `angle-iphoneos-arm64.tar.gz`), без sha256. SHA-256 закреплены только на стороне CI: `CI/verify_angle_assets.py:16-28` — device `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`, simulator `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`.
- SDL: 2.0.17 — VERIFIED тремя источниками: `CI/build_sdl_matrix.sh:15-17` (assert `SDL_MAJOR 2`, `MINOR 0`, `PATCHLEVEL 17`), комментарий `sdlmgr.cpp:2411`, plist `build-deps.sh:245-247`; статическая lib обёрнута в dylib через `clang -dynamiclib --target=aarch64-apple-ios -mios-version-min=12.0` (`build-deps.sh:227-236`).
- ANGLE: страница релиза kivy/angle-builder `chromium-7151_rev1` (commit `2e0cffee9de5b1f19f7fb07264718331db387d83`, ветка `chromium/7151`, помечен «Latest», дата «26 Jun» без года — VERIFIED по странице; год UNKNOWN). Версия в рантайме — «заявлено в docs»: `GL_VERSION="OpenGL ES 3.0.0 (ANGLE 2.1.25345 git hash: df9c59dcacff)"` (`docs/MILESTONE_1B_FINAL_RESULTS.md:523-524`).
- `.gitmodules`: `thirdparty` = nillerusr/source-thirdparty (`c5b901ecef515ea068fa8b8a19ca5cd5353905cb`), `ivp` = nillerusr/source-physics, `lib` = nillerusr/source-engine-libs.

Workflows (VERIFIED): `WF/ios-milestone1b-renderer.yml` — `runs-on: macos-15` (`:44`), аудиты `:102-105` (device) и `:320-323` (simulator), `verify_angle_assets.py` `:127`, `:342`, `build_sdl_matrix.sh` `:134`, `simulator_runtime.sh` `:407`, `:454`, `check_simulator_runtime.py` `:426`, `:470`. Порядок патчей: `apply_ios_patches.py` → `apply_phase3_patches.py` → `patch_waf_missing_vscript.py` → `patch_vscript_guard.py` → `generate_spawn_helper_header.py` → `patch_devshot_local_player.py` → `patch_point_template_portal_apis.py` → `patch_non_portal_vscript.py` → `patch_waf_continue_on_error.py` → `audit_renderer_backend.py` → `audit_togles_surface.py` → `patch_ios_angle_bundle_load.py` → `patch_ios_skip_reexec.py` → `patch_ios_exit_after_launcher.py` → `patch_ios_fatal_error_markers.py`; simulator-job добавляет `patch_ios_unattended.py`, `patch_ios_simulator.py`.

### Q2. Скрипты `CI/` и что каждый правит

VERIFIED по телам скриптов (списки литералов-путей, вне docstring) и по `git status` pinned-клона. Ни один скрипт не меняет логику рендеринга; графику касаются только три (отмечены «ГР»).

| Скрипт (строк) | Файлы, которые переписывает | Отношение к графике |
|---|---|---|
| `patch_ios_angle_bundle_load.py` (139) | `appframework/sdlmgr.cpp` | ГР: `dlopen` `libEGL.framework/libEGL`, `libGLESv2.framework/libGLESv2` сначала из `APP_LIB_PATH` (каталог bundle, экспортируется `IOS_LaunchDialog()`), исходный вызов — fallback; каждый load печатается через `Msg`. Без него `_glGetProcAddress` остаётся NULL, `dlsym(NULL)` для всех entry points → `Error("Could not find required OpenGL entry point …")` (`togles/linuxwin/glentrypoints.cpp:154` — вывод в stderr; точка `Error` в `CreateHiddenGameWindow()` по docstring скрипта). Применяется в device- и simulator-job; тест `CI/test_ios_angle_bundle_load.py` (19 тестов) |
| `patch_ios_simulator.py` (127) | `scripts/ios/build-deps.sh`, `scripts/ios/package-ipa.sh` | ГР (упаковка): SDK `iphonesimulator`, `--ios --simulator --togles --angle`, bundle подписывается без entitlements (причина SIGKILL `Code Signature Invalid` в run `50319061312` не установлена — сказано в docstring) |
| `patch_ios_unattended.py` (152) | `launcher_main/ios/Launchdiag.m`, `thirdparty/SDL-src/src/video/uikit/SDL_uikitmessagebox.m` | ГР (косвенно): `IOS_AUTOSTART_ARGS` пропускает launch-alert; `UIKit_ShowMessageBox()` сразу возвращается — иначе процесс виснет на боксах `Sys_Error_Internal()` и `CEngineAPI::HandleSetModeError()` |
| `patch_ios_skip_reexec.py` (117) | `launcher_main/main.cpp` | нет (skip re-exec) |
| `patch_ios_exit_after_launcher.py` (112) | `launcher_main/main.cpp` | нет (завершение процесса после `launchermain()`) |
| `patch_ios_fatal_error_markers.py` (168) | `engine/sys_dll.cpp`, `launcher/launcher.cpp` | нет (маркеры `Sys_Error:`, `Error() ends the process`) |
| `patch_waf_continue_on_error.py` (57) | `scripts/ios/package-ipa.sh` | нет (`./waf build --keep`) |
| `patch_waf_missing_vscript.py` (33) | root `wscript` (удаление `vscript`) | нет |
| `patch_vscript_guard.py` (56) | `game/shared/baseentity_shared.cpp` | нет (объясняет ` M` в статусе) |
| `generate_spawn_helper_header.py` (30) | `game/server/spawn_helper_nut.h` | нет (объясняет `??`) |
| `patch_devshot_local_player.py` (44) | `game/server/point_devshot_camera.cpp` | нет |
| `patch_point_template_portal_apis.py` (75) | `game/server/point_template.cpp` | нет |
| `patch_non_portal_vscript.py` (274) | `baseentity.cpp/.h`, `point_template.h/.cpp`, `sceneentity.h/.cpp` | нет |
| `apply_phase3_patches.py` (75) | `appframework/AppSystemGroup.cpp` | нет (маркеры стадий через `Msg`/os_log) |
| `ci/tier1-ios/apply_ios_patches.py` (73) | `public/tier1/fileio.h`, `tier1/fileio.cpp` | нет |

Замечание по порядку (VERIFIED, `WF/ios-milestone1b-renderer.yml:102-108`): `audit_renderer_backend.py` выполняется до `patch_ios_angle_bundle_load.py` и читает непропатченную (device-) форму `sdlmgr.cpp` — так задумано комментарием на `:108`.

### Q3. Путь кадра на iOS (все ссылки VERIFIED по коду pinned-клона)

3.1. Выбор ShaderAPI. `launcher/launcher.cpp:803-810`: `pMaterialSystem->SetShaderAPI("shaderapidx9")` (с `-noshaderapi` — `shaderapiempty`); `:1327-1332` на POSIX вырезаются `-dxlevel`, `+mat_hdr_level`, `+mat_dxlevel`. `materialsystem/cmaterialsystem.cpp:580-597` `CreateShaderAPI` → `Sys_LoadModule`. Событие `SetShaderAPI` вернул — «заявлено в docs» (run `50409997806`).

3.2. Создание устройства.
- `engine/sys_getmodes.cpp:2446`: `materials->SetMode(game->GetMainDeviceWindow(), config)`.
- `materialsystem/shaderapidx9/shaderdevicedx8.cpp:1396-1455` `CShaderDeviceMgrDx8::SetMode` → `InitDevice` → `CreateD3DDevice` (`:2292`) → `InvokeCreateDevice` (`:2201-2286`) → `D3D()->CreateDevice` (`:2231-2232`). `Direct3DCreate9(D3D_SDK_VERSION)` — `:195` (else-ветка, не Windows).
- `togles/linuxwin/dxabstract.cpp:6795` `Direct3DCreate9` → `new IDirect3D9`; `:1733-1808` `IDirect3D9::CreateDevice` → `IDirect3DDevice9::Create` (`:2320-2399`, `GLMgr::aGLMgr()->NewContext` на `:2379`, drawing FBO на `:2387-2390`); `glmgr.cpp:457-462` `GLMgr::NewContext` → `new GLMContext`.
- Окно и EGL-контекст (VERIFIED, `appframework/sdlmgr.cpp`):
```
880: 	int flags = SDL_WINDOW_HIDDEN;
883: 	flags |= SDL_WINDOW_METAL;
884: 	flags |= SDL_WINDOW_ALLOW_HIGHDPI;
886: 	flags |= SDL_WINDOW_OPENGL;
```
```
941: 	EGLAttrib egl_display_attribs[] = {
942:         EGL_PLATFORM_ANGLE_TYPE_ANGLE, EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE,
943:         EGL_POWER_PREFERENCE_ANGLE, EGL_HIGH_POWER_ANGLE,
944:         EGL_NONE
945:     };
```
  Далее `eglGetPlatformDisplay(EGL_PLATFORM_ANGLE_ANGLE, EGL_DEFAULT_DISPLAY, …)` (`:948`), `eglInitialize` (`:956`), конфиг с `EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT` (`:964`) и `EGL_DEPTH_SIZE, 24` (`:969`), `eglChooseConfig` (`:984`), `eglCreateContext` с `EGL_CONTEXT_CLIENT_VERSION, 3` (`:975`, `:992`), `SDL_Metal_CreateView`/`SDL_Metal_GetLayer` (`:1001-1003`), `eglCreateWindowSurface` (`:1012`). Окно изначально скрытое 1280×720 (`:734`, `:845`).
- `GLMContext` берёт `g_pLauncherMgr` из `ToGLConnectLibraries` (`togles/linuxwin/glentrypoints.cpp:179-198`, `SDLMGR_INTERFACE_VERSION` на `:193-195`); на iOS подключается `<GL/gl.h>` (`glentrypoints.cpp:50-52`). Заголовки `<GL/gl.h>`, `<GL/glext.h>` (`public/togles/linuxwin/glmgrext.h:35-37`) в дереве есть как `common/GL/gl.h`, `common/GL/glext.h`; какой именно заголовок выбирается при `-isysroot` iOS SDK — LIKELY `common/GL/`, точно UNKNOWN.
- Desktop-унаследованный ретрай в `InvokeCreateDevice` (VERIFIED):
```
2237: 	if ( !IsPC() )
2238: 		return NULL;
2239:
2240: 	// try again, other applications may be taking their time
2241: 	Sleep( 1000 );
2242: 	hr = D3D()->CreateDevice( nAdapter, devType,
2243: 		(VD3DHWND)hWnd, deviceCreationFlags, &m_PresentParameters, &pD3DDevice );
```
  Далее fallback на `D3DSWAPEFFECT_COPY` и `BackBufferCount = 0` (`:2249-2255`). На iOS `Sleep` — `winutils.cpp:58-62` (`DebuggerBreak(); ThreadSleep(ms)`), поведение `DebuggerBreak()` в tier0 iOS UNKNOWN.

3.3. Кадр движка. `engine/sys_dll2.cpp:1500-1533` `CEngineAPI::MainLoop` (PumpMessages + кадр) → `engine/host.cpp:2762-2787` `_Host_RunFrame_Render` → `Host_UpdateScreen()` → `engine/gl_screen.cpp:212-315` `SCR_UpdateScreen`: `materials->BeginFrame`, `Shader_BeginRendering()` (`:275`), `V_RenderView()` (`:278`), `CL_TakeSnapshotAndSwap()` (`:280`), `materials->EndFrame` (`:313`) → `engine/cl_main.cpp:1388-1396` `CL_TakeSnapshotAndSwap` → `Shader_SwapBuffers()` при `ReadPixelsFromFrontBuffer` → `engine/gl_shader.cpp:100-104` → `materials->SwapBuffers()` → `cmaterialsystem.cpp:4203-4208` → `cmatrendercontext.cpp:1551-1555` → `g_pShaderDevice->Present()`.

3.4. Present.
- `shaderdevicedx8.cpp:3369-3440` `CShaderDeviceDx8::Present`: `EndScene` (`:3378`), `CheckDeviceLost` вне main thread (`:3394`), условие `IsIconic` (`:3410`), `Dx9Device()->Present(0,0,0,0)` (`:3436`); `IsWindows()`-блок (`:3442`) мёртв.
- `dxabstract.cpp:2932-2958` `IDirect3DDevice9::Present` → `m_ctx->Present(m_pDefaultColorSurface->m_tex)`; `gl_blitmode` по умолчанию `"1"` (`dxabstract.cpp:2929`).
- `glmgr.cpp:2203-2330` `GLMContext::Present`: `ShowPixels` (sync-view), затем blit: DIAG «Present blit» (`:2288-2301`), `Blit2(tex, …, NULL=GL_BACK, …)`, `BindFBOToCtx(NULL, GL_FRAMEBUFFER)` (использует `gGL->m_nSystemFramebufferID`, `glmgr.cpp:2831,2851,2868`), `ShowPixels(&showparams)` (`:2317`) → `glmgr.cpp:278` → `g_pLauncherMgr->ShowPixels`.
- `appframework/sdlmgr.cpp:1415-1703` `CSDLMgr::ShowPixels`: `if (params->m_onlySyncView) return;` (`:1435-1436`), `SDL_GL_SetSwapInterval` (`:1483`), blit-блок `#ifdef OSX` (`:1494-1668`) не компилируется, `SDL_GL_SwapWindow(m_Window)` (`:1681`). На ANGLE это макрос (`sdlmgr.cpp:54`):
```
54: #define SDL_GL_SwapWindow(x) eglSwapBuffers(native_display, surface)
```
  Собственно `eglSwapBuffers` вызывается только здесь и в трёх DIAG-свопах `CreateHiddenGameWindow` (`:1103-1113`) — VERIFIED по grep `sdlmgr.cpp`.

3.5. Стартовый график. `engine/sys_getmodes.cpp:782-831` `SetupStartupGraphic` грузит `materials/console/<bg>.vtf` и `materials/console/startup_loading.vtf` (вариант SteamDeck); `Error("Can't find background image …")` на `:815` и `:828`; вызов из `DrawStartupGraphic` (`:856-866`). По docs именно здесь остановился run `50409997806` после успешного `SetMode()`.

3.6. Загрузка шейдеров. `materialsystem/shadersystem.cpp:298-357` `LoadAllShaderDLLs`: `stdshader_dbg`, затем `stdshader_dx6 … dxN` по `GetMaxDXSupportLevel()/10`; `LoadShaderDLL` (`:494-545`) → `g_pFullFileSystem->LoadModule` + `SHADER_DLL_INTERFACE_VERSION`; `LoadModShaderDLLs` (`:377-414`) пропускает `hl2`/`cstrike`. `shaderapiempty` исключён из `projects['game']` (`UP/wscript:69`), есть только в `projects['dedicated']` (`:136`).

3.7. Вывод по пути кадра. Цепочка непрерывна в коде и не содержит `#error`/заглушек на iOS-профиле; первое обязательное условие после `SetMode` — наличие контента (`materials/console/*.vtf`); второе — записи shader-DLL в `gameinfo.txt` (fixture `CI/fixtures/hl2/gameinfo.txt` их не содержит). Ни одно звено после `SetMode` в CI не выполнялось — «заявлено в docs», кодовых противоречий нет.

### Q4. Отличия pinned-клона от nillerusr/source-engine

- Общая база: `29985681` (2023-12-30) — предок обоих HEAD (VERIFIED, `git merge-base --is-ancestor`); 546 коммитов форка после базы; diff деревьев HEAD↔HEAD — 409 файлов, из них графические пути (расширенный набор) — 74 файла (+4092/−282).
- nillerusr после базы не изменил ни одного файла в графических путях (VERIFIED, `git diff --numstat 29985681..HEAD -- appframework materialsystem/shaderapidx9 togl togles public/togl public/togles engine/gl_*.cpp engine/{sys_getmodes,host,cl_main,sys_dll2}.cpp launcher/launcher.cpp launcher_main scripts/ios wscript materialsystem/{wscript,stdshaders} studiorender vguimatsurface` → 0 файлов в клоне nillerusr). Следовательно, все графические различия между клонами созданы форком: в том же наборе путей — 53 файла.
- Состав `engine/gl_*.cpp` идентичен (11 файлов в обоих клонах, VERIFIED `git ls-tree`); `studiorender` и ядро `materialsystem` (вне `shaderapidx9`) форком не тронуты.

Что добавил форк в графике (VERIFIED по numstat, `29985681..HEAD`):
- Новые файлы: `appframework/glmrendererinfo_ios.mm` (768 строк), `launcher_main/ios/{Launchdiag.m, Info.plist, entitlements-adhoc.plist}`, `launcher_main/SDL_uikit_main.c` (+23), `scripts/ios/{build-deps.sh, fetch-angle.sh, ios.toolchain.cmake, package-ipa.sh}`.
- `appframework/sdlmgr.cpp` +313/−17: ANGLE-путь создания окна/контекста (`:880-1013`), макросы `:53-56`, `GetNativeDisplayInfo` IOS-блок (`:2369-2382`), `DisplayedSize` через `eglQuerySurface` (`:2406-2418`), DIAG-маркеры; `appframework/wscript` +6/−2 (`glmrendererinfo_ios.mm`).
- `materialsystem/shaderapidx9/shaderdevicedx8.cpp` +10/−1 (HDR принудительно выключен для TOGLES — прочитано в diff), `vertexshaderdx8.cpp` +17/−5 (combo-fallback), `meshdx8.cpp` 1/1.
- `togles/linuxwin/glmgr_flush.inl` +62/−3 (base-vertex эмуляция ANGLE), `glmgr.cpp` +27/−3 (`m_nSystemFramebufferID`, DIAG в `Present`), `dx9asmtogl2.cpp` +10/−6, `dxabstract.cpp` +4/−4, `glentrypoints.cpp` +5/−2, `glmgrbasics.cpp` +2/0, `cglmtex.cpp` 1/1; `togles/wscript` +18/−10 (исключение `asanstubs.cpp`/`glmgrcocoa.mm` на iOS).
- Заголовки: `public/togles/linuxwin/glmdisplaydb.h` 26/26, `glmgr.h` +8/0 (`:1919-1924` — комментарий о silent drop draw на ANGLE), `glfuncs.h` 3/2, `glentrypoints.h` +1, `glmdisplay.h` 1/1, `cglmtex.h` 1/1. LIKELY: «fake sRGB»-суффикс формата встречен в diff, строки не зафиксированы.
- Desktop-ToGL синхронно тронут (`public/togl/linuxwin/*`, `togl/linuxwin/*`, `togl/wscript` 2/2) — на iOS не собирается, но означает, что оба транслятора форк правит параллельно.
- `launcher/launcher.cpp` +62/−3, `launcher_main/main.cpp` +80/−5; `engine/{host,sys_dll2,sys_getmodes}.cpp` — по 1–2 строки (маркеры); `vguimatsurface/{MatSystemSurface.cpp 5/5, MatSystemSurface.h, Input.cpp 2/2, FontTextureCache.cpp 1/1, wscript 1/1}`; root `wscript` +78/−17 (iOS-блок configure, `togles`, `vscript`).
- `appframework/ilaunchermgr.h` стал включать `rendermechanism.h` (прочитано в diff) — связывает appframework с заголовками ToGLES.

### Q5. Скрипты аудита и их тесты

Скрипты (VERIFIED по телам):
- `CI/audit_renderer_backend.py` (168 строк): закрепляет `PINNED_UPSTREAM`, `PINNED_THIRDPARTY=c5b901ecef515ea068fa8b8a19ca5cd5353905cb`, SHA-256 ANGLE-ассетов, `REQUIRED_FILES` (14); JSON-находки с `runtime_build_verified=False`, `gles_profile_claim`, проверки присутствия строк (`"shasum -a 256"` в `fetch-angle`, `"cmake --build"`/`"ninja"`); ошибкой считает только несовпадение ревизий, отсутствие файлов и несовпадение thirdparty.
- `CI/audit_togles_surface.py` (82 строки): регекс-инвентарь `D3D()->X(` / `Dx9Device()->X(` в `shaderdevicedx8.cpp` + `shaderapidx8.cpp` против определений `IDirect3D9::X(` / `IDirect3DDevice9::X(` в `togles/linuxwin/dxabstract.cpp` + `public/togles/**/*.{h,inl}`; всегда возвращает 0; в выводе `indirect_virtual_calls_fully_audited=False` (косвенная диспетчеризация вне области).
- `CI/verify_angle_assets.py` (133 строки): скачивает ассеты `chromium-7151_rev1`, проверяет SHA-256 (`:16-28`), фреймворки `libEGL.framework`/`libGLESv2.framework` (`:29`), через `plistlib`/`vtool` — платформу Mach-O (только macOS, `:38-40`).
- `CI/build_sdl_matrix.sh`: assert ревизий upstream/thirdparty (`:11-14`) и версии SDL 2.0.17 (`:15-17`), сборка SDL Xcode для iphoneos и iphonesimulator.
- `CI/simulator_runtime.sh` (21 КБ) запускает `.app` в headless Simulator с `IOS_AUTOSTART_ARGS` и собирает доказательства (`console.txt`, `system-log.txt`, `boot_diag.log`, `engine.log`, …); `CI/check_simulator_runtime.py` (867 строк, 50 КБ) оценивает их: `evaluate_exit` (`:599`), `evaluate_gameinfo` (`:661`), `evaluate_order` (`:706`), `evaluate` (`:723`); профили `content-free` и `lifecycle`; маркеры — `MAIN_ENTRY`, `LAUNCH_DIALOG`, `SKIP_REEXEC`, `FATAL_MARKERS` (`:96-145`). Сам движок не запускает.
- `CI/run_unit_tests.py`: падает при пропуске или нуле тестов; требует `CSSOURCE_REQUIRE_UPSTREAM=1`, `CSSOURCE_UPSTREAM`.

Ограничение по существу: ни один скрипт не проверяет пиксельный результат. «Изображение на экране» подтверждается только маркерами `ShowPixels() call #N about to call SDL_GL_SwapWindow` и «three swaps» launcher-этапа, что в docs корректно названо не-кадром Source.

Тесты (VERIFIED по grep `def test_`): в `CI/test_*.py` — 312 тестовых функций в 16 файлах (крупнейшие: `test_check_simulator_runtime.py` 56, `test_ios_unattended.py` 38, `test_check_phase3_sessions.py` 31, `test_ios_angle_bundle_load.py` 19, `test_ios_simulator.py` 18, `test_simulator_runtime_workflow.py` 17, `test_ios_exit_after_launcher.py` 19, `test_ios_fatal_error_markers.py` 20, `test_ios_skip_reexec.py` 15, `test_build_patch_scripts.py` 19, `test_unit_tests_workflow.py` 14, `test_simulator_runtime_script.py` 13, `test_run_unit_tests.py` 13, `test_non_portal_vscript.py` 9, `test_report_format.py` 7, `test_waf_continue_on_error.py` 4). Fixtures: `fixtures/hl2/gameinfo.txt` (816 байт), `fixtures/phase3-simulator/session-{1,2}.txt`; пробы `EngineHost.cpp`, `engine_core_bootstrap_probe.cpp`.
Покрытие по именам файлов (grep): `audit_togles_surface.py` упоминается только в `test_simulator_runtime_workflow.py` (порядок в workflow); `audit_renderer_backend.py` — пять тестов используют его константы; `verify_angle_assets.py` — `test_ios_simulator.py`, `test_simulator_runtime_workflow.py`; `build_sdl_matrix.sh` — `test_simulator_runtime_workflow.py`. Проверки самой логики регекс-инвентаря `audit_togles_surface.py` по имени файла не найдено — LIKELY отсутствует. Тесты патчей графики: `test_ios_angle_bundle_load.py` (19, проверяет трансформацию против pinned commit), `test_ios_simulator.py` (18).
Расхождение с docs: заявлено 282 теста (run `50431097690`), в дереве 312 `def test_` — LIKELY тесты добавлены после run; точно UNKNOWN.

### Q6. Соответствие docs коду

Совпадает (VERIFIED сопоставлением):
- `docs/adr/0006-ios-renderer-backend.md:23`, `:30`, `:33-34` называет `materialsystem/shaderapidx9/wscript`, `togles/wscript`, `togles/linuxwin/dxabstract.cpp` — соответствует коду; `docs/PHASE_3_RESULTS.md:44` «ToGLES (`togl`)» — имя библиотеки `libtogl` (`togles/wscript:8`), верно, хотя путает с каталогом `togl/`.
- `docs/DEPENDENCY_STATUS.md:103` «11 units `togles/linuxwin`» — совпадает с `togles/wscript:20-40`.
- «Три `SDL_GL_SwapWindow` вернулись» (run `50378640944`, `docs/MILESTONE_1B_FINAL_RESULTS.md:391-397`, `:524`) — в коде ровно три DIAG-свопа в `CreateHiddenGameWindow` (`sdlmgr.cpp:1103-1113`); docs правильно указывают, что это launcher-этап, не Source Renderer.
- GLES-профиль: `EGL_CONTEXT_CLIENT_VERSION = 3` (`sdlmgr.cpp:975`, `:1186`) и `EGL_OPENGL_ES3_BIT` (`:964`) соответствуют заявленной строке `GL_VERSION="OpenGL ES 3.0.0 (ANGLE 2.1.25345 git hash: df9c59dcacff)"` (`MILESTONE_1B_FINAL_RESULTS.md:523-524`); сам хеш ANGLE из репозитория не проверяется — UNKNOWN.
- SDL 2.0.17 и тег ANGLE `chromium-7151_rev1` — три и два независимых места соответственно (раздел Q1).
- «47 целей … включая `libmaterialsystem.dylib`, `libshaderapidx9.dylib`, `libstdshader_dx9.dylib`» (`MILESTONE_1B_FINAL_RESULTS.md:33`, `:276-281`) — соответствует спискам wscript; результат run — «заявлено в docs».
- `FIRST_SOURCE_RENDER_VERIFIED` не присваивается (`MILESTONE_1B_FINAL_RESULTS.md:8`) — согласуется с отсутствием в коде и CI любого pixel-readback.

Не проверяемо локально (заявлено в docs, UNKNOWN): run-идентификаторы и счётчики задач; «ANGLE frameworks declare iOS 16.0» против цели 12.0 (`docs/DEPENDENCY_STATUS.md`) — ассеты локально не скачивались; останов в `SetupStartupGraphic()` в run `50409997806`; код подтверждает только наличие `Error()` на этом месте.

Замечания: docs используют «ToGLES» для каталога `togles/` и библиотеки `togl` — при реворке стоит переименовать в wscript хотя бы в документации, чтобы избежать смешения с desktop `togl/`. Рабочее дерево pinned-клона, из которого цитируются строки `game/shared/baseentity_shared.cpp` в других отчётах, изменено CI-патчем (раздел «Состояние» выше).

### Q7. Desktop-унаследованное в графике, компилируемое на iOS

1. `materialsystem/shaderapidx9` dx8-набор (15 единиц + `winutils.cpp`, `wscript:30-48`, `:56-57`) — код D3D8/9-эпохи, работающий через `D3D()`/`Dx9Device()`-обёртки ToGLES. Мёртвые ветки (VERIFIED по grep): `IsX360()` — `shaderdevicedx8.cpp:360, 398, 864, 1643, 1688, 2438-2808, 3169, 3408-3410, 3474, 3532`, `meshdx8.cpp:1654, 1681, 3078`, `vertexshaderdx8.cpp:902`, `hardwareconfig.cpp:894, 917, 1112`; `IsWindows()` — `shaderdevicedx8.cpp:400, 692, 697, 3442`; `#ifdef _WIN32` — `:2262`, `:3407`.
2. `winutils.cpp` (VERIFIED `:9-93`, весь файл под `#ifndef _WIN32`): `GetInstalledRAM()` вне LINUX — константа 2047 (`:16`, `:38`); `GlobalMemoryStatus` (`:45-56`) строится на ней; `Sleep` → `DebuggerBreak(); ThreadSleep(ms)` (`:58-62`); `ClientToScreen` → `return true` (`:71-75`); `GetCurrentThread` → 0 (`:77-81`); `SetThreadAffinityMask` — пусто (`:83-86`). Единственная содержательная функция — `GUID::operator==` (`:88-92`).
```
64: bool IsIconic( VD3DHWND hWnd )
65: {
66: 	// FIXME for now just act non-minimized all the time
67: 	//DebuggerBreak();
68: 	return false;
69: }
```
3. `InvokeCreateDevice` (`shaderdevicedx8.cpp:2201-2286`): флаг `D3DCREATE_MULTITHREADED` по `mat_queue_mode` (`:2212-2225`), ретрай через `Sleep(1000)`, fallback `D3DSWAPEFFECT_COPY` (`:2249-2255`), сообщения со ссылкой на support.steampowered.com (`:2276-2282`).
4. `CShaderDeviceDx8::Present` (`:3369-3440`): `CheckDeviceLost` и `m_DeviceState` — концепция lost device D3D9, эмулируемая ToGLES; `m_NonInteractiveRefresh` (`:3401-3404`).
5. ToGLES как desktop-GL-код: FBO/PBO/sync (`cglmfbo.cpp`, `cglmbuffer.cpp`, `cglmquery.cpp`), `gl_blitmode`-blit каждый кадр (`dxabstract.cpp:2929`, `glmgr.cpp:2288-2317`), имена desktop-расширений в `public/togles/linuxwin/glfuncs.h:114-120` (`GL_APPLE_fence`, `GL_NV_fence`) — какие из них резолвятся на ANGLE ES 3, UNKNOWN.
6. `appframework/sdlmgr.cpp`: blit-блок `#ifdef OSX` (`:1494-1668`) не компилируется; комментарий `:898` — «`SDL_WINDOW_HIDDEN` + отложенный `SDL_ShowWindow` существует для desktop»; ветка `TOGLES && !IOS` → `SDL_GL_LoadLibrary("libGLESv3.so")` (`:574-578`, Android); `SDL_WINDOW_FULLSCREEN_DESKTOP` (`:1777`).
7. `launcher/launcher.cpp:1327-1332`: вырезание `-dxlevel`, `+mat_hdr_level`, `+mat_dxlevel` — desktop-параметры, нейтрализованные на POSIX.
8. `engine/gl_*.cpp` (11 единиц): имена GL-эпохи, но код идёт через materialsystem (`gl_screen.cpp:212-315`, `gl_shader.cpp:68-104`); своп управляется cvar `ReadPixelsFromFrontBuffer` (`cl_main.cpp:1388-1396`).
9. `togl/` (desktop ToGL) на iOS не собирается, но форк правит его параллельно с `togles/` (раздел Q4) — двойное сопровождение.
10. `gameui/OptionsSubVideo.cpp` (диалог настроек видео) есть в дереве; участие в iOS-сборке UNKNOWN (в docs упомянуты лишь 7 единиц `gameui` — LIKELY частичная сборка).
11. `stdshaders`: шейдеры DX9-asm, LIKELY переводятся в GLSL в рантайме через `dx9asmtogl2.cpp`; точка входа перевода в этой сессии не читалась — UNKNOWN.
12. `gl4es` проверяется только когда не TOGLES (`UP/wscript:442-451`) — в текущем профиле не используется.

### Q8. Итоговый вывод

Подтверждено (VERIFIED по коду/скриптам):
- профиль сборки — вариант A: `shaderapidx9` + ToGLES + ANGLE Metal через SDL-макросы;
- полная цепочка `SetMode → CreateDevice → GLMContext` и `Present → ShowPixels → eglSwapBuffers` присутствует в коде с IOS/ANGLE-ветками;
- `GLMDisplayDB` и EGL-инициализация — реальные iOS-реализации; `winutils.cpp` — заглушки; dx10/wmi/recording/cocoa — вне сборки;
- все 53 графических отличия от nillerusr созданы форком;
- CI-аудиты статические и сами декларируют `runtime_build_verified=False`.

Не подтверждено (нет свидетельств ни в коде, ни в CI):
- ни один кадр Source не отрисован; `MainLoop()` не достигнут (заявлено в docs);
- выполнение `dx9asmtogl2.cpp`, `stdshader_dx9.dylib`, `V_RenderView()`, `SCR_UpdateScreen`, `CL_TakeSnapshotAndSwap`, `GLMContext::Present` с blit на iOS;
- все run-идентификаторы и счётчики (47 целей, 2207/2275 задач, 282 теста, стадии Simulator) — «заявлено в docs»;
- поведение на физическом устройстве (BLOCKED по docs); версия/минимальная iOS фреймворков ANGLE.

Объём реворка по вариантам (историческое задание M2.1–M3 (вне публичного дерева)):
- A — ToGL/OpenGL compatibility (текущий): замена бэкенда не нужна. Работы: (1) прогон с реальным контентом `-game` для прохождения `SetupStartupGraphic`; (2) замена заглушек `winutils.cpp`; (3) сверка required entry points `glfuncs.h` с ANGLE ES 3 по логу устройства; (4) политика sRGB/HDR (HDR сейчас принудительно выключен) и MSAA; (5) производительность — blit каждый кадр (`gl_blitmode`), кэш состояния `GLMContext`; (6) `m_nSystemFramebufferID` при пересоздании контекста (фон/передний план); (7) убрать `Sleep(1000)`-ретрай на iOS; (8) pixel-readback gate в CI. Объём — малый/средний, риск — невыполненный рантайм.
- B — D3D 9 → Metal (mtld3d и подобные): заменить поставщика `IDirect3D9` — собрать `shaderapidx9` с настоящими заголовками D3D9 (`USE_ACTUAL_DX` сейчас только `win32 and not GL`, `shaderapidx9/wscript:23-26`), слинковать с Metal-реализацией libd3d9, обеспечить семантику HWND/swapchain на iOS, решить вопрос `d3d_async.cpp`/`mat_queue_mode` и lost device; перевод шейдеров DX9-asm → Metal вместо GLSL. Объём — средний/большой. Клоны `research/upstream/{athei-mtld3d, kanapitsas-mtld3d-native, horrorpills-tf2mt, kanapitsas-source-recomp}` в этом аудите не читались — UNKNOWN, требуется отдельный аудит.
- C — MoltenVK: движок не имеет Vulkan-рендерера; нужен либо GL-над-Vulkan слой (Zink и т. п.) под ToGL, либо новая трансляция D3D9 → Vulkan; плюс Vulkan loader на iOS. Фактически равен D плюс дополнительный слой — наибольший объём, LIKELY нецелесообразен.
- D — нативный Metal-бэкенд `IShaderDevice`/`IShaderAPI`/`IShaderShadow`/`ITexture`/`IMesh`/`IVertexBuffer`/`IIndexBuffer` с переписыванием всех комбинаций `stdshader_dx9` (шейдеры CS:S) под Metal: наибольший объём, существующий ToGL/ToGLES не используется.
- E — комбинированный: A как база для первого кадра и эталон корректности; present вынести на тонкий слой Metal (`CAMetalLayer` напрямую, без blit) после профилирования; B — как переключаемый в рантайме альтернативный бэкенд для сравнения корректности. Рекомендуемый порядок: A → E.

Риски: R1 — отсутствие пиксельного свидетельства, решения принимаются по маркерам; R2 — жёсткий `Error()` в `SetupStartupGraphic` без контента; R3 — `GetInstalledRAM`=2047 MB влияет на автонастройки текстур/видео; R4 — ANGLE закреплён на ветке `chromium/7151` (год UNKNOWN), docs заявляют min iOS 16.0 против цели 12.0; R5 — upstream `fetch-angle.sh` без sha256 (компенсируется только в CI); R6 — `Sleep`/`DebuggerBreak` в отказных путях на устройстве; R7 — многопоточный режим (`mat_queue_mode 2`) не проверялся; R8 — SDL 2.0.17 без системных message box на iOS (закрыто `patch_ios_unattended.py`); R9 — fixture `gameinfo.txt` без shader-записей — путь `LoadAllShaderDLLs` не выполнялся.

Необходимые проверки/CI: G1 — прогон с реальным `-game` (hl2, затем cstrike) до `MainLoop`; G2 — pixel gate после первого `SCR_UpdateScreen` (`glReadPixels` → гистограмма содержит цвета, отличные от clear-color, PNG в artifact); G3 — лог `GL_VERSION`/`GL_RENDERER`/`GL_EXTENSIONS` и проверка всех required entry points; G4 — счётчики `DXABSTRACT_BREAK_ON_ERROR`/GL-ошибок на кадр; G5 — тот же набор на физическом iPhone; G6 — замена `winutils.cpp` и assert `dwTotalPhys`; G7 — sha256 в upstream `fetch-angle.sh`, фиксация commit/даты ANGLE; G8 — тест логики `audit_togles_surface.py`; G9 — тест потери/пересоздания контекста (фон ↔ передний план); G10 — статистика present interval для решения A/E.

## 4. Открытые вопросы

1. Какой `<GL/gl.h>` реально выбирается при `-isysroot` iOS SDK — `common/GL/gl.h` или SDK-заголовок; влияет на набор прототипов `GL_GLEXT_PROTOTYPES`.
2. Поведение `DebuggerBreak()` в tier0 на iOS (вызывается в `winutils.cpp` `Sleep`/`ClientToScreen`).
3. Год и минимальная iOS-версия ANGLE `chromium-7151_rev1`; совместимость с целью 12.0.
4. Какие extension-имена из `glfuncs.h` (required) резолвятся на ANGLE ES 3 — только по логу устройства.
5. Загружается ли `stdshader_dx9.dylib` на iOS с реальным `gameinfo.txt` и переводит ли `dx9asmtogl2.cpp` шейдеры CS:S без ошибок.
6. `video_services` (`video/`) на iOS и причина двойного включения `video` в `projects['game']`.
7. Расхождение 282 (docs) ↔ 312 (дерево) тестов.
8. Точное место `Error("Could not find required OpenGL entry point …")`: в `glentrypoints.cpp:154` только `fprintf(stderr, …)`; ссылка на `Error` в `CreateHiddenGameWindow()` взята из docstring `patch_ios_angle_bundle_load.py`.
9. Варианты B–D: клоны `research/upstream/{athei-mtld3d, kanapitsas-mtld3d-native, khronos-moltenvk, source-engine-legacy-ios, doitsujin-dxvk, sdl}` в этом аудите не читались — нужны отдельные аудиты.
10. Что именно показывает на экран iOS до первого `ShowWindow`: окно создаётся скрытым 1280×720 (`sdlmgr.cpp:734`, `:880`), а `BackBufWidth: 1311, BackBufHeight: 603` (docs) — соответствует ли drawable экрану.

## Приложение A. Метод аудита (воспроизводимая процедура, только чтение)

Git (все команды с `--no-optional-locks`, без fetch/checkout/stash/reset):
- ревизии: `git log -1 --format="%H %ad" --date=short` в трёх репозиториях; `git status` в pinned-клоне;
- состав деревьев: `git ls-tree -r --name-only HEAD -- <пути>` (списки `engine/gl_*.cpp`, `materialsystem/shaderapidx9/`, `togles/`, заголовков GL);
- различия: `git diff --numstat 29985681..HEAD -- <пути>` в pinned-клоне и в клоне nillerusr; `git merge-base --is-ancestor 29985681 HEAD`.
- Набор путей для воспроизведения цифры «53 файла»: `appframework materialsystem/shaderapidx9 togl togles public/togles public/togl engine/gl_screen.cpp engine/gl_shader.cpp engine/gl_rmain.cpp engine/sys_getmodes.cpp engine/host.cpp engine/cl_main.cpp engine/sys_dll2.cpp launcher/launcher.cpp launcher_main scripts/ios wscript materialsystem/wscript materialsystem/stdshaders studiorender vguimatsurface`.
- Цифры «409 файлов / 74 файла графических путей (+4092/−282)» получены на более раннем шаге с расширенным набором путей; команда в отчёте не воспроизводится — считать оценочными, опорная цифра — 53.
- Ограничение частичного клона (`blob:none`): `git cat-file -t <hash nillerusr>` в pinned-клоне недоступен, поэтому сравнение ведётся от общей базы в каждом клоне.

Прочитанные файлы:
- pinned-клон: `wscript`; `scripts/waifulib/xcompile.py`; `scripts/ios/{package-ipa.sh,build-deps.sh,fetch-angle.sh}`; `togles/wscript`, `togles/linuxwin/{glmgr.cpp,dxabstract.cpp,glentrypoints.cpp}`, `public/togles/linuxwin/{glbase.h,glfuncs.h,glmgrext.h,glmgr.h}`; `materialsystem/{cmaterialsystem.cpp,cmatrendercontext.cpp,shadersystem.cpp}`, `materialsystem/shaderapidx9/{wscript,shaderdevicedx8.cpp,winutils.cpp}`, `materialsystem/stdshaders/wscript`; `appframework/{wscript,sdlmgr.cpp,glmrendererinfo_ios.mm}`; `engine/{wscript,gl_screen.cpp,gl_shader.cpp,cl_main.cpp,host.cpp,sys_dll2.cpp,sys_getmodes.cpp}`; `launcher/launcher.cpp`; `game/{client,server}/wscript`; `.gitmodules`.
- наш репозиторий: шесть файлов `.github/workflows/*.yml`; `docs/{REPORT_FORMAT,ARCHITECTURE,DEPENDENCY_STATUS,PHASE_3_RESULTS,IOS_BUILD,TOOLCHAIN,MILESTONE_1B_FINAL_RESULTS,MILESTONE_1B_RENDERER_BRINGUP,MILESTONE_2_ENGINE_LIFECYCLE}.md`, `docs/adr/{0004,0006}*.md`, историческое задание M2.1–M3 (вне публичного дерева); все `CI/patch_*.py`, `CI/audit_*.py`, `CI/verify_angle_assets.py`, `CI/build_sdl_matrix.sh`, `CI/generate_spawn_helper_header.py`, `ci/tier1-ios/apply_ios_patches.py`, `CI/apply_phase3_patches.py`, `CI/run_unit_tests.py`, заголовки и таблицы констант `CI/simulator_runtime.sh`, `CI/check_simulator_runtime.py`; grep `def test_` и имён скриптов по `CI/test_*.py`.

Сеть: только страница релиза `https://github.com/kivy/angle-builder/releases/tag/chromium-7151_rev1` (webfetch, чтение).

Не читались и не использовались: отчёты других аудиторов (`report-A.md`, `report-B.md`, `report-C1.md`, `report-C2.md`); клоны вариантов B–D; бинарные ассеты ANGLE; тела `CI/test_*.py` (только grep); дословные diff больших файлов (`dxabstract.cpp`, `glmgr.cpp`) — по ним выводы помечены «прочитано в diff».
