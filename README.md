# ioskit

Identify an iPhone over USB, watch it enter recovery or DFU, see which exploit routes its chip family
allows, and launch a jailbreak backend or install an IPA on it. Linux only for now.

ioskit reads the phone. It never restores, erases, rewrites firmware or downloads IPSWs, and it never
asks for your Apple ID: Impactor's own CLI handles signing. The jailbreak backends decide what they
support; surrealra1n can downgrade.

## Requirements

- Linux, Python 3.10 or newer, no Python packages.
- USB tools: `usbmuxd`, `ideviceinfo` and `ideviceenterrecovery` from libimobiledevice;
  `irecovery` from libirecovery for DFU and recovery reports.
- For sideloading: `ideviceinstaller`, or Impactor's `plumesign` CLI.
- For jailbreaks: `ioskit install checkra1n`, `palera1n` or `surrealra1n` sets up the one you pick.
  `palera1n` installs the newest beta, whose rootful boot needs no fakefs.
- Optional: `usbutils` for `lsusb`, which `detect` uses when `irecovery` is missing, and
  `usbliter8ctl`.

The entry point stops on Python older than 3.10 with a one-line message. On Windows and macOS only
the help and version pages work; every other command refuses to run.

## Install

### 1. Clone the repository

```bash
git clone https://github.com/xperia-remixes/ioskit.git
cd ioskit
```

Copying the folder over works too: `ioskit.py`, `ioskit/` and `LICENSE` are all needed, because the
license has to travel with copies. A clone also brings `install-dependencies.sh`, which runs the
dependency step below.

### 2. Check Python

```bash
python3 --version
```

3.10 or newer is required. Ubuntu 22.04+, Debian 12+, Fedora 35+ and current Arch already ship it.
On an older release, use pyenv or a backport; `apt install python3` alone will not get you there.

| Distribution | Command |
| --- | --- |
| Debian, Ubuntu, Mint | `sudo apt update && sudo apt install python3` |
| Fedora | `sudo dnf install python3` |
| Arch, Manjaro | `sudo pacman -S python` |

### 3. Install the USB tools

```bash
python3 ioskit.py install-dependencies
```

It detects the distribution, prints the exact package commands, waits for you to type `install`, then
reports which tools resolved. `./install-dependencies.sh` runs the same command.

| Distribution | Command it runs |
| --- | --- |
| Debian, Ubuntu, Mint | `sudo apt install -y usbmuxd libimobiledevice-utils irecovery ideviceinstaller usbutils` |
| Fedora, RHEL, Rocky | `sudo dnf install -y usbmuxd libimobiledevice-utils libirecovery-utils ideviceinstaller usbutils` |
| Arch, Manjaro | `sudo pacman -S --needed --noconfirm usbmuxd libimobiledevice usbutils` |

Arch keeps two of these in the AUR:

```bash
yay -S libirecovery ideviceinstaller
```

`install-dependencies` runs `yay` or `paru` for `libirecovery` when one of them is installed, and
prints the command when neither is. Without an AUR helper the core tools still install and the command
exits 0 with that warning; DFU and recovery reports wait until `irecovery` is there. `ideviceinstaller`
is optional there because `plumesign` installs apps as well.

### 4. Make the phone visible

Step 3 installs `usbmuxd`, the daemon that talks to a booted iPhone over USB. Most distributions start
it when the phone is plugged in; if not:

```bash
sudo systemctl enable --now usbmuxd
```

Replug the phone after installing the packages so the new udev rules apply, unlock it and tap
**Trust**.

### 5. Open it

```bash
python3 ioskit.py --help
```

The page is a box and lists every command. The same boxed help opens for a single command:

```bash
python3 ioskit.py sideload --help
```

Running `python3 ioskit.py` with no arguments prints the main page too and exits with status 2, so a
bare call is never a silent no-op.

To call it as `ioskit` instead of `python3 ioskit.py`:

```bash
sudo ln -s "$PWD/ioskit.py" /usr/local/bin/ioskit
ioskit --help
```

The launcher resolves the symlink, so the package is still found after linking. That step is optional:
since the rest of this README writes `ioskit`, use `python3 ioskit.py` with the same arguments if you
skip it.

### 6. Check the phone

```bash
python3 ioskit.py device
```

You should see the model, iOS version, chip, ECID and pairing state. If it says no tools, step 3 did
not finish; if it sees the tools but no phone, `python3 ioskit.py diagnose` names which host check is
missing, and step 4 is the place to look. A phone that only shows a black screen or the
connect-to-computer graphic is already readable without unlocking: `ioskit detect` names that mode, and
`ioskit guide dfu` starts from there.

### 7. Impactor CLI for signing

