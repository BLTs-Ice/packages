# Orchard packages

The package repository of the Orchard platform: the parts of a Linux system on
Apple A-chip devices that no stock distribution package provides, built once
and published for every Orchard distribution to install.

A distribution adds one repository to its package manager and gets Mesa with
the GPU driver, the patched compositor stack and the platform's small tools
from it, updated by the system's ordinary update. It builds none of them.

Packages are built **per base**, not per distribution. A package's directory
holds one recipe per base it is built for: `arch/` for Arch Linux ARM
(pacman: `aarch64`, `armv7h`; omarchy-a), `alpine/` for Alpine (apk:
`aarch64`, `armv7`; Minimal Alpine), `debian/` for Debian (dpkg: `arm64`,
`armhf`; the Debian system) and `fedora/` for Fedora (rpm: `aarch64` only,
as Fedora ended 32-bit ARM with Fedora 37; Fedora Remix). Each base has its
own published repository. Most packages are Arch-only today; orchard's kernel
packages are built for all four.

## Packages

| Package | aarch64 | armv7h | What |
|---|---|---|---|
| `mesa` | yes | yes | Mesa from [OrchardLinux/mesa](https://github.com/OrchardLinux/mesa): OpenGL through Zink or in software, the Vulkan driver for the Apple PowerVR GPUs and the asahi drivers and OpenGL ES on Arm Mali (panfrost) on aarch64, OpenGL ES on the SGX543 (sgx) and software OpenGL (softpipe) on armv7h, and `gpu-probe` on both. Pinned to a commit of the fork's `main` until the fork tags its first release; then it follows releases. Replaces Arch's `mesa`. |
| `wlroots0.20` | yes | yes | Arch's wlroots 0.20 with fast rotated software compositing and a GLES2 renderer that reads shared-memory buffers in place. Replaces Arch's `wlroots0.20`. |
| `labwc` | yes | yes | Labwc with the tablet patches: touch input fixes, bottom-edge swipe, session transitions, the overview, the glide after a finger scroll (a touchpad or a Magic Mouse) with the touch flicks' physics. Replaces Arch's `labwc`. |
| `libinput` | yes | yes | Arch's libinput, where an Apple Magic Mouse scrolls from the finger on its surface as two fingers do on a touchpad: finger scrolling with a stop when the finger lifts (labwc glides on from it), a hold while a finger rests, natural scrolling by default, the kernel's emulated wheel dropped. Arch's `libinput-tools` installs beside it. Replaces Arch's `libinput`. |
| `libqmi` | yes | yes | Arch's libqmi that also opens modems whose firmware lacks CTL Get Version Info (the iPhone 6's baseband), so ModemManager can use them. Replaces Arch's `libqmi`. |
| `cellular-intel` | yes | - | [Experimental cellular service](https://github.com/BLTs-Ice/cellular) for Intel iPhones from the iPhone 7 to the XR. See the modem profiles below. Inactive on installation. Requires the IOSM transport and the phone's own signed modem files. Includes an offline diagnostic, `cellular doctor`. |
| `wpewebkit` | yes | yes | WPE WebKit for Omaweb. Touch scrolling flicks as on a tablet: no speed limit, chained flicks build speed, a finger stops the glide. Skia skips filter work outside the damaged region on both architectures. The bindings generator handles 32-bit Perl on armv7h. The aarch64 build supports WebGPU through wgpu-native (off unless the browser switches it on). Follows WebKit's stable releases from wpewebkit.org, checked against their checksums and signatures. Replaces Arch's `wpewebkit`. |
| `qt6-declarative` | yes | yes | Arch's Qt Quick with touch flicks as on a tablet in every Qt Quick app: no flick speed limit, a short coast after each flick, flicks in a row build speed, content dragged past an edge stretches and springs back. Touches and clicks that reach a window more than 0.5 s late (it hung) are dropped, not replayed. Qt's private classes keep their layout. Pinned to qt6-base's exact version (QtQuick uses Qt's private API) and follows Arch Linux ARM's qt6-base, checked against Qt's published checksum. Replaces Arch's `qt6-declarative`. |
| `libva-v4l2-request` | yes | - | VA-API on orchard's hardware video decoders. |
| `avd-fw` | yes | - | Firmware for Apple's video decoder (AVD), built from Asahi Linux's open [avd-fw](https://github.com/AsahiLinux/avd-fw): every variant Asahi builds, and the A12X/A12Z's ("Clover") from Paul Praschl's A12Z work. Follows avd-fw's releases. |
| `omactivity` | yes | yes | The touch task manager, from [OrchardLinux/omactivity](https://github.com/OrchardLinux/omactivity). Follows its releases (the published pin is newer than v0.1.0; its next release moves it). |
| `omacam` | yes | yes | Camera, the camera app (live picture of the device's cameras, photos to Pictures), from [OrchardLinux/camera](https://github.com/OrchardLinux/camera), which keeps the recipe and builds it from each commit. Follows its releases. |
| `omaweb` | yes | yes | Omaweb, the very light browser for the boards Firefox is too heavy for, from [OrchardLinux/omaweb](https://github.com/OrchardLinux/omaweb), which keeps the recipe and builds it from each commit. Follows its releases. |
| `folio-touch` | yes | yes | Files: Folio with touch mode, from the `touch-mode` branch of [OrchardLinux/folio](https://github.com/OrchardLinux/folio), pinned to a commit until the fork tags a release newer than 0.4.0 (`v0.4.1`; its tag `a0.2.0-1` is no version tag). Provides `folio` and conflicts with upstream Omarchy's. |
| `omafox` | yes | yes | Firefox follows the Omarchy theme. |
| `omacalc` | - | yes | Omarchy's calculator, which upstream Omarchy publishes for 64-bit only. |
| `qtengine` | - | yes | The Qt platform theme Omarchy paints Qt apps in the theme's colors with, from Omarchy's recipe; upstream Omarchy publishes it for 64-bit only. |
| `ladybird` | yes | - | Ladybird from [OrchardLinux/ladybird](https://github.com/OrchardLinux/ladybird) (`orchard` branch: touch input, the on-screen keyboard, the desktop's theme colors, system-wide defaults, an ARMv8.0 baseline for the A9 and A10), laid out like upstream Omarchy's `ladybird-bin`; replaces it. Painting on the GPU is off by default: `ladybird --force-enable-features=gpu_painting` turns it on, for Mesa's PowerVR driver too. |
| `omarchy-speedtest` | - | yes | The Network Speed Test's client (`/usr/lib/omarchy/speedtest`), from [omacom/omarchy-speedtest](https://github.com/omacom/omarchy-speedtest), which upstream Omarchy publishes for 64-bit only. Follows its releases. |
| `yay` | yes | yes | The AUR helper Omarchy's menu runs (Install > AUR, Install > Browser and the others that build from the AUR), from [Jguer/yay](https://github.com/Jguer/yay) with the AUR's recipe. Follows its releases. Arch Linux ARM has none; upstream Omarchy publishes it for 64-bit only, and with `[orchard]` first, 64-bit tablets take ours as well: one package for every board. |
| `fix-cortex-a53-843419` | yes | - | Repairs installed programs for erratum 843419 of Arm's Cortex-A53, which Arch Linux ARM links without the workaround for: a pacman hook does it for every package installed. The source is in the recipe. Omarchy A depends on it. |
| `orchard-keyring` | yes | yes | The key that signs `[orchard]` and `[orchard-edge]`, for pacman's keyring (as `archlinuxarm-keyring` carries Arch Linux ARM's): installing it trusts the repositories' signatures. Omarchy A depends on it. |
| `omarchy-a` | yes | yes | Omarchy A's own files: the touch desktop, its configuration and system defaults, from [OrchardLinux/omarchy-a](https://github.com/OrchardLinux/omarchy-a), built with its Makefile. Follows its releases; nothing is built until its first release that builds this way. Conflicts with upstream Omarchy's `omarchy`. |
| `linux-orchard-apple-16k`, `linux-orchard-apple-4k` | yes | - | orchard's kernel, modules, the boards' device trees, initrd and hardware defaults for A9 and later (16 KiB pages) or A7 to A8X: an orchard release's platform layer, installed unchanged by a plain PKGBUILD and APKBUILD; orchard's installer installs this package. Its pacman hooks (apk: scripts and trigger) run orchard's `boot-entries`, which keeps the system's boot entries current and the previous kernel as a fallback. The two conflict. |
| `linux-orchard-apple-armv7` | - | yes | The same for the 32-bit boards (Alpine: `armv7`). |
| `linux-orchard-generic-armv7` | - | yes | The same for the 32-bit boards a plain zImage boots, of any SoC maker: the Fire TV Stick 2nd generation (MediaTek MT8127) and the Galaxy S5 (Qualcomm MSM8974). Built from the first orchard release that has their platform layer; until then their systems take the dev package below. |
| `linux-orchard-dev-apple-16k`, `-4k`, `-armv7`, `linux-orchard-dev-generic-armv7` | yes | yes | The dev channel of the same: the platform layer of orchard's newest dev build (every component built from the mains of orchard, linux and m1n1). Each conflicts with every kernel package of its platform, so a system has exactly one: installing it switches a tablet to dev kernels, installing `linux-orchard-PLATFORM` switches it back. |

### The edge repository

`[orchard-edge]` holds the **-dev twins** of the packages below. They follow
their source's `main` branch, except for Ladybird, which follows `orchard`.
The `Follow sources` workflow checks for new commits every 20 minutes.

| Package | Built from | Twin of |
|---|---|---|
| `omarchy-a-dev` | `main` of [OrchardLinux/omarchy-a](https://github.com/OrchardLinux/omarchy-a) | `omarchy-a` |
| `omaweb-dev` | `main` of [OrchardLinux/omaweb](https://github.com/OrchardLinux/omaweb) | `omaweb` |
| `omacam-dev` | `main` of [OrchardLinux/camera](https://github.com/OrchardLinux/camera) | `omacam` |
| `omactivity-dev` | `main` of [OrchardLinux/omactivity](https://github.com/OrchardLinux/omactivity) | `omactivity` |
| `cellular-intel-dev` | `main` of [BLTs-Ice/cellular](https://github.com/BLTs-Ice/cellular) | `cellular-intel` (aarch64 only) |
| `mesa-dev` | `main` of [OrchardLinux/mesa](https://github.com/OrchardLinux/mesa) | `mesa` |
| `ladybird-dev` | `orchard` of [OrchardLinux/ladybird](https://github.com/OrchardLinux/ladybird) | `ladybird` |

Each twin builds for the same architectures as its package. It **provides**,
**conflicts with** and **replaces** that package. Select the twin by name
when switching to Edge. Dependencies stay satisfied. The version combines
a base version, the commit count on the tracked branch and its hash
(`0.4.10.1191.gfa0637d0d5b`). Cellular starts at `0.1.0` from its Cargo
manifest until a newer release is available.

The dev kernel packages (`linux-orchard-dev-*`) stay in `[orchard]`: every
channel uses them. `mesa-dev` builds as `mesa` does (compiler cache, time
limit, kept local build), keeps its epoch (`1:`) and provides and conflicts
with everything `mesa` does (`mesa-libgl`, `opengl-driver`, `vulkan-driver`,
`mesa-orchard`, `vulkan-powervr-orchard`). The other heavy builds have no twin.

Packages that replace an Arch package keep Arch's name and carry epoch 1. pacman
takes a package from the first repository that lists it, so with `[orchard]`
first, `pacman -S labwc` and `pacman -Syu` install ours, and a system that
still has Arch's build moves to ours on its next update.
A package whose recipe is removed leaves the repository at the next publish,
and tablets go back to Arch's build by the ordinary update.

## Using the repository

The repository is signed ([docs/signing.md](docs/signing.md)). Trust its key
once: install `orchard-keyring` from the repository's unsigned release, which
has the same packages (list `[orchard]` with
`Server = https://github.com/OrchardLinux/packages/releases/download/repo-$arch`
and `SigLevel = Optional TrustAll`, run `pacman -Sy orchard-keyring`, then
change the entry to the one below), or add the key by hand from
`packages/orchard-keyring/arch/orchard.gpg`:

```sh
pacman-key --add orchard.gpg
pacman-key --lsign-key 3487317EC3E52603C54B6743B2E8B9F67D52036B
```

Then in `/etc/pacman.conf`, before every other repository (and before
`[omarchy]` on an Omarchy system):

```ini
[orchard]
SigLevel = Required DatabaseOptional
Server = https://github.com/OrchardLinux/packages/releases/download/orchard-$arch

[omarchy]
Server = https://pkgs.omarchy.org/stable/$arch

[core]
Include = /etc/pacman.d/mirrorlist
# ... extra, alarm, aur as Arch Linux ARM ships them
```

Then `pacman -Syu`.

Systems set up before the repository was signed name the unsigned release
(`Server = …/repo-$arch` with `SigLevel = Optional TrustAll`). It is still
published with every package, so they keep updating; Omarchy A moves them to
the signed entry on its own once `orchard-keyring` is installed.

`gpu-probe` is at `/usr/lib/orchard/gpu-probe`; `/usr/lib/omarchy-a/gpu-probe`
links to it for omarchy-a's login session.

On Alpine (Minimal Alpine, from OrchardLinux/alpine) the apk index is signed,
and apk refuses an index whose key it does not trust. Add the key once, then
the repository:

```sh
wget -O /etc/apk/keys/orchardlinux-packages-6b1bb147.rsa.pub \
  https://raw.githubusercontent.com/OrchardLinux/packages/main/keys/orchardlinux-packages-6b1bb147.rsa.pub
echo https://github.com/OrchardLinux/packages/releases/download >> /etc/apk/repositories
apk update
```

orchard's kernel packages (`linux-orchard-*`) install the key too, so a
system the Orchard installer set up trusts the repository from the start. A
system that took its kernel package before the key existed gets it with one
upgrade, the last one that needs the flag:

```sh
apk upgrade --allow-untrusted
```

Until then, from apk-tools 3.0.12 on, every apk command without the flag stops
with `Refusing to use untrusted repository indexes`. The key belongs to the
kernel package: removing every kernel package removes it too.

apk asks for `SERVER/ARCH/APKINDEX.tar.gz`, so each architecture's apk
repository is the release named after it (`aarch64`, `armv7`).

On Debian each architecture has a flat apt repository, the release
`debian-ARCH` (`debian-arm64`, `debian-armhf`), signed with the key in
`keys/orchardlinux-packages.gpg`. apt refuses an index that key did not sign.
The Debian system lists it from the start; by hand:

```sh
wget -O /usr/share/keyrings/orchardlinux-packages.gpg \
  https://raw.githubusercontent.com/OrchardLinux/packages/main/keys/orchardlinux-packages.gpg
cat > /etc/apt/sources.list.d/orchard.sources <<SOURCES
Types: deb
URIs: https://github.com/OrchardLinux/packages/releases/download/debian-$(dpkg --print-architecture)/
Suites: ./
Signed-By: /usr/share/keyrings/orchardlinux-packages.gpg
SOURCES
apt update
```

orchard's kernel packages install the keyring too.

On Fedora the dnf repository is two releases, as dnf asks
`BASEURL/repodata/repomd.xml` and a release's files have no directories: the
index (`repomd.xml`, the metadata it names, each under its checksum
(`<sha256>-primary.xml.gz`, `-filelists`, `-other`), `built.json`,
`kernels.json`) is the release tagged `fedora-aarch64/repodata`, and the
packages are the release `fedora-aarch64-rpms`, which the index names by an
absolute `xml:base`. No release is tagged `fedora-aarch64`. Packages are
signed with the key in `keys/orchardlinux-packages-rpm.asc` and dnf refuses
one unsigned (`gpgcheck=1`); the index is not checked (`repo_gpgcheck=0`), as
in Fedora's own repositories. A publish never overwrites a metadata file, so
`repomd.xml` is the one file it replaces. orchard's kernel packages own
`/etc/yum.repos.d/orchard.repo` (a `%config` file, as Fedora's
`fedora-repos` owns Fedora's), so Fedora Remix has it from the start; by
hand:

```sh
curl -fsSLo /etc/pki/rpm-gpg/RPM-GPG-KEY-orchardlinux \
  https://raw.githubusercontent.com/OrchardLinux/packages/main/keys/orchardlinux-packages-rpm.asc
cat > /etc/yum.repos.d/orchard.repo <<'REPO'
[orchard]
name=Orchard packages
baseurl=https://github.com/OrchardLinux/packages/releases/download/fedora-$basearch/
gpgcheck=1
repo_gpgcheck=0
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-orchardlinux
REPO
dnf install linux-orchard-apple-16k
```

orchard's kernel packages install the key as that file too. Fedora's rpm
checks every package's signature, `rpm -i` of a file included: a root
installs a kernel package by hand only once it trusts the key
(`rpmkeys --import /etc/pki/rpm-gpg/RPM-GPG-KEY-orchardlinux`; dnf imports
it from `gpgkey=` by itself).

**The edge channel.** A tablet on Omarchy A's edge channel (`omarchy-channel-set
edge`, which comes with omarchy-a) lists `[orchard-edge]` after `[orchard]`
and installs the twins:

```ini
[orchard-edge]
SigLevel = Required DatabaseOptional
Server = https://github.com/OrchardLinux/packages/releases/download/orchard-edge-$arch
```

```sh
pacman -Syu omarchy-a-dev omaweb-dev omacam-dev omactivity-dev mesa-dev ladybird-dev   # answer yes to removing each release package
```

On aarch64, include `cellular-intel-dev` if `cellular-intel` is installed.
On a device already using Edge, run `pacman -Syu cellular-intel-dev` once
to switch providers. With `[orchard]` listed first, a plain `pacman -Syu` can
keep the stable package. Subsequent updates follow the installed twin.
Both packages use the same service, activation ticket and settings.

To return to releases, remove the `[orchard-edge]` entry and run
`pacman -Syu omarchy-a omaweb omacam omactivity mesa ladybird`. Include
`cellular-intel` if you installed `cellular-intel-dev`. Both repositories
use the same signing key. The unsigned Edge release is `repo-edge-$arch`.

A test tablet installed before kernel packages takes its kernel package once with
`pacman -S --overwrite '/usr/*' linux-orchard-PLATFORM` (Alpine: `apk add linux-orchard-PLATFORM`).

## iOS

The packages for iPhone and iPad themselves, for a device that is jailbroken
already: its package manager (Cydia, Sileo, Zebra) installs them with that
jailbreak's own root. Add this source:

    https://github.com/OrchardLinux/packages/releases/download/repo-ios/

| Package | iphoneos-arm | iphoneos-arm64 | What |
|---|---|---|---|
| `resize-apfs` | yes | yes | [Resize APFS](https://github.com/OrchardLinux/resize-apfs): makes room next to iOS by shrinking its storage. Follows its releases; nothing is published before its first release with packages. |

Its own base, not a Debian one: the index has the layout jailbreak package
managers read (a flat repository) and their architectures, `iphoneos-arm`
(installs into the system itself; iOS 12 to 14: unc0ver, Chimera, Odyssey,
checkra1n) and `iphoneos-arm64` (rootless under `/var/jb`; iOS 15 and later:
Dopamine, palera1n). Nothing is built here: a source's release builds its
`.deb` files, and `packages/NAME/ios/package.json` pins that release and each
file's checksum. `tools/iosrepo follow` moves the pin when the source makes a
release with every architecture's package (the follow-sources workflow runs
it), and every push to `main` publishes the release `repo-ios` with
`ci/publish-ios`: the pinned files, checked, and their index (`Packages`,
`Packages.gz`, `Packages.bz2`, `Release`).

## Layout

```
CHANGELOG.md                  what each package version changes for a tablet (see its top)
packages/NAME/source.json     the pinned source: URL, checksum, commit; "track" if it follows a branch
packages/NAME-dev/            a -dev twin of [orchard-edge]: "twin" in source.json, recipe written by tools/pkgrepo twins
packages/NAME/patches/        changes to the source, for every base
packages/NAME/arch/           the Arch recipe (PKGBUILD) and its files
packages/NAME/alpine/         the Alpine recipe (APKBUILD) and its scripts
packages/NAME/debian/         the Debian recipe (recipe: plain shell, ci/container-build-debian) and its
                              maintainer scripts and triggers
packages/NAME/fedora/         the Fedora recipe (recipe: plain shell, ci/container-build-fedora) and its
                              scriptlets (pretrans.lua, preun, posttrans) and file trigger (filetriggerin)
packages/NAME/tests/          tests of the patches; the recipe's check() runs them
packages/NAME/ios/package.json  an iOS package: the source release and each .deb's checksum
ci/                           the build container and the build, publish and install-check scripts
tools/pkgrepo                 what to build, moving pins (see --help)
tools/iosrepo                 the iOS repository: its pins, their moves, its index (see --help)
```

## How it builds

**Only what changed.** The published repository is the cache. Every push to
`main` compares each recipe's version (`epoch:pkgver-pkgrel`) with the
published index and builds the packages whose version is not there, each in
its own job, for each of its architectures. A push that changes no version
builds nothing and ends after the plan (about 15 seconds).

So a change to a package is: edit its patches or recipe, raise `pkgrel`
(`tools/pkgrepo rebuild NAME`), push. A changed recipe under a version that
is already published is refused with that advice rather than published
silently.

**Releases only.** A package publishes when its source tags a release, never
for a push to the source or a dev build. A package with `"track"` in its
`source.json` follows the releases of its source repository (`"track"` names the
branch its first pin was taken from). Still pinned to a commit until their
first release: Mesa (OrchardLinux/mesa has no release) and folio-touch
(OrchardLinux/folio needs a version tag newer than 0.4.0). The experimental
`cellular-intel` recipe pins a source snapshot and its voice
helpers separately. It ships no firmware, activation tickets or desktop apps.
It provides the Rust client `/usr/bin/cellular` and the disabled
`cellular.service` unit, which starts `/usr/lib/cellular/cellulard`.
The service uses `/var/lib/cellular` for persistent state and `/run/cellular`
for runtime files. On Intel iPhones it supports the following modems.

- **iPhone 7 and 7 Plus (XMM7360).** The service powers up the PCI slot on
  kernels with OrchardLinux/linux#510. Supply the phone's own ICE16 files and
  activation ticket. The 7 Plus profile (D111) still needs a hardware test.
- **iPhone 8, 8 Plus and X (XMM7480).** An Orchard installation copies the
  modem files from iOS. The owner adds the activation ticket.
- **iPhone XR (XMM7560).** The profile supports data and texts. LTE data
  has worked on Telstra and AT&T. Voice calls are not supported on the XR.

The provider selects the Internet APN from `mobile-broadband-provider-info`
using the home network reported by the SIM. IMS uses the SIM's identity
and the operator's provisioning. On a provisioned iPhone 8 or 8 Plus, new
profiles allow up to 4G and prefer Wi-Fi Calling and VoLTE. Mobile data
starts off. VoLTE currently requires a working mobile data connection.
Existing choices are preserved. See the [provider guide](https://github.com/BLTs-Ice/cellular/blob/main/docs/integration.md)
for the activation ticket, SIM PIN, PUK and phonebook controls.

**orchard's kernels.** `linux-orchard-PLATFORM` has an Arch, an Alpine, a
Debian and (64-bit platforms) a Fedora recipe that fetch an orchard release's
`platform-PLATFORM.tar.gz` (pinned by checksum) and install it unchanged, with
the pacman hooks, the apk scripts and trigger, the dpkg maintainer scripts and
triggers, or the rpm scriptlets (`%pretrans`, `%preun`, `%posttrans`) and
`%transfiletriggerin`, that run the layer's `/usr/lib/orchard/boot-entries`.
Plain makepkg, abuild, dpkg-deb and rpmbuild build them; nothing is compiled.
Their version is orchard's (`0.4.0-1`, Alpine `0.4.0-r0`, Debian `0.4.0-1`,
Fedora `0.4.0-1`). A release of orchard is a new pkgver and
checksum in every recipe, which one command writes from the release's assets
(it never moves them back to an older release):

```sh
tools/pkgrepo orchard-release v0.4.0
```

A kernel package for a platform no orchard release has yet is pinned to
orchard `0` (source.json `"orchard": "0"`, its recipes' checksums all zeros,
pkgver `0`): it is not built, and the first release that has its
`platform-PLATFORM.tar.gz` moves it like the others. A release without that
layer leaves it waiting; one without a platform that was released before
fails.

**orchard's dev kernels.** `linux-orchard-dev-PLATFORM` has the same recipes,
fetching `platform-PLATFORM.tar.gz` of orchard's newest dev build (a
pre-release `dev-YYYYMMDD.HHMM`; source.json `"dev"`), whose stamp is the
version (`20261208.1432-1`, Alpine `20261208.1432-r0`, Debian and Fedora `20261208.1432-1`). `tools/pkgrepo bump`
(so *Follow sources*) moves them to the newest dev build only where its layer
differs from the pinned one: a dev build that changed no kernel, initrd or
hardware defaults builds nothing. By hand: `tools/pkgrepo orchard-dev
[dev-YYYYMMDD.HHMM]`. They provide and conflict as the release packages do, so
the channel of a tablet is which of the two it has installed.

Every release kernel package published stays for good: the publish lists
it in the repository's `kernels.json` (file, size, SHA-256, by package and
version) and never prunes it, so `orchard install --orchard v0.4.0` can
install that release's kernel package long after newer ones replaced it in
the index. Dev kernel packages are not kept.

**-dev twins.** `packages/NAME-dev/source.json` names the package it is the
twin of (`"twin"`), the source repository and the branch it follows
(`"branch": "main"`), and pins a commit of it. Its recipe is NAME's, with the
twin's name, commit, version and archive checksum and the provides and
conflicts added (the provide at NAME's epoch, if it has one; NAME's
`replaces` left out), and is written by `tools/pkgrepo twins`: change NAME's
recipe, run that, and the twin follows (with its `pkgrel` raised);
`tools/pkgrepo check` refuses a twin that differs. `tools/pkgrepo edge` moves
the twins to their source's newest main commit; `bump` runs it, so *Follow
sources* does every 20 minutes. A new twin is a `source.json` like the others'
(commit empty) and one `tools/pkgrepo edge --package NAME`. The publish writes
`[orchard-edge]` the same way as `[orchard]`, into the releases
`repo-edge-ARCH` (`orchard-edge.db`) and its signed copy `orchard-edge-ARCH`, and the install check swaps every twin
in after the `[orchard]` packages.

How the packages write boot entries is orchard's
[boot contract](https://github.com/OrchardLinux/orchard/blob/main/docs/boot-contract.md#kernel-packages).

### How packages follow

Nobody moves a pin by hand. When a release is published, the package that
carries it moves on its own, and tablets get it with the next update:

- an **orchard** release moves the kernel packages
  (`linux-orchard-apple-16k`, `-4k`, `-armv7`, `linux-orchard-generic-armv7`) to that release;
- an **orchard dev build** with a changed platform layer moves the dev kernel
  packages (`linux-orchard-dev-*`) to it;
- an **Omarchy A** release moves the `omarchy-a` package to that release;
- the other followed sources (omactivity, omacalc and the rest) move their
  package the same way when they tag a release;
- a **WebKit** stable release (an even minor version, 2.54.x) on
  wpewebkit.org moves `wpewebkit` to it, once the archive matches the
  published checksum, carries a good signature by a WebKit release key
  (`packages/wpewebkit/keys/`) and every patch of the recipe still applies.
  When one does not, the *Follow sources* run fails with the reason and
  nothing moves until the recipe is fixed (its PKGBUILD says how);
- a new commit on a [twin's tracked branch](#the-edge-repository) updates
  that twin in `[orchard-edge]`. The pin in `[orchard]` stays in place.

How: the workflow *Follow sources* moves the pin (commit or orchard version,
checksums, `pkgver`), commits that to `main` and starts the build, which builds
just the packages whose version is new. Its scheduled run finds the release:
every 20 minutes it compares each source's latest release with the pin,
orchard's included, and moves what is behind. No source repository starts it,
so no cross-repository token is needed. A pin never moves back: a tag older
than the pin, a dev build or a pre-release is ignored. A maintainer who does not
want to wait can announce a release by hand:

```sh
gh api repos/OrchardLinux/packages/dispatches -f event_type=source-updated \
  -F 'client_payload[repo]=OrchardLinux/orchard' -F 'client_payload[tag]=v0.4.0'
```

To check after a release: *Follow sources* has a run that committed "…: the source's new
release" to `main`, the *Build and publish* run after it is green, and
`pacman -Si linux-orchard-apple-16k omarchy-a` on a tablet shows the new
version.

**Arch moves underneath.** Mesa runs on the LLVM it was built with, and
pacman refuses an update that would break that. Every six hours *Follow
sources* asks pacman whether each published package still installs beside
today's Arch packages; one that does not gets its `pkgrel` raised and is built
again. Until that build is published (about ten minutes), `pacman -Syu` on a
tablet stops with a dependency error and changes nothing.

**Publishing.** One job writes the index, one run at a time. Packages are
uploaded first and the index last; the package files of the previous index
are kept, older ones removed. Each pacman release (`repo-ARCH`, unsigned) then
gets its signed copy (`orchard-ARCH`) brought up to date, every file signed
with `ORCHARD_PACMAN_KEY` (docs/signing.md). Then a fresh Arch Linux ARM
container per architecture installs `orchard-keyring` from the unsigned
release, as an older tablet does, and Arch's `labwc`, `wlroots0.20` and
`mesa`, adds the signed `[orchard]`, and has to end up with every package of
the repository installed
from it and a clean `pacman -Dk`. A fresh Alpine container per architecture
does the same with the apk repository, a fresh Debian container per
architecture with the apt repository, and a fresh Fedora container with the
dnf repository alone (`--repo=orchard`). The kernel packages, which conflict,
go one at a time, and on those containers, which the Orchard installer did not
set up, their hooks have to leave `/boot` and `/usr/lib/modules` alone. apk
indexes are signed with `ORCHARD_APK_KEY`, the private half of `keys/*.rsa.pub`
(docs/signing.md); every publish signs an index again that carries another
key's signature, and the Alpine containers trust only that key. apt indexes
(`Release`, `InRelease`, `Release.gpg`) are signed with `ORCHARD_APT_KEY`, the
private half of `keys/orchardlinux-packages.gpg`; the Debian containers trust
only that key. dnf's packages are signed with `ORCHARD_RPM_KEY`, the private
half of `keys/orchardlinux-packages-rpm.asc` (`repomd.xml` too, as
`repomd.xml.asc`, until systems' repository files have `repo_gpgcheck=0`);
the Fedora container trusts only that key for the packages (`gpgcheck`).

**Builders.** GitHub's free arm64 runners. Alpine packages build with abuild in
Alpine's official image (the release Minimal Alpine, OrchardLinux/alpine,
uses), `armv7` in its 32-bit mode. Debian packages build with dpkg-deb in Debian's official image,
both architectures in its arm64 container: nothing of the package runs while
it is built. Fedora packages build with rpmbuild in Fedora's official image
(the release Fedora Remix builds on). `aarch64` builds in a pinned Arch
Linux ARM image; `armv7h` in Arch Linux ARM's official ARMv7 root, run by the
runner's 64-bit kernel in 32-bit mode, or under qemu-arm on the runners whose
CPU has no 32-bit mode. WebKit's `armv7h` build compiles with the runner's own
64-bit clang and lld (`tools/pkgrepo` `NATIVE_CLANG`, `ci/container-native-clang`),
which the kernel runs directly in either case: a 32-bit compiler under qemu-arm
takes it past GitHub's six hours. Each build first
updates its container fully, installs what the recipe names, and runs
`makepkg` as an unprivileged user. Mesa and WebKit keep a compiler cache between
builds. A package that needs another package of the same push (WebKit on
aarch64 needs wgpu-native) is built in a second round, against the package the
first round built (`tools/pkgrepo plan`, `matrix2`). A package with its own
test of itself installed (`packages/NAME/tests/installed`) runs it after its
build, in a fresh container (`ci/test-installed`): WebKit's starts Omaweb on
it and logs the browser's processes and their memory.

Locally, on an arm64 Linux host with Docker, or a Mac with Podman's VM:

```sh
ci/build-package arch labwc aarch64 1:0.20.2-1                    # package in out/
ci/build-package alpine linux-orchard-apple-16k aarch64 0.3.1-r0
ci/build-package debian linux-orchard-apple-armv7 armhf 0.3.24-1
ci/build-package fedora linux-orchard-apple-16k aarch64 0.4.0-1
python3 -m unittest discover -s tests
```

To try a change in an image before it is published, build the distribution with
this checkout: `orchard build --packages ../packages` in omarchy-a (or `packages`
in its `orchard.local.toml`). It asks `tools/pkgrepo local` which of the image's
packages have a recipe here that the published repository lacks, and builds those
with `ci/build-package` (`OUT`: where the package goes, `LOCAL_REPO`: the ones built
before it, which it builds against).

### Working on Mesa

A local build of Mesa (any `ci/build-package` run outside CI, so every
`orchard build --packages`) keeps what makes the next one fast
(`tools/pkgrepo` `KEEP_BUILD`; `ci/build-package` says how):

- its **builder image** (`localhost/orchard-packages-builder:mesa-ARCH-…`), the
  container fully updated with everything the recipe needs, made again once a
  day or when the recipe needs other packages;
- its **build directory** (the volume `orchard-packages-build-mesa-ARCH`): the
  recipe configures it again only when its options change, and ninja compiles
  only the files that changed;
- its **compiler cache** (the volume `orchard-packages-ccache-mesa-ARCH`), for
  whatever the build directory cannot keep (a new pin, other options).

On an M4 Pro Mac (aarch64, Podman), a first build takes about 4 minutes, the
same build again about 5 seconds, and after a one-file change about 9. On an
x86_64 PC (GitHub's 4-core runner), where every build used to take about 80
minutes: a first build 13 to 28 minutes, the same build again 37 seconds
(armv7h) to 47–61 seconds (aarch64), a change to a driver's file 38 to 63.

Where the container runs under emulation (an x86_64 PC, which emulates both
architectures, or an arm64 CPU without 32-bit mode for armv7h), Mesa compiles
and links with the host's own clang and lld, which the kernel runs directly
(`ci/container-native-clang`), instead of the container's GCC under qemu.

To build Mesa from your own checkout of
[OrchardLinux/mesa](https://github.com/OrchardLinux/mesa) instead of the commit
the recipe pins, run `orchard build` in it, or give it to a distribution's build:

```sh
cd ~/src/mesa && orchard build --device j71b       # Omarchy A with this Mesa
cd omarchy-a && orchard build --mesa ~/src/mesa    # the same from the distribution
```

(or `mesa = "~/src/mesa"` in `orchard.local.toml`). orchard passes the tree to
the distribution's build as `ORCHARD_PACKAGE_SOURCE=mesa=DIR`, which
`ci/build-package` and `tools/pkgrepo local` read: every change to the tree
builds the package again, compiling just what changed. The package keeps the
recipe's version. Built from a tree, the build directory and the compiler cache
stay in the tree, in `.orchard-out/packages/mesa-ARCH/` (git ignores it there),
not in the volumes; deleting that directory frees the space. Without a packages
checkout beside the tree or the distribution, orchard uses one it keeps in its
cache.

To free the space of a build from the recipe's own source:
`podman volume rm orchard-packages-build-mesa-aarch64 orchard-packages-ccache-mesa-aarch64`,
and of the builder images `podman rmi $(podman images -q localhost/orchard-packages-builder)`.
`KEEP_BUILD=0` builds as CI does.

## License

GPL-2.0-or-later for this repository's own files ([LICENSE](LICENSE)). The
packaged software keeps its own licenses; [NOTICE](NOTICE) lists them and
where each recipe and patch came from.
