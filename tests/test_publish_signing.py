"""ci/publish's signed copies of the pacman repositories, and the key orchard-keyring carries.

The signed-copy part of ci/publish runs against releases kept in directories (a gh that reads and
writes them), its container replaced by the host, and a throwaway key: the copy gets every package
of the unsigned release with a signature that orchard.gpg verifies, the index signed, and loses what
the release no longer has; a copy signed with another key is signed again whole.
"""
import base64
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import importlib.machinery
import importlib.util
loader = importlib.machinery.SourceFileLoader('pkgrepo', str(ROOT / 'tools/pkgrepo'))
spec = importlib.util.spec_from_loader('pkgrepo', loader)
pkgrepo = importlib.util.module_from_spec(spec)
loader.exec_module(pkgrepo)

KEYRING = ROOT / 'packages/orchard-keyring/arch'
GPG = shutil.which('gpg')


def section(text, start, end):
    return text[text.index(start):text.index(end)]


def fingerprints(armored):
    """The v4 fingerprints of the primary keys in armored public key blocks (RFC 4880 4.2, 12.2), without gpg."""
    found = []
    for block in armored.split('-----BEGIN PGP PUBLIC KEY BLOCK-----')[1:]:
        lines = block.split('-----END')[0].strip('\n').splitlines()
        body = lines[lines.index('') + 1:] if '' in lines else lines
        data = base64.b64decode(''.join(line for line in body if not line.startswith('=')))
        at = 0
        while at < len(data):
            tag = data[at]
            assert tag & 0x80, 'not an OpenPGP packet'
            if tag & 0x40:  # new format
                kind, first = tag & 0x3f, data[at + 1]
                if first < 192:
                    length, start = first, at + 2
                elif first < 224:
                    length, start = ((first - 192) << 8) + data[at + 2] + 192, at + 3
                else:
                    length, start = int.from_bytes(data[at + 2:at + 6], 'big'), at + 6
            else:
                kind, width = (tag >> 2) & 0xf, (1, 2, 4)[tag & 3]
                length, start = int.from_bytes(data[at + 1:at + 1 + width], 'big'), at + 1 + width
            packet = data[start:start + length]
            if kind == 6:
                assert packet[0] == 4, 'not a v4 key'
                found.append(hashlib.sha1(b'\x99' + len(packet).to_bytes(2, 'big') + packet).hexdigest().upper())
            at = start + length
    return found


class Keyring(unittest.TestCase):
    def test_trusted_is_the_key_it_carries(self):
        self.assertEqual(sorted(pkgrepo.signing_fingerprints()), sorted(fingerprints((KEYRING / 'orchard.gpg').read_text())))
        for line in (KEYRING / 'orchard-trusted').read_text().splitlines():
            self.assertRegex(line, r'^[0-9A-F]{40}:4:$', 'pacman-key --populate reads FINGERPRINT:4: (full trust)')

    def test_no_key_is_revoked(self):
        self.assertEqual((KEYRING / 'orchard-revoked').read_text().split(), [])

    def test_the_recipe_installs_what_pacman_key_populates(self):
        recipe = (KEYRING / 'PKGBUILD').read_text()
        self.assertIn('/usr/share/pacman/keyrings', recipe)
        for name in ('orchard.gpg', 'orchard-trusted', 'orchard-revoked'):
            digest = hashlib.sha256((KEYRING / name).read_bytes()).hexdigest()
            self.assertIn(f"'{digest}'", recipe, f'{name}: its checksum in the recipe')
        install = (KEYRING / 'orchard-keyring.install').read_text()
        self.assertIn('pacman-key --populate orchard\n', install)
        self.assertIn('post_install()', install)
        self.assertIn('post_upgrade()', install)

    def test_every_tablet_gets_it(self):
        # omarchy-a (and its twin) depends on it, so it is installed before the tablet asks for signatures.
        for name in ('omarchy-a', 'omarchy-a-dev'):
            recipe = (ROOT / 'packages' / name / 'arch/PKGBUILD').read_text()
            depends = recipe[recipe.index('depends=(\n'):]
            depends = depends[:depends.index('\n)\n')]
            self.assertIn('\n  orchard-keyring\n', depends, name)
            # So its build waits for the keyring of the same push: a ')' in a comment ends no list.
            needs = pkgrepo.relations(name, 'aarch64')[0]
            self.assertTrue({'orchard-keyring', 'sudo', 'omaweb', 'yay', 'mesa'} <= needs, sorted(needs))


