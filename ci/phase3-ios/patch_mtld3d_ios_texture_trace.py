"""Apply the iPhoneOS BC capability fix and opt-in Metal tracing to mtld3d."""

from pathlib import Path
import sys


EDITS = (
    (
        "unix/unix/src/encoder.rs",
        b"        let desc = self.texture_desc_from_view(info);\n",
        b"""        let desc = self.texture_desc_from_view(info);
        #[cfg(target_os = "ios")]
        log::trace!(
            target: "cssource::metal_texture",
            "texture.record id={:#x} d3d_format={:#x} flags={:#x} requested_usage={:#x}",
            desc.tex_id,
            info.d3d_format(),
            desc.flags.bits(),
            info.usage_flags().bits(),
        );
""",
    ),
    (
        "unix/unix/src/metal/texture.rs",
        b'    let texture = new_texture(device, &tex_desc, "mtld3d-tex")?;\n',
        rb'''    #[cfg(target_os = "ios")]
    log::trace!(
        target: "cssource::metal_texture",
        "texture.create.before id={:#x} size={}x{}x{} mips={} type={} format={:?} \
         metal_format={} usage={:#x} storage={} samples={} array_length={}",
        desc.tex_id,
        tex_desc.width(),
        tex_desc.height(),
        tex_desc.depth(),
        tex_desc.mipmapLevelCount(),
        tex_desc.textureType().0,
        desc.pixel_format,
        tex_desc.pixelFormat().0,
        tex_desc.usage().0,
        tex_desc.storageMode().0,
        tex_desc.sampleCount(),
        tex_desc.arrayLength(),
    );
    let texture = new_texture(device, &tex_desc, "mtld3d-tex");
    #[cfg(target_os = "ios")]
    log::trace!(
        target: "cssource::metal_texture",
        "texture.create.return id={:#x} created={}",
        desc.tex_id,
        texture.is_some(),
    );
    let texture = texture?;
''',
    ),
)

BC_EDITS = (
    (
        "unix/shared/src/mtl.rs",
        b"        const VISIBILITY_OFFSET_256K = 1 << 7;\n",
        b"""        const VISIBILITY_OFFSET_256K = 1 << 7;
        /// Metal accepts textures that use BC compression on this device.
        const BC_TEXTURE_COMPRESSION = 1 << 8;
""",
    ),
    (
        "unix/unix/src/metal/device.rs",
        b"    Some((name, registry_id, caps))\n",
        b"""    #[cfg(target_os = "ios")]
    {
        let supports_bc = supports_bc_texture_compression(&device);
        caps.set(DeviceCapsFlags::BC_TEXTURE_COMPRESSION, supports_bc);
        log::info!(target: LOG_TARGET, "Metal BC texture compression supported={supports_bc}");
    }
    Some((name, registry_id, caps))
""",
    ),
    (
        "unix/unix/src/metal/device.rs",
        b"/// True when the device can create border-colour samplers.\n",
        b"""/// Whether this iPhoneOS device accepts native BC textures.
#[cfg(target_os = "ios")]
pub(super) fn supports_bc_texture_compression(device: &ProtocolObject<dyn MTLDevice>) -> bool {
    objc2::available!(ios = 16.4) && device.supportsBCTextureCompression()
}

/// True when the device can create border-colour samplers.
""",
    ),
    (
        "windows/d3d9/src/direct3d9.rs",
        b"/// Whether the packed 16-bit Metal formats exist natively on this device.\n",
        b"""/// True when this D3D format needs BC support that iPhoneOS does not expose.
#[cfg(target_os = "ios")]
pub(crate) fn unavailable_bc_format(format: u32) -> bool {
    (mtld3d_core::format::is_dxt_format(format) || format == D3DFMT_ATI1)
        && !device_caps_flags().contains(DeviceCapsFlags::BC_TEXTURE_COMPRESSION)
}

/// Whether the packed 16-bit Metal formats exist natively on this device.
""",
    ),
    (
        "windows/d3d9/src/direct3d9.rs",
        b"    // `caps.dfFormats = false` hides the DF fourccs (INTZ stays): an engine\n",
        b"""    #[cfg(target_os = "ios")]
    if unavailable_bc_format(check_format) {
        return D3DERR_NOTAVAILABLE;
    }
    // `caps.dfFormats = false` hides the DF fourccs (INTZ stays): an engine
""",
    ),
    *(
        (
            "windows/d3d9/src/device.rs",
            anchor,
            b"""    #[cfg(target_os = "ios")]
    if !mtld3d_core::pool::is_cpu_only(pool) && crate::direct3d9::unavailable_bc_format(format) {
        null_out(texture);
        return D3DERR_NOTAVAILABLE;
    }
""" + anchor,
        )
        for anchor in (
            b"    // D3DUSAGE_WRITEONLY is a vertex/index-buffer-only flag; on a texture it is\n",
            b"    // NULL exists as a 2D render target alone, in no pool as a volume.\n",
            b"    // D3DUSAGE_WRITEONLY is a vertex/index-buffer-only flag; on a cube texture it\n",
        )
    ),
    (
        "unix/unix/src/metal/texture.rs",
        b"    let mtl_format = mtl_pixel_format(desc.pixel_format);\n    let is_depth",
        b"""    #[cfg(target_os = "ios")]
    if desc.pixel_format.block_layout().width() > 1 && !super::device::supports_bc_texture_compression(device) {
        mtld3d_shared::log_once_warn_by!(
            target: crate::LOG_TARGET,
            key: desc.tex_id,
            "refusing unsupported BC texture id={:#x} format={:?} before Metal allocation",
            desc.tex_id,
            desc.pixel_format,
        );
        return None;
    }
    let mtl_format = mtl_pixel_format(desc.pixel_format);
    let is_depth""",
    ),
)

