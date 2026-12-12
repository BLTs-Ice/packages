"""The installed ARMv7 Omarchy closure has one usable external Qt runtime."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / 'ci/container-verify'


class OmarchyRuntime(unittest.TestCase):
    QT_PACKAGES = (
        'qt6-base',
        'qt6-declarative',
        'qt6-imageformats',
        'qt6-multimedia',
        'qt6-svg',
        'qt6-wayland',
    )

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.bin = self.work / 'bin'
        self.bin.mkdir()
        self.log = self.work / 'calls'
        self.write_command('timeout', r'''
if [[ ${1:-} == -k ]]; then shift 2; fi
shift
exec "$@"
''')
        self.write_command('pacman', r'''
{
  printf 'pacman'
  printf ' %s' "$@"
  printf '\n'
} >> "$CALL_LOG"
if [[ ${1:-} == -Qoq && $# == 2 ]]; then
  echo quickshell
  exit 0
fi
if [[ ${1:-} != -Q || $# != 2 ]]; then
  echo "unexpected pacman arguments: $*" >&2
  exit 64
fi
case $2 in
  omarchy-a) echo 'omarchy-a 0.4.10-6' ;;
  qt6-base) echo "qt6-base ${QT6_BASE_VERSION:-6.12.1-1}" ;;
  qt6-declarative) echo "qt6-declarative ${QT6_DECLARATIVE_VERSION:-6.12.1-2}" ;;
  qt6-imageformats) echo "qt6-imageformats ${QT6_IMAGEFORMATS_VERSION:-6.12.1-1}" ;;
  qt6-multimedia) echo "qt6-multimedia ${QT6_MULTIMEDIA_VERSION:-6.12.1-1}" ;;
  qt6-svg) echo "qt6-svg ${QT6_SVG_VERSION:-6.12.1-1}" ;;
  qt6-wayland) echo "qt6-wayland ${QT6_WAYLAND_VERSION:-6.12.1-1}" ;;
  *) echo "unexpected package: $2" >&2; exit 64 ;;
esac
''')
        self.write_command('ldd', r'''
printf 'ldd %s\n' "$*" >> "$CALL_LOG"
if [[ -n ${LDD_ERROR:-} ]]; then
  printf '%s\n' "$LDD_ERROR" >&2
  exit 1
fi
echo 'libQt6Core.so.6 => /usr/lib/libQt6Core.so.6 (0x00001000)'
if [[ -n ${MISSING_LIBRARY:-} ]]; then
  printf '%s => not found\n' "$MISSING_LIBRARY"
fi
''')
        self.write_command('qs', r'''
printf 'qs %s\n' "$*" >> "$CALL_LOG"
printf '%s\n' "${QUICKSHELL_OUTPUT:-quickshell 0.3.2, revision abcdef0}"
exit "${QUICKSHELL_STATUS:-0}"
''')

    def write_command(self, name, body):
        path = self.bin / name
        path.write_text('#!/usr/bin/env bash\nset -euo pipefail\n' + body.lstrip())
        path.chmod(0o755)

    def run_verify(self, arch='armv7h', **overrides):
        env = {
            **os.environ,
            'ORCHARD_ARCH': arch,
            'CALL_LOG': str(self.log),
            'PATH': str(self.bin) + os.pathsep + os.environ['PATH'],
            **overrides,
        }
        command = f'source {shlex.quote(str(VERIFY))}; verify_armv7_omarchy_runtime'
        return subprocess.run(
            [shutil.which('bash'), '-c', command],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_armv7_runs_quickshell_and_the_explicit_qt_runtime(self):
        result = self.run_verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('quickshell 0.3.2', result.stdout)
        self.assertIn('armv7h omarchy-a: Qt runtime 6.12.1', result.stdout)
        calls = self.calls()
        queried = [line.removeprefix('pacman -Q ') for line in calls
                   if line.startswith('pacman -Q qt6-')]
        self.assertEqual(queried, list(self.QT_PACKAGES))
        self.assertIn(f'pacman -Qoq {self.bin / "qs"}', calls)
        self.assertTrue(any(line.startswith('ldd ') for line in calls))
        self.assertIn('qs --version', calls)

    def test_aarch64_does_not_invoke_armv7_runtime_checks(self):
        result = self.run_verify(arch='aarch64')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [])

    def test_a_missing_shared_library_names_the_failure(self):
        result = self.run_verify(MISSING_LIBRARY='libQt6WaylandClient.so.6')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('qs has missing shared libraries', result.stderr)
        self.assertIn('libQt6WaylandClient.so.6', result.stderr)

    def test_quickshell_must_start_and_report_its_version(self):
        result = self.run_verify(
            QUICKSHELL_STATUS='127',
            QUICKSHELL_OUTPUT='quickshell: symbol lookup error: undefined symbol',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('qs could not report a Quickshell version', result.stderr)
        self.assertIn('undefined symbol', result.stderr)

        result = self.run_verify(QUICKSHELL_OUTPUT='version unavailable')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('qs returned no Quickshell version', result.stderr)

    def test_qt_upstream_version_skew_prints_every_package(self):
        result = self.run_verify(QT6_DECLARATIVE_VERSION='6.11.2-2')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Qt runtime packages do not share one upstream version', result.stderr)
        for package in self.QT_PACKAGES:
            self.assertIn(f'  {package} ', result.stderr)

    def test_qt_epoch_and_package_releases_do_not_create_false_skew(self):
        result = self.run_verify(
            QT6_BASE_VERSION='1:6.12.1-1.1',
            QT6_DECLARATIVE_VERSION='6.12.1-9',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Qt runtime 6.12.1', result.stdout)

    def test_qt_and_quickshell_stay_outside_the_orchard_repository(self):
        # Except qt6-declarative: touch flicks as on a tablet in every Qt Quick
        # app (packages/qt6-declarative), pinned to qt6-base's exact version.
        for package in ('quickshell', *self.QT_PACKAGES):
            if package != 'qt6-declarative':
                self.assertFalse((ROOT / 'packages' / package).exists(), package)
        text = VERIFY.read_text()
        installed = text.index('pacman -Qk "${ours[@]}"')
        checked = text.index('\nverify_armv7_omarchy_runtime\n', installed)
        self.assertLess(installed, checked)


if __name__ == '__main__':
    unittest.main()
