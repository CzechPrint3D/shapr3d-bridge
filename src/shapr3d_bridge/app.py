"""Control the Shapr3D app on macOS and Windows.

Shapr3D has no API. On macOS files are handed over through the system (`open`), dialogs, menus and screenshots go through
"Bridge Helper for Shapr3D.app", the only holder of the Accessibility and Screen Recording permissions. Everything happens in the
background, only a menu action (export, undo…) brings Shapr3D forward for about a second, because it disables its menus otherwise.

On Windows the same steps go through helper/windows_helper.ps1 (UI Automation, no permissions needed). Files are imported through the menu of
Shapr3D and its file dialog.
"""
import contextlib
import filecmp
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import uuid
from pathlib import Path

from . import TEMPORARY, units

MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"
SHAPR3D = "com.shapr3d.shapr"
WINDOWS_APP = "Shapr3D.Shapr3D_dvv5p1vgwv6mp!App"  # the Store package of Shapr3D
WINDOWS_HELPER = Path(__file__).parent / "helper" / "windows_helper.ps1"
HELPER_ID = "io.github.shapr3d-bridge.helper"
HELPER_NAME = "Bridge Helper for Shapr3D.app"
BUNDLED_HELPER = Path(__file__).parent / "helper" / HELPER_NAME
HELPER = Path.home() / "Applications" / HELPER_NAME  # a fixed, visible place: the permissions belong to this copy
OPENABLE = {".shapr", ".step", ".stp", ".iges", ".igs", ".stl", ".3mf", ".x_t", ".x_b", ".xmt_txt", ".xmt_bin", ".dxf", ".dwg", ".dxb",
            ".sldprt", ".sldasm", ".prt", ".par", ".psm", ".asm", ".jt", ".catpart", ".catproduct"}
EXPORTS = {"step": ".step", "shapr": ".shapr", "stl": ".stl", "3mf": ".3mf", "iges": ".igs", "parasolid": ".x_t", "obj": ".obj",
           "glb": ".glb", "usdz": ".usdz", "svg": ".svg", "pdf": ".pdf"}  # JT is missing on purpose: Enterprise plan only
PAGES = {"accessibility": "Privacy_Accessibility", "screen_recording": "Privacy_ScreenCapture"}
PERMISSION_HELP = ("In System Settings > Privacy & Security, turn on \"Bridge Helper for Shapr3D\" under Accessibility (on macOS 27: Device Control and "
                   "Data Access; needed for import and export) and under Screen Recording (needed only for screenshots). If it is not listed, add it with + from the Applications folder in "
                   "your home folder. If it is listed and on but still refused, remove it with - and add it again.")


TESTED_VERSION = (26, 231)  # newest Shapr3D this version was tested with


class BridgeError(RuntimeError):
    def __init__(self, message, code="error"):
        super().__init__(message)
        self.code = code


def _mac_only():
    if not MAC:
        raise BridgeError("this is needed on macOS only")


def _app_control():
    if not (MAC or WINDOWS):
        raise BridgeError("controlling the app works on macOS and Windows only; reading .shapr files and modelling to STEP work here too")


def _private_folder():
    return Path.home() / "Library/Caches/shapr3d-bridge" if MAC else Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "shapr3d-bridge"


def _lock(f):
    try:
        if WINDOWS:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


_alone = False  # whether this process holds the lock, so no other agent is in the middle of something


@contextlib.contextmanager
def exclusive(wait=120):
    """One agent at a time: the clicks of two of them would mix in the one Shapr3D window. The system frees the lock even after a crash."""
    global _alone
    f = None
    try:
        _private_folder().mkdir(parents=True, exist_ok=True)
        f = open(_private_folder() / "lock", "a+")
    except OSError:  # an agent in a sandbox may not write there; it works without the lock
        pass
    try:
        end = time.time() + wait
        while f and not _lock(f):
            if time.time() > end:
                raise BridgeError(f"another agent is working with Shapr3D and did not finish in {wait} s; try again later", "busy")
            time.sleep(0.3)
        _alone = f is not None
        yield
    finally:
        _alone = False
        if f:
            f.close()


# --- helper ---
def helper_current():
    rel = Path("Contents/MacOS/helper")
    return (HELPER / rel).is_file() and filecmp.cmp(HELPER / rel, BUNDLED_HELPER / rel, shallow=False)


def install_helper():
    """Copy the helper to ~/Applications. Returns True when it was new or changed, so macOS needs the permissions again."""
    _mac_only()
    if helper_current():
        return False
    replaced = HELPER.exists()
    if replaced:
        shutil.rmtree(HELPER)
    HELPER.parent.mkdir(exist_ok=True)
    shutil.copytree(BUNDLED_HELPER, HELPER, symlinks=True)
    if replaced:
        forget_permissions()
    return True


