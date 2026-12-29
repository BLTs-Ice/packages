# Changelog

Notable changes to the packages: what someone using a tablet would notice
after `pacman -Syu` (or `apk upgrade`). Packages follow their sources'
releases; a release of a source itself (Omarchy A, orchard, Mesa) is in its
own changelog, and only what this repository changes is here.

Add an entry under **Unreleased** in the same pull request as the change,
under the package and the version it builds (`epoch:pkgver-pkgrel`). A push
to `main` publishes every changed version at once, so when merging, rename
**Unreleased** to that day's date (`## 2026-11-20`).

## Unreleased

### cellular-intel-dev 0.1.0.120.gcb41c5cc3bd-1 (new)

- On aarch64, `cellular-intel-dev` is available in `[orchard-edge]`.
  Select it to follow the latest packaged build from the `main` branch of
  `BLTs-Ice/cellular`. The service keeps its settings across channel changes.
  Devices on the stable channel keep the pinned provider.

### labwc 1:0.20.2-34

- Re-apply layout geometry for mapped non-floating views on session unlock and
  re-send a configure when an earlier one timed out while occluded, so a
  maximized app rotated while locked or asleep no longer wakes at half-screen
  landscape dimensions in portrait.

### linux-orchard-dev-generic-armv7 20261228.1108-1, linux-orchard-generic-armv7 (new)

- The Fire TV Stick 2nd generation and the Galaxy S5 get kernel updates. Their
  kernel (Linux 7.4, modules, device trees and initrd) is now a package, so an
  install puts it in as a package and every system update brings orchard's
  newest one, which remakes the Fire TV Stick's boot image and the Galaxy S5's
  boot entries. A system installed before keeps its kernel until it takes the
  package once: `pacman -S --overwrite '/usr/*' linux-orchard-dev-generic-armv7`
  (Alpine: `apk add linux-orchard-dev-generic-armv7`).
  `linux-orchard-generic-armv7` follows orchard's releases from the first one
  with these boards' kernel.

### linux-orchard-apple-armv7 0.4.5-2, linux-orchard-dev-apple-armv7 20261228.1108-2 (Debian)

- Replace the new 32-bit kernel packages above, so a Debian system has one
  kernel package.

### fix-cortex-a53-843419 1-1 (new)

- Programs no longer crash or misbehave at random on devices with Cortex-A53
  cores, first the Samsung Galaxy S6. On every update it repairs what Arch Linux
  ARM's packages leave exposed to a fault of those cores (erratum 843419). Other
  devices run the repaired programs as before. Omarchy A depends on it.

### mesa, mesa-dev (pkgrel 3)

- OpenGL ES on Arm Mali graphics chips (panfrost), first used by the Samsung
  Galaxy S6.

### cellular-intel 0.r1798102700.gd7d9fb9d5aa7-1

- Calls over 2G and 3G have sound without a phone app. A call made over VoLTE
  or Wi-Fi Calling now also reaches a phone that has only 3G or 2G, and the
  caller hears that it rings.
- On the iPhone 8, too, calls have sound, and VoLTE and Wi-Fi Calling are
  available. Nobody has tested them there yet.
- A call or a text wakes the sleeping phone. This needs a kernel with
  OrchardLinux/linux#584.
- While the screen is dark, calls come in over VoLTE, because Wi-Fi is off
  during sleep. Wi-Fi Calling returns when the phone is in use again.
- After a call over 2G, VoLTE is back within seconds. Before, it could be
  missing for up to two minutes.
- The service reads the modem files that an Orchard installation copies from
  the phone's iOS. Only the activation ticket is added by hand, with
  `sudo cellular provision FILE`. Files that were added by hand keep working.
- Mobile data also works on networks that give out IPv6, alone or next to IPv4,
  and when the network adds the operator's code to the access point name. No
  network with IPv6 was at hand to test this.
- The iPhone XR has a first profile for data and texts, without calls. Nobody
  has tried it on a phone yet.
- Restart the phone after this update.

