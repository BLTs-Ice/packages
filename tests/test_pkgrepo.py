"""tools/pkgrepo: versions read from the recipes, pin moves, and what a publish keeps."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import gzip
import hashlib
import io
import json
import re
from pathlib import Path
from types import SimpleNamespace
import shutil
import tarfile
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader('pkgrepo', str(ROOT / 'tools/pkgrepo'))
pkgrepo = module_from_spec(spec_from_loader('pkgrepo', loader))
loader.exec_module(pkgrepo)


def index(packages):
    """A pacman index as repo-add writes it."""
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as archive:
        for name, version, filename in packages:
            desc = f'%FILENAME%\n{filename}\n\n%NAME%\n{name}\n\n%VERSION%\n{version}\n'.encode()
            member = tarfile.TarInfo(f'{name}-{version}/desc')
            member.size = len(desc)
            archive.addfile(member, io.BytesIO(desc))
    return data.getvalue()


class Recipes(unittest.TestCase):
    def test_every_recipe_agrees_with_its_pin(self):
        pkgrepo.check()

    def test_versions_carry_the_epoch_of_the_arch_packages_they_replace(self):
        for name in ('mesa', 'labwc', 'wlroots0.20', 'libqmi', 'wpewebkit'):
            self.assertTrue(pkgrepo.recipe(name)['version'].startswith('1:'), name)

    def test_mesa_records_soname_dependencies_on_aarch64(self):
        # The Vulkan drivers link libdisplay-info and llvmpipe links LLVM.
        # Depending on their sonames lets makepkg record the built versions so
        # pacman and ci/container-installable catch Arch soname bumps (#132).
        for name in ('mesa', 'mesa-dev'):
            needs = pkgrepo.relations(name, 'aarch64')[0]
            self.assertIn('libdisplay-info.so', needs, name)
            self.assertNotIn('libdisplay-info', needs, name)
            self.assertIn('libLLVM.so', needs, name)

    def test_architectures(self):
        self.assertEqual(pkgrepo.recipe('mesa')['arch'], ['aarch64', 'armv7h'])
        self.assertEqual(pkgrepo.recipe('omacalc')['arch'], ['armv7h'])
        self.assertEqual(pkgrepo.recipe('cellular-intel')['arch'], ['aarch64'])
        self.assertEqual(pkgrepo.recipe('labwc')['arch'], ['aarch64', 'armv7h'])
        self.assertEqual(pkgrepo.recipe('wpewebkit')['arch'], ['aarch64', 'armv7h'])

    def test_yay_is_on_every_board_and_follows_its_releases(self):
        # One rule for every board: upstream Omarchy publishes yay for 64-bit only.
        self.assertEqual(pkgrepo.recipe('yay')['arch'], ['aarch64', 'armv7h'])
        source = pkgrepo.pin('yay')
        self.assertEqual((source['repository'], source['track']), ('Jguer/yay', 'releases'))
        self.assertEqual(pkgrepo.recipe('yay')['pkgver'], pkgrepo.release_pkgver(source['tag']))
        # Omarchy A installs gum (Arch's) and yay on every board, as upstream Omarchy does.
        omarchy_a = (ROOT / 'packages/omarchy-a/arch/PKGBUILD').read_text()
        common = omarchy_a[omarchy_a.index('depends=('):omarchy_a.index('depends_aarch64=')]
        for name in ('gum', 'yay'):
            self.assertRegex(common, rf'(?m)^  {name}$', name)

    def test_omarchy_a_brings_omaweb_and_camera_on_every_board(self):
        omarchy_a = (ROOT / 'packages/omarchy-a/arch/PKGBUILD').read_text()
        common = omarchy_a[omarchy_a.index('depends=('):omarchy_a.index('depends_aarch64=')]
        for name in ('omaweb', 'omacam'):
            self.assertRegex(common, rf'(?m)^  {name}$', name)

    def test_omarchy_a_brings_mise_where_upstream_publishes_it(self):
        omarchy_a = (ROOT / 'packages/omarchy-a/arch/PKGBUILD').read_text()
        aarch64 = omarchy_a[omarchy_a.index('depends_aarch64='):omarchy_a.index('depends_armv7h=')]
        armv7h = omarchy_a[omarchy_a.index('depends_armv7h='):omarchy_a.index('makedepends=')]
        # The Agents panel installs its CLIs through mise. Upstream Omarchy
        # publishes mise-bin for aarch64 only, so this cannot extend to ARMv7.
        self.assertRegex(aarch64, r'(?m)^  mise-bin$')
        self.assertNotRegex(armv7h, r'(?m)^  mise-bin$')
        common = omarchy_a[omarchy_a.index('depends=('):omarchy_a.index('depends_aarch64=')]
        self.assertNotRegex(common, r'(?m)^  mise-bin$')

    def test_the_kernel_packages_exist_for_every_base(self):
        for platform, arch, alpine, debian in (('apple-16k', 'aarch64', 'aarch64', 'arm64'),
                                               ('apple-4k', 'aarch64', 'aarch64', 'arm64'),
                                               ('apple-armv7', 'armv7h', 'armv7', 'armhf'),
                                               ('generic-armv7', 'armv7h', 'armv7', 'armhf')):
            name = 'linux-orchard-' + platform
            # Fedora has no 32-bit ARM (it ended armhfp with Fedora 37).
            self.assertEqual(pkgrepo.bases(name), ['arch', 'alpine', 'debian'] + ([] if 'armv7' in platform else ['fedora']))
            self.assertEqual(pkgrepo.recipe(name)['arch'], [arch])
            self.assertEqual(pkgrepo.recipe(name, 'alpine')['arch'], [alpine])
            self.assertEqual(pkgrepo.recipe(name, 'debian')['arch'], [debian])
            version = pkgrepo.pin(name)['orchard']
            self.assertEqual(pkgrepo.recipe(name)['version'], version + '-1')
            self.assertRegex(pkgrepo.recipe(name, 'alpine')['version'], rf'^{re.escape(version)}-r[0-9]+$')
            self.assertRegex(pkgrepo.recipe(name, 'debian')['version'], rf'^{re.escape(version)}-[0-9]+$')
            if 'armv7' not in platform:
                self.assertEqual(pkgrepo.recipe(name, 'fedora')['arch'], ['aarch64'])
                self.assertRegex(pkgrepo.recipe(name, 'fedora')['version'], rf'^{re.escape(version)}-[0-9]+$')

    def test_every_fedora_kernel_package_installs_the_repository_key_and_runs_boot_entries(self):
        # dnf refuses an index or package its key did not sign; the kernel package brings the key.
        first = ROOT / 'packages/linux-orchard-apple-16k/fedora'
        self.assertTrue((ROOT / 'keys/orchardlinux-packages-rpm.asc').is_file())
        directories = sorted((ROOT / 'packages').glob('linux-orchard-*/fedora'))
        self.assertEqual(len(directories), 4)
        for directory in directories:
            text = (directory / 'recipe').read_text()
            self.assertIn('install -Dm644 "$keys/orchardlinux-packages-rpm.asc" '
                          '"$pkgdir/etc/pki/rpm-gpg/RPM-GPG-KEY-orchardlinux"', text, directory)
            # And the repository file, as Fedora's fedora-repos ships Fedora's: packages signed, the index
            # not; byte for byte what a Fedora root lists (OrchardLinux/fedora build.py), so a root's copy
            # is taken over without a .rpmorig.
            self.assertIn("'gpgcheck=1' 'repo_gpgcheck=0' 'gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-orchardlinux'",
                          text, directory)
            self.assertIn('>"$pkgdir/etc/yum.repos.d/orchard.repo"', text, directory)
            for script in ('pretrans.lua', 'preun', 'posttrans', 'filetriggerin'):
                self.assertEqual((directory / script).read_text(), (first / script).read_text(), directory)
        self.assertIn('rpm.execute("/usr/lib/orchard/boot-entries", "save")', (first / 'pretrans.lua').read_text())
        self.assertIn('/usr/lib/orchard/boot-entries save', (first / 'preun').read_text())
        for script in ('posttrans', 'filetriggerin'):
            self.assertIn('/usr/lib/orchard/boot-entries sync', (first / script).read_text())

    def test_one_fedora_kernel_package_per_system(self):
        names = [name for name in pkgrepo.names('fedora') if name.startswith('linux-orchard-')]
        for name in names:
            text = pkgrepo.recipe(name, 'fedora')['text']
            found = re.search(r'^conflicts="(.*)"$', text, re.M).group(1)
            self.assertEqual({word.strip() for word in found.split(',')}, set(names) - {name}, name)
            self.assertIn('\nobsoletes="wireless-regdb"\nprovides="wireless-regdb"\n', text, name)

    def test_every_debian_kernel_package_installs_the_repository_key_and_runs_boot_entries(self):
        # apt refuses an index its keyring does not trust; the kernel package brings the keyring.
        first = ROOT / 'packages/linux-orchard-apple-16k/debian'
        self.assertTrue((ROOT / 'keys/orchardlinux-packages.gpg').is_file())
        for directory in sorted((ROOT / 'packages').glob('linux-orchard-*/debian')):
            text = (directory / 'recipe').read_text()
            self.assertIn('install -Dm644 "$keys/orchardlinux-packages.gpg" '
                          '"$pkgdir/usr/share/keyrings/orchardlinux-packages.gpg"', text, directory)
            for script in ('postinst', 'prerm', 'triggers'):
                self.assertEqual((directory / script).read_text(), (first / script).read_text(), directory)
            for script in ('postinst', 'prerm'):
                self.assertTrue((directory / script).stat().st_mode & 0o111, directory / script)
        self.assertIn('/usr/lib/orchard/boot-entries sync', (first / 'postinst').read_text())
        self.assertIn('/usr/lib/orchard/boot-entries save', (first / 'prerm').read_text())

    def test_one_debian_kernel_package_per_system(self):
        # Each conflicts with and replaces every other kernel package of its architecture.
        for directory in sorted((ROOT / 'packages').glob('linux-orchard-*/debian')):
            name = directory.parent.name
            arch = pkgrepo.recipe(name, 'debian')['arch']
            others = {other for other in pkgrepo.names('debian')
                      if other.startswith('linux-orchard-') and other != name
                      and pkgrepo.recipe(other, 'debian')['arch'] == arch}
            text = pkgrepo.recipe(name, 'debian')['text']
            for key in ('conflicts', 'replaces'):
                found = re.search(rf'^{key}="(.*)"$', text, re.M).group(1)
                self.assertEqual({word.strip() for word in found.split(',')} - {'wireless-regdb'}, others, (name, key))

    def test_every_alpine_description_fits_abuild(self):
        # abuild refuses a pkgdesc longer than 128 characters.
        for path in sorted((ROOT / 'packages').glob('*/alpine/APKBUILD')):
            for desc in re.findall(r'^pkgdesc="(.*)"$', path.read_text(), re.M):
                self.assertLessEqual(len(desc), 128, path)

    def test_every_alpine_kernel_package_installs_the_repository_key(self):
        # A system with orchard's kernel trusts the repository: apk refuses an index it does not trust.
        key = next((ROOT / 'keys').glob('*.rsa.pub'))
        digest = hashlib.sha512(key.read_bytes()).hexdigest()
        for path in sorted((ROOT / 'packages').glob('linux-orchard-*/alpine/APKBUILD')):
            text = path.read_text()
            self.assertIn(f'\n_key={key.name}\n', text, path)
            self.assertIn('\t$_key"', text, path)
            self.assertIn('install -Dm644 "$srcdir/$_key" "$pkgdir/etc/apk/keys/$_key"', text, path)
            self.assertIn(f'{digest}  $_key\n', text, path)

    def test_every_kernel_package_runs_the_same_hooks_and_trigger(self):
        first = ROOT / 'packages/linux-orchard-apple-16k'
        for other in ('apple-4k', 'apple-armv7', 'generic-armv7', 'dev-generic-armv7'):
            directory = ROOT / 'packages' / ('linux-orchard-' + other)
            for hook in ('05-orchard-boot-entries-save.hook', '95-orchard-boot-entries.hook'):
                self.assertEqual((directory / 'arch' / hook).read_text(), (first / 'arch' / hook).read_text())
            for script in ('trigger', 'pre-upgrade', 'pre-deinstall'):
                self.assertEqual((directory / f'alpine/linux-orchard-{other}.{script}').read_text(),
                                 (first / f'alpine/linux-orchard-apple-16k.{script}').read_text())
        self.assertIn('exec /usr/lib/orchard/boot-entries sync', (first / 'arch/95-orchard-boot-entries.hook').read_text())
        self.assertIn('/usr/lib/orchard/boot-entries sync', (first / 'alpine/linux-orchard-apple-16k.trigger').read_text())

    def test_versions_order_as_pacman_orders_them(self):
        self.assertGreater(pkgrepo.vercmp('0.1.1', '0.1.0.3.g3ffeac29dea'), 0)
        self.assertLess(pkgrepo.vercmp('0.1.0', '0.1.0.3.g3ffeac29dea'), 0)
        self.assertGreater(pkgrepo.vercmp('27.0.0', '27.0.0.dev.232935.g2c1aa767d8d'), 0)
        self.assertEqual(pkgrepo.vercmp('1.2', '1.2'), 0)

    def test_omarchy_a_follows_its_releases(self):
        self.assertEqual(pkgrepo.bases('omarchy-a'), ['arch'])
        self.assertEqual(pkgrepo.recipe('omarchy-a')['arch'], ['aarch64', 'armv7h'])
        self.assertEqual(pkgrepo.pin('omarchy-a')['track'], 'releases')
        text = pkgrepo.recipe('omarchy-a')['text']
        # omarchy-a's image build replaces _commit, pkgver and the first source and checksum.
        for key in ('pkgver', '_commit', 'source', 'sha256sums'):
            self.assertEqual(len(pkgrepo.re.findall(rf'^{key}=.*$', text, pkgrepo.re.M)), 1, key)
        self.assertRegex(text, r'(?m)^source=\("omarchy-a-\$\{_commit\}\.tar\.gz::\$\{url\}/archive/\$\{_commit\}\.tar\.gz"$')
        self.assertRegex(text, r"(?m)^sha256sums=\('[^']+'$")
        # makepkg alone: make, no omarchy-a tooling.
        self.assertIn('make -C "omarchy-a-${_commit}" install', text)
        self.assertNotIn('release.package', text)
        self.assertNotIn('python3', text.split('build()')[1])

    def test_omarchy_a_waits_for_its_first_release_then_bump_pins_it(self):
        commit = 'c' * 40
        archive = b'omarchy-a v99.0.0'
        digest = hashlib.sha256(archive).hexdigest()
        replies = {'repos/OrchardLinux/omarchy-a/releases/latest': {'tag_name': 'v99.0.0'},
                   'repos/OrchardLinux/omarchy-a/commits/v99.0.0': {'sha': commit}}
        with tempfile.TemporaryDirectory() as directory:
            packages = Path(directory) / 'packages'
            shutil.copytree(ROOT / 'packages/omarchy-a', packages / 'omarchy-a')
            # Before its first release: the pin names the repository and the tracking only.
            (packages / 'omarchy-a/source.json').write_text(pkgrepo.json.dumps(
                {'repository': 'OrchardLinux/omarchy-a', 'track': 'releases'}))
            with mock.patch.object(pkgrepo, 'PACKAGES', packages), \
                    mock.patch.object(pkgrepo, 'api', lambda path: replies[path]), \
                    mock.patch.object(pkgrepo, 'fetch', return_value=archive) as fetch, \
                    mock.patch('sys.stdout', io.StringIO()):
                self.assertTrue(pkgrepo.waiting('omarchy-a'))
                self.assertTrue(pkgrepo.bump_one('omarchy-a'))
                self.assertEqual(pkgrepo.recipe('omarchy-a')['version'], '99.0.0-1')
                self.assertFalse(pkgrepo.waiting('omarchy-a'))
                pkgrepo.check()
            fetch.assert_called_once_with(f'https://github.com/OrchardLinux/omarchy-a/archive/{commit}.tar.gz')
            text = (packages / 'omarchy-a/arch/PKGBUILD').read_text()
            self.assertIn(f"_commit={commit}\n", text)
            self.assertIn(f"sha256sums=('{digest}'\n", text)
            # The other sources keep their checksums.
            self.assertIn("'330e7d41e2ccf3f984af701c0d055d919cff66710dfe05ce9d77e4ae6e1adc16'", text)

    def test_a_newer_commit_is_a_newer_version(self):
        source = {'version': '27.0.0-devel', 'revision': 232935, 'commit': '2c1aa767d8d8836739260177144716271e05f686'}
        self.assertEqual(pkgrepo.tracked_pkgver(source), '27.0.0.dev.232935.g2c1aa767d8d')


def unreleased(packages, name):
    """Copy NAME into PACKAGES as a package whose platform is in no orchard release yet: orchard UNRELEASED, zero sums."""
    directory = packages / name
    shutil.copytree(ROOT / 'packages' / name, directory)
    source = json.loads((directory / 'source.json').read_text())
    for path in directory.rglob('*'):
        if path.is_file() and path.name != 'source.json':
            text = path.read_text()
            for key in ('sha256', 'sha512'):
                text = text.replace(source[key], '0' * len(source[key]))
            path.write_text(re.sub(r'^pkgver=.*$', 'pkgver=' + pkgrepo.UNRELEASED, text, flags=re.M))
    zeroed = dict(source, orchard=pkgrepo.UNRELEASED, sha256='0' * 64, sha512='0' * 128)
    (directory / 'source.json').write_text(json.dumps(zeroed, indent=2) + '\n')


class Plan(unittest.TestCase):
    def plan(self, published, recorded=None):
        output = io.StringIO()
        def index(arch, base='arch', repository='orchard'):
            return published.get((base, arch) if repository == 'orchard' else (base, arch, repository), {})
        with mock.patch.object(pkgrepo, 'published', index), \
                mock.patch.object(pkgrepo, 'state', lambda arch, base='arch', repository='orchard': recorded or {}), \
                mock.patch.dict('os.environ', {}, clear=False), \
                mock.patch('sys.stdout', output), mock.patch('sys.stderr', io.StringIO()):
            pkgrepo.os.environ.pop('GITHUB_OUTPUT', None)
            pkgrepo.plan(mock.Mock(package=None))
        result = dict(line.split('=', 1) for line in output.getvalue().splitlines() if '=' in line)
        # Both rounds: what the push builds at all.
        result['all'] = pkgrepo.json.dumps({'include': pkgrepo.json.loads(result['matrix'])['include'] +
                                            pkgrepo.json.loads(result['matrix2'])['include']})
        return result

    def everything(self):
        return {(base, arch) + (() if repository == 'orchard' else (repository,)):
                {name: pkgrepo.recipe(name, base)['version'] for name in pkgrepo.names(base, repository)
                 if arch in pkgrepo.recipe(name, base)['arch']}
                for base, row in pkgrepo.BASES.items() for arch in row['arches']
                for repository in pkgrepo.REPOSITORIES}

    def test_an_empty_repository_builds_each_package_for_its_architectures(self):
        result = self.plan({})
        builds = {(b['package'], b['base'], b['arch']) for b in pkgrepo.json.loads(result['all'])['include']}
        self.assertIn(('mesa', 'arch', 'aarch64'), builds)
        self.assertIn(('mesa', 'arch', 'armv7h'), builds)
        self.assertIn(('omacalc', 'arch', 'armv7h'), builds)
        self.assertNotIn(('omacalc', 'arch', 'aarch64'), builds)
        self.assertNotIn(('mesa', 'alpine', 'aarch64'), builds)
        # orchard's kernel packages wait for an orchard release with kernel packages.
        self.assertIn(('linux-orchard-apple-armv7', 'alpine', 'armv7'), builds)
        self.assertIn({'base': 'alpine', 'arch': 'armv7'}, pkgrepo.json.loads(result['targets']))

    def test_a_package_waiting_for_its_first_release_is_not_built(self):
        with mock.patch.object(pkgrepo, 'waiting', lambda name: name == 'omarchy-a'):
            builds = {b['package'] for b in pkgrepo.json.loads(self.plan({})['all'])['include']}
        self.assertNotIn('omarchy-a', builds)
        with mock.patch.object(pkgrepo, 'waiting', lambda name: False):
            builds = {(b['package'], b['arch']) for b in pkgrepo.json.loads(self.plan({})['all'])['include']}
        self.assertLessEqual({('omarchy-a', 'aarch64'), ('omarchy-a', 'armv7h')}, builds)

    def test_a_kernel_package_waiting_for_its_platforms_first_release_is_not_built(self):
        # A platform in no orchard release yet (generic-armv7 until 0.4.6): its dev kernel builds.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        packages = Path(directory.name)
        for path in (ROOT / 'packages').iterdir():
            if path.name != 'linux-orchard-generic-armv7':
                (packages / path.name).symlink_to(path)
        unreleased(packages, 'linux-orchard-generic-armv7')
        with mock.patch.object(pkgrepo, 'PACKAGES', packages):
            self.assertTrue(pkgrepo.waiting('linux-orchard-generic-armv7'))
            self.assertFalse(pkgrepo.waiting('linux-orchard-apple-armv7'))
            builds = {(b['package'], b['base']) for b in pkgrepo.json.loads(self.plan({})['all'])['include']}
        self.assertNotIn('linux-orchard-generic-armv7', {name for name, _ in builds})
        for base in ('arch', 'alpine', 'debian'):
            self.assertIn(('linux-orchard-dev-generic-armv7', base), builds)

    def test_a_long_build_gets_more_time(self):
        with mock.patch.dict(pkgrepo.TIMEOUTS, {'mesa': 300}):
            builds = pkgrepo.json.loads(self.plan({})['all'])['include']
        timeouts = {b['package']: b['timeout'] for b in builds}
        self.assertEqual(timeouts['labwc'], 90)
        self.assertEqual(timeouts['mesa'], 300)
        # WebKit gets all GitHub gives a hosted job, and a compiler cache.
        self.assertEqual(timeouts['wpewebkit'], 150)
        caches = {b['package']: b['ccache'] for b in builds}
        self.assertFalse(caches['labwc'])
        self.assertTrue(caches['mesa'])
        self.assertTrue(caches['wpewebkit'])
        # WebKit's armv7h build compiles with the runner's 64-bit clang, its aarch64 build as before.
        native = {(b['package'], b['arch']) for b in builds if b['native_clang']}
        self.assertEqual(native, {('qt6-declarative', 'armv7h'), ('wpewebkit', 'armv7h')})
        # QtQuick: long enough for a compiler cache, and its armv7h build likewise native.
        self.assertTrue(caches['qt6-declarative'])
        self.assertEqual(timeouts['qt6-declarative'], 330)

    def test_a_package_without_a_recipe_is_dropped_from_the_index(self):
        published = self.everything()
        published[('arch', 'aarch64')]['qt6-base'] = '6.12.0-5.1'
        result = self.plan(published)
        self.assertEqual(result['any'], 'false')
        self.assertEqual(result['publish'], 'true')
        self.assertEqual(pkgrepo.json.loads(result['targets']), [{'base': 'arch', 'arch': 'aarch64'}])

    def test_dropped_lists_index_names_without_a_recipe(self):
        index = {'labwc': ('1:0.20.2-10', 'labwc.pkg.tar.zst'), 'qt6-base': ('6.12.0-5.1', 'qt6-base.pkg.tar.zst')}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(pkgrepo, 'entries', lambda data, base='arch': index), \
                mock.patch('sys.stdout', io.StringIO()) as out:
            path = pkgrepo.Path(tmp) / 'orchard.db'
            path.write_bytes(b'')
            pkgrepo.dropped(mock.Mock(index=str(path), base='arch', repository='orchard'))
        self.assertEqual(out.getvalue(), 'qt6-base\n')

    def test_nothing_builds_when_every_version_is_published(self):
        result = self.plan(self.everything())
        self.assertEqual(result['any'], 'false')

    def test_only_the_package_whose_version_moved_builds(self):
        published = self.everything()
        published[('arch', 'aarch64')]['mesa'] = '1:27.0.0.dev.r1.0000000-1'
        result = self.plan(published)
        self.assertEqual([(b['package'], b['base'], b['arch']) for b in pkgrepo.json.loads(result['matrix'])['include']],
                         [('mesa', 'arch', 'aarch64')])

    def test_a_changed_recipe_under_a_published_version_is_refused(self):
        with self.assertRaises(SystemExit) as stopped:
            self.plan(self.everything(), {'labwc': {'recipe': 'the digest of other patches'}})
        self.assertIn('Raise pkgrel', str(stopped.exception))

    def test_a_package_that_needs_another_of_the_push_builds_after_it(self):
        # wpewebkit on aarch64 needs wgpu-native: a push that moves both builds it second, against
        # the first round's wgpu-native; armv7h WebKit needs no wgpu-native and builds first.
        published = self.everything()
        published[('arch', 'aarch64')]['wgpu-native'] = '0-1'
        published[('arch', 'aarch64')]['wpewebkit'] = '0-1'
        published[('arch', 'armv7h')]['wpewebkit'] = '0-1'
        result = self.plan(published)
        first = [(b['package'], b['arch']) for b in pkgrepo.json.loads(result['matrix'])['include']]
        then = pkgrepo.json.loads(result['matrix2'])['include']
        self.assertEqual(sorted(first), [('wgpu-native', 'aarch64'), ('wpewebkit', 'armv7h')])
        self.assertEqual([(b['package'], b['arch'], b['needs'], b['artifacts']) for b in then],
                         [('wpewebkit', 'aarch64', 'wgpu-native', 'package-arch-aarch64-wgpu-native')])
        self.assertEqual(result['any2'], 'true')

    def test_alone_it_builds_in_the_first_round_against_the_published_one(self):
        published = self.everything()
        published[('arch', 'aarch64')]['wpewebkit'] = '0-1'
        result = self.plan(published)
        self.assertEqual([b['package'] for b in pkgrepo.json.loads(result['matrix'])['include']], ['wpewebkit'])
        self.assertEqual((result['matrix2'], result['any2']), ('{"include": []}', 'false'))

    def test_an_empty_repository_still_plans_in_two_rounds(self):
        result = self.plan({})
        first = {(b['package'], b['arch']) for b in pkgrepo.json.loads(result['matrix'])['include']}
        then = {(b['package'], b['arch']) for b in pkgrepo.json.loads(result['matrix2'])['include']}
        self.assertIn(('wgpu-native', 'aarch64'), first)
        self.assertIn(('wpewebkit', 'aarch64'), then)
        self.assertFalse(first & then)


def apkindex(packages, signed=True):
    """An apk index as abuild-sign leaves it: the signature's tar, then the index's, gzipped apart."""
    def tar(members, end):
        data = io.BytesIO()
        archive = tarfile.open(fileobj=data, mode='w')
        for name, content in members:
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
        if end:
            archive.close()
            return data.getvalue()
        archive.fileobj.write(b'')  # no end-of-archive blocks: the next tar follows
        return data.getvalue()
    text = ''.join(f'C:Q1x=\nP:{name}\nV:{version}\nA:aarch64\n\n' for name, version in packages).encode()
    parts = [gzip.compress(tar([('APKINDEX', text), ('DESCRIPTION', b'Orchard packages')], True))]
    if signed:
        parts.insert(0, gzip.compress(tar([('.SIGN.RSA.orchard.rsa.pub', b'signature')], False)))
    return b''.join(parts)


class Local(unittest.TestCase):
    """pkgrepo local: what a distribution's local image build compiles, and in which order."""
    NAMES = ['labwc', 'wlroots0.20', 'mesa', 'omafox']

    def run_local(self, published, recorded=None):
        output = io.StringIO()
        with mock.patch.object(pkgrepo, 'published', lambda arch, base='arch', repository='orchard': published), \
                mock.patch.object(pkgrepo, 'state', lambda arch, base='arch', repository='orchard': recorded or {}), \
                mock.patch('sys.stdout', output):
            pkgrepo.local(SimpleNamespace(arch='aarch64', names=self.NAMES))
        return {row['name']: row for row in json.loads(output.getvalue())['packages']}, \
            [row['name'] for row in json.loads(output.getvalue())['packages']]

    def current(self):
        return {name: pkgrepo.recipe(name)['version'] for name in self.NAMES}

    def test_a_package_builds_after_what_it_needs_of_the_others(self):
        rows, order = self.run_local({})
        # labwc links wlroots; wlroots needs an opengl-driver, which Mesa provides.
        self.assertLess(order.index('mesa'), order.index('wlroots0.20'))
        self.assertLess(order.index('wlroots0.20'), order.index('labwc'))
        self.assertEqual(rows['labwc']['needs'], ['wlroots0.20'])
        self.assertEqual(rows['omafox']['needs'], [])
        self.assertTrue(all(row['build'] for row in rows.values()))

    def test_published_packages_of_the_same_recipe_are_not_built(self):
        recorded = {name: {'recipe': pkgrepo.recipe_digest(name)} for name in self.NAMES}
        rows, _ = self.run_local(self.current(), recorded)
        self.assertFalse(any(row['build'] for row in rows.values()))

    def test_a_recipe_ahead_of_the_published_version_builds(self):
        published = {**self.current(), 'labwc': '1:0.20.2-1'}
        rows, _ = self.run_local(published)
        self.assertEqual([name for name, row in rows.items() if row['build']], ['labwc'])
        self.assertEqual(rows['labwc']['published'], '1:0.20.2-1')

    def test_a_changed_recipe_under_the_published_version_builds(self):
        recorded = {name: {'recipe': pkgrepo.recipe_digest(name)} for name in self.NAMES}
        recorded['wlroots0.20'] = {'recipe': 'an older recipe'}
        rows, _ = self.run_local(self.current(), recorded)
        self.assertEqual([name for name, row in rows.items() if row['build']], ['wlroots0.20'])


    def test_a_source_tree_builds_its_package_again_after_each_change(self):
        # ORCHARD_PACKAGE_SOURCE: Mesa from a developer's tree. Its state is in the key, so the
        # distribution's build cache never takes the package of an older state of the tree.
        with tempfile.TemporaryDirectory() as tree:
            (Path(tree) / 'meson.build').write_text('project()\n')
            with mock.patch.dict('os.environ', {'ORCHARD_PACKAGE_SOURCE': f'mesa={tree}'}):
                rows, _ = self.run_local(self.current())
                self.assertTrue(rows['mesa']['build'])
                self.assertFalse(rows['labwc']['build'])
                self.assertNotEqual(rows['mesa']['recipe'], pkgrepo.recipe_digest('mesa'))
                (Path(tree) / 'meson.build').write_text('project(changed)\n')
                again, _ = self.run_local(self.current())
                self.assertNotEqual(again['mesa']['recipe'], rows['mesa']['recipe'])
                # The build kept in the tree's .orchard-out is not the tree's state.
                (Path(tree) / '.orchard-out/packages/mesa-aarch64').mkdir(parents=True)
                (Path(tree) / '.orchard-out/packages/mesa-aarch64/build.ninja').write_text('built\n')
                kept, _ = self.run_local(self.current())
                self.assertEqual(kept['mesa']['recipe'], again['mesa']['recipe'])
            # Only a package that keeps its build takes a tree.
            with mock.patch.dict('os.environ', {'ORCHARD_PACKAGE_SOURCE': f'labwc={tree}'}), \
                    self.assertRaises(SystemExit):
                self.run_local(self.current())

    def test_traits_say_which_builds_are_kept(self):
        output = io.StringIO()
        with mock.patch('sys.stdout', output):
            pkgrepo.traits(SimpleNamespace(name='mesa'))
        self.assertEqual(json.loads(output.getvalue()), {'ccache': True, 'keep_build': True})

