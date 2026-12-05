# ioskit

Plug in an iPhone, see what's on the other end, and walk it into recovery or DFU. From there you can
start a jailbreak or install an IPA. Linux only for now.

ioskit only reads the phone. Nothing here restores or erases it, and it leaves the firmware and any
IPSW alone. Your Apple ID stays with Impactor's own command line, which handles the signing. What a
backend does once it starts is up to the backend. surrealra1n, for example, can downgrade.

## What you need

- Linux and Python 3.10 or newer. No Python packages.
- `usbmuxd`, plus `ideviceinfo` and `ideviceenterrecovery` from libimobiledevice.
- `irecovery` from libirecovery, which is what reads a phone in DFU or recovery.
- For sideloading: `ideviceinstaller`, or Impactor's `plumesign` CLI.
- For jailbreaks: `ioskit install checkra1n`, `palera1n` or `surrealra1n` sets up whichever you
  pick. `palera1n` goes for the newest beta, since that build boots rootful without a fakefs.
- Optional: `usbutils` for `lsusb` (`detect` uses it when `irecovery` is missing) and
  `usbliter8ctl`.

On Python older than 3.10 the entry point stops with one line of explanation. On Windows and macOS
only `--help` and `--version` work; everything else refuses to run.

## Getting it running

### 1. Clone it

```bash
git clone https://github.com/xperia-remixes/ioskit.git
cd ioskit
```

Copying the folder works too, as long as `ioskit.py`, `ioskit/` and `LICENSE` come along. The
license has to travel with copies. A clone also has `install-dependencies.sh`, which runs the
dependency step below.

### 2. Check Python

```bash
python3 --version
```

You want 3.10 or newer. Ubuntu 22.04+, Debian 12+, Fedora 35+ and current Arch ship one already.
If yours is older, pyenv or a backport is the way; `apt install python3` on its own won't get you
there.

| Distribution | Command |
| --- | --- |
| Debian, Ubuntu, Mint | `sudo apt update && sudo apt install python3` |
| Fedora | `sudo dnf install python3` |
| Arch, Manjaro | `sudo pacman -S python` |

### 3. Install the USB tools

```bash
python3 ioskit.py install-dependencies
```

It works out which distribution you're on, prints the package commands, waits for you to type
`install`, and then tells you what actually showed up. `./install-dependencies.sh` runs the same
thing.

| Distribution | Command it runs |
| --- | --- |
| Debian, Ubuntu, Mint | `sudo apt-get install -y usbmuxd libimobiledevice-utils irecovery ideviceinstaller usbutils` |
| Fedora, RHEL, Rocky | `sudo dnf install -y usbmuxd libimobiledevice-utils libirecovery-utils ideviceinstaller usbutils` |
| Arch, Manjaro | `sudo pacman -S --needed --noconfirm usbmuxd libimobiledevice usbutils` |

Two of these live in the AUR on Arch:

```bash
yay -S libirecovery ideviceinstaller
```

`install-dependencies` calls `yay` or `paru` for `libirecovery` when it finds one of them, and
prints the command when it doesn't. Without an AUR helper the core tools still install and the
command exits 0 with a warning; DFU and recovery reports just have to wait for `irecovery`.
`ideviceinstaller` is optional there, since `plumesign` installs apps too.

### 4. Make the phone visible

Step 3 installs `usbmuxd`, the daemon that talks to a booted iPhone. Most distributions start it
when you plug the phone in. If yours doesn't:

```bash
sudo systemctl enable --now usbmuxd
```

Replug the phone after the packages land so the new udev rules apply, then unlock it and tap Trust.

### 5. Open it

```bash
python3 ioskit.py --help
```

The page comes in a box and lists every command. You get the same box for a single command:

```bash
python3 ioskit.py sideload --help
```

Bare `python3 ioskit.py` prints the main page too and exits 2, so it can't sit there doing nothing
by accident.

If you'd rather type `ioskit` than `python3 ioskit.py`:

```bash
sudo ln -s "$PWD/ioskit.py" /usr/local/bin/ioskit
ioskit --help
```

The launcher follows the symlink, so the package is still found. This step is optional; the rest of
the README writes `ioskit`, and `python3 ioskit.py` takes the same arguments if you skip it.

### 6. Check the phone

```bash
python3 ioskit.py device
```