def forget_permissions():
    """Drop the helper's own permission entries. Entries of an older build look enabled in System Settings but do not work."""
    for service in ("Accessibility", "ScreenCapture"):
        subprocess.run(["/usr/bin/tccutil", "reset", service, HELPER_ID], capture_output=True)


def uninstall_helper():
    shutil.rmtree(_private_folder(), ignore_errors=True)
    if MAC and HELPER.exists():
        forget_permissions()
        shutil.rmtree(HELPER)
        return True
    return False


SCRIPTS_BLOCKED = ("this Windows does not let the bridge run its PowerShell helper, probably because of a company policy or an antivirus, so it cannot control "
                   "Shapr3D. Reading .shapr files, modelling and measuring still work. Nothing is wrong with Shapr3D; only the administrator of this computer can "
                   "allow the script (windows_helper.ps1 in the folder of the bridge)")


def _run_windows_helper(request, limit):
    with tempfile.TemporaryDirectory(prefix=TEMPORARY) as d:
        todo, result = Path(d) / "steps.json", Path(d) / "result.json"
        todo.write_text(json.dumps([request], ensure_ascii=False), encoding="utf-8")
        root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        shell = root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        try:  # Bypass applies to this one process only; no window, no profile
            r = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(WINDOWS_HELPER),
                                "-In", str(todo), "-Out", str(result)], capture_output=True, text=True, timeout=limit,
                               errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise BridgeError(f"the helper did not answer in {limit} s") from None
        except OSError as e:  # powershell.exe itself is missing or forbidden
            raise BridgeError(f"{SCRIPTS_BLOCKED} ({e.strerror})", "scripts_blocked") from None
        if not result.exists():
            why = (r.stderr or r.stdout).strip()
            if re.search("PSSecurityException|UnauthorizedAccess|ScriptContainedMaliciousContent", "".join(why.split())):  # ids, the same in every language
                raise BridgeError(SCRIPTS_BLOCKED, "scripts_blocked")
            raise BridgeError(f"the helper returned nothing: {why[-600:]}")
        v = json.loads(result.read_text(encoding="utf-8"))
        if v.get("code") == "scripts_blocked":
            raise BridgeError(SCRIPTS_BLOCKED, "scripts_blocked")
        return v


def _run_helper(request, limit=60):
    _app_control()
    if WINDOWS:
        return _run_windows_helper(request, limit)
    if not HELPER.exists():
        raise BridgeError("the helper app is not installed yet; run the setup (tool shapr3d_setup or `shapr3d-bridge setup`)", "no_helper")
    with tempfile.TemporaryDirectory(prefix=TEMPORARY) as d:
        todo, result = Path(d) / "steps.json", Path(d) / "result.json"
        todo.write_text(json.dumps([request], ensure_ascii=False), encoding="utf-8")
        try:  # started through `open` the helper is responsible for itself, so its own permissions count, not those of the agent
            subprocess.run(["/usr/bin/open", "-g", "-n", "-W", "-a", str(HELPER), "--args", "--in", str(todo), "--out", str(result)],
                           check=True, capture_output=True, text=True, timeout=limit)
        except subprocess.TimeoutExpired:
            raise BridgeError(f"the helper did not answer in {limit} s") from None
        except subprocess.CalledProcessError as e:
            # `open -W` also fails when the helper is done before `open` starts to wait for it; then the result is there
            end = time.time() + 5
            while not result.exists() and "block on applications" in e.stderr and time.time() < end:
                time.sleep(0.1)
            if not result.exists():
                raise BridgeError(f"the helper cannot be started: {e.stderr.strip()}") from None
        if not result.exists():
            raise BridgeError("the helper returned nothing")
        return json.loads(result.read_text(encoding="utf-8"))


def _app_runs():
    if WINDOWS:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Shapr3D.exe", "/NH"], capture_output=True, text=True, errors="replace",
                           creationflags=subprocess.CREATE_NO_WINDOW)
        return "Shapr3D.exe" in r.stdout
    return subprocess.run(["/usr/bin/pgrep", "-x", "Shapr3D"], capture_output=True).returncode == 0


def _composed(x):
    """macOS spells accents in file names as letter + accent, others as one character. One spelling everywhere, so names can be compared."""
    if isinstance(x, str):
        return unicodedata.normalize("NFC", x)
    if isinstance(x, list):
        return [_composed(y) for y in x]
    return {k: _composed(y) for k, y in x.items()} if isinstance(x, dict) else x


def step(op, **args):
    """Run one step in the helper; raises BridgeError with the helper's message."""
    for attempt in range(4):
        v = _run_helper({"op": op, **args})
        code = v.get("code")
        if not v.get("error"):
            return _composed(v["steps"][0])
        # Once in a while macOS does not see the running app or its menus for a moment. These errors come before anything is
        # pressed, so it is safe to repeat the step.
        if attempt == 3 or not (code in ("menu_missing", "no_save_panel") or code == "not_running" and _app_runs()):
            break
        time.sleep(0.3)
    hint = " " + PERMISSION_HELP if code in ("no_accessibility", "no_screen_recording") else ""
    raise BridgeError(f"{v['error']}.{hint}", code)


