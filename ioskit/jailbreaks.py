import platform
import shutil
import tempfile
from pathlib import Path

from .installer import aur_helper, is_root, package_manager, sudo_prefix
from .ui import launcher

NAMES = ("checkra1n", "palera1n", "surrealra1n")
CHECKRA1N_REPO = "https://assets.checkra.in/debian"
CHECKRA1N_KEY = f"{CHECKRA1N_REPO}/archive.key"
CHECKRA1N_GPG = "/usr/share/keyrings/checkra1n.gpg"
CHECKRA1N_LIST = "/etc/apt/sources.list.d/checkra1n.list"
CHECKRA1N_BIN = "/usr/local/bin/checkra1n"
CHECKRA1N_PAGE = "https://checkra.in/linux"
# 0.12.4 is checkra1n's last build (2021), and these links are
# content-addressed, so they don't move.
CHECKRA1N_CLI = {
    "x86_64": (
        "https://assets.checkra.in/downloads/linux/cli/x86_64/"
        "dac9968939ea6e6bfbdedeb41d7e2579c4711dc2c5083f91dced66ca397dc51d/checkra1n"
    ),
    "arm": (
        "https://assets.checkra.in/downloads/linux/cli/arm/"
        "ff05dfb32834c03b88346509aec5ca9916db98de3019adf4201a2a6efe31e9f5/checkra1n"
    ),
    "arm64": (
        "https://assets.checkra.in/downloads/linux/cli/arm64/"
        "43019a573ab1c866fe88edb1f2dd5bb38b0caf135533ee0d6e3ed720256b89d0/checkra1n"
    ),
    "i486": (
        "https://assets.checkra.in/downloads/linux/cli/i486/"
        "77779d897bf06021824de50f08497a76878c6d9e35db7a9c82545506ceae217e/checkra1n"
    ),
}
CLI_ARCH = {
    "x86_64": "x86_64",
    "amd64": "x86_64",
    "aarch64": "arm64",
    "arm64": "arm64",
    "armv6l": "arm",
    "armv7l": "arm",
    "arm": "arm",
    "i386": "i486",
    "i486": "i486",
    "i586": "i486",
    "i686": "i486",
}
PALERA1N = "https://static.palera.in/scripts/install.sh"
# palera1n's installer asks whether to download the newest beta or the
# 2.x release. The beta is the build that boots rootful without a fakefs,
# so the whole question is matched and replaced by its beta branch; a
# reflowed or reordered question refuses instead of guessing the build.
PALERA1N_ASK = r"""if [ -n "$latest_tag" ] && [ "$latest_tag" != "$latest_release" ]; then
    printf "Select a version to download:\n"
    printf "  1) Latest Beta           (%s)\n" "$latest_tag"
    printf "  2) Latest Release        (%s)\n" "$latest_release"
    printf "Choice [1/2, default: 2]: "
    read -r choice

    case "$choice" in
        1)
            download_version="$latest_tag"
            ;;
        ""|2)
            download_version="$latest_release"
            ;;
        *)
            error "Invalid selection."
            exit 1
            ;;
    esac
else
    download_version="$latest_release"
fi
"""
PALERA1N_PIN = """if [ -z "$latest_tag" ]; then
    error "Could not retrieve the newest tag from GitHub."
    exit 1
fi
download_version="$latest_tag"
"""
SURREALRA1N = "https://github.com/pwnerblu/surrealra1n.git"
FOLDER = Path.home() / ".local" / "share" / "ioskit" / "surrealra1n"
SCRIPT = FOLDER / "surrealra1n.sh"


def pin_beta(text):
    if PALERA1N_ASK not in text:
        return None
    return text.replace(PALERA1N_ASK, PALERA1N_PIN)