KERNELS = ('linux-orchard-apple-16k', 'linux-orchard-apple-4k', 'linux-orchard-apple-armv7')


class Orchard(unittest.TestCase):
    """A release of orchard is one command: every kernel package's version and checksums."""
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.packages = Path(directory.name)
        for name in KERNELS + ('mesa', 'omarchy-a'):
            shutil.copytree(ROOT / 'packages' / name, self.packages / name)
        self.fetched = []

    def release(self, version, platforms=('apple-16k', 'apple-4k', 'apple-armv7')):
        """orchard release VERSION's assets (PLATFORMS' layers), as fetch serves them."""
        layers = {f'platform-{p}.tar.gz': f'layer {p}'.encode() for p in platforms}
        sums = ''.join(f'{hashlib.sha256(data).hexdigest()}  ./{name}\n' for name, data in layers.items()).encode()
        base = f'https://github.com/OrchardLinux/orchard/releases/download/v{version}/'

        def fetch(url, binary=True, **_):
            self.fetched.append(url)
            data = sums if url == base + 'SHA256SUMS' else layers[url.removeprefix(base)]
            return data if binary else data.decode()
        return mock.patch.object(pkgrepo, 'fetch', fetch)

    def releases(self, latest, **extra):
        """GitHub's answers: orchard's latest release is LATEST; other repositories have none."""
        def api(path):
            if path == 'repos/OrchardLinux/orchard/releases/latest':
                return {'tag_name': latest, **extra}
            if path.startswith('repos/OrchardLinux/orchard/releases/tags/'):
                return {'tag_name': path.rsplit('/', 1)[1], **extra}
            raise pkgrepo.HTTPError(path, 404, 'none', None, None)
        return mock.patch.object(pkgrepo, 'api', api)

    def bump(self, **args):
        output = io.StringIO()
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages), mock.patch('sys.stdout', io.StringIO()), \
                mock.patch.dict('os.environ', {}, clear=False), tempfile.NamedTemporaryFile('r') as github:
            pkgrepo.os.environ['GITHUB_OUTPUT'] = github.name
            pkgrepo.bump(SimpleNamespace(**{'repository': None, 'package': None, 'tag': None, **args}))
            # No twin moved: these sources have none.
            output.write(github.read().replace('edge=\n', ''))
        return output.getvalue()

    def pinned(self):
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages):
            return {name: pkgrepo.pin(name)['orchard'] for name in KERNELS}

    def test_the_release_moves_both_bases_of_every_kernel_package(self):
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages), self.release('9.1.0'), \
                mock.patch('sys.stdout', io.StringIO()):
            pkgrepo.orchard_release(mock.Mock(version='v9.1.0'))
            self.assertEqual(pkgrepo.recipe('linux-orchard-apple-4k')['version'], '9.1.0-1')
            self.assertEqual(pkgrepo.recipe('linux-orchard-apple-4k', 'alpine')['version'], '9.1.0-r0')
            self.assertEqual(pkgrepo.recipe('linux-orchard-apple-4k', 'debian')['version'], '9.1.0-1')
            self.assertEqual(pkgrepo.recipe('linux-orchard-apple-4k', 'fedora')['version'], '9.1.0-1')
            self.assertIn(hashlib.sha512(b'layer apple-4k').hexdigest(), pkgrepo.recipe('linux-orchard-apple-4k', 'fedora')['text'])
            pin = pkgrepo.pin('linux-orchard-apple-armv7')
            self.assertEqual(pin['sha512'], hashlib.sha512(b'layer apple-armv7').hexdigest())
            self.assertIn(pin['sha512'], pkgrepo.recipe('linux-orchard-apple-armv7', 'alpine')['text'])
            self.assertIn(pin['sha256'], pkgrepo.recipe('linux-orchard-apple-armv7')['text'])
            self.assertEqual(pkgrepo.recipe('mesa')['version'], pkgrepo.recipe('mesa')['version'])

    def test_an_older_release_moves_nothing(self):
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages), self.release('0.0.1'), \
                mock.patch('sys.stdout', io.StringIO()) as output:
            before = self.pinned()
            pkgrepo.orchard_release(mock.Mock(version='v0.0.1'))
        self.assertEqual(self.pinned(), before)
        self.assertEqual(self.fetched, [])
        self.assertIn('staying', output.getvalue())

    def test_orchards_announced_release_moves_the_kernel_packages(self):
        with self.releases('v9.1.0'), self.release('9.2.0'):
            moved = self.bump(repository='OrchardLinux/orchard', tag='v9.2.0')
        self.assertEqual(moved, 'moved=' + ' '.join(KERNELS) + '\n')
        self.assertEqual(set(self.pinned().values()), {'9.2.0'})

    def test_the_scheduled_run_catches_up_with_orchards_latest_release(self):
        with self.releases('v9.1.0'), self.release('9.1.0'):
            self.assertIn('linux-orchard-apple-4k', self.bump())
            self.assertEqual(set(self.pinned().values()), {'9.1.0'})
            # Once current, the next run moves nothing.
            self.assertEqual(self.bump(), 'moved=\n')

    def test_an_announced_tag_older_than_the_pin_is_ignored(self):
        with self.releases('v9.1.0'), self.release('9.1.0'):
            self.bump()
        with self.releases('v9.1.0'), self.release('9.0.0'):
            self.assertEqual(self.bump(repository='OrchardLinux/orchard', tag='v9.0.0'), 'moved=\n')
        self.assertEqual(set(self.pinned().values()), {'9.1.0'})

    def test_a_prerelease_or_another_repositorys_release_moves_nothing(self):
        with self.releases('dev', prerelease=True), self.release('9.1.0'):
            before = self.pinned()
            self.assertEqual(self.bump(repository='OrchardLinux/orchard', tag='dev'), 'moved=\n')
            self.assertEqual(self.bump(repository='OrchardLinux/omarchy-a', tag='v9.9.9'), 'moved=\n')
        self.assertEqual(self.pinned(), before)
        self.assertEqual(self.fetched, [])

    def test_a_platform_newer_than_the_release_waits_for_one_that_has_it(self):
        waiting = 'linux-orchard-generic-armv7'
        unreleased(self.packages, waiting)
        with self.releases('v9.1.0'), self.release('9.1.0'):
            # Its release has no platform-generic-armv7.tar.gz: the others move, it waits.
            self.assertEqual(self.bump(), 'moved=' + ' '.join(KERNELS) + '\n')
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages):
            self.assertEqual(pkgrepo.pin(waiting)['orchard'], pkgrepo.UNRELEASED)
            self.assertTrue(pkgrepo.waiting(waiting))
        with self.releases('v9.2.0'), self.release('9.2.0', ('apple-16k', 'apple-4k', 'apple-armv7', 'generic-armv7')):
            self.assertEqual(self.bump(), 'moved=' + ' '.join(sorted(KERNELS + (waiting,))) + '\n')
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages):
            self.assertFalse(pkgrepo.waiting(waiting))
            self.assertEqual(pkgrepo.recipe(waiting)['version'], '9.2.0-1')
            self.assertEqual(pkgrepo.recipe(waiting, 'alpine')['version'], '9.2.0-r0')
            self.assertEqual(pkgrepo.recipe(waiting, 'debian')['version'], '9.2.0-1')
            self.assertIn(hashlib.sha512(b'layer generic-armv7').hexdigest(), pkgrepo.recipe(waiting, 'alpine')['text'])
            self.assertIn(hashlib.sha256(b'layer generic-armv7').hexdigest(), pkgrepo.recipe(waiting)['text'])
            self.assertNotIn('0' * 64, pkgrepo.recipe(waiting)['text'])

    def test_a_released_platform_missing_from_a_release_still_fails(self):
        with self.releases('v9.1.0'), self.release('9.1.0', ('apple-16k', 'apple-4k')), self.assertRaises(SystemExit):
            self.bump()

    def test_assets_still_uploading_wait_for_the_next_run(self):
        def fetch(url, **_):
            raise pkgrepo.HTTPError(url, 404, 'not yet', None, None)
        with self.releases('v9.1.0'), mock.patch.object(pkgrepo, 'fetch', fetch):
            before = self.pinned()
            self.assertEqual(self.bump(), 'moved=\n')
        self.assertEqual(self.pinned(), before)