def status():
    if WINDOWS:
        out = {"platform": "windows", "helper": "built in, needs no permissions"}
        out.update(step("status"))
        out["shapr3d_version"] = out.get("shapr3d_version") or "Shapr3D is not installed (it comes from the Microsoft Store)"
        return _with_version_note(out)
    if not MAC:
        return {"platform": sys.platform, "app_control": False}
    out = {"helper": "installed" if helper_current() else "outdated: run the setup" if HELPER.exists() else "not installed: run the setup"}
    if HELPER.exists():
        try:
            out.update(step("status"))
        except BridgeError as e:
            if e.code != "not_running":  # the app was just quitting
                raise
            out["running"] = False
    r = subprocess.run(["/usr/bin/mdfind", f"kMDItemCFBundleIdentifier == '{SHAPR3D}'"], capture_output=True, text=True)
    path = next((x for x in r.stdout.splitlines() if x.endswith(".app")), None) or "/Applications/Shapr3D.app"
    v = subprocess.run(["/usr/bin/plutil", "-extract", "CFBundleShortVersionString", "raw", f"{path}/Contents/Info.plist"], capture_output=True, text=True)
    out["shapr3d_version"] = v.stdout.strip() if v.returncode == 0 else "Shapr3D is not installed"
    return _with_version_note(out)


def newer_than_tested(version):
    m = re.match(r"(\d+)\.(\d+)", version or "")
    return bool(m) and (int(m[1]), int(m[2])) > TESTED_VERSION


def _with_version_note(out):
    if _locked():
        out["locked"] = True
    if newer_than_tested(out["shapr3d_version"]):
        out["note"] = (f"This Shapr3D is newer than the one the bridge was tested with ({TESTED_VERSION[0]}.{TESTED_VERSION[1]}). If something fails, let the user "
                       "run `shapr3d-bridge doctor` and look for an update of the bridge.")
    return out


def request_permissions():
    """Install the helper, let macOS ask, and open the settings page of the first missing permission."""
    if WINDOWS:
        return {"helper": str(WINDOWS_HELPER), "newly_installed": False, "accessibility": True, "screen_recording": True, "ready": True}
    changed = install_helper()
    p = step("request_permissions")
    missing = next((k for k in PAGES if not p[k]), None)
    if missing:
        open_settings(missing)
        subprocess.run(["/usr/bin/open", "-R", str(HELPER)], capture_output=True)
    return {"helper": str(HELPER), "newly_installed": changed, **p, "ready": missing is None}


def open_settings(permission):
    subprocess.run(["/usr/bin/open", f"x-apple.systempreferences:com.apple.preference.security?{PAGES[permission]}"], capture_output=True)


# --- app ---
def _launch(path=None):
    if WINDOWS:  # never with a file: while a tool is in use Shapr3D ignores it without a word
        try:
            os.startfile(f"shell:AppsFolder\\{WINDOWS_APP}")
        except OSError as e:
            raise BridgeError(f"Shapr3D cannot be started: {e}") from None
        return
    r = subprocess.run(["/usr/bin/open", "-g", "-b", SHAPR3D] + ([str(path)] if path else []), capture_output=True, text=True)
    if r.returncode:
        raise BridgeError(f"Shapr3D cannot be started: {r.stderr.strip()}")


def _dialog_text():
    d = step("dialog_text")
    return " ".join(x for x in d["text"] if not x.startswith(("_", "action-button"))) or "a dialog without text", d["buttons"]


def _mark_panel(on):
    """Note that a save panel is ours, from the moment it is asked for until its file name is confirmed. The note outlives a crash."""
    try:
        mark = _private_folder() / "save_panel"
        mark.touch() if on else mark.unlink(missing_ok=True)
    except OSError:  # a sandbox without write access; then the user closes the panel
        pass


def _close_left_panel():
    """Close the save panel of an export that was cut off, for example because the agent was quit. True when it is gone.

    Only a panel that the bridge itself opened within the last hour, and only while no other agent can be exporting."""
    try:
        age = time.time() - (_private_folder() / "save_panel").stat().st_mtime
    except OSError:
        return False
    if not _alone:
        return False
    _mark_panel(False)
    if age > 3600:
        return False
    step("cancel_save")
    end = time.time() + 5
    while step("status").get("dialog") == "save_panel":
        if time.time() > end:
            return False
        time.sleep(0.3)
    return True


