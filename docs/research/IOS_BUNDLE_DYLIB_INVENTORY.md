# Инвентарь IPA и граф Mach-O — прогон 50526090888

Пути в таблицах Mach-O относительны `Payload/SourceEngine.app/`. `system` обозначает системный install name без проверки dyld cache на устройстве. `bundle` означает, что load command разрешается в файл IPA.

| Mach-O | CPU / subtype | Type | Platform | Min OS | SDK | Init entries | Ad-hoc / pages |
|---|---|---|---|---|---|---:|---|
| `Frameworks/SDL2.framework/SDL2` | 0x100000c/0x0 | DYLIB | 2 | 12.0 | 18.5 | 0 | True / True |
| `hl2_launcher` | 0x100000c/0x0 | EXECUTE | 2 | 16.0 | 18.5 | 0 | True / True |
| `libGameUI.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 63 | True / True |
| `libclient.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 464 | True / True |
| `libdatacache.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 8 | True / True |
| `libengine.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 206 | True / True |
| `libfilesystem_stdio.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 11 | True / True |
| `libinputsystem.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 6 | True / True |
| `liblauncher.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 5 | True / True |
| `libmaterialsystem.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 20 | True / True |
| `libscenefilecache.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 4 | True / True |
| `libserver.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 459 | True / True |
| `libserverbrowser.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 44 | True / True |
| `libshaderapidx9.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 12 | True / True |
| `libsoundemittersystem.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 4 | True / True |
| `libstdshader_dx9.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 98 | True / True |
| `libsteam_api.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 0 | True / True |
| `libstudiorender.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 7 | True / True |
| `libtier0.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 6 | True / True |
| `libvaudio_minimp3.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 2 | True / True |
| `libvgui2.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 9 | True / True |
| `libvguimatsurface.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 47 | True / True |
| `libvideo_services.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 3 | True / True |
| `libvphysics.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 22 | True / True |
| `libvstdlib.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 8 | True / True |
| `libvtex_dll.dylib` | 0x100000c/0x0 | DYLIB | 2 | 16.0 | 18.5 | 5 | True / True |

CPU `0x100000c/0x0` — ARM64 ALL; platform `2` — iOS. Столбец `pages` фиксирует сверку хешей страниц из основного CodeDirectory с байтами образа в IPA.

## Динамические зависимости по образам

### `Frameworks/SDL2.framework/SDL2`

- LC_ID_DYLIB: `@rpath/SDL2.framework/SDL2`
- LC_RPATH: (none)
- UUID: `70ff3c61301435d280230d64328884d4`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Foundation.framework/Foundation` -> system `/System/Library/Frameworks/Foundation.framework/Foundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/UIKit.framework/UIKit` -> system `/System/Library/Frameworks/UIKit.framework/UIKit`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics` -> system `/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/QuartzCore.framework/QuartzCore` -> system `/System/Library/Frameworks/QuartzCore.framework/QuartzCore`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreAudio.framework/CoreAudio` -> system `/System/Library/Frameworks/CoreAudio.framework/CoreAudio`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox` -> system `/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/AVFoundation.framework/AVFoundation` -> system `/System/Library/Frameworks/AVFoundation.framework/AVFoundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreMotion.framework/CoreMotion` -> system `/System/Library/Frameworks/CoreMotion.framework/CoreMotion`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/GameController.framework/GameController` -> system `/System/Library/Frameworks/GameController.framework/GameController`
- LC_LOAD_WEAK_DYLIB: `/System/Library/Frameworks/CoreHaptics.framework/CoreHaptics` -> system `/System/Library/Frameworks/CoreHaptics.framework/CoreHaptics`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/OpenGLES.framework/OpenGLES` -> system `/System/Library/Frameworks/OpenGLES.framework/OpenGLES`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Metal.framework/Metal` -> system `/System/Library/Frameworks/Metal.framework/Metal`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreBluetooth.framework/CoreBluetooth` -> system `/System/Library/Frameworks/CoreBluetooth.framework/CoreBluetooth`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/usr/lib/libobjc.A.dylib` -> system `/usr/lib/libobjc.A.dylib`

