#!/usr/bin/env python3
"""Group the raw Apple nm -u output from the Tier1 archive."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ENGINE_SYMBOLS = {
    "_Error": ("tier0/dbg.cpp", "Tier0"),
    "_Warning": ("tier0/dbg.cpp", "Tier0"),
    "_Msg": ("tier0/dbg.cpp", "Tier0"),
    "_CommandLine_Tier0": ("tier0/commandline.cpp", "Tier0"),
    "_Plat_IsInDebugSession": ("tier0/platform_posix.cpp", "Tier0/platform"),
    "_Plat_localtime": ("tier0/platform_posix.cpp", "Tier0/platform"),
    "_ThreadGetCurrentId": ("tier0/threadtools.cpp", "Tier0/platform"),
    "_ThreadInMainThread": ("tier0/threadtools.cpp", "Tier0/platform"),
    "_LoggingSystem_LogDirect": ("tier0/logging.cpp", "Tier0"),
    "_g_pCVar": ("tier1/tier1.cpp", "Tier1 global"),
    "_KeyValuesSystem": ("vstdlib/KeyValuesSystem.cpp", "vstdlib"),
    "__Z13V_binarytohex": ("tier1/strtools.cpp", "Tier1"),
    "__Z18V_MakeAbsolutePath": ("tier1/strtools.cpp", "Tier1"),
    "__Z18V_FixDoubleSlashes": ("tier1/strtools.cpp", "Tier1"),
    "__Z9V_stricmp": ("tier1/strtools.cpp", "Tier1"),
    "__ZN10CUtlBuffer": ("tier1/utlbuffer.cpp / utlbufferutil.cpp", "Tier1"),
    "__ZN10CUtlString": ("tier1/utlstring.cpp", "Tier1"),
    "__ZN9KeyValues": ("tier1/KeyValues.cpp", "Tier1"),
    "__ZN6snappy": ("tier1/snappy.cpp", "Tier1"),
    "_LzmaDec_": ("utils/lzma/C/LzmaDec.c", "Tier1"),
}


def classify(symbol: str) -> tuple[str, str, str]:
    for prefix, (source, component) in ENGINE_SYMBOLS.items():
        if symbol.startswith(prefix):
            return source, component, "VERIFIED"
    if symbol.startswith((
        "__cxa_",
        "__gxx_",
        "__Unwind",
        "___",
        "__ZSt",
        "__ZNSt",
        "__ZTISt",
        "__ZTVSt",
        "__ZTVN10__cxxabiv1",
    )):
        return "Apple C/C++ runtime", "C/C++ runtime", "SYSTEM"
    if symbol.startswith(("_pthread", "pthread_")):
        return "Apple libSystem", "pthread", "SYSTEM"
    if symbol.startswith(("_malloc", "_calloc", "_free", "_realloc", "_mem", "_str", "_wcs", "_f", "_qsort", "_time", "_clock", "_get", "_stat", "_close", "_read", "_write", "_iconv", "_pow", "_atoi", "_atof", "_sscanf", "_sched")):
        return "Apple libSystem", "POSIX/system", "SYSTEM"
    if symbol.startswith("__Z"):
        return "C++ symbol; demangle raw nm output", "UNKNOWN engine/external", "UNKNOWN"
    return "unmapped; inspect raw nm output", "UNKNOWN external", "UNKNOWN"


def main() -> int:
    if len(sys.argv) != 3:
        print(f"usage: {sys.argv[0]} <nm-undefined.txt> <output.tsv>", file=sys.stderr)
        return 2
    source = Path(sys.argv[1]).read_text(encoding="utf-8")
    rows: list[str] = ["symbol\tsource\tcomponent\tstatus"]
    seen: set[str] = set()
    for line in source.splitlines():
        line = line.strip()
        if not line or line.endswith(":") or line.startswith("+"):
            continue
        symbol = re.sub(r"^U\s+", "", line)
        if symbol in seen:
            continue
        seen.add(symbol)
        implementation, component, status = classify(symbol)
        rows.append(f"{symbol}\t{implementation}\t{component}\t{status}")
    Path(sys.argv[2]).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