def _refuse_open_dialog(s):
    kind = s.get("dialog")
    if kind == "save_panel" and _close_left_panel():
        return
    if kind == "save_panel":
        raise BridgeError("a save panel is already open in Shapr3D; ask the user to finish or cancel it")
    if kind:
        raise BridgeError(f"a dialog is open in Shapr3D ({_dialog_text()[0]}); ask the user to close it")
    if _alone:
        _mark_panel(False)


def _wait_until_ready(p, steps_before, end):
    """The project window appears before a large import is finished; wait for the history step (or at least for the project)."""
    has_step = p.suffix.lower() not in (".shapr", ".dxf", ".dwg", ".dxb")  # these do not add an import step
    end = min(end, time.time() + 20 + p.stat().st_size / 1e6 * 4)
    while time.time() < end:
        if step("status")["project_open"] and (not has_step or _import_steps(p) > steps_before):
            return True
        time.sleep(0.5)
    return False


def _wait_for_project(seconds):
    end = time.time() + seconds
    while time.time() < end:
        if step("status")["project_open"]:
            return True
        time.sleep(0.4)
    return False


def _import_steps(p):
    return sum(f'"{_composed(p.name)}' in x for x in step("labels"))


def open_file(path, into="new"):
    """Open a file in Shapr3D. into: new = always a new project, current = add it to the open project."""
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise BridgeError(f"file not found: {p}")
    if p.suffix.lower() not in OPENABLE:
        raise BridgeError(f"Shapr3D cannot open {p.suffix or 'files without an extension'}")
    if into not in ("new", "current"):
        raise BridgeError("into has to be new or current")
    _app_control()
    _refuse_locked()
    if WINDOWS:
        return _open_windows(p, into)
    s = step("status") if HELPER.exists() else {"accessibility": False}
    if not s["accessibility"]:
        _launch(p)
        return {"opened": str(p), "verified": False,
                "note": "The file was handed to Shapr3D, but without the helper's Accessibility permission the import dialog has to be confirmed by "
                        "hand. Run the setup to automate it."}
    if not s["running"]:
        _launch()
        end = time.time() + 40
        while not (s := step("status")).get("windows"):
            if time.time() > end:
                raise BridgeError("Shapr3D did not start in 40 s")
            time.sleep(0.5)
        time.sleep(3)  # signing in and the dashboard
        s = step("status")
    _refuse_open_dialog(s)
    if s["project_open"]:
        _refuse_unfinished(f"open {p.name}", empty_too=True)
    name = _composed(p.name)
    count = lambda: sum(name in x for x in step("labels"))  # noqa: E731
    before, titles, steps_before = count(), set(s["windows"]), _import_steps(p) if into == "current" else 0
    _launch(p)
    limit = 90 + int(p.stat().st_size / 1e6 * 4)  # large STEP files take longer
    end, chosen, confirmed, quiet, started = time.time() + limit, False, False, 0, time.time()
    while time.time() < end:
        if not chosen and not confirmed and time.time() > started + 12 and _sketching():
            raise BridgeError(UNFINISHED.format(what=f"open {p.name}"), "unfinished")
        kind = step("wait_dialog", timeout=1.0 if not confirmed else 0.3)["dialog"]
        if kind == "import_location":
            if not chosen:
                step("button", name="current_project" if into == "current" else "new_project")
                chosen = True
            time.sleep(0.4)
        elif kind == "import_preferences":
            step("button", name="import")
            confirmed = True
            time.sleep(0.8)
        elif kind:
            raise BridgeError(f"Shapr3D shows a dialog instead of importing: {_dialog_text()[0]}")
        else:
            windows = step("status")["windows"]
            new_title = next((w for w in windows if w not in titles and (w == name or w.startswith(name + " ("))), None)
            if new_title or count() > before:
                out = {"opened": str(p), "verified": True, "into": "current project" if into == "current" and chosen else "new project",
                       "project": new_title or next((w for w in windows if w), name)}
                if not _wait_until_ready(p, steps_before, end):
                    out["note"] = "The project is there, but the import step is not visible yet (still working, or the History panel is closed)."
                return out
            if confirmed:
                quiet += 1
                if quiet > 15 and name in titles:  # a project of the same name was open, so the name proves nothing
                    return {"opened": str(p), "verified": False, "note": "The import was confirmed, but a project of the same name was already open; "
                                                                         "check the result with a screenshot."}
                time.sleep(0.5)
    if not chosen and not confirmed and (state := _tool_state()):  # switched on after the check above
        raise BridgeError((UNFINISHED if state == "unfinished" else EMPTY_TOOL).format(what=f"open {p.name}"), "unfinished")
    raise BridgeError(f"the import of {p.name} could not be verified in {limit} s (dialog confirmed: {'yes' if confirmed else 'no'}). Look at a "
                      "screenshot and do not just repeat it, the part could be imported twice.")