### `hl2_launcher`

- LC_ID_DYLIB: `(none)`
- LC_RPATH: `@executable_path/Frameworks`
- UUID: `1ac1814572613113aa8b105173a0fcf9`; CMS slot: True; DER entitlements: True; XML entitlements: `{'get-task-allow': True}`
- LC_LOAD_DYLINKER: `/usr/lib/dyld`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Foundation.framework/Foundation` -> system `/System/Library/Frameworks/Foundation.framework/Foundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/UIKit.framework/UIKit` -> system `/System/Library/Frameworks/UIKit.framework/UIKit`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics` -> system `/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libobjc.A.dylib` -> system `/usr/lib/libobjc.A.dylib`

### `libGameUI.dylib`

- LC_ID_DYLIB: `@rpath/libGameUI.dylib`
- LC_RPATH: `@loader_path`, `@executable_path/Frameworks`
- UUID: `92fcf5c4294f3307a2b570f2fb77c680`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `@rpath/libsteam_api.dylib` -> bundle `libsteam_api.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libclient.dylib`

- LC_ID_DYLIB: `@rpath/libclient.dylib`
- LC_RPATH: `@loader_path`
- UUID: `1efb0b5f86c63da5918281889081748a`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `@rpath/libsteam_api.dylib` -> bundle `libsteam_api.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libdatacache.dylib`

- LC_ID_DYLIB: `@rpath/libdatacache.dylib`
- LC_RPATH: `@loader_path`
- UUID: `a4a96ab76e6f39abaa4eda7e7f0d6e81`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libengine.dylib`

- LC_ID_DYLIB: `@rpath/libengine.dylib`
- LC_RPATH: `@loader_path`, `@executable_path/Frameworks`
- UUID: `52608b18dab73ea88afee569b5dc3751`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Foundation.framework/Foundation` -> system `/System/Library/Frameworks/Foundation.framework/Foundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/UIKit.framework/UIKit` -> system `/System/Library/Frameworks/UIKit.framework/UIKit`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit` -> system `/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Metal.framework/Metal` -> system `/System/Library/Frameworks/Metal.framework/Metal`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/OpenAL.framework/OpenAL` -> system `/System/Library/Frameworks/OpenAL.framework/OpenAL`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreAudio.framework/CoreAudio` -> system `/System/Library/Frameworks/CoreAudio.framework/CoreAudio`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox` -> system `/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/SystemConfiguration.framework/SystemConfiguration` -> system `/System/Library/Frameworks/SystemConfiguration.framework/SystemConfiguration`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CFNetwork.framework/CFNetwork` -> system `/System/Library/Frameworks/CFNetwork.framework/CFNetwork`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `@rpath/libsteam_api.dylib` -> bundle `libsteam_api.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libbz2.1.0.dylib` -> system `/usr/lib/libbz2.1.0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libfilesystem_stdio.dylib`

- LC_ID_DYLIB: `@rpath/libfilesystem_stdio.dylib`
- LC_RPATH: `@loader_path`
- UUID: `2ce7294303653416afb0d04f56e4efef`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libinputsystem.dylib`

