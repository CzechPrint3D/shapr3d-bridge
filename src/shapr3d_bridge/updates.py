"""Newer versions of the bridge.

At most once a day the server asks GitHub for the number of the newest release and remembers it. The request says nothing about the user, the computer or the
designs. `shapr3d-bridge update off` stops it. Nothing is ever installed without the user.
"""
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path

from . import __version__, app

REPOSITORY = "CzechPrint3D/shapr3d-bridge"
RELEASES = f"https://github.com/{REPOSITORY}/releases"
DAY = 24 * 3600


def number(version):
    return tuple(map(int, version.split(".")))


def _memory():
    return app._private_folder() / "update.json"


def _switch():
    """A file that turns the daily question off. Not among the caches, macOS may empty those."""
    folder = Path.home() / "Library/Application Support" if app.MAC else Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config")
    return folder / "shapr3d-bridge" / "no-update-check"


def allowed():
    return not _switch().exists()


def allow(on):
    if on:
        _switch().unlink(missing_ok=True)
    else:
        _switch().parent.mkdir(parents=True, exist_ok=True)
        _switch().write_text("shapr3d-bridge update on: ask GitHub once a day for a newer version again\n", encoding="utf-8")


def newest_release(timeout=20):
    """(version, what is new) of the newest release on GitHub."""
    import urllib.request
    request = urllib.request.Request(f"https://api.github.com/repos/{REPOSITORY}/releases/latest", headers={"User-Agent": "shapr3d-bridge"})
    with urllib.request.urlopen(request, timeout=timeout) as r:
        release = json.loads(r.read(1_000_000))
    tag = release["tag_name"]
    if not re.fullmatch(r"v\d{1,4}\.\d{1,4}\.\d{1,4}", tag):  # it becomes part of a command
        raise ValueError(f"unexpected version {tag[:40]!r}")
    news = re.search(r"^#+ *what(?:'s| is) new\b[^\n]*\n(.*?)(?=^#|\Z)", (release.get("body") or "").replace("\r", ""), re.S | re.M | re.I)
    return tag[1:], "".join(c for c in news[1].strip() if c.isprintable() or c == "\n")[:1000] if news else ""


def _remember(found):
    """Returns False where nothing can be written, for example in a sandbox."""
    try:
        _memory().parent.mkdir(parents=True, exist_ok=True)
        part = _memory().with_suffix(f".{os.getpid()}")
        part.write_text(json.dumps(found), encoding="utf-8")
        part.replace(_memory())
        return True
    except OSError:
        return False


def check(timeout=5):
    """Ask GitHub now and remember the answer. Returns False without an answer; then the next question is allowed in an hour."""
    if not _remember({**_remembered(), "checked": time.time() - DAY + 3600}):  # noted before asking: where it cannot be noted, it would be asked again and again
        return False
    try:
        version, news = newest_release(timeout)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):  # offline, a firewall, or an unexpected answer
        return False
    return _remember({"checked": time.time(), "newest": version, "news": news})


def check_in_background():
    """Ask once a day, without holding anything up."""
    last = _remembered().get("checked", 0)
    if allowed() and not 0 <= time.time() - last < DAY and not any(t.name == "update check" for t in threading.enumerate()):
        threading.Thread(target=check, name="update check", daemon=True).start()


def _remembered():
    try:
        v = json.loads(_memory().read_text(encoding="utf-8"))
        return {"checked": float(v["checked"]), **({"newest": v["newest"], "news": str(v.get("news", ""))[:1000]} if re.fullmatch(r"\d+\.\d+\.\d+", v.get("newest", "")) else {})}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def installed():
    """The version on the disk. It is newer than the running one after an update, until the agent is restarted."""
    try:
        version = importlib.metadata.version("shapr3d-bridge")
        return version if re.fullmatch(r"\d+\.\d+\.\d+", version) else __version__
    except importlib.metadata.PackageNotFoundError:  # started from the source
        return __version__


def available():
    """The newer version known from the last question, or None. Opens no connection."""
    newest = _remembered().get("newest") if allowed() else None
    return newest if newest and number(newest) > max(number(__version__), number(installed())) else None