def _start_windows():
    """Start Shapr3D and wait for its menu bar (dashboard or project)."""
    _launch()
    end = time.time() + 60
    while not step("status").get("language"):
        if time.time() > end:
            raise BridgeError("Shapr3D did not start in 60 s")
        time.sleep(0.5)
    time.sleep(2)  # signing in and the dashboard
    return step("status")


def _close_project_windows():
    """Back to the dashboard: on Windows a new project from a file is created there. Shapr3D saves projects by itself; anything it asks
    is left to the user."""
    step("menu", action="close_project")
    end = time.time() + 15
    while time.time() < end:
        s = step("status")
        if s.get("dialog"):
            raise BridgeError(f"Shapr3D asks something before it closes the project ({_dialog_text()[0]}); answer it in the app, nothing was chosen")
        if not s["project_open"]:
            return
        time.sleep(0.4)
    raise BridgeError("the open project did not close in 15 s; look at a screenshot")


def _open_windows(p, into):
    s = step("status")
    if not s["running"]:
        s = _start_windows()
    if s.get("minimized"):
        raise BridgeError("the Shapr3D window is minimized and Windows pauses it; restore the window first", "minimized")
    _refuse_open_dialog(s)
    if s["project_open"]:
        _refuse_unfinished(f"open {p.name}")
    note = None
    if into == "current" and not s["project_open"]:
        into, note = "new", "No project was open, so the file was opened as a new project."
    if into == "new" and s["project_open"]:
        _close_project_windows()
    steps_before = _import_steps(p) if into == "current" else 0
    step("menu", action="import_file" if into == "current" else "import_new")
    end = time.time() + 20
    while (kind := step("wait_dialog", timeout=2.0)["dialog"]) != "open_panel":
        if kind:
            raise BridgeError(f"Shapr3D shows a dialog instead of the file dialog: {_dialog_text()[0]}")
        if time.time() > end:
            raise BridgeError("the file dialog of Shapr3D did not open in 20 s; look at a screenshot")
    try:
        step("open_file", path=str(p))
    except BridgeError:
        step("cancel_save")
        raise
    limit = 90 + int(p.stat().st_size / 1e6 * 4)  # large STEP files take longer
    end, confirmed, has_step = time.time() + limit, False, p.suffix.lower() not in (".shapr", ".dxf", ".dwg", ".dxb")
    while time.time() < end:
        kind = step("wait_dialog", timeout=1.0 if not confirmed else 0.3)["dialog"]
        if kind == "import_preferences":
            step("button", name="import")
            confirmed = True
            time.sleep(0.8)
        elif kind == "open_panel":  # it refused the file, or is still busy with it
            time.sleep(0.5)
        elif kind:
            raise BridgeError(f"Shapr3D shows a dialog instead of importing: {_dialog_text()[0]}")
        else:
            now = step("status")
            if now["project_open"] and (_import_steps(p) > steps_before if has_step else into == "new" or confirmed):
                out = {"opened": str(p), "verified": True, "into": "current project" if into == "current" else "new project",
                       "project": next((w for w in now["windows"] if w), _composed(p.name))}
                return {**out, **({"note": note} if note else {})}
            time.sleep(0.5)
    raise BridgeError(f"the import of {p.name} could not be verified in {limit} s (dialog confirmed: {'yes' if confirmed else 'no'}). Look at a "
                      "screenshot and do not just repeat it, the part could be imported twice.")


def _wait_for_file(folder, token, timeout):
    """The exported file in its own folder, once its size stopped changing. The dialog may add the extension of its file type (.iges for .igs)."""
    start, sizes = time.time(), {}
    while time.time() - start < timeout:
        for f in folder.glob(token + "*"):
            try:
                now = f.stat().st_size
            except OSError:
                continue
            if now and sizes.get(f) == now:
                return f
            sizes[f] = now
        time.sleep(0.4)
    return None


UNFINISHED = ("Shapr3D did not {what}: a sketch or tool is still in use there. Nothing was changed, so the work in it is safe. Ask the user to "
              "finish it (Return) or cancel it (Esc) in Shapr3D, then try again")
EMPTY_TOOL = ("Shapr3D did not {what}: a tool is switched on there and waits for a selection. Nothing was changed. Ask the user to press Esc in Shapr3D, "
              "then try again")


def _mac_words(**keys):
    """Words of the Mac app in its own language: the key in its translations -> the text; English if they cannot be read."""
    try:
        own = f"/Applications/Shapr3D.app/Contents/Resources/{step('status').get('language') or 'en'}.lproj/Localizable.strings"
        r = subprocess.run(["/usr/bin/plutil", "-convert", "xml1", "-o", "-", own], capture_output=True, timeout=20)
        table = plistlib.loads(r.stdout) if r.returncode == 0 else {}
    except (subprocess.TimeoutExpired, plistlib.InvalidFileException, ValueError):
        table = {}
    return [table.get(key.replace("__", ".")) or english for key, english in keys.items()]