- LC_ID_DYLIB: `@rpath/libinputsystem.dylib`
- LC_RPATH: `@loader_path`, `@executable_path/Frameworks`
- UUID: `dc8d68f36e083fab94d612d39f456556`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `@rpath/libsteam_api.dylib` -> bundle `libsteam_api.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `liblauncher.dylib`

- LC_ID_DYLIB: `@rpath/liblauncher.dylib`
- LC_RPATH: `@loader_path`, `@executable_path/Frameworks`
- UUID: `10d0e4740090328e958a9035c2ba314e`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Foundation.framework/Foundation` -> system `/System/Library/Frameworks/Foundation.framework/Foundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/UIKit.framework/UIKit` -> system `/System/Library/Frameworks/UIKit.framework/UIKit`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit` -> system `/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Metal.framework/Metal` -> system `/System/Library/Frameworks/Metal.framework/Metal`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `@rpath/libsteam_api.dylib` -> bundle `libsteam_api.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libobjc.A.dylib` -> system `/usr/lib/libobjc.A.dylib`

### `libmaterialsystem.dylib`

- LC_ID_DYLIB: `@rpath/libmaterialsystem.dylib`
- LC_RPATH: `@loader_path`
- UUID: `8a5d87c7a3c73076a3aeb6b9c871959d`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libscenefilecache.dylib`

- LC_ID_DYLIB: `@rpath/libscenefilecache.dylib`
- LC_RPATH: `@loader_path`
- UUID: `c31d22ced46a385fbb593bdb843f0076`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libserver.dylib`

- LC_ID_DYLIB: `@rpath/libserver.dylib`
- LC_RPATH: `@loader_path`
- UUID: `ff89337edb263a40a68752995fb436f7`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `@rpath/libsteam_api.dylib` -> bundle `libsteam_api.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libserverbrowser.dylib`

- LC_ID_DYLIB: `@rpath/libserverbrowser.dylib`
- LC_RPATH: `@loader_path`
- UUID: `7682e0de48c833e08f8a46dac7716b35`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `@rpath/libsteam_api.dylib` -> bundle `libsteam_api.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libshaderapidx9.dylib`

- LC_ID_DYLIB: `@rpath/libshaderapidx9.dylib`
- LC_RPATH: `@loader_path`, `@executable_path/Frameworks`
- UUID: `16ee7d5de3953f1badde803d1dad8bdf`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Metal.framework/Metal` -> system `/System/Library/Frameworks/Metal.framework/Metal`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/QuartzCore.framework/QuartzCore` -> system `/System/Library/Frameworks/QuartzCore.framework/QuartzCore`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/Foundation.framework/Foundation` -> system `/System/Library/Frameworks/Foundation.framework/Foundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/MetalFX.framework/MetalFX` -> system `/System/Library/Frameworks/MetalFX.framework/MetalFX`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreVideo.framework/CoreVideo` -> system `/System/Library/Frameworks/CoreVideo.framework/CoreVideo`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/UIKit.framework/UIKit` -> system `/System/Library/Frameworks/UIKit.framework/UIKit`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libobjc.A.dylib` -> system `/usr/lib/libobjc.A.dylib`

### `libsoundemittersystem.dylib`

- LC_ID_DYLIB: `@rpath/libsoundemittersystem.dylib`
- LC_RPATH: `@loader_path`
- UUID: `8a1d138a831d3904a0deb8c7b24969f3`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libstdshader_dx9.dylib`

- LC_ID_DYLIB: `@rpath/libstdshader_dx9.dylib`
- LC_RPATH: `@loader_path`
- UUID: `7740b24ab1be35d28e4328c4705b0777`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libsteam_api.dylib`

- LC_ID_DYLIB: `@rpath/libsteam_api.dylib`
- LC_RPATH: (none)
- UUID: `f0cd47c94385333bb95d8decee98e677`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`

### `libstudiorender.dylib`

- LC_ID_DYLIB: `@rpath/libstudiorender.dylib`
- LC_RPATH: `@loader_path`
- UUID: `77f91862f29e37f9895ef1f6fab52423`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libtier0.dylib`

- LC_ID_DYLIB: `@rpath/libtier0.dylib`
- LC_RPATH: (none)
- UUID: `9337ddd2926538dab9a19dbec65a4de4`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libvaudio_minimp3.dylib`

