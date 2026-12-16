"""Control the Shapr3D app on macOS.

Shapr3D has no API. Files are handed over through the system (`open`), dialogs, menus and screenshots go through
"Bridge Helper for Shapr3D.app", the only holder of the Accessibility and Screen Recording permissions. Everything happens in the
background, only a menu action (export, undo…) brings Shapr3D forward for about a second, because it disables its menus otherwise.
"""
import filecmp
import json
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

MAC = sys.platform == "darwin"
SHAPR3D = "com.shapr3d.shapr"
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


class BridgeError(RuntimeError):
    def __init__(self, message, code="error"):
        super().__init__(message)
        self.code = code


def _mac_only():
    if not MAC:
        raise BridgeError("controlling the app works on macOS only; reading .shapr files and modelling to STEP work here too")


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
    _mac_only()
    if HELPER.exists():
        forget_permissions()
        shutil.rmtree(HELPER)
        return True
    return False


def _run_helper(request, limit=60):
    _mac_only()
    if not HELPER.exists():
        raise BridgeError("the helper app is not installed yet; run the setup (tool shapr3d_setup or `shapr3d-bridge setup`)", "no_helper")
    with tempfile.TemporaryDirectory(prefix="shapr3d-bridge-") as d:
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
    return subprocess.run(["/usr/bin/pgrep", "-x", "Shapr3D"], capture_output=True).returncode == 0


def step(op, **args):
    """Run one step in the helper; raises BridgeError with the helper's message."""
    for attempt in range(4):
        v = _run_helper({"op": op, **args})
        code = v.get("code")
        if not v.get("error"):
            return v["steps"][0]
        # Once in a while macOS does not see the running app or its menus for a moment. These errors come before anything is
        # pressed, so it is safe to repeat the step.
        if attempt == 3 or not (code in ("menu_missing", "no_save_panel") or code == "not_running" and _app_runs()):
            break
        time.sleep(0.3)
    hint = " " + PERMISSION_HELP if code in ("no_accessibility", "no_screen_recording") else ""
    raise BridgeError(f"{v['error']}.{hint}", code)


def status():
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
    return out


def request_permissions():
    """Install the helper, let macOS ask, and open the settings page of the first missing permission."""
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
    r = subprocess.run(["/usr/bin/open", "-g", "-b", SHAPR3D] + ([str(path)] if path else []), capture_output=True, text=True)
    if r.returncode:
        raise BridgeError(f"Shapr3D cannot be started: {r.stderr.strip()}")


def _dialog_text():
    d = step("dialog_text")
    return " ".join(x for x in d["text"] if not x.startswith(("_", "action-button"))) or "a dialog without text", d["buttons"]


def _refuse_open_dialog(s):
    if s.get("dialog") == "save_panel":
        raise BridgeError("a save panel is already open in Shapr3D; close it first")
    if s.get("dialog"):
        raise BridgeError(f"a dialog is open in Shapr3D ({_dialog_text()[0]}); close it first")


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
    return sum(f'"{p.name}' in x for x in step("labels"))