def _sketching():
    """Whether the sketch tools are on (Mac)."""
    return _mac_words(Overlay__SketchingSubMenu__exitSketching="Exit Sketching")[0] in labels()


def _tool_state():
    """unfinished = a tool waits for Done or Cancel, for example an extrusion with a new length that is not confirmed yet. empty = a tool was only
    switched on and nothing is selected for it (Mac): there is no work in it, but Shapr3D ignores imports and undo without a word. Otherwise None."""
    if WINDOWS:
        return "unfinished" if step("tool_in_use")["tool_in_use"] else None
    seen = labels()
    cancel, done = (word in seen for word in _mac_words(General__cancel="Cancel", General__done="Done"))
    return "unfinished" if cancel and done else "empty" if cancel else None


def _locked():
    """Whether the screen of the Mac is locked, or another user is at it. macOS then gives no pictures of windows and Shapr3D disables its menus."""
    if not MAC:
        return False
    try:
        r = subprocess.run(["/usr/sbin/ioreg", "-n", "Root", "-d1", "-a"], capture_output=True, timeout=10)
        mine = [u for u in plistlib.loads(r.stdout).get("IOConsoleUsers") or [] if u.get("kCGSSessionUserIDKey") == os.getuid()]
    except (subprocess.TimeoutExpired, plistlib.InvalidFileException, ValueError, OSError):
        return False
    return bool(mine) and all(u.get("CGSSessionScreenIsLocked") or not u.get("kCGSSessionOnConsoleKey", True) for u in mine)


def _refuse_locked():
    if _locked():
        raise BridgeError("the Mac is locked, and then Shapr3D cannot be controlled. Nothing was changed. Ask the user to unlock it, then try again. Reading .shapr "
                          "files, modelling and measuring work meanwhile", "locked")


def _since_last_key():
    """Seconds since a key was last pressed on this Mac. It needs no permission and does not tell which key."""
    try:
        import ctypes
        ask = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics").CGEventSourceSecondsSinceLastEventType
    except (OSError, AttributeError):
        return 3600.0
    ask.restype, ask.argtypes = ctypes.c_double, [ctypes.c_int32, ctypes.c_uint32]
    return ask(1, 10)  # the state of the hardware, key down


def _wait_for_typing(what, wait=30):
    """Shapr3D comes forward for a menu, and a key pressed at that moment would start a tool in it. So wait until the user stops typing."""
    start = time.time()
    while MAC and _since_last_key() < (1.2 if time.time() - start < wait / 3 else 0.7):
        if time.time() - start > wait:
            raise BridgeError(f"the user is typing, and Shapr3D would catch the keys while it is in front. Nothing was changed. Ask the user not to type for a "
                              f"few seconds, then {what} again", "typing")
        time.sleep(0.1)


def _refuse_unfinished(what, empty_too=False):
    """Before anything is pressed: Shapr3D leaves an unfinished tool without asking. On Windows its values are lost, on the Mac they are confirmed.
    empty_too: refuse also with a tool that was only switched on. Returns the state of the tools."""
    end = time.time() + 2  # on Windows the back button can be off for a moment while the app works
    while (state := _tool_state()) == "unfinished" or empty_too and state:
        if time.time() > end:
            raise BridgeError((UNFINISHED if state == "unfinished" else EMPTY_TOOL).format(what=what), "unfinished")
        time.sleep(0.4)
    return state


def _note_caught_key(out, before, started):
    """Shapr3D is in front for about a second. A key pressed in that second can switch a tool on there: say so, because the user does not see why."""
    if MAC and not before and _since_last_key() < time.time() - started and _tool_state():
        out["note"] = ("this worked, but a key pressed meanwhile switched a tool on in Shapr3D. Nothing in the project was changed by it. Ask the user to press "
                       "Esc in Shapr3D before the next step")
    return out


def _find_saved(token, timeout):
    """Find the exported file. The system panel picks the folder (the last one used), the name is unique."""
    folders = [Path.home() / x for x in ("Downloads", "Desktop", "Documents")]
    start, sizes, denied = time.time(), {}, set()
    while time.time() - start < timeout:
        found = []
        for f in folders:
            try:
                found += [x for x in f.iterdir() if x.name.startswith(token)]
            except PermissionError:
                denied.add(f.name)
            except OSError:
                pass
        if not found and time.time() - start > 4:
            r = subprocess.run(["/usr/bin/mdfind", "-name", token], capture_output=True, text=True)
            found = [Path(x) for x in r.stdout.splitlines() if Path(x).is_file()]
        for x in found:
            size = x.stat().st_size
            if size and sizes.get(x) == size:  # the size stopped changing
                return x, denied
            sizes[x] = size
        time.sleep(0.4)
    return None, denied


