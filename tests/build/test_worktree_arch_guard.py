"""Tests for the work-tree architecture guard.

The guard exists because a stale `# Linux/x86` config in an arm64 build directory was
twice read as evidence about an arm64 artifact. Its own failure mode is the same one:
missing a wrong-arch file, or flagging a correct one. Both directions are pinned here.
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    'archguard', ROOT / 'scripts/build/check-worktree-arch.py')
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


def write(path: Path, arch):
    path.parent.mkdir(parents=True, exist_ok=True)
    head = ('#\n# Automatically generated file; DO NOT EDIT.\n'
            f'# Linux/{arch} 6.1.172 Kernel Configuration\n#\n')
    path.write_text(head + 'CONFIG_ARM64=y\n')


class Verdict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_all_arm64_passes(self):
        write(self.root / 'a' / '.config', 'arm64')
        write(self.root / 'b' / '.config.old', 'arm64')
        self.assertEqual(guard.main([str(self.root)]), 0)

    def test_one_x86_config_fails(self):
        write(self.root / 'a' / '.config', 'arm64')
        write(self.root / 'b' / '.config', 'x86')
        self.assertEqual(guard.main([str(self.root)]), 1)

    def test_the_arm64_copy_in_the_same_directory_still_passes(self):
        # This is the real shape: an x86 .config beside an arm64 .config.old.
        write(self.root / 'd' / '.config', 'x86')
        write(self.root / 'd' / '.config.old', 'arm64')
        self.assertEqual(guard.main([str(self.root)]), 1)
        # and with the stale one removed it passes
        (self.root / 'd' / '.config').unlink()
        self.assertEqual(guard.main([str(self.root)]), 0)

    def test_a_config_without_a_header_is_reported(self):
        # Unknown provenance is not evidence about arm64 either.
        p = self.root / 'c' / '.config'
        p.parent.mkdir(parents=True)
        p.write_text('CONFIG_ARM64=y\n')
        self.assertEqual(guard.main([str(self.root)]), 1)

    def test_an_unrelated_architecture_is_reported(self):
        write(self.root / 'c' / '.config', 'riscv')
        self.assertEqual(guard.main([str(self.root)]), 1)

    def test_missing_root_is_a_usage_error(self):
        self.assertEqual(guard.main([str(self.root / 'nope')]), 2)
        self.assertEqual(guard.main([]), 2)

    def test_expect_override(self):
        write(self.root / 'c' / '.config', 'x86')
        self.assertEqual(guard.main([str(self.root), '--expect', 'x86']), 0)


class CommandLine(unittest.TestCase):
    def test_cli_prints_a_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp) / 'a' / '.config', 'arm64')
            result = subprocess.run(
                [sys.executable, '-I', '-B',
                 str(ROOT / 'scripts/build/check-worktree-arch.py'), tmp],
                capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('ARCH CHECK: PASS', result.stdout)


if __name__ == '__main__':
    unittest.main()
