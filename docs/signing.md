# Signing the repository

## Alpine (apk): signed

apk indexes are signed with one RSA key. Its public half is
`keys/orchardlinux-packages-6b1bb147.rsa.pub`; tablets trust it in `/etc/apk/keys/` (README). Its private half
is the secret `ORCHARD_APK_KEY`, which only CI holds: it was generated straight
into the secret and exists nowhere else.

- `ci/publish` signs every index with it, refuses to run without it or when
  it is not the private half of `keys/*.rsa.pub`, and signs an index again
  that carries another signature, even when nothing of its architecture
  changed.
- `ci/container-build-alpine` signs the packages with it too. apk takes a
  package by the checksum in the signed index, so a package signed with
  another key (an older build, a fork's pull request) installs all the same.
- `ci/container-verify-alpine` trusts only `keys/*.rsa.pub`: no
  `--allow-untrusted`.

Replacing the key: generate a new one straight into the secret
(`openssl genrsa 4096 | tee >(gh secret set ORCHARD_APK_KEY --repo OrchardLinux/packages) | openssl rsa -pubout > keys/orchardlinux-packages-$(printf %x $(date +%s)).rsa.pub`),
remove the old file from `keys/`, push. Tablets need the new public key
before the next publish (the old one can stay in their `/etc/apk/keys`).

## Debian (apt): signed

Each flat apt repository (`debian-arm64`, `debian-armhf`) is signed with one
OpenPGP key (ed25519, signing only). Its public half is
`keys/orchardlinux-packages.gpg`; Debian systems trust it as
`/usr/share/keyrings/orchardlinux-packages.gpg` (`Signed-By:` in their
`orchard.sources`), which every kernel package installs. Its private half is
the secret `ORCHARD_APT_KEY`, which only CI holds: it was generated straight
into the secret and exists nowhere else.

- `ci/publish` (`ci/container-index-debian`) signs `Release` as `InRelease`
  and `Release.gpg`, and refuses to run with a key other than the one in
  `keys/`.
- The packages themselves are not signed, as in Debian: apt checks each one
  against the SHA-256 in the signed index.
- `InRelease` lists SHA-256 only and says `Acquire-By-Hash: yes`, as Debian's
  archive does: apt fetches `Packages` by its checksum
  (`by-hash/SHA256/<sha256>`, the release `debian-ARCH/by-hash/SHA256`), a
  file no publish overwrites, so a publish never leaves apt an index that
  does not match the `InRelease` it read. Checked with apt in Debian trixie:
  it fetches only `InRelease` and the `by-hash` copy, and falls back to the
  plain name when the copy is missing.
- `ci/container-verify-debian` trusts only `keys/orchardlinux-packages.gpg`.

Replacing the key: generate a new one in a scratch keyring, pipe its armored
secret key into the secret (`gh secret set ORCHARD_APT_KEY --repo
OrchardLinux/packages`), export its public key (`gpg --export`) to
`keys/orchardlinux-packages.gpg`, delete the scratch keyring, push. Systems
need the new keyring before the next publish: a kernel package update brings
it.

## Fedora (rpm, dnf): signed

The dnf repository (index release `fedora-aarch64/repodata`, packages
`fedora-aarch64-rpms`) is signed with one OpenPGP key (RSA 4096, signing
only: what rpm 6 and Sequoia on current Fedora accept everywhere). Its public
half is `keys/orchardlinux-packages-rpm.asc`; Fedora systems trust it as
`/etc/pki/rpm-gpg/RPM-GPG-KEY-orchardlinux` (`gpgkey=` in their
`orchard.repo`), which every kernel package installs. Its private half is the
secret `ORCHARD_RPM_KEY`, which only CI holds: it was generated straight into
the secret, in a container's memory, and exists nowhere else.

- `ci/publish` (`ci/container-index-fedora`) signs every package it
  publishes (`rpmsign`, checked with the public key alone), and refuses to
  run with a key other than the one in `keys/`. Packages already published
  keep their signature.
- The index is not checked, as in Fedora's own repositories (`fedora-repos`:
  `gpgcheck=1`, `repo_gpgcheck=0`): `repomd.xml` and its signature are two
  files a release replaces one at a time, so a signed index could be read
  beside the other publish's signature and refused. The repository file that
  every kernel package owns (`/etc/yum.repos.d/orchard.repo`, `%config`) says
  so, and takes over the copy an earlier root wrote (kept as `.rpmorig`).
  `repomd.xml.asc` is still published, signed, for systems whose repository
  file still has `repo_gpgcheck=1`, until their kernel package update has
  replaced it.
- `ci/container-verify-fedora` trusts only that key for the packages
  (`gpgcheck=1`) and checks that each installed package carries its
  signature, and that each kernel package brings the key and the repository
  file.
- Fedora's rpm enforces signatures on every install (`%_pkgverify_level`
  `all`): `rpm -i` of a kernel package into a root needs the key imported
  there first (`rpmkeys --root ROOT --import KEY`).

Replacing the key: generate a new one in a throwaway keyring (a container's
tmpfs), pipe its armored secret key into the secret (`gh secret set
ORCHARD_RPM_KEY --repo OrchardLinux/packages`), export its public key
(`gpg --armor --export`) to `keys/orchardlinux-packages-rpm.asc`, push, then
raise every Fedora package's `pkgrel` so each is signed again. Systems need
the new key before the next publish: a kernel package update brings it.