class Releases(unittest.TestCase):
    """Packages publish for releases of their sources: bump follows release tags only."""
    def answers(self, releases):
        def api(path):
            if '/releases/' in path:
                if not releases:
                    raise pkgrepo.HTTPError(path, 404, 'none', None, None)
                return {'tag_name': releases[0]}
            return {'sha': 'c' * 40}
        return mock.patch.object(pkgrepo, 'api', api)

    def test_a_repository_without_releases_keeps_its_pin(self):
        with self.answers([]), mock.patch('sys.stdout', io.StringIO()) as output:
            self.assertFalse(pkgrepo.bump_one('mesa'))
        self.assertIn('has no release', output.getvalue())

    def test_only_a_newer_version_tag_moves_a_pin(self):
        for tag in ('a0.2.0-1', 'v0.1.0'):
            with self.answers([tag]), mock.patch('sys.stdout', io.StringIO()):
                self.assertFalse(pkgrepo.bump_one('omactivity'), tag)

    def test_a_new_release_moves_the_pin_to_its_tag(self):
        with tempfile.TemporaryDirectory() as directory:
            packages = Path(directory)
            shutil.copytree(ROOT / 'packages/omactivity', packages / 'omactivity')
            with mock.patch.object(pkgrepo, 'PACKAGES', packages), self.answers(['v9.9.9']), \
                    mock.patch.object(pkgrepo, 'fetch', return_value=b'archive'), mock.patch('sys.stdout', io.StringIO()):
                self.assertTrue(pkgrepo.bump_one('omactivity'))
                pkgrepo.check()
                pin = pkgrepo.pin('omactivity')
                self.assertEqual((pin['tag'], pin['track'], pin['commit']), ('v9.9.9', 'releases', 'c' * 40))
                self.assertEqual(pkgrepo.recipe('omactivity')['version'], '9.9.9-1')


    def test_a_first_release_of_the_recipes_own_version_moves_the_pin(self):
        # A recipe written for 0.1.0 that waits for its first release: v0.1.0 pins it.
        with tempfile.TemporaryDirectory() as directory:
            packages = Path(directory)
            shutil.copytree(ROOT / 'packages/omactivity', packages / 'omactivity')
            source = pkgrepo.json.loads((packages / 'omactivity/source.json').read_text())
            version = source.pop('version')
            del source['tag']
            (packages / 'omactivity/source.json').write_text(pkgrepo.json.dumps(source))
            with mock.patch.object(pkgrepo, 'PACKAGES', packages), self.answers(['v' + version]), \
                    mock.patch.object(pkgrepo, 'fetch', return_value=b'archive'), mock.patch('sys.stdout', io.StringIO()):
                self.assertTrue(pkgrepo.waiting('omactivity'))
                self.assertTrue(pkgrepo.bump_one('omactivity'))
                self.assertFalse(pkgrepo.waiting('omactivity'))
                pkgrepo.check()
                self.assertEqual(pkgrepo.pin('omactivity')['tag'], 'v' + version)
                self.assertEqual(pkgrepo.recipe('omactivity')['version'], version + '-1')