- LC_ID_DYLIB: `@rpath/libvaudio_minimp3.dylib`
- LC_RPATH: `@loader_path`
- UUID: `c0669c9d25de3947aea962e2ded49625`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libvgui2.dylib`

- LC_ID_DYLIB: `@rpath/libvgui2.dylib`
- LC_RPATH: `@loader_path`, `@executable_path/Frameworks`
- UUID: `2008f6f3b42b34fb858549ab1e30904d`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libvguimatsurface.dylib`

- LC_ID_DYLIB: `@rpath/libvguimatsurface.dylib`
- LC_RPATH: `@loader_path`, `@executable_path/Frameworks`
- UUID: `e62ceaececa53410a6c9566175fdb287`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/SDL2.framework/SDL2` -> bundle `Frameworks/SDL2.framework/SDL2`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libvideo_services.dylib`

- LC_ID_DYLIB: `@rpath/libvideo_services.dylib`
- LC_RPATH: `@loader_path`
- UUID: `0b26f4c1a62c38e2891047a31da0f209`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics` -> system `/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libvphysics.dylib`

- LC_ID_DYLIB: `@rpath/libvphysics.dylib`
- LC_RPATH: `@loader_path`
- UUID: `e2bf7b5840eb3df3adc126f02c9b9e71`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libvstdlib.dylib`