## Arch Linux ARM (pacman): signed

Each pacman repository is published twice:

| Repository | Signed copy (`SigLevel = Required DatabaseOptional`) | Unsigned release (`SigLevel = Optional TrustAll`) |
|---|---|---|
| `[orchard]` | `orchard-ARCH` | `repo-ARCH` |
| `[orchard-edge]` | `orchard-edge-ARCH` | `repo-edge-ARCH` |

The signed copy has the same package files and index as the unsigned
release, and a detached signature beside each package (`FILE.sig`), made with
one ed25519 OpenPGP key. The index (`orchard.db`, `orchard.files`) is not
signed, as Arch's own repositories' indexes are not: `DatabaseOptional` lets
pacman read it without a signature, and every package it names must carry
one. A release replaces its files one at a time, so a signed index could be
read beside its signature from another publish and refused
(`signature … is invalid`) while a publish runs. `ci/publish` deletes an
earlier publish's index signatures before it uploads a new index.

- Public half: `packages/orchard-keyring/arch/orchard.gpg`, fingerprint
  `3487317EC3E52603C54B6743B2E8B9F67D52036B`
  (`OrchardLinux packages <packages@orchardlinux.org>`, no expiry). The
  package `orchard-keyring` installs it, its fingerprint (`orchard-trusted`)
  and the revoked ones (`orchard-revoked`, empty) in
  `/usr/share/pacman/keyrings/`, and runs `pacman-key --populate orchard`, as
  `archlinuxarm-keyring` does for Arch Linux ARM's keys.
- Secret half: the secret `ORCHARD_PACMAN_KEY` (armored, no passphrase), which
  only CI holds: it was generated straight into the secret, in a container
  that was then removed, and exists nowhere else. Only the publish job sees
  it, and only for pushes to `main`.

### Why two copies

pacman refuses a signature made by a key it does not have, even with
`SigLevel = Optional TrustAll`: `pacman -Sy` stops with
`key "…" is unknown` and `invalid or corrupted database (PGP signature)`.
Every tablet installed before signing names `repo-ARCH` with that SigLevel
and no key, so signing `repo-ARCH` itself would stop every such tablet's
updates, including the one that would bring it the key. So `repo-ARCH` stays
unsigned and keeps being published, and tablets move to the signed copy on
their own:

1. omarchy-a depends on `orchard-keyring`. A tablet's next `pacman -Syu`,
   still from the unsigned `repo-ARCH`, installs it, and its install script
   adds the key to pacman's keyring and signs it locally.
2. omarchy-a's package-install then (in the same update, once the key is in
   the keyring) points `[orchard]` and `[orchard-edge]` at their signed copies
   with `SigLevel = Required DatabaseOptional`. A new image has that from the
   start, and the key from the same package.

A tablet that skipped any number of updates does the same on the update it
finally runs: the unsigned release always has the newest packages.

### What the publish does

- `ci/publish` publishes `repo-ARCH` as before, unsigned, then brings its
  signed copy up to date: each package file the copy lacks (or lacks the
  signature of) is signed and uploaded, then the index and its signatures in
  one upload, then files the release no longer has are removed from the copy
  (`tools/pkgrepo signed-plan`).
- It refuses to sign with a key that `orchard-trusted` does not list, and checks
  each signature against `orchard.gpg` alone, as a tablet does.
- The copy's `signed-by` asset names the key that signed it; a copy signed
  with another key is signed again whole, and `signed-by` is written last.
- A tablet that syncs in the second between the upload of a new index and of
  its signature gets one signature error; the next `pacman -Sy` works.
- `ci/container-verify` (after every publish) first updates a fresh Arch Linux
  ARM container from the unsigned release with the old entry and installs
  `orchard-keyring` there, checks that the key is trusted, then installs every
  package from the signed copy with `Required DatabaseOptional` and that key
  alone. The build and install checks use the signed copy too.

### Replacing the key

Like the apk key, in two pushes, so that no tablet sees a signature by a key
it does not trust yet:

1. Generate the new key straight into a second secret and commit its public
   half beside the old one in `orchard-keyring`: append it to `orchard.gpg`
   and its fingerprint to `orchard-trusted` (`FINGERPRINT:4:`), raise the
   recipe's `pkgver`, update its checksums, push. Tablets now trust both keys.

   ```sh
   # In a throwaway container (podman run --rm -i --network=none --tmpfs /gnupg -e GNUPGHOME=/gnupg docker.io/archlinux):
   gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
     'OrchardLinux packages <packages@orchardlinux.org>' ed25519 cert,sign never
   gpg --armor --export-secret-keys | gh secret set ORCHARD_PACMAN_KEY_NEXT --repo OrchardLinux/packages  # on the host, from the container's output
   gpg --armor --export                 # the public half, for orchard.gpg
   ```

2. Some days later, when tablets have the new keyring: make the new secret
   `ORCHARD_PACMAN_KEY` (rename it in `.github/workflows/build.yml`, or set
   the secret again the same way), remove the old key from `orchard.gpg` and
   `orchard-trusted` and add its fingerprint to `orchard-revoked`, raise
   `pkgver` again, push. The next publish signs every copy again with the new
   key.

### Retiring the unsigned releases

`repo-ARCH` and `repo-edge-ARCH` can stop being published once no tablet
names them any more, which is no sooner than every Omarchy A release since
the move has had time to reach them. Until then they cost one upload of each
new package more per publish.