def _press_export(fmt):
    """Shapr3D enables its menus only in front. A user who clicks elsewhere at that moment takes the focus back: nothing was pressed, so try again."""
    for attempt in range(4):
        _wait_for_typing("export")
        try:
            return step("menu", action=f"export_{fmt}")
        except BridgeError as e:
            if e.code != "menu_disabled":
                raise
            if MAC and attempt == 2 and _sketching():
                raise BridgeError(UNFINISHED.format(what="export"), "unfinished") from None
            if attempt == 3:
                raise BridgeError("Shapr3D does not offer this export now. Either the project has nothing to export in this format, or a tool is still in use in "
                                  "Shapr3D (finish it with Return or cancel it with Esc), or another app kept the focus: ask the user not to click or type for a "
                                  "few seconds and try again", e.code) from None
        time.sleep(1)


def export(fmt, output, overwrite=False, timeout=120):
    """Export the open project to a file."""
    fmt = fmt.lower().lstrip(".")
    if fmt not in EXPORTS:
        raise BridgeError(f"the format has to be one of: {', '.join(EXPORTS)}")
    ext, p = EXPORTS[fmt], Path(output).expanduser()
    if p.suffix.lower() != ext and not (fmt == "step" and p.suffix.lower() == ".stp"):
        p = p.with_name(p.name + ext)
    if p.exists() and not overwrite:
        raise BridgeError(f"{p} already exists; choose another name or pass overwrite=true")
    _refuse_locked()
    s = step("status")
    if not s["running"]:
        raise BridgeError("Shapr3D is not running")
    if not s["accessibility"]:
        raise BridgeError(f"the helper does not have the Accessibility permission. {PERMISSION_HELP}", "no_accessibility")
    _refuse_open_dialog(s)
    if not s["project_open"] and not _wait_for_project(3):
        raise BridgeError("no project is open in Shapr3D, there is nothing to export")
    before, begun = _refuse_unfinished("export"), time.time()
    _mark_panel(True)
    try:
        _press_export(fmt)
    except BridgeError:  # nothing was pressed
        _mark_panel(False)
        raise
    started, again = time.time(), False
    end = started + 60  # large projects take a while to prepare
    while (kind := step("wait_dialog", timeout=3.0)["dialog"]) != "save_panel":
        if kind:
            _mark_panel(False)
            message, buttons = _dialog_text()
            closed = len(buttons) == 1
            if closed:  # a plain message caused by this export: clean up after ourselves
                try:
                    step("button", name="ok")
                except BridgeError:
                    closed = False
            raise BridgeError(f"the export is not possible, Shapr3D says: {message}" + ("" if closed else " Close the dialog in the app."))
        if not again and time.time() > started + 25:  # rarely Shapr3D ignores the command right after a project was opened
            _press_export(fmt)
            again = True
        if time.time() > end:
            raise BridgeError("the save panel did not open in 60 s; look at a screenshot")
    token = f"shapr3d-bridge-{uuid.uuid4().hex[:10]}"
    with tempfile.TemporaryDirectory(prefix=TEMPORARY, ignore_cleanup_errors=True) as folder:
        try:  # on Windows the dialog takes a full path: a new, empty folder, so it never asks to replace a file
            saved = step("save", path=str(Path(folder) / (token + ext))) if WINDOWS else step("save", name=token + ext)
        except BridgeError:
            step("cancel_save")
            raise
        finally:
            _mark_panel(False)
        if again and step("wait_dialog", timeout=3.0)["dialog"] == "save_panel":  # it was only slow and now asks a second time
            step("cancel_save")
        found, denied = (_wait_for_file(Path(folder), token, timeout), set()) if WINDOWS else _find_saved(token, timeout)
        if WINDOWS and not found and (kind := step("status").get("dialog")):
            if kind != "save_panel":
                raise BridgeError(f"the export did not finish, Shapr3D says: {_dialog_text()[0]}")
            step("cancel_save")
            raise BridgeError("the save dialog did not take the file name; it was cancelled")
        if not found:
            hint = (f" The agent is not allowed to read {', '.join(sorted(denied))}: allow it in System Settings > Privacy & Security > Files and Folders."
                    if denied else "")
            raise BridgeError(f"Shapr3D saved {saved['name']} into \"{saved['folder']}\", but the file was not found in {timeout} s.{hint}")
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(found), str(p))
    out = {"file": str(p), "project": next((w for w in s["windows"] if w), ""), "bytes": p.stat().st_size}
    if fmt in ("obj", "glb"):
        out["units"] = "metres (that is how Shapr3D writes this format); scale by 1000 for printing"
    if fmt == "stl":
        out["units"] = _stl_in_mm(p)
    return _note_caught_key(out, before, begun)