class Publish(unittest.TestCase):
    def test_an_apk_index_names_its_files_signed_or_not(self):
        for signed in (True, False):
            self.assertEqual(pkgrepo.entries(apkindex([('linux-orchard-apple-16k', '0.4.0-r0')], signed), 'alpine'),
                             {'linux-orchard-apple-16k': ('0.4.0-r0', 'linux-orchard-apple-16k-0.4.0-r0.apk')})

    def test_an_apk_index_signed_again_keeps_the_index_apk_wrote(self):
        with tempfile.TemporaryDirectory() as directory:
            index = Path(directory, 'APKINDEX.tar.gz')
            unsigned = apkindex([('linux-orchard-apple-16k', '0.4.0-r0')], False)
            index.write_bytes(apkindex([('linux-orchard-apple-16k', '0.4.0-r0')]))
            with mock.patch('sys.stdout', new=io.StringIO()) as out:
                pkgrepo.apk_signer(SimpleNamespace(index=str(index)))
            self.assertEqual(out.getvalue(), 'orchard.rsa.pub\n')
            pkgrepo.apk_unsign(SimpleNamespace(index=str(index)))
            self.assertEqual(index.read_bytes(), unsigned)
            with mock.patch('sys.stdout', new=io.StringIO()) as out:
                pkgrepo.apk_signer(SimpleNamespace(index=str(index)))
            self.assertEqual(out.getvalue(), '')
            with self.assertRaises(SystemExit):
                pkgrepo.apk_unsign(SimpleNamespace(index=str(index)))

    def test_apk_files_of_neither_index_go(self):
        with tempfile.TemporaryDirectory() as directory:
            new, old = Path(directory, 'new'), Path(directory, 'old')
            new.write_bytes(apkindex([('linux-orchard-apple-16k', '0.5.0-r0')]))
            old.write_bytes(apkindex([('linux-orchard-apple-16k', '0.4.0-r0')]))
            output = io.StringIO()
            with mock.patch('sys.stdout', output):
                pkgrepo.prune(mock.Mock(base='alpine', kept=None, index=[str(new), str(old)], assets=[
                    'APKINDEX.tar.gz', 'built.json', 'linux-orchard-apple-16k-0.3.0-r0.apk',
                    'linux-orchard-apple-16k-0.4.0-r0.apk', 'linux-orchard-apple-16k-0.5.0-r0.apk']))
        self.assertEqual(output.getvalue().split(), ['linux-orchard-apple-16k-0.3.0-r0.apk'])

    def test_the_files_of_the_new_and_the_previous_index_stay(self):
        with tempfile.TemporaryDirectory() as directory:
            new, old = Path(directory, 'new.db'), Path(directory, 'old.db')
            new.write_bytes(index([('labwc', '1:0.20.2-3', 'labwc-1.0.20.2-3-aarch64.pkg.tar.zst')]))
            old.write_bytes(index([('labwc', '1:0.20.2-2', 'labwc-1.0.20.2-2-aarch64.pkg.tar.zst')]))
            output = io.StringIO()
            with mock.patch('sys.stdout', output):
                pkgrepo.prune(mock.Mock(base='arch', kept=None, index=[str(new), str(old), str(Path(directory, 'none'))], assets=[
                    'orchard.db', 'built.json', 'labwc-1.0.20.2-1-aarch64.pkg.tar.zst',
                    'labwc-1.0.20.2-2-aarch64.pkg.tar.zst', 'labwc-1.0.20.2-3-aarch64.pkg.tar.zst']))
        self.assertEqual(output.getvalue().split(), ['labwc-1.0.20.2-1-aarch64.pkg.tar.zst'])


