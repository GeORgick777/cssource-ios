#!/usr/bin/env python3
"""Compare Source shaderapidx9 D3D9-shaped calls with pinned ToGLES definitions."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


def git(source: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(source), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def methods(text: str, interface: str) -> set[str]:
    pattern = re.compile(rf"\b{interface}::(\w+)\s*\(")
    return set(pattern.findall(text))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    source = args.upstream.resolve()
    shader_dir = source / "materialsystem/shaderapidx9"
    togles_file = source / "togles/linuxwin/dxabstract.cpp"
    device_text = (shader_dir / "shaderdevicedx8.cpp").read_text(encoding="utf-8", errors="replace")
    api_text = (shader_dir / "shaderapidx8.cpp").read_text(encoding="utf-8", errors="replace")
    gl_text = togles_file.read_text(encoding="utf-8", errors="replace")
    interface_headers = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in (source / "public/togles").rglob("*")
        if path.is_file() and path.suffix in {".h", ".inl"}
    )

    # The shader device's direct call sites are a conservative inventory; indirect
    # calls through helpers and virtual dispatch remain subject to full build/runtime.
    call_names = set(
        re.findall(r"(?:D3D\(\)|Dx9Device\(\))->([A-Za-z_]\w*)\s*\(", device_text + api_text)
    )
    definitions = {
        "IDirect3D9": methods(gl_text + interface_headers, "IDirect3D9"),
        "IDirect3DDevice9": methods(gl_text + interface_headers, "IDirect3DDevice9"),
    }
    used_device_names = {
        name for name in call_names
        if re.search(rf"Dx9Device\(\)->{re.escape(name)}\s*\(", device_text + api_text)
    }
    used_d3d_names = {
        name for name in call_names
        if re.search(rf"D3D\(\)->{re.escape(name)}\s*\(", device_text + api_text)
    }
    report = {
        "upstream_revision": git(source, "rev-parse", "HEAD"),
        "call_graph_scope": "direct member calls compared with ToGLES .cpp plus public/togles inline declarations/definitions; indirect dispatch remains outside scope",
        "idirect3d9_direct_calls": sorted(used_d3d_names),
        "idirect3d9_implementations_found": sorted(used_d3d_names & definitions["IDirect3D9"]),
        "idirect3d9_direct_call_names_without_out_of_line_definition": sorted(used_d3d_names - definitions["IDirect3D9"]),
        "idirect3ddevice9_direct_calls": sorted(used_device_names),
        "idirect3ddevice9_implementations_found": sorted(used_device_names & definitions["IDirect3DDevice9"]),
        "idirect3ddevice9_direct_call_names_without_out_of_line_definition": sorted(used_device_names - definitions["IDirect3DDevice9"]),
        "call_names_without_out_of_line_definition_note": "These names may be inline API methods, wrapper aliases, or inherited shader API methods; this source inventory does not establish unresolved symbols.",
        "togles_factory_present": bool(re.search(r"\bDirect3DCreate9\s*\(", gl_text)),
        "togles_license_present": "TOGL CODE LICENSE" in gl_text,
        "gles_profile_claim": "unknown until runtime GL_VERSION and shader execution evidence",
        "indirect_virtual_calls_fully_audited": False,
    }
    output = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8", newline="\n")
    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
