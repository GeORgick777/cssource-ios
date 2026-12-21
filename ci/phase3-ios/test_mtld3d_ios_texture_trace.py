"""Check that the renderer probe patches the pinned sources without mutating inputs."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from patch_d3d9metal_profile import MTLD3D_COMMIT
from patch_mtld3d_ios_texture_trace import BC_EDITS, EDITS, FRAME_EDITS, GPU_EDITS, patch_tree


UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/kanapitsas-mtld3d-native"


class MetalTextureTraceTest(unittest.TestCase):
    def test_pinned_trace_is_idempotent_and_brackets_the_metal_call(self):
        if not UPSTREAM.is_dir():
            self.skipTest("requires the pinned mtld3d checkout")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            files = {name for name, _, _ in (*EDITS, *BC_EDITS, *FRAME_EDITS, *GPU_EDITS)}
            for name in files:
                source = subprocess.check_output(
                    ["git", "-C", str(UPSTREAM), "show", f"{MTLD3D_COMMIT}:{name}"]
                )
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(source)

            self.assertEqual(patch_tree(root), len(files) + 1)
            self.assertEqual(patch_tree(root), 0)
            gpu_time = (root / GPU_EDITS[0][0]).read_bytes()
            self.assertLess(gpu_time.index(b"cssource_gpu_metrics::record"), gpu_time.index(b"if !perf_enabled()"))
            encoder = (root / EDITS[0][0]).read_bytes()
            self.assertLess(encoder.index(b'"texture.record'), encoder.index(
                b"self.batch_create_textures(", encoder.index(b'"texture.record')
            ))
            submit = encoder.split(b"fn finalize_submit(", 1)[1]
            self.assertLess(submit.index(b"apply_pass_rules(enc, no_present);"),
                            submit.index(b'"frame.submit seq='))
            self.assertLess(submit.index(b'"frame.pass seq='),
                            submit.index(b"enc.pass_state.take_finished_passes()"))
            self.assertIn(b'log::log_enabled!(target: "cssource::metal_frame", log::Level::Trace)', submit)
            self.assertIn(b"pass.commands().iter().filter(|cmd| cmd.is_draw()).count()", submit)
            texture = (root / EDITS[1][0]).read_bytes()
            positions = [texture.index(marker) for marker in (
                b'"texture.create.before', b'let texture = new_texture(device, &tex_desc, "mtld3d-tex");',
                b'"texture.create.return', b"let texture = texture?;",
            )]
            self.assertEqual(positions, sorted(positions))
            self.assertIn(b'tex_desc.mipmapLevelCount()', texture)
            self.assertIn(b'tex_desc.usage().0', texture)
            self.assertLess(texture.index(b'"refusing unsupported BC texture'), positions[0])
            device = (root / "windows/d3d9/src/device.rs").read_bytes()
            self.assertEqual(device.count(b"!mtld3d_core::pool::is_cpu_only(pool) && crate::direct3d9::unavailable_bc_format(format)"), 3)
            api = (root / "windows/d3d9/src/direct3d9.rs").read_bytes()
            self.assertIn(b"if unavailable_bc_format(check_format) {\n        return D3DERR_NOTAVAILABLE;", api)
            metal = (root / "unix/unix/src/metal/device.rs").read_bytes()
            self.assertIn(b"objc2::available!(ios = 16.4) && device.supportsBCTextureCompression()", metal)

            path = root / EDITS[1][0]
            path.write_bytes(texture.replace(b'"texture.create.return', b'"changed'))
            encoder_path = root / EDITS[0][0]
            original_encoder = encoder.replace(EDITS[0][2], EDITS[0][1])
            encoder_path.write_bytes(original_encoder)
            with self.assertRaises(ValueError):
                patch_tree(root)
            self.assertEqual(encoder_path.read_bytes(), original_encoder)