class QtFollowsArch(unittest.TestCase):
    """qt6-declarative follows qt6-base's version in Arch Linux ARM: QtQuick uses Qt's private API."""
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.packages = Path(self.directory.name)
        shutil.copytree(ROOT / 'packages/qt6-declarative', self.packages / 'qt6-declarative')
        self.archive = b'the 6.12.2 archive'
        self.digest = hashlib.sha256(self.archive).hexdigest()

    def tearDown(self):
        self.directory.cleanup()

    def database(self, version):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode='w:gz') as tar:
            for name in ('qt6-base', 'qt6-declarative'):
                desc = f'%FILENAME%\n{name}-{version}-aarch64.pkg.tar.xz\n\n%NAME%\n{name}\n\n%VERSION%\n{version}\n'.encode()
                member = tarfile.TarInfo(f'{name}-{version}/desc')
                member.size = len(desc)
                tar.addfile(member, io.BytesIO(desc))
        return data.getvalue()

    def follow(self, version, digest=None, patches=None, failing=0):
        calls = []
        def fetch(url, binary=True, **_):
            calls.append(url)
            if url.endswith('extra.db'):
                if len([c for c in calls if c.endswith('extra.db')]) <= failing:
                    raise pkgrepo.URLError('no answer')
                return self.database(version)
            if url.endswith('.sha256'):
                return f'{digest or self.digest}  qtdeclarative-everywhere-src-x.tar.xz\n'
            return self.archive
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages), \
                mock.patch.object(pkgrepo, 'fetch', fetch), \
                mock.patch.object(pkgrepo, 'patches_apply', patches or (lambda *a: None)), \
                mock.patch('sys.stdout', io.StringIO()):
            moved = pkgrepo.arch_follow('qt6-declarative')
            pkgrepo.check()
            return moved, pkgrepo.recipe('qt6-declarative'), pkgrepo.pin('qt6-declarative'), calls

    def test_a_new_qt_base_moves_the_recipe(self):
        moved, built, pin, calls = self.follow('6.12.2-1')
        self.assertTrue(moved)
        self.assertEqual(built['version'], '1:6.12.2-1')
        self.assertIn(self.digest, built['text'])
        self.assertEqual((pin['version'], pin['sha256']), ('6.12.2', self.digest))
        self.assertEqual(pin['url'], 'https://download.qt.io/official_releases/qt/6.12/6.12.2/submodules/'
                                     'qtdeclarative-everywhere-src-6.12.2.tar.xz')

    def test_the_same_version_or_only_a_new_arch_pkgrel_moves_nothing(self):
        moved, built, _, calls = self.follow('6.12.1-3')
        self.assertFalse(moved)
        self.assertEqual(built['pkgver'], '6.12.1')
        self.assertFalse(any(url.endswith('.tar.xz') for url in calls))

    def test_the_next_mirror_answers_when_one_does_not(self):
        moved, _, _, calls = self.follow('6.12.2-1', failing=1)
        self.assertTrue(moved)
        self.assertEqual(len([url for url in calls if url.endswith('extra.db')]), 2)

    def test_an_archive_unlike_its_published_checksum_moves_nothing(self):
        with self.assertRaises(pkgrepo.FollowError):
            self.follow('6.12.2-1', digest='0' * 64)
        self.assertIn('pkgver=6.12.1', (self.packages / 'qt6-declarative/arch/PKGBUILD').read_text())

    def test_a_patch_that_no_longer_applies_moves_nothing(self):
        def patches(*_):
            raise pkgrepo.FollowError('0001 does not apply')
        with self.assertRaises(pkgrepo.FollowError):
            self.follow('6.12.2-1', patches=patches)
        self.assertEqual(pkgrepo.json.loads((self.packages / 'qt6-declarative/source.json').read_text())['version'], '6.12.1')

    def test_the_recipe_pins_qt_base_to_its_own_version(self):
        self.assertIn('"qt6-base=$pkgver"', (ROOT / 'packages/qt6-declarative/arch/PKGBUILD').read_text())


if __name__ == '__main__':
    unittest.main()


DEV = ('linux-orchard-dev-apple-16k', 'linux-orchard-dev-apple-4k', 'linux-orchard-dev-apple-armv7',
       'linux-orchard-dev-generic-armv7')


class OrchardDev(unittest.TestCase):
    """The dev kernel packages follow orchard's newest dev build, and only where its layer changed."""
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.packages = Path(directory.name)
        for name in DEV + KERNELS + ('linux-orchard-generic-armv7',):
            shutil.copytree(ROOT / 'packages' / name, self.packages / name)
        self.fetched = []

    def build(self, tag, layers=None, newest=None):
        """orchard's dev build TAG, as fetch serves it; dev/latest.json names NEWEST (TAG)."""
        layers = layers or {f'platform-{p}.tar.gz': f'dev layer {p}'.encode()
                            for p in ('apple-16k', 'apple-4k', 'apple-armv7', 'generic-armv7')}
        sums = ''.join(f'{hashlib.sha256(data).hexdigest()}  ./{name}\n' for name, data in layers.items()).encode()
        releases = 'https://github.com/OrchardLinux/orchard/releases/download/'
        pointer = json.dumps({'name': newest or tag}).encode()

        def fetch(url, binary=True, **_):
            self.fetched.append(url)
            if url == releases + 'dev/latest.json':
                data = pointer
            elif url == f'{releases}{tag}/SHA256SUMS':
                data = sums
            else:
                data = layers[url.removeprefix(f'{releases}{tag}/')]
            return data if binary else data.decode()
        return mock.patch.object(pkgrepo, 'fetch', fetch)

    def follow(self, tag=None):
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages), mock.patch('sys.stdout', io.StringIO()) as out:
            moved = pkgrepo.orchard_dev_follow(list(DEV), tag)
            pkgrepo.check()
        return moved, out.getvalue()

    def test_the_dev_packages_replace_the_kernel_packages_on_both_bases(self):
        for platform in ('apple-16k', 'apple-4k', 'apple-armv7', 'generic-armv7'):
            name = 'linux-orchard-dev-' + platform
            self.assertEqual(pkgrepo.bases(name), ['arch', 'alpine', 'debian'] + ([] if 'armv7' in platform else ['fedora']))
            self.assertEqual(pkgrepo.recipe(name)['arch'], pkgrepo.recipe('linux-orchard-' + platform)['arch'])
            arch = pkgrepo.recipe(name)['text']
            self.assertIn("provides=('linux-orchard' 'wireless-regdb')", arch)
            self.assertIn("conflicts=('linux-orchard' 'wireless-regdb')", arch)
            self.assertIn(f'!linux-orchard-{platform}', pkgrepo.recipe(name, 'alpine')['text'])
            for hook in ('05-orchard-boot-entries-save.hook', '95-orchard-boot-entries.hook'):
                self.assertEqual((ROOT / 'packages' / name / 'arch' / hook).read_text(),
                                 (ROOT / 'packages/linux-orchard-apple-16k/arch' / hook).read_text())
            for script in ('trigger', 'pre-upgrade', 'pre-deinstall'):
                self.assertEqual((ROOT / f'packages/{name}/alpine/{name}.{script}').read_text(),
                                 (ROOT / f'packages/linux-orchard-apple-16k/alpine/linux-orchard-apple-16k.{script}').read_text())

    def test_the_newest_dev_build_moves_every_dev_package(self):
        with self.build('dev-20991231.2359'):
            moved, _ = self.follow()
        self.assertEqual(moved, list(DEV))
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages):
            self.assertEqual(pkgrepo.recipe('linux-orchard-dev-apple-4k')['version'], '20991231.2359-1')
            self.assertEqual(pkgrepo.recipe('linux-orchard-dev-apple-4k', 'alpine')['version'], '20991231.2359-r0')
            self.assertEqual(pkgrepo.recipe('linux-orchard-dev-apple-4k', 'debian')['version'], '20991231.2359-1')
            self.assertEqual(pkgrepo.recipe('linux-orchard-dev-apple-4k', 'fedora')['version'], '20991231.2359-1')
            text = pkgrepo.recipe('linux-orchard-dev-apple-16k', 'fedora')['text']
            self.assertIn('_tag=dev-20991231.2359\n', text)
            self.assertIn(hashlib.sha512(b'dev layer apple-16k').hexdigest(), text)
            text = pkgrepo.recipe('linux-orchard-dev-apple-armv7', 'debian')['text']
            self.assertIn('_tag=dev-20991231.2359\n', text)
            self.assertIn(hashlib.sha512(b'dev layer apple-armv7').hexdigest(), text)
            text = pkgrepo.recipe('linux-orchard-dev-apple-armv7', 'alpine')['text']
            self.assertIn('_tag=dev-20991231.2359\n', text)
            self.assertIn(hashlib.sha512(b'dev layer apple-armv7').hexdigest(), text)
            # The kernel packages of releases stay where they are.
            self.assertEqual(pkgrepo.recipe('linux-orchard-apple-4k')['version'],
                             pkgrepo.pin('linux-orchard-apple-4k')['orchard'] + '-1')

    def test_an_unchanged_layer_builds_nothing_again(self):
        with self.build('dev-20991231.2359'):
            self.follow()
        self.fetched.clear()
        with self.build('dev-20991231.2400'):
            moved, out = self.follow()
        self.assertEqual(moved, [])
        self.assertIn('the same platform-apple-16k.tar.gz', out)
        # Only the checksums were read, no layer downloaded.
        self.assertEqual([url.rsplit('/', 1)[1] for url in self.fetched], ['latest.json', 'SHA256SUMS'])

    def test_only_a_changed_layer_moves_its_package(self):
        with self.build('dev-20991231.2359'):
            self.follow()
        changed = {f'platform-{p}.tar.gz': f'dev layer {p}'.encode() for p in ('apple-16k', 'apple-4k', 'apple-armv7', 'generic-armv7')}
        changed['platform-apple-armv7.tar.gz'] = b'new armv7 kernel'
        with self.build('dev-21000101.0000', changed):
            moved, _ = self.follow()
        self.assertEqual(moved, ['linux-orchard-dev-apple-armv7'])

    def test_no_dev_build_or_an_older_one_moves_nothing(self):
        for newest in ('nightly-20261208-82f37cb6c114', 'dev-20000101.0000'):
            with self.build(newest):
                moved, out = self.follow()
            self.assertEqual(moved, [], newest)
        self.assertIn('no dev build yet', self.follow_output_for('nightly-20261208-82f37cb6c114'))

    def follow_output_for(self, newest):
        with self.build(newest):
            return self.follow()[1]

    def test_orchards_announcement_moves_the_dev_packages_too(self):
        def api(path):
            raise pkgrepo.HTTPError(path, 404, 'none', None, None)
        with self.build('dev-20991231.2359'), mock.patch.object(pkgrepo, 'api', api), \
                mock.patch.object(pkgrepo, 'PACKAGES', self.packages), mock.patch('sys.stdout', io.StringIO()), \
                tempfile.NamedTemporaryFile('r') as github, mock.patch.dict('os.environ', {'GITHUB_OUTPUT': ''}):
            pkgrepo.os.environ['GITHUB_OUTPUT'] = github.name
            pkgrepo.bump(SimpleNamespace(repository='OrchardLinux/orchard', package=None, tag=None))
            self.assertEqual(github.read(), 'moved=' + ' '.join(DEV) + '\nedge=\n')


