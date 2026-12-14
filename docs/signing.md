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
  publishes (`rpmsign`, checked with the public key alone) and `repomd.xml`
  (`repomd.xml.asc`), and refuses to run with a key other than the one in
  `keys/`. Packages already published keep their signature.
- `ci/container-verify-fedora` trusts only that key for the repository
  (`gpgcheck=1`, `repo_gpgcheck=1`) and checks that each installed package
  carries its signature.
- Fedora's rpm enforces signatures on every install (`%_pkgverify_level`
  `all`): `rpm -i` of a kernel package into a root needs the key imported
  there first (`rpmkeys --root ROOT --import KEY`).

Replacing the key: generate a new one in a throwaway keyring (a container's
tmpfs), pipe its armored secret key into the secret (`gh secret set
ORCHARD_RPM_KEY --repo OrchardLinux/packages`), export its public key
(`gpg --armor --export`) to `keys/orchardlinux-packages-rpm.asc`, push, then
raise every Fedora package's `pkgrel` so each is signed again. Systems need
the new key before the next publish: a kernel package update brings it.

## Arch Linux ARM (pacman)

The pacman repository is published unsigned today. This is what is left to
do, in order. Step 1 is Henrik's alone: the primary key must never exist on a machine
that runs CI or agents.

## What is in place

- `ci/publish` signs every package and the index when the secret
  `ORCHARD_SIGNING_KEY` is set, and publishes the `.sig` files beside them.
  With no secret it publishes unsigned. This path has not run yet.
- The publish job is the only job that sees the secret. It runs for pushes to
  `main` only, never for pull requests.

## 1. Create the key (offline, once)

One primary key that only certifies, kept offline, and one signing subkey for
CI. The primary key can replace the subkey at any time without tablets having
to trust a new key.

```sh
export GNUPGHOME=$(mktemp -d)     # a scratch keyring; ideally on a machine that is offline
NAME='OrchardLinux packages <ADDRESS>'      # choose the address

# Primary key: certify only, no expiry. No passphrase here; the backup below is encrypted.
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key "$NAME" ed25519 cert never
FPR=$(gpg --list-keys --with-colons "$NAME" | awk -F: '$1 == "fpr" { print $10; exit }')

# Signing subkey for CI, two years.
gpg --batch --pinentry-mode loopback --passphrase '' --quick-add-key "$FPR" ed25519 sign 2y

# Public key: goes into this repository and onto tablets.
gpg --armor --export "$FPR" > orchard.asc

# The CI secret: the signing subkey without the primary key's secret part.
gpg --armor --export-secret-subkeys "$FPR" > orchard-signing-subkey.asc

# The offline backup: everything, encrypted with a passphrase you choose. Also a revocation certificate.
gpg --export-secret-keys "$FPR" | gpg --symmetric --cipher-algo AES256 -o orchard-primary.gpg
gpg --gen-revoke "$FPR" > orchard-revoke.asc

echo "$FPR"
```

Keep `orchard-primary.gpg` and `orchard-revoke.asc` offline (two places).

## 2. Give CI the subkey

```sh
gh secret set ORCHARD_SIGNING_KEY --repo OrchardLinux/packages < orchard-signing-subkey.asc
rm -rf "$GNUPGHOME" orchard-signing-subkey.asc
```

Commit `orchard.asc` as `keyring/orchard.asc`.

## 3. Sign what is published

Signatures are made when a package is published, so every package has to go
through a publish once: raise each `pkgrel` (`tools/pkgrepo rebuild NAME...`)
and push. Check that each release has a `.sig` per package and
`orchard.db.sig`.

## 4. Tablets trust the key

Until an `orchard-keyring` package exists (not built yet; it would ship
`orchard.asc` and the fingerprint the way `archlinuxarm-keyring` does), an
image or a user adds the key once:

```sh
pacman-key --add orchard.asc
pacman-key --lsign-key FINGERPRINT
```

and the repository entry becomes

```ini
[orchard]
SigLevel = Required DatabaseOptional
Server = https://github.com/OrchardLinux/packages/releases/download/repo-$arch
```

`DatabaseOptional` is what upstream Omarchy's repository uses. The index is
signed too, so `SigLevel = Required` works; a tablet that syncs in the moment
between the upload of a new index and of its signature would then get an
error once and succeed on the next try.

`ci/container-verify` and `ci/container-installable` use `Optional TrustAll`
and need the same change (add the key, `Required`).

## Replacing the CI subkey

With the primary key restored from the backup: revoke or expire the old
subkey (`gpg --edit-key FPR`), add a new one as in step 1, export the public
key and the subkey again, set the secret again, commit the new
`keyring/orchard.asc`. Tablets that trust the primary key accept the new
subkey once they have the updated public key (the keyring package's job).