- LC_ID_DYLIB: `@rpath/libvstdlib.dylib`
- LC_RPATH: `@loader_path`
- UUID: `e714a0be4fae3837b7ae16fd6fe5432f`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreServices.framework/CoreServices` -> system `/System/Library/Frameworks/CoreServices.framework/CoreServices`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

### `libvtex_dll.dylib`

- LC_ID_DYLIB: `@rpath/libvtex_dll.dylib`
- LC_RPATH: `@loader_path`
- UUID: `688f53192d373c23863bf643070a9cb7`; CMS slot: True; DER entitlements: False; XML entitlements: `{}`
- LC_LOAD_DYLIB: `/usr/lib/libiconv.2.dylib` -> system `/usr/lib/libiconv.2.dylib`
- LC_LOAD_DYLIB: `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation` -> system `/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation`
- LC_LOAD_DYLIB: `@rpath/libvstdlib.dylib` -> bundle `libvstdlib.dylib`
- LC_LOAD_DYLIB: `@rpath/libtier0.dylib` -> bundle `libtier0.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libSystem.B.dylib` -> system `/usr/lib/libSystem.B.dylib`
- LC_LOAD_DYLIB: `/usr/lib/libc++.1.dylib` -> system `/usr/lib/libc++.1.dylib`

- [('Info.plist', True), ('_CodeSignature/CodeResources', True)]
- ('', {'match': 203}, [])
- [('Frameworks/SDL2.framework/Info.plist', True), ('Frameworks/SDL2.framework/_CodeSignature/CodeResources', True)]
- ('Frameworks/SDL2.framework/', {'match': 176}, [])

## Все записи ZIP

| Путь | Байт |
|---|---:|
| `Payload/` | 0 |
| `Payload/SourceEngine.app/` | 0 |
| `Payload/SourceEngine.app/Frameworks/` | 0 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/` | 0 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/` | 0 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL.h` | 7753 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/` | 0 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL.h` | 7753 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_assert.h` | 12268 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_atomic.h` | 13105 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_audio.h` | 48992 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_bits.h` | 3205 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_blendmode.h` | 9066 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_clipboard.h` | 2618 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config.h` | 1835 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_android.h` | 4881 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_emscripten.h` | 5316 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_iphoneos.h` | 5668 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_macosx.h` | 7405 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_minimal.h` | 2710 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_os2.h` | 4800 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_pandora.h` | 3504 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_psp.h` | 4220 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_windows.h` | 7970 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_winrt.h` | 6556 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_config_wiz.h` | 3884 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_copying.h` | 939 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_cpuinfo.h` | 15537 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_egl.h` | 73665 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_endian.h` | 8432 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_error.h` | 4948 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_events.h` | 43937 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_filesystem.h` | 5320 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_gamecontroller.h` | 32916 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_gesture.h` | 3418 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_haptic.h` | 42693 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_hints.h` | 77760 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_joystick.h` | 30059 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_keyboard.h` | 9284 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_keycode.h` | 15364 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_loadso.h` | 3737 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_locale.h` | 3754 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_log.h` | 10856 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_main.h` | 5523 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_messagebox.h` | 6636 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_metal.h` | 3069 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_misc.h` | 2851 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_mouse.h` | 15728 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_mutex.h` | 13260 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_name.h` | 1155 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengl.h` | 82593 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengl_glext.h` | 731576 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengles.h` | 1254 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengles2.h` | 1552 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengles2_gl2.h` | 31876 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengles2_gl2ext.h` | 98695 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengles2_gl2platform.h` | 913 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_opengles2_khrplatform.h` | 10022 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_pixels.h` | 23531 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_platform.h` | 6021 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_power.h` | 3142 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_quit.h` | 2106 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_rect.h` | 6880 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_render.h` | 66301 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_revision.h` | 54 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_rwops.h` | 13601 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_scancode.h` | 15254 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_sensor.h` | 8350 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_shape.h` | 5676 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_stdinc.h` | 25021 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_surface.h` | 33054 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_system.h` | 16035 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_syswm.h` | 11125 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test.h` | 2000 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_assert.h` | 3235 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_common.h` | 6670 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_compare.h` | 2163 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_crc32.h` | 3385 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_font.h` | 2423 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_fuzzer.h` | 13203 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_harness.h` | 4616 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_images.h` | 2215 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_log.h` | 1954 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_md5.h` | 4630 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_memory.h` | 1787 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_test_random.h` | 3156 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_thread.h` | 16817 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_timer.h` | 5406 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_touch.h` | 4166 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_types.h` | 1031 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_version.h` | 5705 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_video.h` | 71066 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/SDL_vulkan.h` | 8463 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/begin_code.h` | 4739 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL2/close_code.h` | 1480 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_assert.h` | 12268 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_atomic.h` | 13105 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_audio.h` | 48992 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_bits.h` | 3205 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_blendmode.h` | 9066 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_clipboard.h` | 2618 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config.h` | 1835 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_android.h` | 4881 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_emscripten.h` | 5316 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_iphoneos.h` | 5668 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_macosx.h` | 7405 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_minimal.h` | 2710 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_os2.h` | 4800 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_pandora.h` | 3504 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_psp.h` | 4220 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_windows.h` | 7970 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_winrt.h` | 6556 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_config_wiz.h` | 3884 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_copying.h` | 939 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_cpuinfo.h` | 15537 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_egl.h` | 73665 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_endian.h` | 8432 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_error.h` | 4948 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_events.h` | 43937 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_filesystem.h` | 5320 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_gamecontroller.h` | 32916 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_gesture.h` | 3418 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_haptic.h` | 42693 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_hints.h` | 77760 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_joystick.h` | 30059 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_keyboard.h` | 9284 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_keycode.h` | 15364 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_loadso.h` | 3737 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_locale.h` | 3754 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_log.h` | 10856 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_main.h` | 5523 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_messagebox.h` | 6636 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_metal.h` | 3069 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_misc.h` | 2851 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_mouse.h` | 15728 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_mutex.h` | 13260 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_name.h` | 1155 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengl.h` | 82593 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengl_glext.h` | 731576 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengles.h` | 1254 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengles2.h` | 1552 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengles2_gl2.h` | 31876 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengles2_gl2ext.h` | 98695 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengles2_gl2platform.h` | 913 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_opengles2_khrplatform.h` | 10022 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_pixels.h` | 23531 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_platform.h` | 6021 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_power.h` | 3142 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_quit.h` | 2106 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_rect.h` | 6880 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_render.h` | 66301 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_revision.h` | 54 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_rwops.h` | 13601 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_scancode.h` | 15254 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_sensor.h` | 8350 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_shape.h` | 5676 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_stdinc.h` | 25021 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_surface.h` | 33054 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_system.h` | 16035 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_syswm.h` | 11125 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test.h` | 2000 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_assert.h` | 3235 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_common.h` | 6670 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_compare.h` | 2163 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_crc32.h` | 3385 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_font.h` | 2423 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_fuzzer.h` | 13203 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_harness.h` | 4616 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_images.h` | 2215 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_log.h` | 1954 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_md5.h` | 4630 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_memory.h` | 1787 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_test_random.h` | 3156 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_thread.h` | 16817 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_timer.h` | 5406 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_touch.h` | 4166 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_types.h` | 1031 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_version.h` | 5705 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_video.h` | 71066 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/SDL_vulkan.h` | 8463 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/begin_code.h` | 4739 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Headers/close_code.h` | 1480 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/Info.plist` | 598 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/SDL2` | 1219968 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/_CodeSignature/` | 0 |
| `Payload/SourceEngine.app/Frameworks/SDL2.framework/_CodeSignature/CodeResources` | 43202 |
| `Payload/SourceEngine.app/Info.plist` | 2021 |
| `Payload/SourceEngine.app/_CodeSignature/` | 0 |
| `Payload/SourceEngine.app/_CodeSignature/CodeResources` | 58544 |
| `Payload/SourceEngine.app/hl2_launcher` | 93264 |
| `Payload/SourceEngine.app/libGameUI.dylib` | 4567200 |
| `Payload/SourceEngine.app/libclient.dylib` | 11467696 |
| `Payload/SourceEngine.app/libdatacache.dylib` | 668896 |
| `Payload/SourceEngine.app/libengine.dylib` | 8596960 |
| `Payload/SourceEngine.app/libfilesystem_stdio.dylib` | 883728 |
| `Payload/SourceEngine.app/libinputsystem.dylib` | 243840 |
| `Payload/SourceEngine.app/liblauncher.dylib` | 386352 |
| `Payload/SourceEngine.app/libmaterialsystem.dylib` | 1843248 |
| `Payload/SourceEngine.app/libscenefilecache.dylib` | 217440 |
| `Payload/SourceEngine.app/libserver.dylib` | 10727616 |
| `Payload/SourceEngine.app/libserverbrowser.dylib` | 2136064 |
| `Payload/SourceEngine.app/libshaderapidx9.dylib` | 15482800 |
| `Payload/SourceEngine.app/libsoundemittersystem.dylib` | 333520 |
| `Payload/SourceEngine.app/libstdshader_dx9.dylib` | 1065408 |
| `Payload/SourceEngine.app/libsteam_api.dylib` | 54272 |
| `Payload/SourceEngine.app/libstudiorender.dylib` | 826720 |
| `Payload/SourceEngine.app/libtier0.dylib` | 197776 |
| `Payload/SourceEngine.app/libvaudio_minimp3.dylib` | 226976 |
| `Payload/SourceEngine.app/libvgui2.dylib` | 534336 |
| `Payload/SourceEngine.app/libvguimatsurface.dylib` | 2834032 |
| `Payload/SourceEngine.app/libvideo_services.dylib` | 221648 |
| `Payload/SourceEngine.app/libvphysics.dylib` | 1766160 |
| `Payload/SourceEngine.app/libvstdlib.dylib` | 371504 |
| `Payload/SourceEngine.app/libvtex_dll.dylib` | 1070816 |

## Замыкание клиента: импорты и экспорты

- `libclient.dylib`: `{'libtier0': 59, 'libvstdlib': 13, 'libsteam_api': 10}`
- `libvstdlib.dylib`: `{'libtier0': 54}`
- `libtier0.dylib`: `{}`
- `libsteam_api.dylib`: `{}`

Импорты, отсутствующие в export trie указанного поставщика: `[]`.
