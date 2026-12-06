import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('nvml_probe', ROOT / 'scripts/cluster/probe_nvml.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class NvmlDiagnosticTests(unittest.TestCase):
    def test_clean_environment_preserves_cuda_and_python_cache(self):
        env = {'LD_LIBRARY_PATH': '/bad', 'LD_PRELOAD': '/bad.so', 'LD_AUDIT': '/audit.so',
               'CUDA_VISIBLE_DEVICES': '2', 'PYTHONPATH': '/project:/cache', 'PATH': '/usr/bin'}
        clean = probe.clean_environment(env)
        self.assertEqual(clean, {'CUDA_VISIBLE_DEVICES': '2', 'PYTHONPATH': '/project:/cache', 'PATH': '/usr/bin'})
        self.assertIn('LD_LIBRARY_PATH', env)

    def test_library_version_error_is_not_treated_as_success(self):
        library = MagicMock()
        library.nvmlInit_v2.return_value = 18
        library.nvmlErrorString.return_value = b'Driver/library version mismatch'
        with patch.object(probe.ctypes, 'CDLL', return_value=library):
            result = probe.library_probe('libnvidia-ml.so.1')
        self.assertEqual(result['init_returncode'], 18)
        self.assertIn('mismatch', result['init_message'])
        library.nvmlSystemGetDriverVersion.assert_not_called()
        library.nvmlShutdown.assert_not_called()

    def test_missing_library_is_reported(self):
        with patch.object(probe.ctypes, 'CDLL', side_effect=OSError('not found')):
            result = probe.library_probe('/missing/libnvidia-ml.so.1')
        self.assertEqual(result['error'], 'not found')

    def test_inventory_excludes_linker_stubs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'libnvidia-ml.so.580.1').write_bytes(b'test fixture')
            (root / 'stubs').mkdir()
            (root / 'stubs/libnvidia-ml.so.1').write_bytes(b'stub fixture')
            entries = '\n'.join('libnvidia-ml.so.1 => ' + str(p) for p in
                                (root / 'libnvidia-ml.so.580.1', root / 'stubs/libnvidia-ml.so.1'))
            result = probe.candidates({}, entries)
            self.assertIn(str((root / 'libnvidia-ml.so.580.1').resolve()), result)
            self.assertFalse(any('stubs' in Path(p).parts for p in result))
