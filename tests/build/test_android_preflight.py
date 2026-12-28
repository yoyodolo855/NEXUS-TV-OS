"""Exercise the CLI with synthetic host readings only."""
import contextlib
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/build/android-preflight.py'
spec = importlib.util.spec_from_file_location('preflight', SCRIPT)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
GB = 10**9


def volume(device, free, inodes=50000):
    return SimpleNamespace(device=device, free=free, inodes=inodes)


class Preflight(unittest.TestCase):
    def setUp(self):
        self.files = {
            '/etc/os-release': 'ID=ubuntu\nVERSION_ID="18.04"\n',
            '/proc/meminfo': 'MemTotal: 62500000 kB\nMemAvailable: 5000000 kB\nSwapTotal: 99000000 kB',
            '/proc/self/cgroup': '0::/private/group',
            '/sys/fs/cgroup/private/group/memory.max': 'max',
            '/sys/fs/cgroup/private/memory.max': str(64 * GB),
            '/sys/fs/cgroup/cgroup.controllers': 'memory cpu',
        }
        self.host = SimpleNamespace(sysname='Linux', machine='x86_64', nodename='private')
        self.volumes = [volume(1, 400 * GB), volume(1, 400 * GB)]
        self.tools = {'git', 'repo'}

    def read(self, path):
        if str(path) not in self.files:
            raise FileNotFoundError('private')
        return self.files[str(path)]

    def check(self, expected):
        output = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(app, 'read', self.read))
            stack.enter_context(patch.object(app.os, 'uname', return_value=self.host))
            stack.enter_context(patch.object(app, 'cpu_count', return_value=4))
            stack.enter_context(patch.object(app, 'volume', side_effect=self.volumes))
            stack.enter_context(patch.object(app.shutil, 'which', side_effect=self.tools.__contains__))
            stack.enter_context(contextlib.redirect_stdout(output))
            status = app.main(['--source', '/private/src', '--output', '/private/out'])
        text = output.getvalue()
        self.assertNotIn('private', text)
        self.assertEqual(status, expected, text)
        return text

    def test_boundaries_and_advisories(self):
        text = self.check(0)
        self.assertIn('optional', text)
        self.assertIn('400000000000', text)
        self.assertIn('not build approval', text)

    def test_swap_cannot_compensate(self):
        self.files['/proc/meminfo'] = 'MemTotal: 8000000 kB\nSwapTotal: 99000000 kB'
        self.assertIn('FAIL RAM', self.check(1))

    def test_ancestor_limit(self):
        self.files['/sys/fs/cgroup/private/memory.max'] = str(64 * GB - 1)
        self.assertIn('FAIL RAM', self.check(1))

    def test_unknown_limits(self):
        for value in ['garbage', '-1', '']:
            self.files['/sys/fs/cgroup/private/memory.max'] = value
            self.assertIn('UNKNOWN', self.check(1))
        self.files['/proc/self/cgroup'] = '4:memory:/private'
        self.check(1)

    def test_root_group(self):
        self.files['/proc/self/cgroup'] = '0::/'
        self.check(0)
        self.files['/sys/fs/cgroup/memory.max'] = '1234'
        self.check(1)

    def test_shared_volume(self):
        self.volumes[1].free -= 1
        self.check(1)

    def test_split_volumes(self):
        self.volumes = [volume(1, 250 * GB), volume(2, 150 * GB)]
        self.check(0)
        for disk in self.volumes:
            disk.free -= 1
            self.check(1)
            disk.free += 1
        self.volumes[1].inodes = 0
        self.check(1)

    def test_unavailable_measurements(self):
        self.volumes[0] = PermissionError('private')
        del self.files['/proc/meminfo']
        self.assertIn('UNKNOWN', self.check(1))

    def test_host_and_sync_requirements(self):
        self.host.machine = 'aarch64'
        self.check(1)
        self.host.machine = 'x86_64'
        self.files['/etc/os-release'] = 'ID=ubuntu\nVERSION_ID=16.04'
        self.check(1)
        self.files['/etc/os-release'] = 'ID=ubuntu\nVERSION_ID=24.04'
        self.tools.remove('repo')
        self.assertIn('FAIL repo', self.check(1))

    def test_volume_uses_unprivileged_counts(self):
        stat = SimpleNamespace(st_dev=42, st_mode=0o40755)
        fs = SimpleNamespace(f_frsize=4096, f_bavail=10, f_favail=9, f_flag=0)
        with patch.object(app.os, 'stat', return_value=stat), patch.object(app.os, 'statvfs', return_value=fs), \
                patch.object(app.os, 'access', return_value=True) as access:
            result = app.volume('fixture')
            access.return_value = False
            with self.assertRaises(ValueError):
                app.volume('fixture')
        self.assertEqual((result.device, result.free, result.inodes), (42, 40960, 9))


if __name__ == '__main__':
    unittest.main()