def open_file(path, into="new"):
    """Open a file in Shapr3D. into: new = always a new project, current = add it to the open project."""
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise BridgeError(f"file not found: {p}")
    if p.suffix.lower() not in OPENABLE:
        raise BridgeError(f"Shapr3D cannot open {p.suffix or 'files without an extension'}")
    if into not in ("new", "current"):
        raise BridgeError("into has to be new or current")
    _mac_only()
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
    count = lambda: sum(p.name in x for x in step("labels"))  # noqa: E731
    before, titles, steps_before = count(), set(s["windows"]), _import_steps(p) if into == "current" else 0
    _launch(p)
    limit = 90 + int(p.stat().st_size / 1e6 * 4)  # large STEP files take longer
    end, chosen, confirmed, quiet = time.time() + limit, False, False, 0
    while time.time() < end:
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
            new_title = any(w == p.name or w.startswith(p.name + " (") for w in step("status")["windows"] if w not in titles)
            if new_title or count() > before:
                out = {"opened": str(p), "verified": True, "into": "current project" if into == "current" and chosen else "new project"}
                if not _wait_until_ready(p, steps_before, end):
                    out["note"] = "The project is there, but the import step is not visible yet (still working, or the History panel is closed)."
                return out
            if confirmed:
                quiet += 1
                if quiet > 15 and p.name in titles:  # a project of the same name was open, so the name proves nothing
                    return {"opened": str(p), "verified": False, "note": "The import was confirmed, but a project of the same name was already open; "
                                                                         "check the result with a screenshot."}
                time.sleep(0.5)
    raise BridgeError(f"the import of {p.name} could not be verified in {limit} s (dialog confirmed: {'yes' if confirmed else 'no'}). Look at a "
                      "screenshot and do not just repeat it, the part could be imported twice.")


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
        try:
            return step("menu", action=f"export_{fmt}")
        except BridgeError as e:
            if e.code != "menu_disabled":
                raise
            if attempt == 3:
                raise BridgeError("Shapr3D does not offer this export now. Either the project has nothing to export in this format, or another app kept the "
                                  "focus: ask the user not to click or type for a few seconds and try again", e.code) from None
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
    s = step("status")
    if not s["running"]:
        raise BridgeError("Shapr3D is not running")
    if not s["accessibility"]:
        raise BridgeError(f"the helper does not have the Accessibility permission. {PERMISSION_HELP}", "no_accessibility")
    _refuse_open_dialog(s)
    if not s["project_open"] and not _wait_for_project(3):
        raise BridgeError("no project is open in Shapr3D, there is nothing to export")
    _press_export(fmt)
    started, again = time.time(), False
    end = started + 60  # large projects take a while to prepare
    while (kind := step("wait_dialog", timeout=3.0)["dialog"]) != "save_panel":
        if kind:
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
    try:
        saved = step("save", name=token + ext)
    except BridgeError:
        step("cancel_save")
        raise
    if again and step("wait_dialog", timeout=3.0)["dialog"] == "save_panel":  # it was only slow and now asks a second time
        step("cancel_save")
    found, denied = _find_saved(token, timeout)
    if not found:
        hint = (f" The agent is not allowed to read {', '.join(sorted(denied))}: allow it in System Settings > Privacy & Security > Files and Folders."
                if denied else "")
        raise BridgeError(f"Shapr3D saved {saved['name']} into \"{saved['folder']}\", but the file was not found in {timeout} s.{hint}")
    p.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(found), str(p))
    out = {"file": str(p), "project": next((w for w in s["windows"] if w), ""), "bytes": p.stat().st_size}
    if fmt in ("obj", "glb"):
        out["units"] = "metres (that is how Shapr3D writes this format); scale by 1000 for printing"
    return out


def screenshot(path):
    return step("screenshot", path=str(Path(path).expanduser().resolve()))


def history_marks(picture):
    """Count the red marks of failed history steps in a picture of the window.

    The History button carries one even when its panel is closed or the failed step is scrolled away; neither the exported file nor the labels
    say it reliably. The mark is a compact red spot of about 12 points in the right half of the window.
    """
    from PIL import Image
    with Image.open(picture) as i:
        image = i.convert("RGB")
    width, height = image.size
    pixels, left = image.tobytes(), width // 2
    red = set()
    for y in range(height):
        row = pixels[(y * width + left) * 3:(y + 1) * width * 3]
        red.update((x, y) for x in range(width - left) if row[3 * x] > 170 and row[3 * x] - row[3 * x + 1] > 90 and row[3 * x] - row[3 * x + 2] > 90)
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
        count += 10 <= w <= 16 and 10 <= h <= 16 and abs(w - h) <= 2 and 0.5 < len(spot) / (w * h) < 0.9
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
    if action == "view":
        return step("menu", path=path or [])
    if action:
        return step("menu", action=action)
    return step("menu_list", path=path or [])