class Record(unittest.TestCase):
    def test_record_notes_each_package_files_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, state = Path(tmp), Path(tmp) / 'built.json'
            version = pkgrepo.recipe('linux-orchard-dev-apple-16k', 'alpine')['version']
            apk = files / f'linux-orchard-dev-apple-16k-{version}.apk'
            apk.write_bytes(b'apk data')
            arch_version = pkgrepo.recipe('linux-orchard-dev-apple-16k')['version']
            pkg = files / f'linux-orchard-dev-apple-16k-{arch_version}-aarch64.pkg.tar.zst'
            pkg.write_bytes(b'pacman data')
            with mock.patch('sys.stdout', io.StringIO()):
                pkgrepo.record(SimpleNamespace(state=str(state), repository='orchard', names=['linux-orchard-dev-apple-16k'], base='alpine', files=tmp, kernels=None))
            entry = json.loads(state.read_text())['linux-orchard-dev-apple-16k']
            self.assertEqual((entry['file'], entry['bytes'], entry['sha256']),
                             (apk.name, 8, hashlib.sha256(b'apk data').hexdigest()))
            state.unlink()
            pkgrepo.record(SimpleNamespace(state=str(state), repository='orchard', names=['linux-orchard-dev-apple-16k'], base='arch', files=tmp, kernels=None))
            self.assertEqual(json.loads(state.read_text())['linux-orchard-dev-apple-16k']['file'], pkg.name)
            # Without --files, as before.
            pkgrepo.record(SimpleNamespace(state=str(state), repository='orchard', names=['linux-orchard-dev-apple-16k'], base='arch', files=None, kernels=None))
            self.assertNotIn('sha256', json.loads(state.read_text())['linux-orchard-dev-apple-16k'])


    def test_record_finds_an_epoch_package_by_its_dotted_file_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, state = Path(tmp), Path(tmp) / 'built.json'
            with mock.patch.object(pkgrepo, 'recipe', return_value={'version': '1:27.0.0.13-1'}), \
                    mock.patch.object(pkgrepo, 'recipe_digest', return_value='d'):
                pkg = files / 'mesa-1.27.0.0.13-1-aarch64.pkg.tar.zst'
                pkg.write_bytes(b'mesa')
                pkgrepo.record(SimpleNamespace(repository='orchard', state=str(state), names=['mesa'], base='arch', files=tmp, kernels=None))
            self.assertEqual(json.loads(state.read_text())['mesa']['file'], pkg.name)


