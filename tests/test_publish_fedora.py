"""ci/publish's dnf repository: the metadata under checksum names, repomd.xml replaced last, the metadata
of the index before kept for dnf that read it a moment before a publish (gh and the Fedora container
faked)."""
import gzip
import hashlib
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('pkgrepo', str(ROOT / 'tools/pkgrepo'))
spec = importlib.util.spec_from_loader('pkgrepo', loader)
pkgrepo = importlib.util.module_from_spec(spec)
loader.exec_module(pkgrepo)

from test_publish_signing import FAKE_CONTAINER  # noqa: E402

# gh release over directories ($RELEASES/TAG/ASSET), with download's --output.
FAKE_GH = r'''#!/usr/bin/env bash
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
  create) mkdir -p "$dir" ;;
  download)
    pattern= target= output=
    while (( $# )); do
      case $1 in --pattern) pattern=$2; shift 2 ;; --dir) target=$2; shift 2 ;; --output) output=$2; shift 2 ;; *) shift ;; esac
    done
    [[ -f $dir/$pattern ]] || { echo "no asset $pattern" >&2; exit 1; }
    if [[ -n $output ]]; then cp "$dir/$pattern" "$output"; else cp "$dir/$pattern" "$target/"; fi ;;
  upload)
    [[ $1 == --clobber ]] && shift
    for file in "$@"; do cp "$file" "$dir/"; done ;;
  delete-asset) rm "$dir/$1" ;;
  *) exit 64 ;;
esac
'''

# container-index-fedora without dnf: createrepo_c's layout (metadata under checksum names, repomd.xml
# naming them) for the .rpm files here, each NAME-VERSION-RELEASE.aarch64.rpm.
FAKE_INDEX = r'''#!/usr/bin/env python3
import gzip, hashlib, os, re, sys
baseurl = sys.argv[2]
os.makedirs('repodata', exist_ok=True)
rows = []
for name in sorted(os.listdir('.')):
    found = re.fullmatch(r'(.+)-([^-]+)-([^-]+)\.aarch64\.rpm', name)
    if found:
        rows.append(f'<package type="rpm"><name>{found[1]}</name><arch>aarch64</arch>'
                    f'<version epoch="0" ver="{found[2]}" rel="{found[3]}"/>'
                    f'<location xml:base="{baseurl}/" href="{name}"/></package>')
xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<metadata xmlns="http://linux.duke.edu/metadata/common" '
       f'xmlns:rpm="http://linux.duke.edu/metadata/rpm" packages="{len(rows)}">' + ''.join(rows) + '</metadata>\n')
data = {'primary': gzip.compress(xml.encode(), mtime=0), 'filelists': gzip.compress(b'f' + xml.encode(), mtime=0),
        'other': gzip.compress(b'o' + xml.encode(), mtime=0)}
entries = []
for kind, content in data.items():
    file = f'{hashlib.sha256(content).hexdigest()}-{kind}.xml.gz'
    open(f'repodata/{file}', 'wb').write(content)
    entries.append(f'<data type="{kind}"><location href="repodata/{file}"/></data>')
open('repodata/repomd.xml', 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<repomd '
                                       'xmlns="http://linux.duke.edu/metadata/repo">' + ''.join(entries) + '</repomd>\n')
open('repodata/repomd.xml.asc', 'w').write('signature\n')
'''

NAME = 'linux-orchard-apple-16k'


def plain_index(baseurl, files):
    """An index from before: createrepo_c --simple-md-filenames."""
    rows = ''.join(f'<package type="rpm"><name>{NAME}</name><arch>aarch64</arch>'
                   f'<version epoch="0" ver="{f.split("-")[-2]}" rel="{f.split("-")[-1].split(".")[0]}"/>'
                   f'<location xml:base="{baseurl}/" href="{f}"/></package>' for f in files)
    xml = ('<metadata xmlns="http://linux.duke.edu/metadata/common" xmlns:rpm="http://linux.duke.edu/metadata/rpm">'
           + rows + '</metadata>')
    return {'repomd.xml': b'<repomd xmlns="http://linux.duke.edu/metadata/repo">'
                          b'<data type="primary"><location href="repodata/primary.xml.gz"/></data></repomd>',
            'repomd.xml.asc': b'old signature', 'primary.xml.gz': gzip.compress(xml.encode(), mtime=0),
            'filelists.xml.gz': b'old', 'other.xml.gz': b'old'}


