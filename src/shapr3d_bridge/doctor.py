"""`shapr3d-bridge doctor`: look at everything the bridge needs and say what to do. It changes nothing."""
import datetime
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import TEMPORARY, __version__, app, shapr_file, updates


def _modelling():
    """Build and measure a small box the way the tools do."""
    with tempfile.TemporaryDirectory(prefix=TEMPORARY, ignore_cleanup_errors=True) as d:
        from .server import model
        v = model({"action": "create", "script": "result = Box(10, 20, 30)", "output": str(Path(d) / "box.step"), "preview": str(Path(d) / "box.png")})
    return abs(v["volume_mm3"] - 6000) < 0.01


def _old_processes():
    """Bridges that agents started before this version was installed: they keep running the old code."""
    installed = max(f.stat().st_mtime for f in Path(__file__).parent.glob("*.py"))
    if app.WINDOWS:
        shell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        # Only the server itself, not an agent or editor that works in a folder of this name. One server is a chain of processes (the installed
        # command or the Python of the environment starts the real Python), so a process whose parent is in the list does not count.
        r = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command",
                            "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python[\\d.w]*|shapr3d-bridge)\\.exe$' -and "
                            "$_.CommandLine -match 'shapr3d_bridge\\.server\\s*$|shapr3d-bridge(\\.exe)?\"?\\s*$' } | ForEach-Object { "
                            "\"$($_.ProcessId) $($_.ParentProcessId) $([DateTimeOffset]::new($_.CreationDate).ToUnixTimeSeconds())\" }"],
                           capture_output=True, text=True, errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        rows = [tuple(map(int, line.split())) for line in r.stdout.splitlines() if len(line.split()) == 3]
        found = [(pid, started) for pid, parent, started in rows if parent not in {x[0] for x in rows}]
    else:
        r = subprocess.run(["ps", "-axo", "pid=,lstart=,command="], capture_output=True, text=True, errors="replace", env={**os.environ, "LC_ALL": "C"})
        found = []
        for line in r.stdout.splitlines():
            p = line.split(None, 6)
            if len(p) == 7 and ("shapr3d-bridge" in p[6] or "shapr3d_bridge" in p[6]) and "python" in p[6].lower():
                found.append((int(p[0]), time.mktime(datetime.datetime.strptime(" ".join(p[1:6]), "%a %b %d %H:%M:%S %Y").timetuple())))
    return [pid for pid, started in found if started < installed - 1 and pid not in (os.getpid(), os.getppid())]


def checks():
    """Yield (what, ok, detail). ok is True, False, or None for a hint."""
    yield "bridge", True, f"{__version__}, Python {sys.version.split()[0]}"
    if updates.allowed():
        updates.check()
    if updates.available():
        yield "update", None, f"version {updates.available()} is out: shapr3d-bridge update (changes: {updates.RELEASES}/tag/v{updates.available()})"
    try:
        yield "modelling", _modelling(), "a test box has the right volume"
    except Exception as e:
        arm = app.WINDOWS and os.environ.get("PROCESSOR_ARCHITECTURE", "").upper() == "ARM64"
        yield "modelling", False, ("the CAD kernel does not exist for Windows on ARM; see docs/install.md" if arm else f"{e}. Install the bridge again: uv tool install --force …")
    free = shutil.disk_usage(tempfile.gettempdir()).free / 1e9
    yield "disk", free > 1 or None, f"{free:.0f} GB free" + ("" if free > 1 else "; large projects need more")
    if not (app.MAC or app.WINDOWS):
        yield "Shapr3D", None, "controlling the app works on macOS and Windows only"
        return
    try:
        s = app.status()
    except app.BridgeError as e:
        yield "app control", False, str(e)
        return
    version = s["shapr3d_version"]
    if not version[:1].isdigit():
        yield "Shapr3D", False, version
        return
    tested = ".".join(map(str, app.TESTED_VERSION))
    new = app.newer_than_tested(version)
    yield "Shapr3D", None if new else True, version + (f", newer than the tested {tested}; watch the results below" if new else "")
    if app.MAC:
        yield "helper app", s["helper"] == "installed", s["helper"] + ("" if s["helper"] == "installed" else ": shapr3d-bridge setup")
        if "accessibility" not in s and s.get("running") is not False:
            return
        for key, what in (("accessibility", "import and export"), ("screen_recording", "screenshots and the check of failed sketches")):
            if key in s:
                yield key.replace("_", " "), s[key], what + ("" if s[key] else f". {app.PERMISSION_HELP}")
    old = _old_processes()
    if old:
        yield "running agents", False, f"{len(old)} agent(s) still use an older version of the bridge (process {', '.join(map(str, old))}): restart them"
    if s.get("locked"):
        yield "app control", None, "the Mac is locked; unlock it and run the doctor again"
        return
    if not s.get("running"):
        yield "app control", None, "Shapr3D is not running; start it, open any project and run the doctor again to check menus and files"
        return
    if s.get("dialog"):
        yield "app control", None, "a dialog is open in Shapr3D; close it and run the doctor again"
        return
    if not s.get("project_open"):
        yield "app control", None, "no project is open; open any project and run the doctor again to check export and the file format"
        return
    if not s.get("accessibility"):
        return
    with tempfile.TemporaryDirectory(prefix=TEMPORARY, ignore_cleanup_errors=True) as d:
        try:
            with app.exclusive(30):
                design = shapr_file.Design(app.export("shapr", Path(d) / "check.shapr")["file"])
            newer = (design.schema or 0) > shapr_file.NEWEST_TESTED_SCHEMA
            yield "export", True, "the open project was exported and read; it was not changed"
            yield "file format", None if newer else True, f"{design.schema}" + (", newer than the tested one: check changed dimensions with care" if newer else "")
        except (app.BridgeError, ValueError) as e:
            yield "export", None if getattr(e, "code", "") in ("unfinished", "busy") else False, str(e)  # the user or another agent is at work


def run():
    worst = 0
    for what, ok, detail in checks():
        print(f"{'ok     ' if ok else 'hint   ' if ok is None else 'PROBLEM'}  {what}: {detail}", flush=True)
        worst = worst or (1 if ok is False else 0)
    print("\nEverything the bridge needs is there." if not worst else "\nFix the lines marked PROBLEM, then run the doctor again.")
    return worst