class KeptKernels(unittest.TestCase):
    def test_release_kernel_packages_are_kept_for_good(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, state, kept = Path(tmp), Path(tmp) / 'built.json', Path(tmp) / 'kernels.json'
            version = pkgrepo.recipe('linux-orchard-apple-16k')['version']
            pkg = files / f'linux-orchard-apple-16k-{version}-aarch64.pkg.tar.zst'
            pkg.write_bytes(b'release kernel')
            dev_version = pkgrepo.recipe('linux-orchard-dev-apple-16k')['version']
            (files / f'linux-orchard-dev-apple-16k-{dev_version}-aarch64.pkg.tar.zst').write_bytes(b'dev kernel')
            pkgrepo.record(SimpleNamespace(state=str(state), repository='orchard', names=['linux-orchard-apple-16k', 'linux-orchard-dev-apple-16k'],
                                           base='arch', files=tmp, kernels=str(kept)))
            listed = json.loads(kept.read_text())
            self.assertEqual(list(listed), ['linux-orchard-apple-16k'], 'dev builds are not kept')
            self.assertEqual(listed['linux-orchard-apple-16k'][version]['sha256'], hashlib.sha256(b'release kernel').hexdigest())
            # prune leaves a kept file even when no index names it any more.
            empty = Path(tmp) / 'orchard.db'
            empty.write_bytes(index([]))
            with mock.patch('sys.stdout', io.StringIO()) as out:
                pkgrepo.prune(SimpleNamespace(base='arch', index=[str(empty)], kept=str(kept),
                                              assets=[pkg.name, 'old-1-1-aarch64.pkg.tar.zst']))
            self.assertEqual(out.getvalue().split(), ['old-1-1-aarch64.pkg.tar.zst'])


class Edge(unittest.TestCase):
    """[orchard-edge]: the -dev twins, built from their source's main."""
    TWINS = ['cellular-intel-dev', 'ladybird-dev', 'mesa-dev', 'omacam-dev', 'omactivity-dev',
             'omarchy-a-dev', 'omaweb-dev']

    def test_the_twins_are_orchard_edges_and_nothing_else_is(self):
        self.assertEqual(pkgrepo.twins(), self.TWINS)
        self.assertEqual(pkgrepo.names('arch', pkgrepo.EDGE), self.TWINS)
        self.assertNotIn('omarchy-a', pkgrepo.names('arch', pkgrepo.EDGE))
        self.assertEqual(pkgrepo.names('alpine', pkgrepo.EDGE), [])
        # The dev kernel packages stay in [orchard]: every channel uses them.
        self.assertIn('linux-orchard-dev-apple-16k', pkgrepo.names('arch', 'orchard'))
        self.assertEqual(pkgrepo.server('aarch64', 'arch', pkgrepo.EDGE),
                         f'https://github.com/{pkgrepo.REPOSITORY}/releases/download/repo-edge-aarch64')
        self.assertEqual(pkgrepo.index_name('arch', pkgrepo.EDGE), 'orchard-edge.db')

    def test_a_twin_provides_conflicts_with_and_replaces_its_package_only(self):
        for name in self.TWINS:
            release = pkgrepo.pin(name)['twin']
            text = pkgrepo.recipe(name)['text']
            epoch = '${epoch}:' if ':' in pkgrepo.recipe(release)['version'] else ''
            self.assertIn(f'provides+=("{release}={epoch}${{pkgver}}")', text)
            self.assertIn(f'conflicts+=({release})', text)
            # It replaces its package, so an edge tablet's pacman -Syu swaps it in, and nothing else
            # (not the package's own old names, such as mesa's mesa-orchard).
            self.assertEqual(re.findall(r'^replaces(?:_[a-z0-9]+)?=\((.*?)\)', text, re.M | re.S), [release])
            self.assertEqual(pkgrepo.recipe(name)['arch'], pkgrepo.recipe(release)['arch'])
            self.assertIn(release, pkgrepo.relations(name, 'aarch64')[1])
            self.assertEqual(pkgrepo.recipe(name)['pkgver'], pkgrepo.tracked_pkgver(pkgrepo.pin(name)))

    def test_cellular_edge_tracks_the_provider_and_builds_only_for_aarch64(self):
        name = 'cellular-intel-dev'
        self.assertEqual(pkgrepo.selected_twins('BLTs-Ice/cellular'), [name])
        self.assertEqual(pkgrepo.pin(name)['branch'], 'main')
        self.assertEqual(pkgrepo.pin(name)['twin'], 'cellular-intel')
        self.assertEqual(pkgrepo.repository_of('cellular-intel'), 'orchard')
        published = Plan.everything(None)
        self.assertNotIn(name, published['arch', 'armv7h', pkgrepo.EDGE])
        del published['arch', 'aarch64', pkgrepo.EDGE][name]
        builds = json.loads(Plan.plan(None, published)['all'])['include']
        self.assertEqual([(b['package'], b['base'], b['arch']) for b in builds], [(name, 'arch', 'aarch64')])

    def test_mesa_dev_builds_as_mesa_and_takes_its_place(self):
        # mesa's build settings: compiler cache (its cache to start from), time limit, kept local build.
        with mock.patch.dict(pkgrepo.TIMEOUTS, {'mesa': 123}):
            builds = json.loads(Plan.plan(None, {})['all'])['include']
        twin = [b for b in builds if b['package'] == 'mesa-dev']
        self.assertEqual({b['arch'] for b in twin}, {'aarch64', 'armv7h'})
        for build in twin:
            self.assertEqual((build['ccache'], build['ccache_from'], build['timeout']), (True, 'mesa', 123))
        output = io.StringIO()
        with mock.patch('sys.stdout', output):
            pkgrepo.traits(SimpleNamespace(name='mesa-dev'))
        self.assertEqual(json.loads(output.getvalue()), {'ccache': True, 'keep_build': True})
        with mock.patch.dict('os.environ', {'ORCHARD_PACKAGE_SOURCE': f'mesa-dev={ROOT}'}):
            self.assertEqual(pkgrepo.source_trees(), {'mesa-dev': ROOT})
        # Everything mesa provides and conflicts with, on each architecture, and mesa itself at its epoch.
        text = pkgrepo.recipe('mesa-dev')['text']
        self.assertIn('provides+=("mesa=${epoch}:${pkgver}")', text)
        self.assertTrue(pkgrepo.recipe('mesa-dev')['version'].startswith('1:'))
        for arch in ('aarch64', 'armv7h'):
            provided = pkgrepo.relations('mesa-dev', arch)[1]
            self.assertLessEqual(pkgrepo.relations('mesa', arch)[1] - {'mesa'}, provided)
            self.assertIn('mesa', provided)
        for key in ('conflicts', 'conflicts_aarch64'):
            body = re.search(rf'^{key}=\((.*?)\)', pkgrepo.recipe('mesa')['text'], re.M).group(1)
            self.assertIn(f'\n{key}=({body})\n', text)
        self.assertIn('conflicts+=(mesa)', text)
        # Its build takes the files mesa's does (gpu-probe.c beside the recipe).
        self.assertEqual(pkgrepo.current_twin_files('mesa-dev')['gpu-probe.c'],
                         (ROOT / 'packages/mesa/gpu-probe.c').read_text())

    def test_plan_builds_twins_for_orchard_edge(self):
        published = Plan.everything(None)
        del published[('arch', 'aarch64', pkgrepo.EDGE)]['omaweb-dev']
        result = Plan.plan(None, published)
        builds = [(b['package'], b['arch']) for b in json.loads(result['matrix'])['include']]
        self.assertEqual(builds, [('omaweb-dev', 'aarch64')])

    def copy(self, directory, *names):
        packages = Path(directory)
        for name in names:
            shutil.copytree(ROOT / 'packages' / name, packages / name)
        return packages

    def test_a_changed_package_recipe_needs_the_twin_written_again_with_a_new_pkgrel(self):
        with tempfile.TemporaryDirectory() as directory:
            packages = self.copy(directory, 'omaweb', 'omaweb-dev')
            with mock.patch.object(pkgrepo, 'PACKAGES', packages), mock.patch('sys.stdout', io.StringIO()):
                before = int(pkgrepo.recipe('omaweb-dev')['pkgrel'])
                path = packages / 'omaweb/arch/PKGBUILD'
                path.write_text(path.read_text().replace("depends=('qt6-base'", "depends=('qt6-imageformats' 'qt6-base'"))
                with self.assertRaises(SystemExit):
                    pkgrepo.check()
                pkgrepo.twins_command(None)
                self.assertEqual(pkgrepo.recipe('omaweb-dev')['pkgrel'], str(before + 1))
                self.assertIn("'qt6-imageformats'", pkgrepo.recipe('omaweb-dev')['text'])
                # A release that moves omaweb leaves its twin as it is.
                self.assertFalse(pkgrepo.write_twin('omaweb-dev'))

    def test_a_new_main_commit_moves_the_twin(self):
        with tempfile.TemporaryDirectory() as directory:
            packages = self.copy(directory, 'omaweb', 'omaweb-dev')
            old = pkgrepo.json.loads((packages / 'omaweb-dev/source.json').read_text())
            def api(path):
                if path.endswith('/releases/latest'):
                    return {'tag_name': 'v9.0.0'}
                return {'sha': 'd' * 40}
            link = {'Link': '<https://api.github.com/x?sha=d&per_page=1&page=2>; rel="next", '
                            '<https://api.github.com/x?sha=d&per_page=1&page=4321>; rel="last"'}
            def fetch(url, headers=False, **_):
                return (b'[]', link) if headers else b'archive'
            with mock.patch.object(pkgrepo, 'PACKAGES', packages), mock.patch.object(pkgrepo, 'api', api), \
                    mock.patch.object(pkgrepo, 'fetch', fetch), mock.patch('sys.stdout', io.StringIO()):
                self.assertEqual(pkgrepo.edge_follow(['omaweb-dev']), ['omaweb-dev'])
                pkgrepo.check()
                built = pkgrepo.recipe('omaweb-dev')
                self.assertEqual(built['version'], f'9.0.0.4321.g{"d" * 11}-1')
                self.assertGreater(pkgrepo.vercmp(built['pkgver'], pkgrepo.tracked_pkgver(old)), 0)
                self.assertIn(hashlib.sha256(b'archive').hexdigest(), built['text'])
                # The same commit again moves nothing.
                self.assertEqual(pkgrepo.edge_follow(['omaweb-dev']), [])

    def test_selected_twins_by_source_repository_or_package(self):
        self.assertEqual(pkgrepo.selected_twins('orchardlinux/omarchy-a'), ['omarchy-a-dev'])
        self.assertEqual(pkgrepo.selected_twins(package='omaweb'), ['omaweb-dev'])
        self.assertEqual(pkgrepo.selected_twins(pkgrepo.ORCHARD), [])



class WebKitReleases(unittest.TestCase):
    """wpewebkit follows WebKit's stable releases from wpewebkit.org's release directory."""
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.packages = Path(self.directory.name)
        shutil.copytree(ROOT / 'packages/wpewebkit', self.packages / 'wpewebkit')
        # The pinned release, whichever the follow runs took last; the next stable and development ones.
        self.pinned = json.loads((self.packages / 'wpewebkit/source.json').read_text())['version']
        major, minor, micro = map(int, self.pinned.split('.'))
        self.next = f'{major}.{minor}.{micro + 1}'
        self.development = f'{major}.{minor + 1}.1'
        self.archive = f'the {self.next} archive'.encode()
        self.digest = hashlib.sha256(self.archive).hexdigest()

    def tearDown(self):
        self.directory.cleanup()

    def site(self, versions, digest=None):
        listing = ''.join(f'<a href="wpewebkit-{v}.tar.xz">wpewebkit-{v}.tar.xz</a>' for v in versions)
        def fetch(url, binary=True, **_):
            if url.endswith('/releases/'):
                return listing
            if url.endswith('.sums'):
                return f'wpewebkit-x.tar.xz (47 MiB)\n   sha256sum: {digest or self.digest}\n'
            return self.archive if url.endswith('.tar.xz') else b'signature'
        return fetch

    def follow(self, versions, digest=None, patches=None, signature=None):
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages), \
                mock.patch.object(pkgrepo, 'fetch', self.site(versions, digest)), \
                mock.patch.object(pkgrepo, 'patches_apply', patches or (lambda *a: None)), \
                mock.patch.object(pkgrepo, 'signature_valid', signature or (lambda *a: 'F' * 40)), \
                mock.patch('sys.stdout', io.StringIO()):
            moved = pkgrepo.release_index_follow('wpewebkit')
            pkgrepo.check()
            return moved, pkgrepo.recipe('wpewebkit'), pkgrepo.pin('wpewebkit')

    def test_stable_releases_are_the_even_minor_versions(self):
        self.assertTrue(pkgrepo.stable_release('2.54.5'))
        self.assertTrue(pkgrepo.stable_release('2.56.0'))
        self.assertFalse(pkgrepo.stable_release('2.55.1'))

    def test_a_new_stable_release_moves_the_recipe(self):
        moved, built, pin = self.follow([self.pinned, self.next, self.development])
        self.assertTrue(moved)
        self.assertEqual(built['version'], f'1:{self.next}-1')
        self.assertIn(self.digest, built['text'])
        self.assertEqual((pin['version'], pin['sha256']), (self.next, self.digest))
        self.assertEqual(pin['url'], f'https://wpewebkit.org/releases/wpewebkit-{self.next}.tar.xz')

    def test_a_development_release_or_the_pinned_one_moves_nothing(self):
        moved, built, _ = self.follow([self.pinned, self.development])
        self.assertFalse(moved)
        self.assertEqual(built['pkgver'], self.pinned)

    def test_an_archive_unlike_its_published_checksum_moves_nothing(self):
        with self.assertRaises(pkgrepo.FollowError):
            self.follow([self.next], digest='0' * 64)
        self.assertEqual(pkgrepo.json.loads((self.packages / 'wpewebkit/source.json').read_text())['version'],
                         self.pinned)

    def test_a_patch_that_no_longer_applies_moves_nothing(self):
        def patches(*_):
            raise pkgrepo.FollowError('0002 does not apply')
        with self.assertRaises(pkgrepo.FollowError):
            self.follow([self.next], patches=patches)
        self.assertIn(f'pkgver={self.pinned}\n', (self.packages / 'wpewebkit/arch/PKGBUILD').read_text())

    def test_the_patch_check_applies_the_recipes_patches_with_no_fuzz(self):
        # A real archive and a real patch: the line it changes is there, then it is not.
        def archive(line):
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode='w:xz') as tar:
                content = f'one\n{line}\nthree\n'.encode()
                member = tarfile.TarInfo('wpewebkit-9.0.0/a.txt')
                member.size = len(content)
                tar.addfile(member, io.BytesIO(content))
            return data.getvalue()
        package = self.packages / 'wpewebkit'
        shutil.rmtree(package / 'patches')
        (package / 'patches').mkdir()
        (package / 'patches/0001-a.patch').write_text(
            '--- a/a.txt\n+++ b/a.txt\n@@ -1,3 +1,3 @@\n one\n-two\n+2\n three\n')
        with mock.patch.object(pkgrepo, 'PACKAGES', self.packages), \
                mock.patch.object(pkgrepo, 'recipe_patches', lambda name: ['0001-a.patch']):
            pkgrepo.patches_apply('wpewebkit', archive('two'), 'wpewebkit-9.0.0')
            with self.assertRaises(pkgrepo.FollowError) as failed:
                pkgrepo.patches_apply('wpewebkit', archive('deux'), 'wpewebkit-9.0.0')
        self.assertIn('0001-a.patch does not apply', str(failed.exception))

    def test_the_recipe_names_its_patches_in_order(self):
        self.assertEqual(pkgrepo.recipe_patches('wpewebkit')[:2],
                         ['0001-bindings-Hasher.pm-32-bit-Perl.patch', '0001-skia-skip-filters-outside-damage.patch'])
        self.assertEqual(sorted(pkgrepo.recipe_patches('wpewebkit')),
                         sorted(p.name for p in (ROOT / 'packages/wpewebkit/patches').glob('*.patch')))

    def test_bump_reports_a_release_it_cannot_take_and_moves_the_rest(self):
        def follow(name, version=None):
            raise pkgrepo.FollowError('0002 does not apply')
        with mock.patch.object(pkgrepo, 'release_index_follow', follow), \
                mock.patch.object(pkgrepo, 'bump_one', lambda name, tag=None: False), \
                mock.patch.object(pkgrepo, 'orchard_follow', lambda kernels, tag=None: []), \
                mock.patch.object(pkgrepo, 'orchard_dev_follow', lambda dev, tag=None: []), \
                mock.patch.object(pkgrepo, 'edge_follow', lambda twins: []), \
                mock.patch('sys.stdout', io.StringIO()) as out, tempfile.NamedTemporaryFile('r') as github, \
                mock.patch.dict('os.environ', {'GITHUB_OUTPUT': github.name}):
            pkgrepo.bump(SimpleNamespace(tag=None, repository=None, package=None))
            self.assertIn('failed=wpewebkit', github.read())
        self.assertIn('::error', out.getvalue())