@unittest.skipUnless(shutil.which('bash'), 'bash is required')
class FedoraIndex(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix='fed')
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.bin, repo = self.work / 'bin', self.work / 'repo'
        self.ci = repo / 'ci'
        for directory in (self.bin, self.ci, repo / 'tools', self.work / 'releases', self.work / 'artifacts'):
            directory.mkdir(parents=True)
        # The real pkgrepo, which finds the recipes beside itself.
        (repo / 'tools/pkgrepo').symlink_to(ROOT / 'tools/pkgrepo')
        for path, text in ((self.bin / 'gh', FAKE_GH), (self.ci / 'container', FAKE_CONTAINER),
                           (self.ci / 'container-index-fedora', FAKE_INDEX), (self.bin / 'sudo', '#!/bin/sh\nexec "$@"\n')):
            path.write_text(text)
            path.chmod(0o755)
        # bash /repo/ci/container-index-fedora: the fake is Python.
        (self.bin / 'bash').write_text('#!/bin/sh\ncase "$1" in */container-index-fedora) shift; '
                                       f'exec python3 {self.ci / "container-index-fedora"} "$@" ;; esac\n'
                                       f'exec {shutil.which("bash")} "$@"\n')
        (self.bin / 'bash').chmod(0o755)
        self.log = self.work / 'calls'
        script = (ROOT / 'ci/publish').read_text()
        self.script = self.work / 'fedora'
        # The section runs to the end of the script.
        start = script.index('# DIR/repomd.xml and DIR/primary.xml.gz')
        self.script.write_text('set -euo pipefail\n'
                               f'here={self.ci}\nrepo={repo}\nartifacts={self.work / "artifacts"}\n' + script[start:])
        self.version = pkgrepo.recipe(NAME, 'fedora')['version']
        self.rpms = 'https://github.com/OrchardLinux/packages/releases/download/fedora-aarch64-rpms'

    def release(self, tag, files):
        directory = self.work / 'releases' / tag
        directory.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (directory / name).write_bytes(content)

    def assets(self, tag):
        directory = self.work / 'releases' / tag
        return sorted(p.name for p in directory.iterdir()) if directory.is_dir() else []

    def built(self, name):
        version = pkgrepo.recipe(name, 'fedora')['version']
        directory = self.work / 'artifacts' / f'package-fedora-aarch64-{name}'
        directory.mkdir()
        (directory / f'{name}-{version}.aarch64.rpm').write_bytes(version.encode())

    def publish(self):
        env = {'PATH': f'{self.bin}:{os.environ["PATH"]}', 'CALL_LOG': str(self.log), 'GH_REPO': 'OrchardLinux/packages',
               'RELEASES': str(self.work / 'releases'), 'HOME': str(self.work), 'TMPDIR': '/tmp',
               'ORCHARD_RPM_KEY': 'key'}
        self.log.write_text('')
        result = subprocess.run([str(self.bin / 'bash'), str(self.script)], capture_output=True, text=True, env=env,
                                timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def repomd(self):
        return pkgrepo.repodata_files((self.work / 'releases/fedora-aarch64/repodata/repomd.xml').read_bytes())

    def test_checksum_names_repomd_last_and_the_index_before_kept(self):
        old = f'{NAME}-0.0.1-1.aarch64.rpm'
        self.release('fedora-aarch64/repodata', plain_index(self.rpms, [old]))
        self.release('fedora-aarch64-rpms', {old: b'old'})
        # The first publish after an index from before: read through its repomd.xml.
        self.built(NAME)
        self.publish()
        first = self.repomd()
        self.assertTrue(first['primary'].endswith('-primary.xml.gz') and first['primary'] != 'primary.xml.gz')
        index = self.assets('fedora-aarch64/repodata')
        for name in first.values():
            self.assertIn(name, index)
        # The index before (its repomd.xml named primary.xml.gz) keeps its metadata for now.
        self.assertIn('primary.xml.gz', index)
        primary = (self.work / 'releases/fedora-aarch64/repodata' / first['primary']).read_bytes()
        self.assertEqual(pkgrepo.entries(primary, 'fedora')[NAME][0], self.version)
        # Its package is still there too, for dnf that read the index before.
        self.assertIn(old, self.assets('fedora-aarch64-rpms'))
        # repomd.xml and its signature come after every file they name, in an upload of their own.
        uploads = [c for c in self.log.read_text().splitlines() if c.startswith('gh release upload fedora-aarch64/repodata')]
        self.assertEqual(len(uploads), 2)
        self.assertIn(first['primary'], uploads[0])
        self.assertNotIn('repomd.xml', uploads[0])
        self.assertEqual([Path(f).name for f in uploads[1].split()[5:]], ['repomd.xml', 'repomd.xml.asc'])
        # A second publish (another package): the plain metadata goes, the first publish's stays.
        shutil.rmtree(self.work / 'artifacts' / f'package-fedora-aarch64-{NAME}')
        self.built('linux-orchard-dev-apple-16k')
        self.publish()
        second = self.repomd()
        index = self.assets('fedora-aarch64/repodata')
        for name in ('primary.xml.gz', 'filelists.xml.gz', 'other.xml.gz'):
            self.assertNotIn(name, index)
        for name in (*first.values(), *second.values()):
            self.assertIn(name, index)
        self.assertNotIn(old, self.assets('fedora-aarch64-rpms'))


if __name__ == '__main__':
    unittest.main()