class SignedPlan(unittest.TestCase):
    RELEASE = ['orchard.db', 'orchard.files', 'built.json', 'a-1-1-aarch64.pkg.tar.zst', 'b-1-1-aarch64.pkg.tar.zst']

    def test_a_new_copy_signs_every_package(self):
        self.assertEqual(pkgrepo.signed_plan(self.RELEASE, []),
                         (['a-1-1-aarch64.pkg.tar.zst', 'b-1-1-aarch64.pkg.tar.zst'], []))

    def test_only_what_lacks_a_file_or_a_signature(self):
        copy = ['a-1-1-aarch64.pkg.tar.zst', 'a-1-1-aarch64.pkg.tar.zst.sig', 'b-1-1-aarch64.pkg.tar.zst',
                'orchard.db', 'signed-by']
        self.assertEqual(pkgrepo.signed_plan(self.RELEASE, copy), (['b-1-1-aarch64.pkg.tar.zst'], []))

    def test_an_earlier_index_signature_goes(self):
        # The index is not signed: a signature beside a new index would not match it.
        copy = ['a-1-1-aarch64.pkg.tar.zst', 'a-1-1-aarch64.pkg.tar.zst.sig', 'b-1-1-aarch64.pkg.tar.zst',
                'b-1-1-aarch64.pkg.tar.zst.sig', 'orchard.db', 'orchard.db.sig', 'orchard.files',
                'orchard.files.sig', 'signed-by']
        self.assertEqual(pkgrepo.signed_plan(self.RELEASE, copy), ([], ['orchard.db.sig', 'orchard.files.sig']))

    def test_another_key_signs_everything_again(self):
        copy = [*self.RELEASE, *(name + '.sig' for name in self.RELEASE if '.pkg.tar.' in name), 'signed-by']
        self.assertEqual(pkgrepo.signed_plan(self.RELEASE, copy), ([], []))
        self.assertEqual(pkgrepo.signed_plan(self.RELEASE, copy, resign=True)[0],
                         ['a-1-1-aarch64.pkg.tar.zst', 'b-1-1-aarch64.pkg.tar.zst'])

    def test_what_the_release_lost_goes_with_its_signature(self):
        copy = ['old-1-1-aarch64.pkg.tar.zst', 'old-1-1-aarch64.pkg.tar.zst.sig', 'kernels.json', 'signed-by',
                'orchard.files.sig']
        self.assertEqual(pkgrepo.signed_plan(self.RELEASE, copy)[1],
                         ['kernels.json', 'old-1-1-aarch64.pkg.tar.zst', 'old-1-1-aarch64.pkg.tar.zst.sig',
                          'orchard.files.sig'])


FAKE_GH = r'''#!/usr/bin/env bash
# gh release, over directories: $RELEASES/TAG/ASSET.
set -euo pipefail
echo "gh $*" >> "$CALL_LOG"
[[ $1 == release ]] || exit 64
command=$2 tag=$3
shift 3
dir=$RELEASES/$tag
case $command in
  view)
    [[ -d $dir ]] || exit 1
    if [[ ${1:-} == --json ]]; then ls "$dir"; fi ;;
  create) mkdir "$dir" ;;
  download)
    pattern=$2 target=$4
    [[ -f $dir/$pattern ]] || { echo "no asset $pattern" >&2; exit 1; }
    cp "$dir/$pattern" "$target/" ;;
  upload)
    [[ $1 == --clobber ]] && shift
    for file in "$@"; do cp "$file" "$dir/"; done ;;
  delete-asset) rm "$dir/$1" ;;
  *) exit 64 ;;
esac
'''

# The container: the host, with each -v mount's container path in -w and -e values mapped back.
FAKE_CONTAINER = r'''#!/usr/bin/env bash
set -euo pipefail
shift  # the architecture
mounts=() workdir=. envs=()
while [[ $1 != -- ]]; do
  case $1 in
    -v) mounts+=("${2%:ro}"); shift 2 ;;
    -w) workdir=$2; shift 2 ;;
    -e) envs+=("$2"); shift 2 ;;
    *) exit 64 ;;
  esac
done
shift
map() {
  local value=$1 mount
  for mount in "${mounts[@]}"; do
    local host=${mount%%:*} inside=${mount#*:}
    [[ $value != "$inside"* ]] || { echo "$host${value#"$inside"}"; return; }
  done
  echo "$value"
}
for item in "${envs[@]}"; do
  [[ $item == *=* ]] && export "${item%%=*}=$(map "${item#*=}")"
done
cd "$(map "$workdir")"
exec "$@"
'''