class Debian(unittest.TestCase):
    PACKAGES = """Package: linux-orchard-apple-16k
Version: 0.3.24-1
Architecture: arm64
Description: orchard's kernel
 a second line: with a colon
Filename: ./linux-orchard-apple-16k_0.3.24-1_arm64.deb
Size: 7

Package: linux-orchard-dev-apple-16k
Version: 20261214.0605-1
Filename: ./linux-orchard-dev-apple-16k_20261214.0605-1_arm64.deb

"""

    def test_a_flat_repository_is_a_release_per_architecture(self):
        self.assertEqual(pkgrepo.tag('arm64', 'debian'), 'debian-arm64')
        self.assertEqual(pkgrepo.index_name('debian'), 'Packages')
        self.assertTrue(pkgrepo.server('armhf', 'debian').endswith('/releases/download/debian-armhf'))

    def test_the_index_names_each_package_and_its_file(self):
        self.assertEqual(pkgrepo.entries(self.PACKAGES.encode(), 'debian'), {
            'linux-orchard-apple-16k': ('0.3.24-1', 'linux-orchard-apple-16k_0.3.24-1_arm64.deb'),
            'linux-orchard-dev-apple-16k': ('20261214.0605-1', 'linux-orchard-dev-apple-16k_20261214.0605-1_arm64.deb')})

    def test_merge_keeps_the_others_and_drops_what_has_no_recipe(self):
        with tempfile.TemporaryDirectory() as directory:
            old, new = Path(directory, 'old'), Path(directory, 'new')
            old.write_text(self.PACKAGES + 'Package: gone\nVersion: 1-1\nFilename: ./gone_1-1_arm64.deb\n')
            new.write_text('Package: linux-orchard-apple-16k\nVersion: 0.3.25-1\n'
                           'Filename: ./linux-orchard-apple-16k_0.3.25-1_arm64.deb\n\n')
            output = io.StringIO()
            with mock.patch('sys.stdout', output):
                pkgrepo.deb_merge(SimpleNamespace(old=str(old), new=str(new), drop=['gone']))
        merged = pkgrepo.entries(output.getvalue().encode(), 'debian')
        self.assertEqual(merged, {
            'linux-orchard-apple-16k': ('0.3.25-1', 'linux-orchard-apple-16k_0.3.25-1_arm64.deb'),
            'linux-orchard-dev-apple-16k': ('20261214.0605-1', 'linux-orchard-dev-apple-16k_20261214.0605-1_arm64.deb')})
        # A kept package's entry stays as published, every field of it.
        self.assertIn('Package: linux-orchard-dev-apple-16k\nVersion: 20261214.0605-1\n'
                      'Filename: ./linux-orchard-dev-apple-16k_20261214.0605-1_arm64.deb\n', output.getvalue())

    def test_record_finds_the_deb_and_keeps_release_kernels(self):
        with tempfile.TemporaryDirectory() as directory:
            name = 'linux-orchard-apple-16k'
            version = pkgrepo.recipe(name, 'debian')['version']
            Path(directory, f'{name}_{version}_arm64.deb').write_bytes(b'deb')
            built, kernels = Path(directory, 'built.json'), Path(directory, 'kernels.json')
            pkgrepo.record(SimpleNamespace(state=str(built), names=[name], base='debian', repository='orchard',
                                           files=directory, kernels=str(kernels)))
            row = json.loads(built.read_text())[name]
            self.assertEqual((row['file'], row['bytes'], row['sha256']),
                             (f'{name}_{version}_arm64.deb', 3, hashlib.sha256(b'deb').hexdigest()))
            self.assertIn(version, json.loads(kernels.read_text())[name])

    def test_prune_takes_only_debs_of_neither_index(self):
        with tempfile.TemporaryDirectory() as directory:
            index = Path(directory, 'Packages')
            index.write_text(self.PACKAGES)
            output = io.StringIO()
            with mock.patch('sys.stdout', output):
                pkgrepo.prune(SimpleNamespace(base='debian', index=[str(index)], kept=None, assets=[
                    'linux-orchard-apple-16k_0.3.24-1_arm64.deb', 'linux-orchard-apple-16k_0.3.23-1_arm64.deb',
                    'Packages', 'InRelease', 'built.json']))
        self.assertEqual(output.getvalue().split(), ['linux-orchard-apple-16k_0.3.23-1_arm64.deb'])


def primary(packages):
    """dnf's primary.xml.gz as createrepo_c writes it, with the packages' absolute xml:base."""
    rows = ''.join(f"""<package type="rpm">
  <name>{name}</name>
  <arch>aarch64</arch>
  <version epoch="0" ver="{ver}" rel="{rel}"/>
  <location xml:base="https://github.com/OrchardLinux/packages/releases/download/fedora-aarch64-rpms/" href="{name}-{ver}-{rel}.aarch64.rpm"/>
</package>
""" for name, ver, rel in packages)
    return gzip.compress(f"""<?xml version="1.0" encoding="UTF-8"?>
<metadata xmlns="http://linux.duke.edu/metadata/common" xmlns:rpm="http://linux.duke.edu/metadata/rpm" packages="{len(packages)}">
{rows}</metadata>
""".encode())


class Fedora(unittest.TestCase):
    PACKAGES = [('linux-orchard-apple-16k', '0.4.0', '1'), ('linux-orchard-dev-apple-16k', '20261214.0605', '1')]

    def test_the_index_and_the_packages_are_two_releases(self):
        # dnf asks BASEURL/repodata/repomd.xml: BASEURL .../download/fedora-aarch64/ is the index release's.
        self.assertEqual(pkgrepo.tag('aarch64', 'fedora'), 'fedora-aarch64/repodata')
        self.assertEqual(pkgrepo.rpm_tag('aarch64'), 'fedora-aarch64-rpms')
        self.assertEqual(pkgrepo.index_name('fedora'), 'primary.xml.gz')
        self.assertTrue(pkgrepo.server('aarch64', 'fedora').endswith('/releases/download/fedora-aarch64/repodata'))
        self.assertEqual(pkgrepo.BASES['fedora']['arches'], ('aarch64',))

    def test_the_index_names_each_package_and_its_file(self):
        self.assertEqual(pkgrepo.entries(primary(self.PACKAGES), 'fedora'), {
            'linux-orchard-apple-16k': ('0.4.0-1', 'linux-orchard-apple-16k-0.4.0-1.aarch64.rpm'),
            'linux-orchard-dev-apple-16k': ('20261214.0605-1', 'linux-orchard-dev-apple-16k-20261214.0605-1.aarch64.rpm')})

    def test_files_lists_the_packages_publish_keeps(self):
        with tempfile.TemporaryDirectory() as directory:
            index = Path(directory, 'primary.xml.gz')
            index.write_bytes(primary(self.PACKAGES))
            output = io.StringIO()
            with mock.patch('sys.stdout', output):
                pkgrepo.files(SimpleNamespace(base='fedora', index=str(index), other=['linux-orchard-apple-16k']))
        self.assertEqual(output.getvalue().split(), ['linux-orchard-dev-apple-16k-20261214.0605-1.aarch64.rpm'])

    def test_record_finds_the_rpm_and_keeps_release_kernels(self):
        with tempfile.TemporaryDirectory() as directory:
            name = 'linux-orchard-apple-16k'
            version = pkgrepo.recipe(name, 'fedora')['version']
            Path(directory, f'{name}-{version}.aarch64.rpm').write_bytes(b'rpm')
            built, kernels = Path(directory, 'built.json'), Path(directory, 'kernels.json')
            pkgrepo.record(SimpleNamespace(state=str(built), names=[name], base='fedora', repository='orchard',
                                           files=directory, kernels=str(kernels)))
            row = json.loads(built.read_text())[name]
            self.assertEqual((row['file'], row['bytes'], row['sha256']),
                             (f'{name}-{version}.aarch64.rpm', 3, hashlib.sha256(b'rpm').hexdigest()))
            self.assertIn(version, json.loads(kernels.read_text())[name])

    REPOMD = """<?xml version="1.0" encoding="UTF-8"?>
<repomd xmlns="http://linux.duke.edu/metadata/repo" xmlns:rpm="http://linux.duke.edu/metadata/rpm">
  <revision>1</revision>
  <data type="primary"><location href="repodata/{p}-primary.xml.gz"/></data>
  <data type="filelists"><location href="repodata/{f}-filelists.xml.gz"/></data>
  <data type="other"><location href="repodata/{o}-other.xml.gz"/></data>
</repomd>
"""

    def test_repomd_names_the_metadata_by_checksum(self):
        data = self.REPOMD.format(p='aa', f='bb', o='cc').encode()
        self.assertEqual(pkgrepo.repodata_files(data), {
            'primary': 'aa-primary.xml.gz', 'filelists': 'bb-filelists.xml.gz', 'other': 'cc-other.xml.gz'})
        # An index from before (createrepo_c --simple-md-filenames) names them plainly.
        self.assertEqual(pkgrepo.repodata_files(self.REPOMD.replace('{p}-', '').format(f='bb', o='cc').encode())['primary'],
                         'primary.xml.gz')

    def test_repodata_prune_keeps_what_either_repomd_names(self):
        with tempfile.TemporaryDirectory() as directory:
            new, old = Path(directory, 'new.xml'), Path(directory, 'old.xml')
            new.write_text(self.REPOMD.format(p='n1', f='n2', o='n3'))
            old.write_text(self.REPOMD.format(p='o1', f='o2', o='o3'))
            assets = ['repomd.xml', 'repomd.xml.asc', 'built.json', 'kernels.json',
                      'n1-primary.xml.gz', 'n2-filelists.xml.gz', 'n3-other.xml.gz',
                      'o1-primary.xml.gz', 'o2-filelists.xml.gz', 'o3-other.xml.gz',
                      'x1-primary.xml.gz', 'primary.xml.gz', 'filelists.xml.gz']
            output = io.StringIO()
            with mock.patch('sys.stdout', output):
                pkgrepo.repodata_prune(SimpleNamespace(repomd=[str(new), str(old)], assets=assets))
        # What neither names goes: the index before the one before (and, once an index from before has
        # been replaced twice, its plain names).
        self.assertEqual(output.getvalue().split(), ['x1-primary.xml.gz', 'primary.xml.gz', 'filelists.xml.gz'])

    def test_the_published_index_is_read_through_repomd(self):
        pages = {pkgrepo.server('aarch64', 'fedora') + '/repomd.xml': self.REPOMD.format(p='aa', f='bb', o='cc').encode(),
                 pkgrepo.server('aarch64', 'fedora') + '/aa-primary.xml.gz': primary(self.PACKAGES)}
        with mock.patch.object(pkgrepo, 'fetch', side_effect=lambda url, **_: pages[url]):
            self.assertEqual(pkgrepo.published('aarch64', 'fedora'),
                             {'linux-orchard-apple-16k': '0.4.0-1', 'linux-orchard-dev-apple-16k': '20261214.0605-1'})

    def test_prune_takes_only_rpms_of_neither_index(self):
        with tempfile.TemporaryDirectory() as directory:
            index = Path(directory, 'primary.xml.gz')
            index.write_bytes(primary(self.PACKAGES))
            output = io.StringIO()
            with mock.patch('sys.stdout', output):
                pkgrepo.prune(SimpleNamespace(base='fedora', index=[str(index)], kept=None, assets=[
                    'linux-orchard-apple-16k-0.4.0-1.aarch64.rpm', 'linux-orchard-apple-16k-0.3.24-1.aarch64.rpm']))
        self.assertEqual(output.getvalue().split(), ['linux-orchard-apple-16k-0.3.24-1.aarch64.rpm'])

    def test_an_empty_repository_builds_every_kernel_package_and_verifies_it(self):
        def published(arch, base='arch', repository='orchard'):
            return {} if base == 'fedora' else {name: pkgrepo.recipe(name, base)['version']
                                                 for name in pkgrepo.names(base, repository)
                                                 if arch in pkgrepo.recipe(name, base)['arch']}
        with mock.patch.object(pkgrepo, 'published', published), mock.patch.object(pkgrepo, 'state', lambda *a, **k: {}), \
                mock.patch('sys.stdout', io.StringIO()) as output, mock.patch('sys.stderr', io.StringIO()), \
                mock.patch.dict('os.environ', {'GITHUB_OUTPUT': ''}):
            pkgrepo.plan(SimpleNamespace(package=None))
        result = dict(line.split('=', 1) for line in output.getvalue().splitlines() if not line.startswith('Recipes '))
        builds = json.loads(result['matrix'])['include'] + json.loads(result['matrix2'])['include']
        self.assertEqual(sorted((b['package'], b['arch']) for b in builds if b['base'] == 'fedora'), [
            ('linux-orchard-apple-16k', 'aarch64'), ('linux-orchard-apple-4k', 'aarch64'),
            ('linux-orchard-dev-apple-16k', 'aarch64'), ('linux-orchard-dev-apple-4k', 'aarch64')])
        self.assertEqual([b for b in builds if b['base'] != 'fedora'], [])
        self.assertIn({'base': 'fedora', 'arch': 'aarch64'}, json.loads(result['targets']))