def _stl_in_mm(stl):
    """Shapr3D writes an STL in the unit of the project and the file does not say which. Everybody reads it as mm, so it is converted to mm.
    A 3MF of the same project tells the unit."""
    with tempfile.TemporaryDirectory(prefix=TEMPORARY, ignore_cleanup_errors=True) as d:
        try:
            unit = units.of_3mf(export("3mf", Path(d) / "unit.3mf")["file"])
        except (BridgeError, OSError, ValueError) as e:
            return f"UNKNOWN, check the size: Shapr3D writes STL in the unit of the project and that could not be found out ({e})"
    if unit == "millimeter":
        return "mm"
    units.scale_stl(stl, units.MM[unit])
    return f"mm, converted: the project is in {unit}"


WINDOW_WIDTH = """ObjC.import('CoreGraphics');
const all = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo($.kCGWindowListOptionAll, $.kCGNullWindowID)));
const own = all.filter(w => w.kCGWindowOwnerName == 'Shapr3D' && w.kCGWindowLayer == 0 && w.kCGWindowBounds.Width > 200 && w.kCGWindowBounds.Height > 100);
const rank = w => (w.kCGWindowIsOnscreen ? 1e9 : 0) + w.kCGWindowBounds.Width * w.kCGWindowBounds.Height;
own.sort((a, b) => rank(b) - rank(a)); own.length ? own[0].kCGWindowBounds.Width : 0"""


def screenshot(path, max_width=1600):
    """A picture of the window. scale = pixels of the picture per point of the window, None if unknown.

    max_width=None keeps every pixel, for history_marks. The macOS helper always limits the width to 1600, so wide windows are scaled down there.
    """
    _refuse_locked()
    out = step("screenshot", path=str(Path(path).expanduser().resolve()), **({"max_width": max_width} if WINDOWS else {}))
    if MAC:
        try:  # the size of a window needs no permission
            r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", WINDOW_WIDTH], capture_output=True, text=True, timeout=10)
            width = float(r.stdout.strip() or 0)
        except (subprocess.TimeoutExpired, ValueError):
            width = 0
        out["scale"] = round(min(1.0, out["width"] / width), 4) if width else None
    return out


def history_marks(picture, scale=1.0, windows=WINDOWS):
    """Count the red marks of failed history steps in a picture of the window. None when the picture cannot tell, so nobody takes it for "no marks".

    On the Mac the History button carries a mark of 12 points even when its panel is closed or the failed step is scrolled away; neither the
    exported file nor the labels say it reliably. On Windows the button only gets a dot of 5 points, too small to be sure of; the mark there is a
    light red triangle of about 12 x 10 points next to the step, so only steps that are visible in the History panel count. Both are in the right
    half of the window.
    """
    if not scale or (9 if windows else 12) * scale < 6:  # a mark of a few pixels cannot be told from noise
        return None
    from PIL import Image
    if windows:
        low, high, slack, (r, g, b) = 9 * scale, 16 * scale, max(3, 4 * scale), (200, 70, 60)
    else:
        low, high, slack, (r, g, b) = 10 * scale - 1, 16 * scale + 1, max(2, 2 * scale), (170, 90, 90)
    with Image.open(picture) as i:
        image = i.convert("RGB")
    width, height = image.size
    pixels, left = image.tobytes(), width // 2
    red = set()
    for y in range(height):
        row = pixels[(y * width + left) * 3:(y + 1) * width * 3]
        red.update((x, y) for x in range(width - left) if row[3 * x] > r and row[3 * x] - row[3 * x + 1] > g and row[3 * x] - row[3 * x + 2] > b)
    count = 0
    while red:
        todo, spot = [red.pop()], []
        while todo:
            x, y = todo.pop()
            spot.append((x, y))
            for n in ((x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                if n in red:
                    red.remove(n)
                    todo.append(n)
        w, h = (max(p[k] for p in spot) - min(p[k] for p in spot) + 1 for k in (0, 1))
        count += low <= w <= high and low <= h <= high and abs(w - h) <= slack and 0.4 < len(spot) / (w * h) < 0.9
    return count


def labels():
    seen = []
    for t in step("labels"):
        t = "".join(c if c.isprintable() else " " for c in t)[:300]
        if len(t) > 1 and t not in seen and not t.startswith(("com.shapr3d.", "_Tt", "_NS:")):
            seen.append(t)
    return seen


def menu(path=None, action=None):
    """List a menu (path), or perform an action: undo, redo, close_project, or an item of the View menu given by its path."""
    if action:
        _refuse_locked()
    if action == "view":
        _wait_for_typing("change the view")
        return step("menu", path=path or [])
    if action:
        what = {"close_project": "close the project"}.get(action, action)
        before = _refuse_unfinished(what)
        _wait_for_typing(what)
        begun = time.time()
        try:
            return _note_caught_key(step("menu", action=action), before, begun)
        except BridgeError as e:
            if e.code == "menu_disabled" and _tool_state() == "empty":
                raise BridgeError(EMPTY_TOOL.format(what=what), "unfinished") from None
            raise
    return step("menu_list", path=path or [])