You should get the model, iOS version, chip, ECID and pairing state. If it says the USB tools
aren't installed, step 3 didn't finish. Tools but no phone means `python3 ioskit.py diagnose` can
name the missing host check; step 4 is usually where to look. A phone sitting on a black screen or
the connect-to-computer graphic is readable without unlocking: `ioskit detect` names the mode, and
`ioskit guide dfu` picks it up from there.

### 7. Impactor for signing

Grab `plumesign-linux-x86_64` or `plumesign-linux-aarch64` (whichever matches your machine) from
[github.com/claration/Impactor/releases](https://github.com/claration/Impactor/releases), rename it
to `plumesign`, run `chmod +x plumesign`, put it on your `PATH`, and sign in once:

```bash
plumesign account login
```

It asks for your Apple ID, password and 2FA code in the terminal and saves the account. ioskit never
sees the password; it only runs `plumesign`.

Dopamine and LiveContainer ship without an Apple ID signature, so iOS refuses them. With
`plumesign` on your `PATH`, `ioskit sideload` offers to sign them with your Apple ID and installs
the signed app; without it, it stops and says what to install.

The desktop app is on Flathub if you prefer that:

```bash
flatpak install flathub dev.khcrysalis.PlumeImpactor
```

### 8. checkra1n, if you want it

On Ubuntu and Debian, ioskit adds checkra1n's own apt repo and installs the package. If that
doesn't work (the 0.12.4 deb wants libncurses5, which newer distros dropped), or you're on
another distro, it downloads checkra1n's static CLI build (x86_64, arm, arm64 or i486) into
`/usr/local/bin`. On Arch it comes from the AUR as `checkra1n-cli`. Either way, let ioskit install
it, then run it:

```bash
python3 ioskit.py install checkra1n
sudo python3 ioskit.py run checkra1n
```

It asks before doing anything and prints the repo, the download or the AUR command first. The AUR
step runs as your user; the apt repo and CLI steps ask for sudo. Running checkra1n still needs root.
If it's already installed, `install` says so and stops. checkra1n handles iOS 14.8.1 and older; from
iOS 15 on you want palera1n.

## Commands

The table says `ioskit` for readability. If you skipped the symlink in step 5, put
`python3 ioskit.py` in front of the same arguments.

| Command | Aliases | What it does |
| --- | --- | --- |
| `ioskit install-dependencies` | `install_dependencies` | Works out your distribution, prints the package commands, asks, then reports what's there. |
| `ioskit install <backend>` | | Installs `checkra1n` (the apt repo on Debian and Ubuntu, the static CLI build elsewhere, or the AUR on Arch), `palera1n` (its own script, beta) or `surrealra1n` (a clone). |
| `ioskit launch [backend]` | | Lists the backends and their state, installs a missing one if you say yes, then starts it. No backend means it asks. |
| `ioskit device [--udid UDID]` | | Shows connected phones: mode, chip, ECID, route and pairing. `--udid` narrows it to one booted phone. |
| `ioskit detect [--watch] [--seconds N]` | `detector` | Reads the boot mode over USB and names `irecovery` or `lsusb`; `--watch` prints each change for `--seconds` (30 by default). |
| `ioskit diagnose` | | Walks the USB stack (`lsusb`, usbmuxd, udev, the detector, tool paths) and says what to fix. |
| `ioskit sideload <ipa> [--udid UDID] [--sign]` | `sideloading` | Installs an IPA, signing an unsigned one through Impactor first (`--sign` forces it); `--udid` picks the phone out of several. |
| `ioskit compatibility` | | Shows which exploit route each chip family gets. |
| `ioskit guide [dfu\|recovery] [--udid UDID]` | `dfu-guide` | Prints boot-mode steps; `dfu` also moves the phone to recovery and runs the timer. |
| `ioskit usbliter8` | | Explains the RP2350 requirement and says whether `usbliter8ctl` is installed. |
| `ioskit run <backend>` | | Starts `checkra1n`, `palera1n` or `surrealra1n` without the menu. |
| `ioskit --install-checkra1n` | | Same as `ioskit install checkra1n`. |
| `ioskit --install-palera1n` | | Same as `ioskit install palera1n`. |
| `ioskit --install-surrealra1n` | | Same as `ioskit install surrealra1n`. |
| `ioskit --launch-checkra1n` | | Same as `ioskit launch checkra1n`. |
| `ioskit --launch-palera1n` | | Same as `ioskit launch palera1n`. |
| `ioskit --launch-surrealra1n` | | Same as `ioskit launch surrealra1n`. |
| `ioskit --help` | `-h` | The boxed command list. Works on a command too, e.g. `ioskit device --help`. |
| `ioskit --version` | `-v` | Prints the version. |

Every command takes `-h` or `--help`. Aliases work anywhere the command name does:
`install_dependencies`, `sideloading`, `dfu-guide`, `detector`.

### The DFU timer

`ioskit guide dfu` is the live one. It reboots the phone, and that's all. Nothing gets erased.

1. With the phone booted, it asks iOS to reboot into recovery over usbmuxd
   (`ideviceenterrecovery`). No buttons; just unlock the phone, trust it once, and keep usbmuxd
   running. It pairs the phone first if it has to.
2. The detector watches USB until recovery appears, checks the ECID and product against the phone it
   switched, and prints what it sees, e.g. `ok   detector: Recovery (iBoot) over irecovery`.
3. You get `Press Enter when ready for DFU`, and it waits.
4. Enter starts `(4) (3) (2) (1)` while you hold both buttons; two seconds in it sends the recovery
   reset.
5. Then `now release the side button but keep holding the volume down button`, and `(10) ... (1)`.
6. The detector looks at USB again and reports `DFU (iBSS)`. If it doesn't, it says the countdown
   started too late and points at `detect --watch`.

Which buttons to hold depends on the phone:

| Phone | Hold for 4 seconds | Release | Keep for 10 seconds |
| --- | --- | --- | --- |
| iPhone 8 and later | Volume Down + Side | Side | Volume Down |
| iPhone 7 / 7 Plus | Volume Down + Side | Side | Volume Down |
| iPhone 6s and earlier | Home + Power (or Top) | Power (or Top) | Home |

ioskit picks the set from the chip and product it reads, and asks when the chip is unknown. In a
pipe you get the printed steps, without the timer. `--udid` is for when several phones are booted; a
phone already in recovery or DFU reports no UDID, so leave `--udid` off, or unplug the others first.

`ioskit detect` reads the mode once and says where it came from (`irecovery` for recovery and DFU,
`lsusb` if that's missing, `usbmuxd` for a booted phone). `ioskit detect --watch --seconds 60` polls
and prints every change, which is handy for plugging the phone in, entering recovery by hand, and
proving DFU works before you start a backend.

### Starting a backend

`ioskit launch` lists the backends, notes which are installed, and starts the one you pick. A
missing backend gets installed first, with its own confirmation. If the phone is booted, it offers
the DFU timer before palera1n starts. `ioskit run <backend>` skips the menu, and
`--launch-checkra1n`, `--launch-palera1n` and `--launch-surrealra1n` do the same in one word.

### Exit status

| Status | Meaning |
| --- | --- |
| `0` | It finished. |
| `1` | Nothing changed: no phone to report, you said no, or the phone never reached DFU. |
| `2` | It couldn't run or finish: a usage error, the wrong platform, a missing tool, a bad IPA, or a backend failure. |

## Sideloading

An IPA needs a signature iOS accepts. An app with no Apple ID signature won't install: the phone
answers `ApplicationVerificationFailed`, `0xe800801c` when it finds no signature it can verify and
`0xe8008017` when the signature no longer matches the files. The Dopamine and LiveContainer
releases are like that: they carry an ad-hoc signature, not yours.

ioskit reads `Payload/*.app/embedded.mobileprovision` and `Payload/*.app/SC_Info/*.sinf` from the
archive and picks the route.

**Signed with an Apple ID** (`embedded.mobileprovision`, from Impactor, Sideloadly or AltStore):
hand it to `ideviceinstaller`. If the phone still refuses it (an expired or borrowed profile),
sign it again with `--sign`.

```bash
python3 ioskit.py sideload MyApp.ipa
```

Without `ideviceinstaller` (common on Arch) the same command falls back to Impactor's CLI:

```bash
plumesign device -i MyApp.ipa -u <udid>
```

**An App Store IPA** (`SC_Info`): the same install; when it first opens, the app asks for the
Apple ID that bought it.

**Unsigned** (no `embedded.mobileprovision`, no `SC_Info`): with `plumesign` on your `PATH`,
ioskit offers to sign and install in one go; without it, it stops and says how to sign.

**Sign with Impactor's CLI**: log in once, then `--sign` signs and installs, even when another
developer's profile signed the IPA.

```bash
plumesign account login
python3 ioskit.py sideload MyApp.ipa --sign
```

That runs `plumesign sign -p MyApp.ipa --apple-id --register-and-install --udid <udid>`, which
signs, registers and installs in one go. `plumesign` asks for the password and 2FA code itself. If
`account list` shows nothing selected, ioskit runs `plumesign account login` before signing.

**Sign with the Impactor app**: open Impactor, sign and export the IPA, then install the signed
file with `ioskit sideload`. Free Apple IDs sign for 7 days and 3 apps; a paid account signs for a
year.

ioskit checks the file first (a zip with `Payload/*.app/`), pairs the phone if it needs to, and
handles both `ideviceinstaller` generations: `install PATH` on 1.2.0 and newer, `-i` on older ones.
Add `--udid` when more than one phone is plugged in. When the phone still refuses a signed app,
ioskit reads `ApplicationVerificationFailed` from its answer and names the signature error.

## What `device` prints

A booted iPhone:

```text
device
  udid     00008030-000E1C2D3E4F802E
  mode     normal (iOS running)
  model    iPhone11,2
  ios      16.7.10 (20H350)
  name     iPhone
  board    D22AP
  chip     A12 (0x8020)
  ecid     1234567890 (0x499602D2)
  route    usbliter8: needs an RP2350 board wired to the phone
  pairing  paired
```

A phone in DFU:

```text
device
  mode     DFU (iBSS)
  chip     A11 (0x8015)
  route    checkm8: checkra1n up to iOS 14.8.1, palera1n for A8-A11; surrealra1n can downgrade
  model    iPhone10,3
  ecid     0x1A2B3C4D5E6F7080
```

Recovery and DFU are read without unlocking, through `irecovery`, or through `lsusb` when
`irecovery` is missing (`05ac:1227` is DFU, `05ac:1281` is recovery). `ioskit detect` prints the
mode and its source, so a phone `device` can't read can still be identified.

When nothing is plugged in, `device` names the likeliest cause rather than guessing: a missing
tool, a locked phone, the cable, usbmuxd, udev rules. The last lines say what to run:
`install-dependencies` when a tool is missing, `diagnose` when USB is silent, and `launch` once the
phone shows up.

## Chips and routes

| Route | Chips | What it means |
| --- | --- | --- |
| checkm8 | A7 - A11 | checkra1n up to iOS 14.8.1; palera1n adds A8-A11; surrealra1n downgrades. |
| usbliter8 | A12, A13 | Needs an RP2350 board wired to the phone. |
| none | S5L8720/8900/8920/8922, A4 - A6X, A12X/A12Z, A14 and newer | Recognised and reported, no route here. |

A CPID tells you the chip family, not the exact model, and a route doesn't promise that a given
iOS build works. Check the backend you're actually going to run.

## When something's wrong

- **`device` says the USB tools aren't installed**: run
  `python3 ioskit.py install-dependencies`.
- **Tools are there but no phone**: unlock it, tap Trust, use a data cable in a direct port, and
  check `systemctl status usbmuxd`. Then run `ioskit detect --watch` while you replug the phone and
  enter recovery by hand. If USB never notices it at all, that's your answer.
- **`device` fails while the phone shows the recovery graphic or a black screen**: the detector
  reads both without unlocking. `ioskit detect` says what USB sees. If `lsusb` shows `05ac:1227` or
  `05ac:1281` but the row says no phone, `irecovery` is missing; run
  `ioskit install-dependencies`. `ioskit guide dfu` can start from that mode.
- **`ideviceinstaller` is missing on Arch**: it's in the AUR (`yay -S ideviceinstaller`), or let
  `sideload` fall back to `plumesign`.
- **`irecovery` is missing on Arch**: `libirecovery` is in the AUR (`yay -S libirecovery`); the rest
  comes from `pacman`.
- **`plumesign` says there's no account**: run `plumesign account login`, then
  `plumesign account list` to confirm it's selected.
- **`plumesign` fails while signing**: read what it says. A wrong password, a missing 2FA code and
  a free-account limit all show up right there.
- **Several phones are connected**: list them with `ioskit device`, then pass `--udid` to `device`,
  `guide dfu` or `sideload`.
- **`run checkra1n` does nothing**: checkra1n needs root and a real build. Install it with
  `python3 ioskit.py install checkra1n` (the apt repo on Debian and Ubuntu, the AUR on Arch, or the
  static CLI build elsewhere), then run it with `sudo`. It handles iOS 14.8.1 and older; from iOS 15
  on, use `palera1n`.
- **`launch` says a backend isn't installed**: it offered to install it; if you said no, it prints
  the `ioskit install <backend>` command instead.
- **`launch palera1n` stops on a booted phone**: it needs DFU first. Say yes to its guide prompt,
  or run `ioskit guide dfu` first. In a pipe it exits 2 and prints the `guide dfu` command.
- **`guide dfu` stays in recovery**: install `irecovery`, or enter recovery by hand and run the
  guide again. `ioskit detect --watch` shows the moment DFU arrives.
- **`guide dfu` says a different phone switched to recovery**: another iPhone booted instead.
  Unplug it, then run the guide again on the one you want.
- **`ioskit` isn't found after linking**: use an absolute path in the symlink, or re-run the `ln -s`
  command from the repository folder.
- **The phone isn't recognized**: run `python3 ioskit.py diagnose`. It reports whether `lsusb` sees
  vendor `05ac`, whether usbmuxd is running, the tool paths, the detector mode and any normal
  device. Charge-only cables, hubs, a locked phone and missing udev rules are the usual suspects.
  Replug, unlock, tap Trust, and run `sudo systemctl enable --now usbmuxd`.
- **ECID is missing**: unlock, tap Trust, then check `ideviceinfo -k UniqueChipID`. `device` and
  `diagnose` read that key in normal mode.
- **`palera1n` isn't installed**: run `python3 ioskit.py install palera1n`. `checkra1n` comes from
  its apt repo, the static CLI build or the AUR (`checkra1n-cli`), and `surrealra1n` is cloned
  under `~/.local/share/ioskit`.
- **`install palera1n` picks the beta**: the installer would ask beta or 2.x release; ioskit
  answers with the newest tag, so a newer beta wins over the release, and that build can boot
  rootful without a fakefs. If that question ever changes, `install` stops instead of guessing. The
  PATH question still waits for you, and the installer leaves a login shell open at the end.
  `ioskit run palera1n` passes `-l`, which boots rootless, so run `palera1n` in that shell when you
  want the rootful boot.
- **`palera1n` can't find the phone**: stop the service and run usbmuxd in the foreground:
  `sudo systemctl stop usbmuxd`, then `sudo usbmuxd -f -p` in another terminal.
- **`palera1n` stops on an iPhone 8**: turn the passcode off. A11 needs it off, and after an iOS 16
  restore it must never have been set in the first place.
- **`guide dfu` can't switch to recovery**: install `ideviceenterrecovery` with
  `install-dependencies`, or enter recovery by hand and run the guide again.

## Layout

| File | What's in it |
| --- | --- |
| `ioskit.py` | Entry point. |
| `ioskit/cli.py` | Argument parsing and the boxed help. |
| `ioskit/engine.py` | Request routing, device reports, guides. |
| `ioskit/usb.py` | Enumeration, modes, pairing, usbmuxd. |
| `ioskit/dfu.py` | Boot-mode detector, recovery switch, timed DFU walkthrough. |
| `ioskit/programs.py` | Tool discovery, captured runs, interactive launches. |
| `ioskit/installer.py` | Distribution detection and package installs. |
| `ioskit/jailbreaks.py` | checkra1n, palera1n and surrealra1n install and launch. |
| `ioskit/sideload.py` | IPA checks, Impactor signing, `ideviceinstaller`. |
| `ioskit/chips.py` | CPIDs, chip families, routes. |
| `ioskit/ui.py` | Colors, aligned output, countdowns, boxes. |
| `install-dependencies.sh` | Shortcut for the install command. |
| `LICENSE` | MIT. |

## License

MIT, see [LICENSE](LICENSE). It fits because ioskit runs the tools it needs as separate programs
instead of linking against them. Apache-2.0 adds a patent grant, and GPL-3.0 keeps derivatives open,
if you'd rather have one of those.

ioskit runs other programs: libimobiledevice and libirecovery, checkra1n, Impactor's `plumesign`,
and whatever else it asks you to install. Each keeps its own license.
