#!/usr/bin/env python3
"""Apply the minimal Phase 3 diagnostics adaptation to pinned upstream."""

from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str) -> None:
    data = path.read_text(encoding="utf-8")
    if data.count(old) != 1:
        raise RuntimeError(f"expected one occurrence in {path}: {old!r}")
    path.write_text(data.replace(old, new, 1), encoding="utf-8")


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    source = Path(sys.argv[1]) / "appframework/AppSystemGroup.cpp"
    replace_once(
        source,
        '#include "interface.h"\n',
        '#include "interface.h"\n#include "tier0/dbg.h"\n#include <os/log.h>\n',
    )
    replace_once(
        source,
        "\tm_nErrorStage = NONE;\n",
        '\tm_nErrorStage = NONE;\n\tMsg( "[cssource] AppSystem stage=CREATION\\n" );\n',
    )
    replace_once(
        source,
        "\t// Let all systems know about each other\n",
        '\tMsg( "[cssource] AppSystem stage=CONNECTION\\n" );\n\n\t// Let all systems know about each other\n',
    )
    replace_once(
        source,
        "\t// Allow the application to do some work before init\n",
        '\tos_log( OS_LOG_DEFAULT, "SOURCE_SYSTEMS_CONNECTED" );\n\tMsg( "[cssource] AppSystem stage=CONNECTION complete\\n" );\n\n\t// Allow the application to do some work before init\n',
    )
    replace_once(
        source,
        "\tif ( !PreInit() )\n",
        '\tMsg( "[cssource] AppSystem stage=PREINITIALIZATION\\n" );\n\tif ( !PreInit() )\n',
    )
    replace_once(
        source,
        "\t// Call Init on all App Systems\n",
        '\tos_log( OS_LOG_DEFAULT, "SOURCE_PREINIT_OK" );\n\tMsg( "[cssource] AppSystem stage=PREINITIALIZATION complete\\n" );\n\n\t// Call Init on all App Systems\n',
    )
    replace_once(
        source,
        "\tint nRetVal = InitSystems();\n",
        '\tMsg( "[cssource] AppSystem stage=INITIALIZATION\\n" );\n\tint nRetVal = InitSystems();\n',
    )
    replace_once(
        source,
        "\treturn nRetVal;\n}\n\nvoid CAppSystemGroup::OnShutdown()",
        '\tos_log( OS_LOG_DEFAULT, "SOURCE_INITSYSTEMS_OK" );\n\tos_log( OS_LOG_DEFAULT, "SOURCE_BOOTSTRAP_COMPLETE" );\n\tMsg( "[cssource] AppSystem stage=INITIALIZATION complete\\n" );\n\treturn nRetVal;\n}\n\nvoid CAppSystemGroup::OnShutdown()',
    )
    replace_once(
        source,
        "void CAppSystemGroup::OnShutdown()\n{\n",
        'void CAppSystemGroup::OnShutdown()\n{\n\tMsg( "[cssource] AppSystem stage=SHUTDOWN\\n" );\n',
    )
    replace_once(
        source,
        "\tDestroy();\n}\n\n\n\t\n//-----------------------------------------------------------------------------\n//\n// This class represents a group",
        '\tDestroy();\n\tos_log( OS_LOG_DEFAULT, "SOURCE_SHUTDOWN_COMPLETE" );\n}\n\n\n\t\n//-----------------------------------------------------------------------------\n//\n// This class represents a group',
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
