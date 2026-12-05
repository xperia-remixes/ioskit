from pathlib import Path

from .installer import is_root
from .ui import launcher

NAMES = ("checkra1n", "palera1n", "surrealra1n")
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

    def helper(self):
        for name in ("yay", "paru"):
            executable = self.programs.find(name)
            if executable:
                return executable
        return None

    def installed(self, name):
        if name == "surrealra1n":
            return SCRIPT.exists()
        return bool(self.programs.find(name))

    def install(self, name):
        if name == "checkra1n":
            return self.aur("checkra1n-cli")
        if name == "palera1n":
            return self.palera1n()
        if name == "surrealra1n":
            return self.surrealra1n()
        self.console.fail(f"there's no backend called {name}")
        return 2

    def aur(self, package):
        helper = self.helper()
        if not helper:
            self.console.fail(f"{package} lives in the AUR")
            self.console.rows([("install", f"yay -S {package}")], label_width=8)
            return 2
        if is_root():
            self.console.warn("run the AUR step as your user, not root")
            return 2
        command = [helper, "-S", "--needed", "--noconfirm", package]
        self.console.say(f"install {package} with: {' '.join(command)}")
        if not self.console.confirm("install"):
            return 1
        code = self.programs.stream(command)
        if code != 0:
            self.console.fail(f"{helper} exited with {code}")
            return 2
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