FRAME_EDITS = (
    (
        "unix/unix/src/encoder.rs",
        b"    log_cascade_frame_summary(enc);\n",
        rb'''    #[cfg(target_os = "ios")]
    {
        let seq = frame.header().submit_seq;
        if (seq <= 12 || (120..=124).contains(&seq) || (360..=365).contains(&seq))
            && log::log_enabled!(target: "cssource::metal_frame", log::Level::Trace)
        {
            let backbuffer = frame.backbuffer_handle();
            let passes = enc.pass_state.passes();
            log::trace!(
                target: "cssource::metal_frame",
                "frame.submit seq={seq} no_present={no_present} passes={}",
                passes.len(),
            );
            for (index, pass) in passes.iter().enumerate() {
                let draws = pass.commands().iter().filter(|cmd| cmd.is_draw()).count();
                log::trace!(
                    target: "cssource::metal_frame",
                    "frame.pass seq={seq} index={index} upload={} backbuffer={} draws={draws} \
                     viewport={:?} color={:?}/{:?} stencil={:?}/{:?}",
                    index < upload_pass_count,
                    pass.color_texture() == backbuffer,
                    pass.viewport(),
                    pass.color_load(),
                    pass.color_store(),
                    pass.stencil_load(),
                    pass.stencil_store(),
                );
            }
        }
    }
    log_cascade_frame_summary(enc);
''',
    ),
)

GPU_EDITS = (
    (
        "unix/unix/src/metal/gpu_time.rs",
        b"/// One role's sums since the last drain.\n",
        b"#[cfg(target_os = \"ios\")]\npub(super) mod cssource_gpu_metrics;\n\n/// One role's sums since the last drain.\n",
    ),
    (
        "unix/unix/src/metal/gpu_time.rs",
        b"        if !perf_enabled() {\n",
        b"""        #[cfg(target_os = "ios")]
        cssource_gpu_metrics::record(|| cb.GPUStartTime(), || cb.GPUEndTime());
        if !perf_enabled() {
""",
    ),
    (
        "unix/unix/src/metal/command.rs",
        b"    cb.commit();\n}\n\n/// Put `cb` into the in-flight map",
        b'''    #[cfg(target_os = "ios")]
    super::gpu_time::cssource_gpu_metrics::commit(|| cb.commit());
    #[cfg(not(target_os = "ios"))]
    cb.commit();
}

/// Put `cb` into the in-flight map''',
    ),
    (
        "unix/unix/src/metal/presenter.rs",
        b"                count_paced_present(att, displayed);",
        b'''                #[cfg(target_os = "ios")]
                super::gpu_time::cssource_gpu_metrics::presented(displayed);
                count_paced_present(att, displayed);''',
    ),
)


def patch_tree(root: Path) -> int:
    pending = {}
    for name, anchor, replacement in (*EDITS, *BC_EDITS, *FRAME_EDITS, *GPU_EDITS):
        path = root / name
        data = pending[path] if path in pending else path.read_bytes()
        if b"\r\n" in data:
            anchor = anchor.replace(b"\n", b"\r\n")
            replacement = replacement.replace(b"\n", b"\r\n")
        if data.count(replacement) == 1 and data.count(anchor) == replacement.count(anchor):
            continue
        if data.count(anchor) != 1 or replacement in data:
            raise ValueError(f"expected one iPhoneOS texture patch anchor in {path}")
        pending[path] = data.replace(anchor, replacement, 1)
    telemetry = root / "unix/unix/src/metal/gpu_time/cssource_gpu_metrics.rs"
    asset = (Path(__file__).with_name("mobile") / "gpu_metrics.rs").read_bytes()
    if not telemetry.exists() or telemetry.read_bytes() != asset:
        telemetry.parent.mkdir(parents=True, exist_ok=True)
        pending[telemetry] = asset
    for path, data in pending.items():
        path.write_bytes(data)
    return len(pending)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: patch_mtld3d_ios_texture_trace.py <private-mtld3d-tree>")
    try:
        changed = patch_tree(Path(sys.argv[1]))
    except (OSError, ValueError) as error:
        sys.exit(f"ERROR: {error}")
    print(f"mtld3d iOS texture capability and trace: {changed} files changed")