### cellular-intel 0.r1798542073.gcb41c5cc3bde-1

- The service can start the Intel modem in the iPhone 7 and 7 Plus with a
  kernel that exposes its PCI slot (OrchardLinux/linux#510). It keeps the
  modem powered when the SIM is removed so it can detect the card again.
  The 7 Plus profile still needs a hardware test.
- A modem restart reports when powering up the slot fails. The service
  rejects truncated provisioning records and records with trailing bytes.
- On modems that omit the SIM's identity, the service now reads it from
  the card to set up mobile data.
- For VoLTE and Wi-Fi Calling, the service can read the IMS identity from
  the SIM's ISIM application and register on equivalent home networks
  listed by the SIM. It keeps two- and three-digit network codes distinct.
  Roaming still blocks registration.
- Registration handles longer lists of IMS proxies and more operator
  authentication and routing options.

### labwc 1:0.20.2-33

- An app that is out of sight for 10 seconds (minimized, on another workspace
  or behind a maximized app) gives most of its memory back, so the app in
  front has more. It keeps running, and is moved back into memory as it is
  used again. Nothing happens while half of the memory is free.
  `LABWC_SQUEEZE_HIDDEN_MS` in labwc's `environment` file sets the time in
  milliseconds; 0 turns it off.

### labwc 1:0.20.2-32

- Unlocking the screen no longer pops a minimized app back on top of the home
  screen.

### labwc 1:0.20.2-31

- A tap that lands on a panel or the on-screen keyboard while it is being
  redrawn or taken away no longer ends the desktop session (every open app
  closed and the lock screen came back). This is upstream labwc's fix for
  labwc/labwc#3821, seen on an iPhone XS and an iPhone 8.

### mesa 1:27.0.0.15-2, mesa-dev (pkgrel 2)

- GPU acceleration (PowerVR and Asahi Vulkan, and Zink on top of them) keeps
  working on 64-bit tablets after `pacman -Syu` upgrades `libdisplay-info` to
  0.4.0 (`libdisplay-info.so.4`), instead of falling back to software
  rendering (`llvmpipe`). Both `mesa` and `mesa-dev` now depend on
  `libdisplay-info.so`, so future soname bumps trigger a rebuild instead of
  breaking Vulkan silently (#132).

### omarchy-a 0.6.3-2, omarchy-a-dev (pkgrel 2)

- On 64-bit tablets, Agents → Add account can install Claude, Codex and Grok
  instead of stopping at "installing the CLI failed": Omarchy A now brings
  upstream Omarchy's mise package, which the panel installs them through.
  Upstream publishes no ARMv7 mise, so there is no change on those tablets
  (OrchardLinux/omarchy-a#403).

### omarchy-a 0.6.2-3, omarchy-a-dev (pkgrel 2)

- The menu's Install Package and Install AUR Package entries open their
  package picker instead of closing at once: Omarchy A now brings `fzf`
  along, which they need, as upstream Omarchy does (OrchardLinux/omarchy-a#541).

### libinput 1:1.33.1-1 (new), labwc 1:0.20.2-29

- An Apple Magic Mouse scrolls like a finger on the screen: the content
  follows the finger on the mouse's surface, and a flick (a finger that
  leaves the mouse while still moving fast) glides on with the same
  physics as a touch flick: no speed limit, flicks in a row build speed, a
  hard brake at the end. A finger that slows down or stops before it lifts
  doesn't glide, and a finger landing on the mouse stops a glide. A resting
  or trembling finger moves nothing, fingers gripping the mouse's sides are
  ignored, and two fingers on the surface don't scroll. Before, the surface
  turned into coarse scroll-wheel steps, the wrong way round. Touchpads glide
  the same way after a two-finger scroll. Clicks and ordinary scroll wheels
  are unchanged. Needs the kernel's Magic Mouse driver with its corrected
  surface size (orchard's dev kernels from 2026-12-18).
### [orchard] and [orchard-edge] (pacman)

- `pacman -Syu` works again on tablets that stopped with "signature … is
  invalid": the repositories' index is signed again. Without a signature on
  the server, pacman kept checking the new index against the signature it
  had downloaded before. orchard-keyring is built again (release 2, no change)
  so that the index is signed in the publish right after this change.

### labwc 1:0.20.2-28

- Tell the on-screen keyboard which window each text field is in, so each
  window keeps the keyboard as it left it: a keyboard put away stays away
  when the window comes back to the front (after the control center, a
  dialog, the lock screen or the overview), and one that was up comes back
  up. Needs Omarchy A's keyboard policy that reads it; older ones ignore it.

### mesa-dev, ladybird-dev, omarchy-a-dev, omaweb-dev, omacam-dev, omactivity-dev (pkgrel 2)

- Each edge package now replaces its stable package, so `pacman -Syu` on an
  edge tablet swaps in the edge versions by itself. Before, a fresh edge
  install kept the stable packages until a first-boot step that needs a
  network moved it, and that step failed whenever Wi-Fi was not connected yet
  (always, on a fresh install): the iPads kept the stable Mesa, which shows
  the PowerVR GPU to Vulkan only on request, and Ladybird drew on the CPU. A
  stable package installed later on edge (`pacman -S ladybird`) is swapped
  for its edge version at the next `pacman -Syu`.

### Fedora: linux-orchard-apple-16k, linux-orchard-apple-4k, linux-orchard-dev-apple-16k, linux-orchard-dev-apple-4k (release 2)

- The kernel packages bring Orchard's dnf repository file
  (`/etc/yum.repos.d/orchard.repo`) with Fedora's own settings: every
  package signed (`gpgcheck=1`), the index not checked (`repo_gpgcheck=0`).
  The copy an earlier system wrote is replaced (kept as `orchard.repo.rpmorig`).
  The repository's metadata now carries its checksum in its file names, so a
  publish never overwrites a file `dnf` may be reading; a `dnf upgrade`
  during a publish no longer fails.

### cellular-intel 0.r1797420500.g8989e14bace1-1

- Select the Internet profile from the SIM's home network and the system
  APN database. The Rust client can manage SIM PIN1, recover it with PUK1,
  and read and edit supported SIM phonebooks.
- On an IMS-capable iPhone 8 Plus, a call can move from VoLTE to Wi-Fi
  Calling and back when the network supports it. New profiles prefer both
  services. Saved settings are preserved. The package still leaves modem
  activation and mobile data off.
- Pause periodic signal reports while the D211 display is off. Incoming
  calls and SMS remain subscribed.

### omarchy-a 0.6.2-2, omarchy-a-dev

- Depend on `pipewire-alsa`: programs that play through ALSA (games built
  with cpal or macroquad, `aplay`) now play through PipeWire and are heard,
  instead of staying silent. Thanks to ricktav for the report and the fix
  (#114).

### wpewebkit 1:2.54.5-1

- WebKit 2.54.5 for Omaweb: font optical sizing applies again, collapsed
  table borders under CSS zoom are painted, media over custom URI schemes
  loads, and several crashes and rendering issues are fixed.

### pacman repositories: signed

- `[orchard]` and `[orchard-edge]` are signed now: every package and the
  index carry a signature by the repository's key, published at
  `…/releases/download/orchard-$arch` (`orchard-edge-$arch`), for
  `SigLevel = Required DatabaseOptional`. The unsigned address every tablet
  has used so far (`repo-$arch`, `repo-edge-$arch`) keeps getting every
  package, so tablets that have not moved yet keep updating as before.

### orchard-keyring 1-1 (new)

- The key that signs the repositories, for pacman's keyring. Installing it
  makes pacman trust their signatures, as `archlinuxarm-keyring` does for
  Arch Linux ARM's.

### omarchy-a 0.6.0-2, omarchy-a-dev 0.6.0.1399.g296109a2df7-2

- Depend on `orchard-keyring`, so every tablet gets the repositories' key
  with its next update, before Omarchy A moves its pacman.conf to the signed
  repositories.

### omarchy-a 0.5.0-6, omarchy-a-dev

- Brings the firmware of the 2020 iPad Pros' (A12Z) video decoder
  (`avd-fw`) on 64-bit boards, so installed tablets get hardware video
  decoding by update too, not only new installs.

### linux-orchard-apple-16k, -apple-4k, -apple-armv7 0.3.24-1 and their -dev twins (Debian, new)

- orchard's kernel for Debian: every kernel package is now also published as
  a Debian package, in a signed apt repository per architecture (`arm64`,
  `armhf`). A Debian system on an iPad or iPhone gets kernel updates with its
  ordinary `apt upgrade`, and its boot entries follow each update, keeping
  the previous kernel as the fallback, as on Arch and Alpine.

### linux-orchard-apple-16k, -apple-4k 0.4.0-1 and their -dev twins (Fedora, new)

- orchard's kernel for Fedora: the 64-bit kernel packages are now also
  published as Fedora packages, in a signed dnf repository (`aarch64`; Fedora
  has no 32-bit ARM). A Fedora Remix system on an iPad or iPhone gets kernel
  updates with its ordinary `dnf upgrade`, and its boot entries follow each
  update, keeping the previous kernel as the fallback, as on Arch, Alpine and
  Debian.

### wlroots0.20 1:0.20.2-9

- A fullscreen app gets more of the GPU on the A7 to A10: when its window
  covers the whole screen and nothing opaque is drawn over part of it, the
  compositor no longer has the GPU load the previous frame before drawing
  the window over all of it. On an iPad Air (A7) with a fullscreen game, the
  compositor's GPU time per frame fell from 9.8 ms to 6.8 ms (nyg).

### omacam 0.1.2-3, omacam-dev 0.1.2.19.g409e3397c46-2

- Camera brings ffmpeg along, which it uses to record videos (video
  recording from tlconde, OrchardLinux/camera#7).

### avd-fw 0.2-1 (new)

- Firmware for the hardware video decoder of Apple chips, built from Asahi
  Linux's open avd-fw, with the A12X/A12Z's variant from Paul Praschl's
  iPad Pro 2020 work: with a kernel that has the decoder's driver, the
  iPad Pro 2018 and 2020 decode H.264, HEVC and VP9 in hardware.

### libva-v4l2-request 1.2.r2.cac6ece-3

- HEVC videos encoded with wavefront or tiles play with hardware decoding on
  the A11 decoder: the substream lengths that FFmpeg leaves out now reach the
  decoder. A frame the decoder could not decode is reported as an error to
  Firefox and mpv instead of being shown as a broken picture (BLTs-Ice).

### labwc 1:0.20.2-27, wlroots0.20 1:0.20.2-8

- The compositor lets go of the window buffers of apps that are covered or
  minimised, 5 seconds after it last drew them. While the screen is busy the
  kernel could not swap those buffers out before; now it can when memory
  runs low. On an iPad mini 2 with two apps open behind a third, under
  memory pressure, about 90 MB less GPU memory stays in RAM and about 45 MB
  more RAM is free. A window's buffers come back when it is shown again.
  It needs a kernel that swaps out shared GPU buffers (the dev kernels
  since 2026-12-12); with an older one nothing changes (Chris Durham).

### ladybird 2026.12.13-5

- WebGL games keep the screen updating while they draw: Ladybird no longer
  stops its compositor until each WebGL frame is finished on the GPU, and a
  page that draws faster than the GPU can no longer pile up frames that hold
  the screen still for seconds (OrchardLinux/ladybird#4, #5).

### ladybird 2026.12.13-4

- WebAssembly runs much faster on the tablets whose processors lack the newer
  ARM atomic instructions (A9, A10): Ladybird's WebAssembly JIT now works on
  them, where before every module ran in the slower interpreter
  (OrchardLinux/ladybird#2).
- WebGL pages (games, 3D) show every frame they draw, without a copy per frame,
  and on tablets with 2 GiB of RAM or less Ladybird no longer keeps an idle
  spare page process (about 18 MiB) (OrchardLinux/ladybird#3).

### ladybird 2026.12.13-3

- Web pages that use WebAssembly run on the iPad 6 and the other tablets
  whose processors lack the newer ARM atomic instructions (A9, A10):
  before, the WebAssembly engine stopped such pages. With the fix from
  ricktav (OrchardLinux/ladybird#1).

### ladybird 2026.12.13-1 (new)

- Ladybird, the independent web browser, for the tablets: OrchardLinux/ladybird's
  `orchard` branch with touch input (pan, flick, tap, long-press selection,
  pinch), the on-screen keyboard for web forms and the desktop's colors.
  Animations run smoothly at the display's refresh rate. Painting on the GPU is
  off by default (`ladybird --force-enable-features=gpu_painting`). The
  browser installs under `/opt/ladybird`, like Ladybird's own Linux packages,
  so its command and launcher start it (brkosebay).

### ladybird-dev (new, [orchard-edge])

- Ladybird built from the newest state of its `orchard` branch, within about
  20 minutes of each change. Installing it swaps `ladybird` out; installing
  `ladybird` swaps it back.

### labwc 0.20.2-26

- A swipe in from the left screen edge goes back, from the right edge forward,
  in every app that draws no transition of its own.

### cellular-intel 0.r1797320296.g89d0adef11b9-1 (new)

- Intel iPhone 8, 8 Plus and X owners can install the experimental XMM7480
  cellular service. It requires a compatible kernel and the phone’s own signed
  modem files.

## 2026-12-13

### wlroots0.20 1:0.20.2-7

- Windows no longer flash through to the wallpaper or the window below them
  during animations (iPad 6).

### mesa-dev 1:27.0.0.15.233644.g73b2de93959-1 (new)

- Tablets on the edge channel get Mesa from its main branch within minutes
  of a merge, like Omarchy A and the apps; stable keeps Mesa's releases.

## 2026-12-12

### qt6-declarative 6.12.1-2 (new in this repository)

- Lists and pages in Qt apps (the shell, Settings, Omaweb's own views)
  scroll like a tablet's: a flick has no speed limit, flicks in a row build
  up speed, the ends stretch and spring back, and a finger that stops before
  lifting doesn't flick. Touches that arrive more than half a second late
  are dropped instead of replayed. It follows Arch Linux ARM's qt6-base
  version.

### wpewebkit 2.54.4-8

- Pages in Omaweb flick like a tablet's, with the same feel as the Qt
  apps.

### labwc 1:0.20.2-25

- The compositor gives its screen buffers back when the screen is idle or a
  fullscreen app draws directly, up to about 25-50 MB less memory on a large
  iPad (each buffer is 12.6 MB at 1536x2048). It draws black behind
  fullscreen windows, so the wallpaper no longer shows through a fullscreen
  Firefox (Berkay Kösebay).

### omarchy-a 0.5.0-5, omarchy-a-dev

- Takes the place of `power-profiles-daemon`: Omarchy A brings its own
  power profiles service, which answers the same requests (Power saver,
  Balanced, Performance) on Apple A-chips, where power-profiles-daemon
  changes nothing. Installing Omarchy A removes power-profiles-daemon.

## 2026-12-11

### omarchy-a 0.5.0-3, omarchy-a-dev

- Installs what the iPhone XR, XS and XS Max haptics need (`feedbackd`,
  `alsa-utils`, `libpipewire`), so the Taptic Engine buzzes for programs
  that ask for a vibration.

### omarchy-a 0.5.0-2, omarchy-a-dev

- Thai, Chinese, Japanese, Korean, Hindi and the other scripts DejaVu lacks
  show as letters instead of empty boxes, in Firefox, Omaweb, the terminal and
  the shell: Omarchy A installs upstream Omarchy's Noto fonts (`noto-fonts`,
  `noto-fonts-cjk`), about 400 MiB on disk.

### Alpine repository

- The apk repository is signed with a fixed key now
  (`keys/orchardlinux-packages-6b1bb147.rsa.pub`). apk-tools 3.0.12 refuses an untrusted index, and every apk
  command on a system with the Orchard repository stopped with
  `Refusing to use untrusted repository indexes`. Add the key once
  (README, Alpine) and `--allow-untrusted` is no longer needed.

### linux-orchard-apple-16k, linux-orchard-apple-4k, linux-orchard-apple-armv7 0.3.24-r1; linux-orchard-dev-* (Alpine)

- The kernel packages install the Alpine repository's key in
  `/etc/apk/keys`. A system the Orchard installer sets up trusts the
  repository at once, and one that is already installed gets the key with
  one more `apk upgrade --allow-untrusted`. After that, plain apk commands
  work again with apk-tools 3.0.12.

### labwc 1:0.20.2-18

- A fast swipe up from the bottom edge now plays the overview with the
  finger, as a slow one does: the window shrinks and the other windows come
  in together, nothing skipped. Only letting go decides whether it was a
  flick (the finger still moving fast as it lifts); a flick still goes home
  from a little lower than a slow drag.
- Flicking a window up to close it in the overview no longer bounces back:
  the flick's speed is measured over its last moments instead of being
  averaged up from zero, and a flick closes from 300 px/s once the window
  has moved 8 px, or any let-go above a quarter of the window's height.

### omaweb 0.1.1-3, omaweb-dev 0.1.1.96.g89c17f92a58-3

- pacman lists Omaweb's optional video packages (the GStreamer plugins,
  gst-libav and PipeWire audio output) when Omaweb is installed, as
  Omaweb's own recipe has since it made them optional. The recipe here was
  behind Omaweb's and is now the same.

### omarchy-a-dev, omaweb-dev, omacam-dev, omactivity-dev (new, [orchard-edge])

- An edge channel, as upstream Omarchy has: the new pacman repository
  `[orchard-edge]` carries Omarchy A, Omaweb, Camera and Activity built from
  the newest commit on their main branch, updated within about 20 minutes of
  each commit. Installing one swaps the released app out; installing the
  released app again swaps it back. Tablets that do not add the repository
  see no change.

### wpewebkit 1:2.54.4-6

- [orchard] now carries WebKit for every tablet, 32-bit and 64-bit, and
  follows WebKit's stable releases by itself: each new release (checked
  against its published checksum and signature) is built with our changes
  and published without anyone bumping it.
- On the 32-bit boards, web pages in Omaweb work again: their JavaScript
  sees `setTimeout`, `location`, `fetch` and the rest of the window, which
  Arch Linux ARM's WebKit 2.54 build lost there (its bindings generator
  needs 64-bit Perl).
- Video in Omaweb runs smoother: WebKit no longer
  repaints page effects outside the area that changed. On the iPad 5 a 1080p
  YouTube video went from 40 to 60 displayed frames a second.
- Video-only frames no longer wait for the browser's main thread.
- On 64-bit tablets WebKit can run WebGPU pages through wgpu-native. It is
  off unless the browser switches it on; Omaweb leaves it off.

### wgpu-native 27.0.4.1-2

- New on 64-bit tablets: the Vulkan WebGPU library that Omaweb's WebKit uses
  for WebGPU pages, with DMA-BUF presentation for its compositor.

### libva-v4l2-request 1.2.r2.cac6ece-2

- Videos decoded in hardware through VA-API keep their last frames. Those
  frames came out black at the end of a video and just before a change of
  resolution, as happens in adaptive streaming. FFmpeg no longer crashes or
  stops with an input/output error at the end of a hardware decode.

### linux-orchard-dev-apple-16k, -4k, -armv7 20261205.0407-1

- A dev channel for orchard's kernel, on pacman and apk: these packages
  carry the kernel of orchard's newest dev build, built from the mains of
  orchard, linux and m1n1, and follow it whenever the kernel, initrd or
  hardware defaults change. Installing one switches a tablet to dev kernels;
  installing `linux-orchard-PLATFORM` again switches it back.

### omarchy-a 0.4.10-7

- Omaweb, the very light browser, and Camera come with Omarchy A on every
  tablet, so tablets that are already installed get both with their next
  update.

### omacam 0.1.0-1

- Camera, the camera app on Qt (the live picture of the device's cameras,
  a shutter that saves full-size photos to Pictures, front/back and 1×/2×),
  is in [orchard] for every board, from its first release, 0.1.0. It
  follows Camera's releases.

### omaweb 0.1.0-1

- Omaweb, a very light browser for the low-spec devices, the boards where
  Firefox is too heavy to be usable, is in [orchard] for every board, from
  its first release, 0.1.0. It follows Omaweb's releases.

### labwc 0.20.2-16

- Without a GPU, swiping on into the zone where letting go goes home fades
  the windows with the finger, so it shows beforehand that letting go goes
  home; back below the zone they come back, and let go there they finish
  fading with the overview's dimming. Still nothing moves or shrinks.

### labwc 0.20.2-15

- Without a GPU (the software desktop) the swipe up from the bottom still
  goes on to the home screen: let go far up and the windows go at once,
  without the shrinking animation the processor would have to draw. Home
  and a tap beside the windows in the overview do the same.

### labwc 0.20.2-14

- A swipe up from the bottom goes on through the overview to the home
  screen: swiped on, the windows keep shrinking, gather in one stack that
  follows the finger, and let go there they fly away and are minimised,
  leaving the home screen. The Home button plays the same movement in one
  go (`labwc --home`); so does a tap beside the windows in the overview.
  Swiped up on the home screen itself, the swipe ends in the overview.
- On a phone the overview has the most recently used window on the right,
  as on an iPhone, and opens on it.
- The on-screen keyboard is part of the window it types into: only that
  window makes room for it, and switching windows no longer resizes any
  of them. The keyboard shows in its window's card in the overview, goes
  away when another window is chosen or on the home screen, and comes back
  with its window. Nothing behind a window shows through while the keyboard
  slides away, and moving a window or bringing one back from the overview
  no longer opens the keyboard.

## 2026-12-07

### omarchy-a 0.4.10-6

- gum and yay are installed with Omarchy A on every tablet, ARMv7 included,
  as upstream Omarchy installs them: the menu's AUR entries (Install > AUR,
  Install > Browser > Brave and others) and the entries that ask in the
  terminal work on every board. yay is [orchard]'s on every board.

### yay 13.1.0-1

- yay, the AUR helper upstream Omarchy installs, is in [orchard] for every
  board, ARMv7 included, and follows yay's releases. With [orchard] listed
  first, 64-bit tablets take it from here too.

### iOS: the source for jailbreak package managers

- iPhones and iPads that are jailbroken already get a source for Cydia,
  Sileo and Zebra, `https://github.com/OrchardLinux/packages/releases/download/repo-ios/`:
  Resize APFS installs from it with the existing jailbreak, from Resize
  APFS's first release with packages on.

### mesa 1:27.0.0.8-1

- The 32-bit iPads and iPhones (A5, A5X, A6) get Orchard's Mesa too, with
  the SGX543 GPU's own OpenGL ES driver: where the board's GPU firmware is
  installed and the GPU check passes, the desktop draws on the GPU; anywhere
  else it keeps drawing on the CPU (brkosebay, rzxvx, Simone99). Nothing
  changes on the 64-bit boards.

## 2026-12-06

### wlroots0.20 1:0.20.2-3

- Changing the display's refresh rate at the same resolution, such as
  ProMotion's 120, 60 and 24 Hz on the iPad Pro 10.5, no longer flashes a
  black frame before the desktop repaints (grierj).

### omarchy-a 0.4.10-4

- Network Speed Test works: the speed test client (`omarchy-speedtest`) is
  installed with Omarchy A, from upstream Omarchy's repository on 64-bit
  tablets and from [orchard] on ARMv7 (jannyg).
- yay is installed with Omarchy A on 64-bit tablets, from upstream Omarchy's
  repository, so the menu's AUR entries (Install > Browser > Brave,
  Install > AUR and others) can install. ARMv7 tablets stay without it
  (jannyg).

### omarchy-a 0.4.10-3

- Emoji show in colour in the terminal, TUIs and Firefox instead of blank
  boxes: the package now depends on Noto Color Emoji (about 10 MB installed)
  (ozz1ee-dev).

### omarchy-a 0.4.10-2

- Apps that run in a terminal, and the menu's Install or Remove Package
  entries, open in foot: the package now depends on xdg-terminal-exec
  (ozz1ee-dev).

### mesa 1:27.0.0.6-2

- The Vulkan drivers (the PowerVR GPUs of the A7 to A10, and the A12's
  Honeykrisp) are built without their internal self-checks, as Arch builds
  Mesa and as the OpenGL drivers already were: a little less CPU per frame,
  and a driver check that fails no longer aborts the app (brkosebay).

### Updates follow releases

- The kernel packages and `omarchy-a` move to a new orchard or Omarchy A
  release within minutes of it being published, so Update > Omarchy offers
  it the same hour. The kernel packages no longer wait for someone to move
  them by hand.

### labwc 1:0.20.2-13

- A fast swipe up from the bottom edge no longer plays the overview on the
  way: nothing shows until the finger lets go, and where it lets go decides,
  the overview or, further up, the launcher. A slow swipe still shows the
  overview, then the launcher, and can be dragged back.

### labwc 1:0.20.2-12

- The bottom swipe is shorter and catches fast flicks: the overview is open
  after a fifth of the screen and the launcher takes over from about a
  quarter, a swipe may start a little higher off the edge, and a thumb that
  curves sideways on the way up still counts.

### labwc 1:0.20.2-11

- A swipe up from the bottom edge can open the overview under the finger,
  and past half the screen hand over to the launcher, which can fade in
  with the finger (Omarchy A turns this on). Without the GPU desktop the
  overview now fades in with the finger, for four fingers too, instead of
  after it. A slow start no longer loses the swipe: it has 1.5 s to show
  it means to go up, not 0.7.

### qt6-base: Arch's again

- `[orchard]` no longer carries its own `qt6-base`: Arch's Qt 6.12.1 has the
  on-screen keyboard fix it was carrying. Our 6.12.0 held tablets back while
  Arch's other Qt modules moved to 6.12.1, and after an update the desktop
  stayed black. The next `omarchy-update` (or `pacman -Syu`) moves `qt6-base`
  to Arch's 6.12.1. Reported by ricktav (thanks!), packages#15.

### labwc 1:0.20.2-10

- At boot the splash waits up to 60 seconds for the PIN screen instead of 20.
  After a slow start it no longer goes black before the PIN screen appears.

## 2026-11-24

### omarchy-a 0.3.4-2

- The "Volume was not properly unmounted ... Please run fsck" message at
  boot goes away: the system now checks the boot partition at start and
  clears what an unclean shutdown left behind, from the next start after
  the update on.

## 2026-11-22

### labwc 1:0.20.2-8

- Pressing Home on the lock screen no longer leaves it held down: the lock
  screen gets the release too, so it stops repeating the key and keeping
  the screen lit.

## 2026-11-21

### labwc 1:0.20.2-7

- In the overview, a long press on a window (a right click, the Menu key)
  offers Minimize, Maximize or Restore, and Close, the buttons of a title
  bar for a window that has none. A tap beside the menu puts it away and
  leaves the overview open.

## 2026-11-20

### labwc 1:0.20.2-6

- A swipe up from the bottom edge reaches the notification center and the
  control center as their own drag, which follows the finger, instead of
  closing them at once.

### labwc 1:0.20.2-5

- A touch no longer leaves a hidden cursor behind that hovers whatever ends
  up under it: no stray hover highlights, tooltips or close marks after
  tapping or swiping, in any app.