Grab `plumesign-linux-x86_64` or `plumesign-linux-aarch64` (match your machine) from
[github.com/claration/Impactor/releases](https://github.com/claration/Impactor/releases), rename it
to `plumesign`, make it executable with `chmod +x plumesign`, put it on your `PATH`, and sign in once:

```bash
plumesign account login
```

That asks for your Apple ID, password and 2FA in the terminal and saves the account. ioskit never sees
the password; it only launches `plumesign`.

The desktop app is on Flathub instead:

```bash
flatpak install flathub dev.khcrysalis.PlumeImpactor
```

### 8. Optional: checkra1n

`checkra1n` comes from the AUR (`checkra1n-cli`). Install it through ioskit, then run it:

```bash
python3 ioskit.py install checkra1n
sudo python3 ioskit.py run checkra1n
```

It asks for confirmation. Install it as your user, not root. `checkra1n` supports iOS 14.8.1 or
older; on iOS 15 or newer use `palera1n`.

## Command list

The table uses `ioskit` for readability. If you skipped the symlink in step 5, run
`python3 ioskit.py` followed by the same arguments.

| Command | Aliases | What it does |
| --- | --- | --- |
| `ioskit install-dependencies` | `install_dependencies` | Detects the distribution; prints the package commands, asks first, then reports what resolved. |
| `ioskit install <backend>` | | Installs `checkra1n` (AUR), `palera1n` (official script, beta) or `surrealra1n` (clone). |
| `ioskit launch [backend]` | | Lists the backends with their state, installs a missing one after a confirmation, then launches it. Without a backend it asks which one. |
| `ioskit device [--udid UDID]` | | Lists connected phones with mode, chip, ECID, route and pairing. `--udid` limits the report to one booted phone. |
| `ioskit detect [--watch] [--seconds N]` | `detector` | Reads the boot mode over USB, naming `irecovery` or `lsusb`; `--watch` prints every change for `--seconds` (30). |
| `ioskit diagnose` | | Checks `lsusb`, usbmuxd, udev, the detector and the tool paths, then names what to fix. |
| `ioskit sideload <ipa> [--udid UDID] [--sign]` | `sideloading` | Installs an IPA. `--sign` signs and installs through Impactor; `--udid` picks the phone when several are connected. |
| `ioskit compatibility` | | Prints which exploit routes exist for each chip family. |
| `ioskit guide [dfu\|recovery] [--udid UDID]` | `dfu-guide` | Prints boot-mode steps; `dfu` switches the phone to recovery and runs the timer. |
| `ioskit usbliter8` | | Prints the RP2350 requirement and whether `usbliter8ctl` is installed. |
| `ioskit run <backend>` | | Launches `checkra1n`, `palera1n` or `surrealra1n` without the menu. |
| `ioskit --install-checkra1n` | | Same as `ioskit install checkra1n`. |
| `ioskit --install-palera1n` | | Same as `ioskit install palera1n`. |
| `ioskit --install-surrealra1n` | | Same as `ioskit install surrealra1n`. |
| `ioskit --launch-checkra1n` | | Same as `ioskit launch checkra1n`. |
| `ioskit --launch-palera1n` | | Same as `ioskit launch palera1n`. |
| `ioskit --launch-surrealra1n` | | Same as `ioskit launch surrealra1n`. |
| `ioskit --help` | `-h` | The boxed command list. Also works on a command, for example `ioskit device --help`. |
| `ioskit --version` | `-v` | Prints the version. |

Every command accepts `-h` or `--help`. Aliases are interchangeable with their command names:
`install_dependencies`, `sideloading`, `dfu-guide` and `detector`.

### The DFU timer

`ioskit guide dfu` is the live helper. It reboots the phone but never erases it.

1. With the phone booted, it asks iOS to reboot into recovery over usbmuxd
   (`ideviceenterrecovery`). No buttons are needed, but the phone must be unlocked, trusted once, and
   `usbmuxd` must be running. It pairs the phone first when it has to.
2. The detector watches USB until recovery shows up, checks that its ECID and product match the
   phone it switched, and prints what it sees, for example
   `ok detector: Recovery (iBoot) over irecovery`.
3. It prints `Press Enter when ready for DFU` and waits for you.
4. After Enter it counts `(4) (3) (2) (1)` while you hold the two buttons, and sends the recovery
   reset after two seconds.
5. It prints `now release the side button but keep holding the volume down button` and counts
   `(10) ... (1)`.
6. The detector reads USB again and reports `DFU (iBSS)`, or says which check to rerun.

The buttons depend on the phone:

| Phone | Hold for 4 seconds | Release | Keep for 10 seconds |
| --- | --- | --- | --- |
| iPhone 8 and later | Volume Down + Side | Side | Volume Down |
| iPhone 7 / 7 Plus | Volume Down + Side | Side | Volume Down |
| iPhone 6s and earlier | Home + Power (or Top) | Power (or Top) | Home |

ioskit picks the set from the chip and product it reads; when the chip is unknown it asks. In a pipe it
prints the steps without a timer. `--udid` picks one of several booted phones; a phone already in
recovery or DFU reports no UDID, so leave `--udid` off or disconnect the others then.

`ioskit detect` reads the mode once and names the source (`irecovery` for recovery and DFU, `lsusb` when
that is missing, and `usbmuxd` for a booted phone).
`ioskit detect --watch --seconds 60` polls and prints every change, so you can plug the phone in,
enter recovery by hand and prove that DFU works before starting a backend.

### Launching a backend

`ioskit launch` lists the backends, marks what is installed, and starts the one you pick; a missing
backend is installed first, with its own confirmation. A booted phone is offered the DFU timer before
`palera1n` starts. `ioskit run <backend>` skips the menu, and `--launch-checkra1n`,
`--launch-palera1n` and `--launch-surrealra1n` do the same in one word.


### Exit status

| Status | Meaning |
| --- | --- |
| `0` | The command finished. |
| `1` | Nothing was changed: no device was there to report, a confirmation was declined, or the phone never reached DFU. |
| `2` | The command could not run or finish: usage error, unsupported platform, missing tool, bad IPA, or a backend failure. |

## Sideloading

The IPA has to be signed for your phone. Three ways to get there.

**Already signed**: hand it to `ideviceinstaller`:

```bash
python3 ioskit.py sideload MyApp.ipa
```

Without `ideviceinstaller` (common on Arch), the same command falls back to Impactor's CLI:

```bash
plumesign device -i MyApp.ipa -u <udid>
```

**Sign with Impactor's CLI**: log in once, then let `--sign` do the rest:

```bash
plumesign account login
python3 ioskit.py sideload MyApp.ipa --sign
```

That runs `plumesign sign -p MyApp.ipa --apple-id --register-and-install --udid <udid>`, which signs,
registers the phone and installs in one pass. `plumesign` asks for the password and 2FA code itself.
If `account list` shows no selected account, ioskit starts `plumesign account login` before signing.

**Sign with the Impactor app**: open Impactor, sign and export the IPA, then install the signed file
with `ioskit sideload`. Free Apple IDs sign for 7 days and 3 apps; a paid account signs for a year.

ioskit checks the file first (a zip with `Payload/*.app/`), pairs the phone if needed, and handles both
`ideviceinstaller` versions: `install PATH` on 1.2.0 and newer, `-i` on older releases. Add `--udid`
when more than one phone is plugged in.

## Device output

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
  route    usbliter8 family: needs an RP2350 board
  pairing  paired
```

A phone in DFU:

```text
device
  mode     DFU (iBSS)
  chip     A11 (0x8015)
  route    checkm8: checkra1n (iOS 14.8.1 max), palera1n (A8-A11); surrealra1n downgrades
  model    iPhone10,3
  ecid     0x1A2B3C4D5E6F7080
```

The detector reads recovery and DFU without unlocking the phone, over `irecovery` or, when that is
missing, over `lsusb` (`05ac:1227` is DFU, `05ac:1281` is recovery). `ioskit detect` prints that
mode and its source, so a phone that `device` cannot read can still be identified.

When nothing is connected, `device` names the likely cause instead of guessing: tool missing, phone
locked, cable, usbmuxd, or udev rules, then points at `ioskit launch`.

## Chips and routes

| Route | Chips | What it means |
| --- | --- | --- |
| checkm8 | A7 - A11 | checkra1n up to iOS 14.8.1; palera1n adds A8-A11; surrealra1n downgrades. |
| usbliter8 | A12, A13 | Needs an RP2350 board wired to the phone. |
| none | S5L8720/8900/8920, A4 - A6X, A12X/A12Z, A14 and newer | Identified and reported, no route here. |

A CPID tells you the chip family, not the exact model, and the route does not promise that a given iOS
build is supported. Check the backend you actually run.

## Troubleshooting

- **`device` says no USB tools**: run `python3 ioskit.py install-dependencies`.
- **Tools installed but no phone**: unlock it, tap Trust, use a data cable in a direct port, and check
  `systemctl status usbmuxd`. Then run `ioskit detect --watch` while you replug it and enter recovery
  by hand, to see whether USB notices the phone at all.
- **`device` fails while the phone shows the recovery graphic or a black screen**: the detector reads
  recovery and DFU without unlocking. `ioskit detect` names what USB sees; if `lsusb` sees `05ac:1227`
  or `05ac:1281` but the row says no phone, `irecovery` is missing, so run
  `ioskit install-dependencies`. Then `ioskit guide dfu` starts from that mode.
- **Arch cannot find `ideviceinstaller`**: it is in the AUR (`yay -S ideviceinstaller`), or let
  `sideload` fall back to `plumesign`.
- **Arch: `irecovery` is missing**: `libirecovery` is in the AUR (`yay -S libirecovery`); the rest of
  the tools come from `pacman`.
- **`plumesign` says no account**: run `plumesign account login`, then
  `plumesign account list` to confirm it is selected.
- **`plumesign` fails during signing**: read its own message; a wrong password, a missing 2FA code and
  a free-account limit all surface there.
- **Several phones connected**: list them with `ioskit device`, then pass `--udid` to `device`,
  `guide dfu` or `sideload`.
- **`run checkra1n` does nothing**: it needs root and a checkra1n build. Install the AUR
  package with `python3 ioskit.py install checkra1n`, then run it with `sudo`. It supports
  iOS 14.8.1 or older; on iOS 15+ use `palera1n`.
- **`launch` says a backend is not installed**: it installs it first; decline and it prints the
  `ioskit install <backend>` command instead.
- **`launch palera1n` stops on a booted phone**: it needs DFU first. Answer yes to its guide
  prompt, or run `ioskit guide dfu` first; a pipe exits 2 and asks for exactly that.
- **`guide dfu` stays in recovery**: install `irecovery`, or enter recovery by hand and run the guide
  again. `ioskit detect --watch` shows when DFU arrives.
- **`guide dfu` says a different phone switched to recovery**: another iPhone booted instead;
  disconnect it, then run the guide again on the one you want.
- **`ioskit` not found after linking**: use the absolute path in the symlink, or re-run the `ln -s`
  command from the repository folder.
- **The phone is not recognized**: run `python3 ioskit.py diagnose`. It reports whether `lsusb` sees
  vendor `05ac`, whether usbmuxd is running, the tool paths, the detector mode, and any normal device.
  A charge-only cable, a hub, a locked phone and missing udev rules are the usual causes. Replug
  after installing, unlock and tap Trust, and run `sudo systemctl enable --now usbmuxd`.
- **ECID is missing**: unlock and tap Trust, then check `ideviceinfo -k UniqueChipID`. `device` and
  `diagnose` read that key in normal mode.
- **`palera1n` is not installed**: run `python3 ioskit.py install palera1n`. `checkra1n` comes from
  the AUR (`checkra1n-cli`), and `surrealra1n` is cloned under `~/.local/share/ioskit`.
- **`install palera1n` picks the beta**: the installer would ask for the beta or the 2.x release;
  ioskit answers with the newest tag, so a newer beta wins over the release, and that build boots
  rootful without a fakefs. If that question ever changes, `install` stops instead of guessing. The
  PATH question still waits for you, and the installer then leaves a login shell open. `ioskit run
  palera1n` passes `-l`, which boots rootless, so run `palera1n` in that shell for the rootful boot.
- **`palera1n` cannot find the phone**: stop the service and run usbmuxd in the foreground with
  `sudo systemctl stop usbmuxd`, then `sudo usbmuxd -f -p` in another terminal.
- **`palera1n` stops on an iPhone 8**: disable the passcode; A11 needs it off, and after an iOS 16
  restore it must never have been set.
- **`guide dfu` cannot switch to recovery**: install `ideviceenterrecovery` with
  `install-dependencies`, or enter recovery by hand and run the guide again.

## Layout

| File | Purpose |
| --- | --- |
| `ioskit.py` | Entry point. |
| `ioskit/cli.py` | Argument parsing and the boxed help. |
| `ioskit/engine.py` | Request routing, device reports and guides. |
| `ioskit/usb.py` | Device enumeration, modes, pairing, usbmuxd. |
| `ioskit/dfu.py` | Boot-mode detector, recovery switch and the timed DFU walkthrough. |
| `ioskit/programs.py` | Tool discovery, captured runs, interactive launches. |
| `ioskit/installer.py` | Distribution detection and package installs. |
| `ioskit/jailbreaks.py` | checkra1n, palera1n and surrealra1n install and launch. |
| `ioskit/sideload.py` | IPA checks, Impactor signing, `ideviceinstaller`. |
| `ioskit/chips.py` | CPIDs, chip families and routes. |
| `ioskit/ui.py` | Colors, aligned output, countdowns and boxes. |
| `install-dependencies.sh` | Shortcut for the install command. |
| `LICENSE` | MIT license text. |

## License

MIT, see [LICENSE](LICENSE). It fits because ioskit runs the tools it needs as separate programs
instead of linking against them; Apache-2.0 adds a patent grant and GPL-3.0 keeps derivatives open if
you would rather have one of those.

ioskit launches other programs: libimobiledevice and libirecovery, checkra1n, Impactor's `plumesign`,
and the other tools it asks you to install. Each keeps its own license.