class Jailbreaks:
    def __init__(self, console, programs):
        self.console = console
        self.programs = programs

    def installed(self, name):
        if name == "surrealra1n":
            return SCRIPT.exists()
        return bool(self.programs.find(name))

    def install(self, name):
        if name == "checkra1n":
            return self.checkra1n()
        if name == "palera1n":
            return self.palera1n()
        if name == "surrealra1n":
            return self.surrealra1n()
        self.console.fail(f"there's no backend called {name}")
        return 2

    def checkra1n(self):
        if self.installed("checkra1n"):
            self.console.ok("checkra1n is already installed")
            return 0
        manager = package_manager(self.programs)
        machine = platform.machine().lower()
        arch = CLI_ARCH.get(machine)
        if manager == "pacman":
            return self.checkra1n_aur("checkra1n-cli")
        if arch is None:
            self.console.fail(f"no checkra1n build for {machine}")
            self.console.say(f"look at {CHECKRA1N_PAGE} yourself")
            return 2
        if manager == "apt-get" and arch == "x86_64":
            return self.checkra1n_deb(arch)
        return self.checkra1n_cli(arch)

    def prepared(self):
        curl = self.programs.find("curl")
        wget = self.programs.find("wget")
        if not curl and not wget:
            self.console.fail("installing checkra1n needs curl or wget")
            return None
        prefix = sudo_prefix(self.programs)
        if prefix is None:
            self.console.fail("installing checkra1n needs root or sudo")
            return None
        installer = self.programs.find("install") or "install"
        return curl, wget, prefix, installer

    def checkra1n_deb(self, arch):
        ready = self.prepared()
        if ready is None:
            return 2
        curl, wget, prefix, installer = ready
        gpg = self.programs.find("gpg")
        if not gpg:
            self.console.warn("adding checkra1n's repo needs gpg")
            self.console.say("trying its static CLI build instead")
            return self.checkra1n_cli(arch)

        self.console.say("checkra1n comes from its own apt repo:")
        self.console.rows(
            [
                ("key", f"{CHECKRA1N_KEY} -> {CHECKRA1N_GPG}"),
                ("repo", f"{CHECKRA1N_REPO} -> {CHECKRA1N_LIST}"),
                ("install", "apt-get update, then apt-get install checkra1n"),
            ],
            label_width=8,
        )
        self.console.blank()
        if not self.console.confirm("install"):
            return 1

        temp = Path(tempfile.mkdtemp(prefix="ioskit-"))
        try:
            archive = temp / "archive.key"
            keyring = temp / "checkra1n.gpg"
            listing = temp / "checkra1n.list"
            listing.write_text(
                f"deb [signed-by={CHECKRA1N_GPG}] {CHECKRA1N_REPO} /\n",
                encoding="utf-8",
            )
            if not self.downloaded(archive, CHECKRA1N_KEY, curl, wget, "the key"):
                return 2
            result = self.programs.run(
                [gpg, "--dearmor", "--yes", "-o", str(keyring), str(archive)]
            )
            if result.code != 0 or not keyring.exists():
                self.console.fail(f"couldn't unpack the key (gpg exited with {result.code})")
                message = result.err.strip().splitlines()
                if message:
                    self.console.say(f"  {message[-1]}")
                return 2
            if not self.stepped(
                prefix + [installer, "-D", "-m", "0644", str(keyring), CHECKRA1N_GPG],
                "installing the key",
            ):
                self.console.say("trying the static CLI build instead")
                return self.checkra1n_cli(arch)
            if not self.stepped(
                prefix + [installer, "-D", "-m", "0644", str(listing), CHECKRA1N_LIST],
                "writing the repo list",
            ):
                self.console.say("trying the static CLI build instead")
                return self.checkra1n_cli(arch)
            if not self.stepped(prefix + ["apt-get", "update"], "apt-get update"):
                self.console.say("apt-get update didn't finish; trying the static CLI build")
                return self.checkra1n_cli(arch)
            if not self.stepped(
                prefix + ["apt-get", "install", "-y", "checkra1n"], "apt-get install"
            ):
                self.console.say("the 0.12.4 deb needs libncurses5, which newer distros dropped")
                code = self.checkra1n_cli(arch)
                if code != 0:
                    self.console.say(f"the repo stays at {CHECKRA1N_LIST}; remove it if you like")
                return code
        finally:
            shutil.rmtree(temp, ignore_errors=True)

        if not self.installed("checkra1n"):
            self.console.warn("apt-get finished, but checkra1n isn't on PATH")
            return 2
        self.console.ok("installed checkra1n")
        return 0

    def checkra1n_cli(self, arch):
        ready = self.prepared()
        if ready is None:
            return 2
        curl, wget, prefix, installer = ready
        self.console.say("checkra1n's static CLI build needs no packages:")
        self.console.say(f"  {arch} build, into {CHECKRA1N_BIN}")
        self.console.blank()
        if not self.console.confirm("install"):
            return 1
        temp = Path(tempfile.mkdtemp(prefix="ioskit-"))
        try:
            binary = temp / "checkra1n"
            if not self.downloaded(binary, CHECKRA1N_CLI[arch], curl, wget, f"the {arch} build"):
                self.console.say(f"grab it yourself: {CHECKRA1N_PAGE}")
                return 2
            if not self.stepped(
                prefix + [installer, "-D", "-m", "0755", str(binary), CHECKRA1N_BIN],
                "installing checkra1n",
            ):
                return 2
        finally:
            shutil.rmtree(temp, ignore_errors=True)
        if not self.installed("checkra1n"):
            self.console.warn("checkra1n is installed, but it isn't on PATH")
            return 2
        self.console.ok(f"installed checkra1n in {Path(CHECKRA1N_BIN).parent}")
        return 0

    def downloaded(self, target, url, curl, wget, what):
        if curl:
            fetch = [curl, "-fsSL", "-o", str(target), url]
        else:
            fetch = [wget, "-qO", str(target), url]
        code = self.programs.stream(fetch)
        if code != 0 or not target.exists():
            self.console.fail(f"couldn't download {what}")
            return False
        return True

    def stepped(self, command, what):
        code = self.programs.stream(command)
        if code != 0:
            self.console.fail(f"{what} failed (exit {code})")
            return False
        return True

    def checkra1n_aur(self, package):
        helper = aur_helper(self.programs)
        if not helper:
            arch = CLI_ARCH.get(platform.machine().lower())
            if arch is None:
                self.console.fail(f"{package} lives in the AUR")
                self.console.rows([("install", f"yay -S {package}")], label_width=8)
                return 2
            self.console.warn("no AUR helper found; using checkra1n's static CLI build")
            return self.checkra1n_cli(arch)
        if is_root():
            self.console.warn("run the AUR step as your user, not root")
            return 2
        command = [helper, "-S", "--needed", "--noconfirm", package]
        self.console.say(f"install {package} with: {' '.join(command)}")
        if not self.console.confirm("install"):
            return 1
        code = self.programs.stream(command)
        if code != 0:
            arch = CLI_ARCH.get(platform.machine().lower())
            if arch is None:
                self.console.fail(f"{helper} exited with {code}")
                return 2
            self.console.warn(f"{helper} exited with {code}; using checkra1n's static CLI build")
            return self.checkra1n_cli(arch)
        self.console.ok(f"installed {package}")
        return 0

    def palera1n(self):
        curl = self.programs.find("curl")
        shell = self.programs.find("sh")
        if not curl or not shell:
            self.console.fail("installing palera1n needs curl and sh")
            return 2
        self.console.say("ioskit installs the newest build, the beta when GitHub has one")
        self.console.say("answer its questions, then run palera1n in the shell it leaves open")
        if not self.console.confirm("install"):
            return 1
        fetched = self.programs.run([curl, "-fsSL", PALERA1N])
        if fetched.code != 0 or not fetched.out.strip():
            self.console.fail(f"couldn't download {PALERA1N}")
            return 2
        script = pin_beta(fetched.out)
        if script is None:
            self.console.fail("palera1n's installer changed; ioskit won't guess the build")
            self.console.say(f"read it first: {PALERA1N}")
            return 2
        code = self.programs.stream([shell, "-c", script])
        if code != 0:
            self.console.fail(f"palera1n's installer exited with {code}")
            return 2
        self.console.ok("installed palera1n")
        return 0

    def surrealra1n(self):
        git = self.programs.find("git")
        if not git:
            self.console.fail("installing surrealra1n needs git")
            return 2
        if SCRIPT.exists():
            self.console.ok(f"surrealra1n is already in {FOLDER}")
            return 0
        if FOLDER.exists():
            self.console.fail(f"{FOLDER} is there, but surrealra1n.sh isn't")
            return 2
        self.console.say(f"clone {SURREALRA1N}")
        self.console.say(f"into {FOLDER}")
        if not self.console.confirm("install"):
            return 1
        FOLDER.parent.mkdir(parents=True, exist_ok=True)
        code = self.programs.stream([git, "clone", "--depth", "1", SURREALRA1N, str(FOLDER)])
        if code != 0:
            self.console.fail(f"git exited with {code}")
            return 2
        if SCRIPT.exists():
            try:
                SCRIPT.chmod(0o755)
            except OSError:
                pass
        self.console.ok(f"installed surrealra1n in {FOLDER}")
        return 0

    def run(self, name):
        if name not in NAMES:
            self.console.fail(f"there's no backend called {name}")
            return 2
        if not self.installed(name):
            self.console.warn(f"{name} isn't installed yet")
            if not self.console.interactive():
                self.console.say(f"run: {launcher()} install {name}")
                return 2
            self.console.say("installing it first, then starting it")
            code = self.install(name)
            if code != 0 or not self.installed(name):
                return code or 2
            self.console.blank()
        if name == "surrealra1n":
            return self.surreal_run()
        return self.binary(name)

    def binary(self, name):
        executable = self.programs.find(name)
        if not executable:
            self.console.fail(f"{name} isn't installed")
            self.console.say(f"run: {launcher()} install {name}")
            return 2
        command = [executable]
        if name == "checkra1n" and not is_root():
            sudo = self.programs.find("sudo")
            if not sudo:
                self.console.fail("checkra1n needs root and sudo is missing")
                return 2
            command.insert(0, sudo)
        if name == "palera1n":
            command.append("-l")
            if not is_root():
                sudo = self.programs.find("sudo")
                if sudo:
                    command.insert(0, sudo)
                else:
                    self.console.warn("palera1n needs root; run it with sudo")
            self.console.blank()
            self.console.say("palera1n wants usbmuxd in the foreground:")
            self.console.say("  sudo systemctl stop usbmuxd")
            self.console.say("  sudo usbmuxd -f -p    (in another terminal)")
        self.console.say(f"launch: {' '.join(command)}")
        if not self.console.confirm("launch"):
            return 1
        code = self.programs.stream(command)
        return 0 if code == 0 else 2

    def surreal_run(self):
        if not SCRIPT.exists():
            self.console.fail("surrealra1n isn't installed")
            self.console.say(f"run: {launcher()} install surrealra1n")
            return 2
        shell = self.programs.find("bash") or self.programs.find("sh")
        if not shell:
            self.console.fail("launching surrealra1n needs bash or sh")
            return 2
        if is_root():
            self.console.fail("run surrealra1n as your user, not root")
            return 2
        try:
            SCRIPT.chmod(0o755)
        except OSError as exc:
            self.console.warn(f"couldn't make {SCRIPT.name} readable: {exc}")
        self.console.say(f"launch: {shell} {SCRIPT}")
        if not self.console.confirm("launch"):
            return 1
        self.console.warn("surrealra1n can change the iOS version; read its menu before you go on")
        code = self.programs.stream([shell, str(SCRIPT)], cwd=str(FOLDER))
        return 0 if code == 0 else 2