@unittest.skipUnless(GPG and shutil.which('bash'), 'gpg and bash are required')
class SignedCopy(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix='sig')
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.bin = self.work / 'bin'
        self.ci = self.work / 'repo/ci'
        for directory in (self.bin, self.ci, self.work / 'repo/tools', self.work / 'releases', self.work / 'artifacts'):
            directory.mkdir(parents=True)
        shutil.copy(ROOT / 'tools/pkgrepo', self.work / 'repo/tools/pkgrepo')
        for path, text in ((self.bin / 'gh', FAKE_GH), (self.ci / 'container', FAKE_CONTAINER),
                           (self.bin / 'sudo', '#!/bin/sh\nexec "$@"\n')):
            path.write_text(text)
            path.chmod(0o755)
        self.log = self.work / 'calls'
        self.keyring = self.work / 'repo/packages/orchard-keyring/arch'
        self.keyring.mkdir(parents=True)
        self.key, self.secret = self.make_key('OrchardLinux packages test <test@example.invalid>')
        (self.keyring / 'orchard.gpg').write_text(self.export(self.key))
        (self.keyring / 'orchard-trusted').write_text(f'{self.key}:4:\n')
        script = (ROOT / 'ci/publish').read_text()
        self.script = self.work / 'signed-copy'
        self.script.write_text('set -euo pipefail\n'
                               f'here={self.ci}\nrepo={self.work / "repo"}\nartifacts={self.work / "artifacts"}\n'
                               'mapfile -t pacman_fingerprints < <(awk -F: \'{ print $1 }\' '
                               '"$repo/packages/orchard-keyring/arch/orchard-trusted")\n'
                               + section(script, '# Sign every file DIR/sign.list', '# Sign DIR/APKINDEX.tar.gz'))

    def gpg(self, *args, home=None, check=True):
        return subprocess.run([GPG, '--homedir', str(home or self.home), '--batch', '--quiet', *args],
                              capture_output=True, text=True, check=check, timeout=60)

    def make_key(self, uid):
        self.home = Path(tempfile.mkdtemp(prefix='g', dir='/tmp'))
        self.addCleanup(shutil.rmtree, self.home, True)
        self.addCleanup(subprocess.run, ['gpgconf', '--homedir', str(self.home), '--kill', 'gpg-agent'],
                        capture_output=True)
        self.gpg('--pinentry-mode', 'loopback', '--passphrase', '', '--quick-generate-key', uid, 'ed25519',
                 'cert,sign', 'never')
        key = next(line.split(':')[9] for line in self.gpg('--list-keys', '--with-colons').stdout.splitlines()
                   if line.startswith('fpr:'))
        return key, self.gpg('--armor', '--export-secret-keys', key).stdout

    def export(self, key):
        return self.gpg('--armor', '--export', key).stdout

    def release(self, tag, files):
        directory = self.work / 'releases' / tag
        directory.mkdir(exist_ok=True)
        for name, content in files.items():
            (directory / name).write_bytes(content)
        return directory

    def publish(self, secret=None):
        env = {'PATH': f'{self.bin}:{os.environ["PATH"]}', 'CALL_LOG': str(self.log), 'GH_REPO': 'OrchardLinux/packages',
               'RELEASES': str(self.work / 'releases'), 'HOME': str(self.work), 'TMPDIR': '/tmp',
               'ORCHARD_PACMAN_KEY': secret or self.secret}
        self.log.write_text('')
        return subprocess.run(['bash', str(self.script)], capture_output=True, text=True, env=env, timeout=120)

    def assets(self, tag):
        directory = self.work / 'releases' / tag
        return sorted(p.name for p in directory.iterdir()) if directory.is_dir() else []

    def verifies(self, tag, name):
        """FILE.sig verifies FILE with orchard.gpg alone, as on a tablet."""
        home = Path(tempfile.mkdtemp(prefix='v', dir='/tmp'))
        try:
            self.gpg('--import', str(self.keyring / 'orchard.gpg'), home=home)
            directory = self.work / 'releases' / tag
            return self.gpg('--verify', str(directory / (name + '.sig')), str(directory / name), home=home,
                            check=False).returncode == 0
        finally:
            subprocess.run(['gpgconf', '--homedir', str(home), '--kill', 'gpg-agent'], capture_output=True)
            shutil.rmtree(home, True)

    def first_release(self):
        return self.release('repo-aarch64', {
            'orchard.db': b'db 1', 'orchard.files': b'files 1', 'built.json': b'{}',
            'a-1-1-aarch64.pkg.tar.zst': b'package a', 'labwc-1.0.20.2-1-aarch64.pkg.tar.zst': b'package labwc'})

    def test_the_copy_has_every_file_signed(self):
        self.first_release()
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        assets = self.assets('orchard-aarch64')
        self.assertEqual(assets, sorted([
            'orchard.db', 'orchard.files', 'built.json', 'signed-by',
            'a-1-1-aarch64.pkg.tar.zst', 'a-1-1-aarch64.pkg.tar.zst.sig',
            'labwc-1.0.20.2-1-aarch64.pkg.tar.zst', 'labwc-1.0.20.2-1-aarch64.pkg.tar.zst.sig']))
        self.assertEqual((self.work / 'releases/orchard-aarch64/orchard.db').read_bytes(), b'db 1')
        for name in ('a-1-1-aarch64.pkg.tar.zst', 'labwc-1.0.20.2-1-aarch64.pkg.tar.zst'):
            self.assertTrue(self.verifies('orchard-aarch64', name), name)
        self.assertEqual((self.work / 'releases/orchard-aarch64/signed-by').read_text().strip(), self.key)
        # The unsigned release is left as it was: tablets with the old pacman.conf read it.
        self.assertEqual(self.assets('repo-aarch64'), sorted(['orchard.db', 'orchard.files', 'built.json',
                         'a-1-1-aarch64.pkg.tar.zst', 'labwc-1.0.20.2-1-aarch64.pkg.tar.zst']))
        # The repositories that have no release yet are skipped.
        self.assertEqual(self.assets('orchard-armv7h'), [])

    def test_a_publish_signs_only_what_changed(self):
        source = self.first_release()
        self.assertEqual(self.publish().returncode, 0)
        signature = (self.work / 'releases/orchard-aarch64/a-1-1-aarch64.pkg.tar.zst.sig').read_bytes()
        # Nothing changed: nothing is signed or uploaded.
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('upload', self.log.read_text())
        self.assertIn('0 files signed', result.stdout)
        # a moves to 1-2, built in this run (the artifact): only it is signed, and the new index comes.
        (source / 'a-1-1-aarch64.pkg.tar.zst').unlink()
        (source / 'a-1-2-aarch64.pkg.tar.zst').write_bytes(b'package a 2')
        (source / 'orchard.db').write_bytes(b'db 2')
        (self.work / 'artifacts/package-arch-aarch64-a').mkdir()
        (self.work / 'artifacts/package-arch-aarch64-a/a-1-2-aarch64.pkg.tar.zst').write_bytes(b'package a 2')
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('1 files signed', result.stdout)
        assets = self.assets('orchard-aarch64')
        self.assertIn('a-1-2-aarch64.pkg.tar.zst.sig', assets)
        self.assertNotIn('a-1-1-aarch64.pkg.tar.zst', assets)
        self.assertNotIn('a-1-1-aarch64.pkg.tar.zst.sig', assets)
        self.assertTrue(self.verifies('orchard-aarch64', 'a-1-2-aarch64.pkg.tar.zst'))
        self.assertEqual((self.work / 'releases/orchard-aarch64/orchard.db').read_bytes(), b'db 2')
        self.assertNotIn('orchard.db.sig', assets)
        self.assertNotIn('download repo-aarch64 --pattern a-1-2', self.log.read_text(), 'the artifact is used')
        self.assertNotEqual(signature, b'')

    def test_an_earlier_index_signature_goes_before_the_new_index_comes(self):
        source = self.first_release()
        self.assertEqual(self.publish().returncode, 0)
        copy = self.work / 'releases/orchard-aarch64'
        (copy / 'orchard.db.sig').write_bytes(b'old signature')
        (copy / 'orchard.files.sig').write_bytes(b'old signature')
        (source / 'orchard.db').write_bytes(b'db 2')
        self.log.write_text('')
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('orchard.db.sig', self.assets('orchard-aarch64'))
        self.assertNotIn('orchard.files.sig', self.assets('orchard-aarch64'))
        calls = self.log.read_text().splitlines()
        deleted = next(i for i, c in enumerate(calls) if 'delete-asset orchard-aarch64 orchard.db.sig' in c)
        uploaded = next(i for i, c in enumerate(calls) if c.startswith('gh release upload orchard-aarch64') and 'orchard.db' in c)
        self.assertLess(deleted, uploaded)

    def test_a_copy_signed_with_another_key_is_signed_again(self):
        self.first_release()
        self.assertEqual(self.publish().returncode, 0)
        (self.work / 'releases/orchard-aarch64/signed-by').write_text('0' * 40 + '\n')
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('2 files signed', result.stdout)
        self.assertEqual((self.work / 'releases/orchard-aarch64/signed-by').read_text().strip(), self.key)

    def test_a_key_the_keyring_does_not_trust_signs_nothing(self):
        self.first_release()
        _, other = self.make_key('Someone else <else@example.invalid>')
        result = self.publish(other)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('is not a key orchard-trusted lists', result.stderr)
        self.assertFalse([name for name in self.assets('orchard-aarch64') if name.endswith('.sig')])


if __name__ == '__main__':
    unittest.main()
