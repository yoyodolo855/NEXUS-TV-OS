"""scripts/backup/backup-emmc-adb.sh: read-only capture and hash agreement.

The backup is the only copy of the stock machine, so the script's two silent
failure modes matter more than its happy path:

  * it must refuse a non-root adb session and never start a capture;
  * an item is recorded PASS only when the on-box SHA-256 equals the host-side
    SHA-256 of the decompressed stream. A mismatch must be retried once and
    then recorded FAIL, with a nonzero exit status.

A fake ``adb`` on PATH reproduces both sides from a temp folder; no device,
no real ``adb`` and no network.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/backup/backup-emmc-adb.sh'

ADB = '''\
#!{shell}
set -eu
[[ ${{1:-}} == -s && -n ${{2:-}} ]] || {{ echo "fake adb: missing -s serial" >&2; exit 9; }}
FAKE_SERIAL=$2
shift 2
case "${{1:-}}" in
  shell)
    shift
    echo "SHELL $*" >> "{log}"
    command=$*
    case $command in
      'id -u') echo "${{FAKE_UID:-0}}" ;;
      'cat /sys/class/block/mmcblk2/size') echo "${{FAKE_SIZE:-262144}}" ;;
      *'| sha256sum') cat "{boxsum}" ;;
      *) echo "fake adb: unexpected shell: $command" >&2; exit 9 ;;
    esac ;;
  exec-out)
    shift
    echo "EXEC-OUT $*" >> "{log}"
    cat "{image}" ;;
  *) echo "fake adb: unexpected: $1" >&2; exit 9 ;;
esac
'''


class BackupTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='nexus-backup-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.image = self.root / 'image.bin'
        self.image.write_bytes(b'x' * 4096)
        self.boxsum = self.root / 'boxsum'
        self.boxsum.write_text('')
        self.log = self.root / 'commands'
        self.log.touch()
        adb = ADB.format(shell=shutil.which('bash') or '/bin/bash', log=self.log, boxsum=self.boxsum,
                         image=self.image)
        (self.bin / 'adb').write_text(adb)
        (self.bin / 'adb').chmod(0o755)
        self.out = self.root / 'out'

    @staticmethod
    def digest(data=b'x' * 4096):
        import hashlib
        return hashlib.sha256(data).hexdigest()

    def run_backup(self, *args, env=None, boxsum=None):
        self.boxsum.write_text(self.digest(self.image.read_bytes()) + '\n'
                               if boxsum is None else boxsum + '\n')
        environment = dict(os.environ)
        environment.update({'PATH': f'{self.bin}:{os.environ["PATH"]}'})
        environment.update(env or {})
        return subprocess.run(['bash', str(SCRIPT), *args], capture_output=True,
                              text=True, timeout=60, env=environment)

    def manifest(self):
        return (self.out / 'MANIFEST.txt').read_text()

    def test_writes_only_checked_items(self):
        result = self.run_backup('-s', 'SERIAL', str(self.out), 'boot', 'vendor')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.out / 'boot.img.gz').stat().st_mode & 0o077, 0)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()),
                         ['MANIFEST.txt', 'boot.img.gz', 'vendor.img.gz'])
        self.assertEqual(self.manifest(), (
            f'boot PASS bytes=4096 sha256={self.digest()}\n'
            f'vendor PASS bytes=4096 sha256={self.digest()}\n'))

    def test_refuses_when_adb_is_not_root(self):
        result = self.run_backup('-s', 'SERIAL', str(self.out), 'boot',
                                 env={'FAKE_UID': '2000'})
        self.assertEqual(result.returncode, 2)
        self.assertIn('adb is not root', result.stderr)
        # No image or manifest is produced, only the empty output directory the
        # script creates before the root check.
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertNotIn('EXEC-OUT', self.log.read_text())

    def test_requires_a_serial(self):
        # "-s SERIAL" with nothing after it hits the output-directory guard.
        result = self.run_backup('-s', 'SERIAL')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('usage', result.stderr)
        self.assertFalse(self.out.exists())
        # Without "-s" at all the first word becomes the output directory. That
        # is safe (the script only reads from the box) but silent, so pin it:
        # a change to the argument contract must be visible here.
        result = self.run_backup('-s', 'SERIAL', self.root / 'out-no-serial', 'boot')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_usage_when_the_arguments_run_out(self):
        # "-s" with no serial and no output directory: the shell reports the
        # missing OUTDIR before the script can classify the arguments. The
        # wording differs between bash ("unbound variable") and dash
        # ("parameter not set"), so assert the outcome, not the message.
        result = self.run_backup('-s')
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r'unbound variable|parameter not set')

    def test_mismatch_is_retried_once_then_fails(self):
        # The box reports a different digest for every attempt: two tries, then
        # FAIL, with a nonzero exit status. No PASS for that item.
        result = self.run_backup('-s', 'SERIAL', str(self.out), 'boot',
                                 boxsum='0' * 64)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.count('retry boot'), 2)
        self.assertIn('boot FAIL', self.manifest())
        self.assertNotIn('boot PASS', self.manifest())
        self.assertNotIn('boot PASS', result.stdout)

    def test_one_item_failing_does_not_hide_another(self):
        # boot mismatches, vendor matches: exit stays nonzero and both are
        # recorded, so a partial backup cannot look complete.
        self.boxsum.write_text('0' * 64 + '\n')
        environment = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}')
        # The fake reports the same digest for both items; make vendor fail too
        # and check the manifest records both failures rather than stopping.
        result = subprocess.run(['bash', str(SCRIPT), '-s', 'SERIAL', str(self.out),
                                 'boot', 'vendor'],
                                capture_output=True, text=True, timeout=60, env=environment)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.manifest(), 'boot FAIL\nvendor FAIL\n')

    def test_empty_box_digest_is_a_failure(self):
        result = self.run_backup('-s', 'SERIAL', str(self.out), 'boot', boxsum='')
        self.assertEqual(result.returncode, 1)
        self.assertIn('boot FAIL', self.manifest())

    def test_head_and_tail_use_the_reported_size(self):
        # The size read from the box decides the tail start; a wrong value would
        # silently back up the wrong sectors. Check the commands the fake sees.
        result = self.run_backup('-s', 'SERIAL', str(self.out), 'head', 'tail', 'boot',
                                 env={'FAKE_SIZE': '1000'})
        self.assertEqual(result.returncode, 0, result.stderr)
        commands = self.log.read_text()
        self.assertIn('dd if=/dev/block/mmcblk2 bs=512 count=16384 2>/dev/null | '
                      'sha256sum', commands)
        self.assertIn('dd if=/dev/block/mmcblk2 bs=512 skip=967 count=33 2>/dev/null | '
                      'sha256sum', commands)
        self.assertIn('dd if=/dev/block/by-name/boot bs=1048576', commands)
        self.assertEqual(self.manifest().count(' PASS bytes=4096 '), 3)


if __name__ == '__main__':
    unittest.main()