def notice():
    """What an agent should know and do about updates, or None."""
    if number(installed()) > number(__version__):
        return {"installed": installed(), "running": __version__, "what_to_do": "The new version is installed, but this session still runs the old one. Tell the user to "
                                                                                 "restart the agent (Claude Desktop: quit it completely)."}
    new = available()
    if not new:
        return None
    return {"newest": new, "installed": __version__, **({"what_is_new": news} if (news := _remembered().get("news")) else {}), "all_changes": f"{RELEASES}/tag/v{new}",
            "what_to_do": "Tell the user once in this conversation that a newer version of the bridge is out and what it brings. Only if they agree, call shapr3d_update."}


# --- installing ---
def _receipt():
    """What uv noted about this installation, or None when the bridge was not installed with `uv tool install`."""
    try:
        return tomllib.loads((Path(sys.prefix) / "uv-receipt.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _environment():
    """The environment for uv: the same place this installation is in, and the usual folders of programs, which agents with a window do not know."""
    folders = [Path.home() / ".local/bin", Path.home() / ".cargo/bin", "/opt/homebrew/bin", "/usr/local/bin"]
    env = {**os.environ, "PATH": os.pathsep.join([os.environ.get("PATH", ""), *map(str, folders)])}
    env.pop("VIRTUAL_ENV", None)
    receipt = _receipt()
    if receipt:
        env["UV_TOOL_DIR"] = str(Path(sys.prefix).parent)
        commands = [e.get("install-path") for e in receipt.get("tool", {}).get("entrypoints", []) if isinstance(e, dict)]
        if commands and commands[0]:
            env["UV_TOOL_BIN_DIR"] = str(Path(commands[0]).parent)
    return env


def command(version):
    return ["uv", "tool", "install", "--force", f"git+https://github.com/{REPOSITORY}@v{version}"]


def by_hand(version):
    """Why the bridge cannot install this version itself and what the user does instead, or None when it can."""
    line = " ".join(command(version))
    if not _receipt() and os.environ.get("CLAUDE_PLUGIN_ROOT"):
        return ("The bridge runs as a plugin of Claude Code here. Run:\n\n  claude plugin marketplace update shapr3d-bridge\n  claude plugin update shapr3d@shapr3d-bridge\n\n"
                "or use /plugin in Claude Code, then start a new session.")
    if app.WINDOWS:  # Windows cannot replace a program that is running
        return ("Windows cannot replace a program that is running. Quit all agents that use the bridge first (one that still runs makes the installation fail half way), "
                f"then run in a terminal:\n\n  {line}\n  shapr3d-bridge setup")
    if not _receipt():
        return f"The bridge was not installed with uv here, so update it the way you installed it. With uv it is:\n\n  {line}\n  shapr3d-bridge setup"
    if not shutil.which("uv", path=_environment()["PATH"]):
        return f"The program uv was not found. Install it (https://docs.astral.sh/uv), then run in a terminal:\n\n  {line}\n  shapr3d-bridge setup"
    return None


def install(version, show=False):
    """Install a version over this one. Returns what went wrong, or None. show: uv writes to the terminal."""
    env = _environment()
    try:
        r = subprocess.run([shutil.which("uv", path=env["PATH"]), *command(version)[1:]], env=env, stdin=subprocess.DEVNULL, timeout=1200,
                           **({} if show else {"capture_output": True, "text": True, "errors": "replace"}))
    except subprocess.TimeoutExpired:
        return "uv did not finish in 20 minutes"
    if r.returncode:
        return "uv could not install it" + ("" if show else f": {(r.stderr or r.stdout).strip()[-600:]}")
    return None


def update():
    """Tool shapr3d_update: install the newest version after the user agreed. Returns a text for the agent."""
    try:
        new, news = newest_release()
    except (OSError, ValueError, KeyError) as e:
        raise RuntimeError(f"the newest version could not be found out: {e}. See {RELEASES}") from None
    if number(installed()) > number(__version__) and number(new) <= number(installed()):
        return f"{installed()} is already installed. Tell the user to restart the agent; until then this session runs {__version__}."
    if number(new) <= number(__version__):
        return f"{__version__} is the newest version, there is nothing to install."
    manual = by_hand(new)
    if manual:
        return f"Version {new} is out, this is {__version__}. The user has to install it. Tell them:\n\n{manual}"
    problem = install(new)
    if problem:
        raise RuntimeError(f"{problem}. The user can try it in a terminal: {' '.join(command(new))}")
    return (f"Version {new} is installed (it was {__version__})." + (f" What is new:\n{news}\n" if news else "") + "\nTell the user to restart the agent now (Claude Desktop: quit it "
            "completely); until then this session runs the old version. If shapr3d_status then says that the helper is outdated, call shapr3d_setup.")
