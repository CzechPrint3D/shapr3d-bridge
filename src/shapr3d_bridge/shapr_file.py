"""Read .shapr files (Shapr3D) without the app. Standard library only, so it works on every system.

A .shapr file is a ZIP with an SQLite database called `workspace`. The format is not documented by Shapr3D and can change.
The file is never modified. Parameter names per operation come from unfernandito/shapr3d-mcp, see THIRD_PARTY_LICENSES.md.
"""
import contextlib
import json
import math
import sqlite3
import struct
import tempfile
import zipfile
from pathlib import Path

from . import TEMPORARY

PARAMETERS = json.loads((Path(__file__).parent / "data" / "operation_parameters.json").read_text(encoding="utf-8"))
NEWEST_TESTED_SCHEMA = 343000  # Shapr3D 26.231
NAMED_PARAMETERS_SINCE = 203000
CURVES = {0: "line", 1: "arc", 2: "circle", 3: "spline", 5: "ellipse"}
MAX_DATABASE = 2 * 1024**3  # bytes; with the ratio below it protects the disk from a file that unpacks to something huge
MAX_RATIO = 100  # real designs shrink about 4 times
MAX_LINES = 400  # parameters or curves listed for one item
OPERATORS = "+-*/"  # position = code in the file
LARGEST_MM = 100000.0  # 100 m; anything above is a wrong unit or a typing error
OBJECT = "body or plane"  # the tree does not tell them apart and keeps removed ones

_NUMBERS = {0xCA: ">f", 0xCB: ">d", 0xCC: ">B", 0xCD: ">H", 0xCE: ">I", 0xCF: ">Q",
            0xD0: ">b", 0xD1: ">h", 0xD2: ">i", 0xD3: ">q"}
_SIZED = {0xD9: 1, 0xDA: 2, 0xDB: 4, 0xC4: 1, 0xC5: 2, 0xC6: 4}


def msgpack(b, i=0):
    """Minimal MessagePack decoder: returns (value, position after it)."""
    t = b[i]
    i += 1
    if t < 0x80:
        return t, i
    if t >= 0xE0:
        return t - 256, i
    if t < 0x90:
        return _map(b, i, t & 15)
    if t < 0xA0:
        return _array(b, i, t & 15)
    if t < 0xC0:
        n = t & 31
        return b[i:i + n].decode("utf-8", "replace"), i + n
    if t in (0xC0, 0xC2, 0xC3):
        return {0xC0: None, 0xC2: False, 0xC3: True}[t], i
    if t in _NUMBERS:
        n = struct.calcsize(_NUMBERS[t])
        return struct.unpack(_NUMBERS[t], b[i:i + n])[0], i + n
    if t in _SIZED:
        n = _SIZED[t]
        size = int.from_bytes(b[i:i + n], "big")
        s = b[i + n:i + n + size]
        return (s.decode("utf-8", "replace") if t >= 0xD9 else s), i + n + size
    if t in (0xDC, 0xDD):
        n = 2 if t == 0xDC else 4
        return _array(b, i + n, int.from_bytes(b[i:i + n], "big"))
    if t in (0xDE, 0xDF):
        n = 2 if t == 0xDE else 4
        return _map(b, i + n, int.from_bytes(b[i:i + n], "big"))
    raise ValueError(f"unknown MessagePack code {t:#x}")


def _array(b, i, n):
    out = []
    for _ in range(n):
        v, i = msgpack(b, i)
        out.append(v)
    return out, i


def _map(b, i, n):
    out = {}
    for _ in range(n):
        k, i = msgpack(b, i)
        out[str(k)], i = msgpack(b, i)
    return out, i


def _bytes(x):
    return b"" if x is None else x if isinstance(x, bytes) else str(x).encode("utf-8")


def _text(x):
    return _bytes(x).decode("utf-8", "replace")


def _name(x):
    """A name from the file in one line, without control characters, so it cannot pretend to be part of our output."""
    return "".join(c if c.isprintable() else " " for c in _text(x))[:200].strip()


def _mm(x):
    return round(x * 1000, 6) + 0.0


def _check_size(entry, path):
    if entry.file_size > MAX_DATABASE or entry.file_size > 50e6 and entry.file_size > MAX_RATIO * entry.compress_size:
        raise ValueError(f"the design database in {path.name} is too large")


@contextlib.contextmanager
def _database(path):
    p = Path(path).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"file not found: {p}")
    if not zipfile.is_zipfile(p):
        raise ValueError(f"{p.name} is not a valid .shapr file (not a ZIP archive)")
    with tempfile.TemporaryDirectory(prefix=TEMPORARY) as d:
        with zipfile.ZipFile(p) as z:
            if "workspace" not in z.namelist():
                raise ValueError(f"{p.name} does not contain a design database (workspace)")
            _check_size(z.getinfo("workspace"), p)
            z.extract("workspace", d)
        c = sqlite3.connect((Path(d) / "workspace").as_uri() + "?mode=ro&immutable=1", uri=True)
        c.execute("pragma trusted_schema=off")  # the file can come from anyone
        try:
            yield c
        finally:
            c.close()


class Design:
    """Content of a .shapr file, held in memory, in millimetres and degrees."""

    def __init__(self, path):
        self.path = str(Path(path).expanduser())
        with _database(path) as c:
            q = lambda s: c.execute(s).fetchall()  # noqa: E731
            tables = {r[0] for r in q("select name from sqlite_master where type='table'")}
            has = tables.__contains__
            self.settings = {_text(k): v for k, v in q("select SettingName,SettingValue from Settings")} if has("Settings") else {}
            self.schema = self._int("SchemaVersion")
            self.nodes = {}
            if has("HistoryTreeNodes"):
                for i, t, p in q("select HistoryTreeNodeID,HistoryTreeNodeType,Properties from HistoryTreeNodes"):
                    p = _bytes(p)
                    self.nodes[i] = (t, json.loads(p) if p[:1] == b"{" else msgpack(p)[0])
            self.failed = set()  # steps whose last rebuild ended with an error code
            if has("PersistedCalls"):
                for key, data in q("select CallKey,substr(CallData,1,16) from PersistedCalls"):
                    key, code = msgpack(_bytes(key))[0], _bytes(data)
                    if isinstance(key, list) and key and code[:1] and 0x90 < code[0] < 0xA0 and msgpack(code[1:])[0]:
                        self.failed.add(key[0])
            self.sketches = {}
            if has("SketchControllers"):
                for r in q("select SketchID,Name,IsHidden,PlaneCenterX,PlaneCenterY,PlaneCenterZ,PlaneNormX,PlaneNormY,"
                           "PlaneNormZ,PlaneUDirX,PlaneUDirY,PlaneUDirZ from SketchControllers order by OrderInList"):
                    self.sketches[r[0]] = {"id": r[0], "name": _name(r[1]), "hidden": bool(r[2]),
                                           "origin_mm": [_mm(x or 0) for x in r[3:6]],
                                           "normal": [round(x or 0, 6) + 0.0 for x in r[6:9]],
                                           "x_axis": [round(x or 0, 6) + 0.0 for x in r[9:12]], "curves": []}
            if has("SketchCurves"):
                for cid, sid, data in q("select CurveID,SketchID,Data from SketchCurves order by CurveID"):
                    if sid in self.sketches:
                        self.sketches[sid]["curves"].append(curve(cid, data))
            # Body names hang on history steps, not on the ids in the tree, so only a list is possible.
            self.body_names = sorted({_name(r[0]) for r in q("select Data from Metadata where MetadataTypeID=0")}) if has("Metadata") else []
            self.folders = {}
            if has("HistoryFolders"):
                for fid, name, hidden, kids in q("select FolderID,FolderName,Hidden,NamedChildren from HistoryFolders"):
                    try:
                        elements = json.loads(_text(kids) or "{}").get("elements") or []
                    except ValueError:
                        elements = []
                    self.folders[_folder_key(fid)] = {"name": _name(name), "hidden": bool(hidden), "elements": elements}
            self._hide_by_folder()
            self.drawings = [_name(r[0]) for r in q("select Title from Drawings")] if has("Drawings") else []
            self.images = q("select count(*) from Images")[0][0] if has("Images") else 0
            try:
                self.suppressed = set(json.loads(_text(self.settings.get("HistorySuppressedNodes")) or "{}").get("nodes") or [])
            except ValueError:
                self.suppressed = set()

    def _int(self, key):
        v = self.settings.get(key)
        try:
            return v if isinstance(v, int) else int(_text(v))
        except (TypeError, ValueError):
            return None

    def parameter_ids(self, i):
        v = self.nodes[i][1]
        ids = v.get("parameters") or [] if isinstance(v, dict) else next((x for x in v if isinstance(x, list)), [])
        return [int(x) for x in ids]

    def step(self, i):
        node = self.nodes.get(i)
        if not node or node[0] != 2:
            return None
        v = node[1]
        if isinstance(v, dict):
            name, op, params = v.get("stepName"), v.get("functionName"), v.get("parameters") or []
        else:
            k = next((k for k in range(len(v) - 1) if isinstance(v[k], str) and isinstance(v[k + 1], str)), None)
            if k is None:
                return None
            name, op = v[k], v[k + 1]
            params = v[k + 2] if len(v) > k + 2 and isinstance(v[k + 2], list) else []
        names = PARAMETERS.get(op, []) if (self.schema or 0) >= NAMED_PARAMETERS_SINCE else []
        out = []
        for n, pid in enumerate(params):
            known = names[n] if n < len(names) else {}
            node = self.nodes.get(int(pid), (None, None))
            formula = self.formula(int(pid)) if node[0] in (2, 5) else None  # a calculation or a variable instead of a number
            h = {"formula": formula} if formula else value(node[1])
            if "values" in known and "option" in h:
                h["meaning"] = known["values"].get(str(h["option"]))
            out.append({"name": known.get("label") or known.get("name") or f"#{n}", **h})
        return {"id": i, "name": _name(name), "operation": _name(op), "suppressed": i in self.suppressed, "parameters": out}

    def formula(self, i, depth=0):
        """Text of a calculated value, for example "length1 + 5 mm". None if it is something else or not understood."""
        kind, v = self.nodes.get(i, (None, None))
        try:
            if depth > 12:  # a hostile file can link nodes in circles
                return None
            if kind == 5:
                return _name(v[0])
            if kind == 3:
                q = value(v)
                return f"{q['mm']:g} mm" if "mm" in q else f"{q['deg']:g}°" if "deg" in q else f"{q['si_value']:g}" if "si_value" in q else None
            if kind == 2 and v[3] == "ArithmeticBinaryOperation":
                a, b = (self.formula(int(x), depth + 1) for x in v[4][1:3])
                text = f"{a} {OPERATORS[value(self.nodes[v[4][0]][1])['option']]} {b}"
                return (f"({text})" if depth else text) if a and b else None
            if kind == 2 and v[3] == "ApplyUnit":
                number = self.formula(int(v[4][0]), depth + 1)
                unit = value(self.nodes[v[4][1]][1]).get("option")
                return number and (f"{number} mm" if unit == 0 else f"{number} (unit {unit})")  # 0 is the only code seen so far
        except (TypeError, IndexError, KeyError, ValueError):
            pass
        return None

    def order(self):
        """Ids of everything in the history in its order: steps and variables."""
        for t, v in self.nodes.values():
            if t == 0:
                return [int(x) for x in next((x for x in (v.values() if isinstance(v, dict) else v) if isinstance(x, list)), [])]
        return []

    def variables(self):
        """Variables of the design: [{id, name, node of the value, mm | deg | si_value | formula}]."""
        out = []
        for i in self.order():
            kind, v = self.nodes.get(i, (None, None))
            if kind == 4 and isinstance(v, list) and len(v) > 2 and isinstance(v[2], int) and v[2] in self.nodes:
                node = self.nodes[v[2]]
                formula = self.formula(v[2]) if node[0] in (2, 5) else None
                out.append({"id": i, "name": _name(v[0]), "node": v[2], **({"formula": formula} if formula else value(node[1]))})
        return out

    def history(self):
        return [s for s in (self.step(i) for i in self.order()) if s]

    def failed_steps(self):
        """Names of steps that Shapr3D could not rebuild. Sketches that lost their plane are not marked in the file, only in the app."""
        return [s["name"] for s in self.history() if s["id"] in self.failed]

    def _hide_by_folder(self):
        """A hidden folder hides everything inside; the sketch itself does not say so."""
        todo, done = [k for k, f in self.folders.items() if f["hidden"]], set()
        while todo:
            key = todo.pop()
            if key in done or key not in self.folders:
                continue
            done.add(key)  # every folder once: a hostile file can link folders in circles or in ever wider trees
            for e in self.folders[key]["elements"]:
                i = _element_id(e)
                if e.get("type") == 0:
                    todo.append(i)
                elif e.get("type") == 2 and i.isdigit() and int(i) in self.sketches:
                    self.sketches[int(i)]["hidden"] = True

    def tree(self):
        nested = {_element_id(e) for f in self.folders.values() for e in f["elements"] if e.get("type") == 0}
        roots = [k for k, f in self.folders.items() if f["name"] == "root"] or [k for k in self.folders if k not in nested]
        seen = set()
        return [x for k in roots for x in self._branch(k, seen)]

    def _branch(self, key, seen):
        if key in seen or key not in self.folders:
            return []
        seen.add(key)
        out = []
        for e in self.folders[key]["elements"]:
            t, i = e.get("type"), _element_id(e)
            if t == 0 and i in self.folders:
                f = self.folders[i]
                out.append({"kind": "folder", "name": f["name"], "hidden": f["hidden"], "content": self._branch(i, seen)})
            elif t == 2 and i.isdigit() and int(i) in self.sketches:
                s = self.sketches[int(i)]
                out.append({"kind": "sketch", "name": s["name"], "id": s["id"], "hidden": s["hidden"]})
            elif t == 6:
                out.append({"kind": OBJECT})
            else:
                out.append({"kind": {5: "image"}.get(t, f"other item ({t})")})
        return out


def _element_id(e):
    return str(e.get("id", "")).lower()


def _folder_key(fid):
    """Folder ids are 16 raw bytes or text in the table, but plain hex in references."""
    if isinstance(fid, bytes):
        try:
            s = fid.decode("ascii")
        except UnicodeDecodeError:
            return fid.hex()
        if len(fid) == 16 and not s.isprintable():
            return fid.hex()
        fid = s
    return str(fid).lower().replace("-", "")


def value(v):
    """One parameter of a history step: [[[tag, payload]]] -> dict with units."""
    try:
        tagged = v[0][0]
        tag, payload = tagged[0], (tagged[1] if len(tagged) > 1 else None)
    except (TypeError, IndexError, KeyError):
        return {"raw": v}
    try:
        if tag == 12:
            unit, si = payload
            if unit[0] == 1:
                return {"mm": _mm(si)}
            if unit[0] == 2:
                return {"deg": round(math.degrees(si), 6) + 0.0}
            return {"si_value": si, "unit": unit}
        if tag == 1:
            return {"bool": bool(payload)}
        if tag == 2:
            return {"option": payload}
        if tag == 9:
            return {"references": len(payload) if isinstance(payload, list) else 0}
        if tag == 10:
            return {"sketch_id": payload}
        if tag in (7, 11):
            return {"reference": payload}
        if tag == 0:
            return {"empty": True}
        if tag == 6:
            return {"position_mm": [_mm(x) for x in payload[0]], "directions": payload[1:]}
    except (TypeError, IndexError, ValueError):
        pass
    return {"raw": tagged}


def curve(cid, data):
    """A sketch curve in sketch coordinates (mm)."""
    try:
        d = json.loads(_text(data))
    except ValueError:
        return {"id": cid, "type": "unreadable"}
    pt = lambda b: [_mm(b["x"]), _mm(b["y"])]  # noqa: E731
    k = {"id": cid, "type": CURVES.get(d.get("type"), f"type {d.get('type')}")}
    try:
        if d["type"] == 0:
            a, b = pt(d["start"]), pt(d["end"])
            k.update({"from": a, "to": b, "length_mm": round(math.dist(a, b), 6)})
        elif d["type"] == 1:
            s, a, b = pt(d["center"]), pt(d["start"]), pt(d["end"])
            k.update({"center": s, "from": a, "to": b, "radius_mm": round(math.dist(s, a), 6)})
        elif d["type"] == 2:
            k.update({"center": pt(d["center"]), "radius_mm": _mm(d["radius"]), "diameter_mm": _mm(2 * d["radius"])})
        elif d["type"] == 3:
            k.update({"degree": d.get("degree"), "control_points": [pt(b) for b in d["controlPoints"]]})
        elif d["type"] == 5:
            k.update({"center": pt(d["center"]), "major_radius_mm": _mm(d["majorRadius"]), "minor_radius_mm": _mm(d["minorRadius"]),
                      "direction": [d["direction"]["x"], d["direction"]["y"]]})
        else:
            k["raw"] = d
    except (KeyError, TypeError):
        k["raw"] = d
    return k


def _value_text(p):
    n = p["name"]
    if "formula" in p:
        return f"{n} = {p['formula']} (calculated)"
    if "mm" in p:
        return f"{n}={p['mm']:g} mm"
    if "deg" in p:
        return f"{n}={p['deg']:g}°"
    if p.get("meaning"):
        return f"{n}={p['meaning']}"
    if "option" in p:
        return f"{n}=option {p['option']}"
    if "bool" in p:
        return f"{n}={'yes' if p['bool'] else 'no'}"
    if "references" in p:
        return f"{n}: {p['references']} item(s)"
    if "position_mm" in p:
        return f"{n}: position {p['position_mm']} mm"
    if "sketch_id" in p:
        return f"{n}: sketch {p['sketch_id']}"
    return None


def overview(d, title=None, max_steps=150, max_items=200):
    version = _name(d.settings.get("Latest_ParasolidVersion") or d.settings.get("Create_ParasolidVersion"))
    everything = d.history()
    marker = next((k for k, x in enumerate(everything) if x["operation"] == "UserBreakpoint"), None)
    steps = [x for x in everything if x["operation"] != "UserBreakpoint"]
    out = [f"Design: {title or d.path}",
           f"Format: schema {d.schema}, Parasolid {version or '?'}; created {_name(d.settings.get('Create_Date')) or '?'}, "
           f"saved {_name(d.settings.get('Persistence_SaveTimestamp')) or '?'}"]
    if (d.schema or 0) > NEWEST_TESTED_SCHEMA:
        out.append(f"NOTE: newer format than the tested one ({NEWEST_TESTED_SCHEMA}); treat parameter names with care.")
    elif (d.schema or 0) < NAMED_PARAMETERS_SINCE:
        out.append("NOTE: older format; step parameters have no names.")
    folders, lines = 0, []

    def walk(items, indent):
        nonlocal folders
        unnamed = {}
        for x in items:
            folders += x["kind"] == "folder"
            if "name" not in x:
                unnamed[x["kind"]] = unnamed.get(x["kind"], 0) + 1
                continue
            lines.append("  " * indent + f"- {x['kind']}: {x['name']}" + (f" [id {x['id']}]" if "id" in x else "")
                         + (" (hidden)" if x.get("hidden") else ""))
            walk(x.get("content") or [], indent + 1)
        lines.extend("  " * indent + f"- {k}: {n}x" for k, n in unnamed.items())

    walk(d.tree(), 0)
    out.append(f"Content: {len(d.sketches)} sketches, {folders} folders, {len(d.drawings)} drawings, {d.images} images, "
               f"{len(steps)} history steps. The exact bodies are only known from a STEP export.")
    if d.body_names:
        out.append(f"Body names used in the history: {', '.join(d.body_names[:60])}" + (" …" if len(d.body_names) > 60 else ""))
    out += ["", "ITEMS"] + lines[:max_items] + ([f"… and {len(lines) - max_items} more"] if len(lines) > max_items else [])
    variables = d.variables()
    if variables:
        out += ["", "VARIABLES"] + ["- " + (_value_text(v) or f"{v['name']} = {v.get('si_value', '?')}") for v in variables[:max_items]]
    out += ["", "HISTORY"]
    for k in steps[:max_steps]:
        sizes = [r for p in k["parameters"] if p.get("mm") or p.get("deg") or p.get("formula") or p.get("meaning") if (r := _value_text(p))]
        out.append(f"{k['id']}: {k['name']} ({k['operation']})" + (" SUPPRESSED" if k["suppressed"] else "")
                   + (": " + ", ".join(sizes) if sizes else ""))
    if len(steps) > max_steps:
        out.append(f"… and {len(steps) - max_steps} more steps")
    if marker is not None and marker < len(everything) - 1:
        out.append(f"The history is rolled back: the marker is after step {marker} of {len(steps)}.")
    if d.sketches:
        out += ["", "SKETCHES"]
        for s in d.sketches.values():
            kinds = {}
            for k in s["curves"]:
                kinds[k["type"]] = kinds.get(k["type"], 0) + 1
            out.append(f"{s['id']}: {s['name']}{' (hidden)' if s['hidden'] else ''}, origin {s['origin_mm']} mm, normal {s['normal']}, "
                       "curves: " + (", ".join(f"{n}x {k}" for k, n in kinds.items()) or "none"))
    if d.drawings:
        out += ["", "DRAWINGS: " + ", ".join(v or "(untitled)" for v in d.drawings)]
    return "\n".join(out)


def _encode_quantity(unit, si):
    return bytes([0x91, 0x91, 0x92, 12, 0x92, 0x92, unit[0], unit[1], 0xCB]) + struct.pack(">d", si)


def plan_changes(d, changes):
    """Check the wished dimensions against the history of a design, without writing anything. Returns (changes, new values by node, rebuilt steps)."""
    if (d.schema or 0) < NAMED_PARAMETERS_SINCE:
        raise ValueError("this design was saved by an old version of Shapr3D; open it in the app and export it again first")
    steps, order, variables, done, blobs = d.history(), d.order(), d.variables(), [], {}
    for c in changes:
        wanted, name, number = str(c["step"]).strip(), str(c["parameter"]).strip(), float(c["value"])
        if not math.isfinite(number):
            raise ValueError("the value has to be a finite number")
        variable = next((v for v in variables if wanted in (str(v["id"]), v["name"])), None)
        if variable:
            s, k = {"id": variable["id"], "name": variable["name"], "suppressed": False, "parameters": [{**variable, "name": "value"}]}, 0
            if "mm" not in variable and "deg" not in variable:
                raise ValueError(f'the variable "{variable["name"]}" is {"calculated: " + variable["formula"] if "formula" in variable else "not a length or angle"}'
                                 ", so it is left alone; ask the user to change it in Shapr3D")
        hits = [s] if variable else [s for s in steps if str(s["id"]) == wanted] or [s for s in steps if (s["name"] or "").lower() == wanted.lower()]
        if len(hits) != 1:
            values = {s["id"]: ", ".join(_value_text(p) for p in s["parameters"] if "mm" in p or "deg" in p or "formula" in p) or s["operation"] for s in hits[:20]}
            some = [f"{number} ({text})" for number, text in values.items()]
            raise ValueError(f'step "{wanted}": ' + (f"there are {len(hits)} steps of this name, use the id: {', '.join(some)}" if hits else
                             "not found in the history (ids change when a design is opened as a new project, so read it again)"))
        s = hits[0]
        numeric = [p for p in s["parameters"] if "mm" in p or "deg" in p]
        calculated = next((p for p in s["parameters"] if "formula" in p and p["name"].lower() == name.lower()), None)
        if calculated and not variable:
            raise ValueError(f'"{calculated["name"]}" of step "{s["name"]}" is calculated: {calculated["formula"]}. Change the variable instead '
                             '(step = name of the variable, parameter = "value") or ask the user')
        k = 0 if variable else next((i for i, p in enumerate(s["parameters"]) if p in numeric and p["name"].lower() == name.lower()), None)
        if k is None:
            raise ValueError(f'step "{s["name"]}" has no dimension "{name}"; it has: {", ".join(p["name"] for p in numeric) or "none"}')
        p, node = s["parameters"][k], variable["node"] if variable else d.parameter_ids(s["id"])[k]
        if abs(number) > (LARGEST_MM if "mm" in p else 360):
            raise ValueError(f"{number:g} {'mm' if 'mm' in p else 'degrees'} is out of range for {p['name']}; values are in mm and degrees")
        unit = d.nodes[node][1][0][0][1][0]
        blobs[node] = (unit, number / 1000 if "mm" in p else math.radians(number))
        done.append({"step": s["name"], "id": s["id"], "variable": bool(variable), "position": order.index(s["id"]), "suppressed": s["suppressed"], "parameter": p["name"], "unit": "mm" if "mm" in p else "°",
                     "before": p.get("mm", p.get("deg")), "after": number})
    first = min(x["position"] for x in done)
    return done, blobs, [s for s in steps if order.index(s["id"]) >= first]


def change_parameters(source, target, changes):
    """Write a copy of a design with other dimensions in its history steps.

    changes: [{"step": id or name, "parameter": name, "value": number in mm or degrees}]; a variable is a step with the parameter "value". Shapr3D keeps the finished
    shapes in the file; without the cached results (PersistedCalls) of a step it rebuilds that step when the copy is opened. Only the first changed step and those
    after it are rebuilt, so older steps stay exactly as they were. The source file is never modified. Returns (changes done, rebuilt steps).
    """
    done, blobs, rebuilt = plan_changes(Design(source), changes)
    rebuilt_ids = {s["id"] for s in rebuilt}
    target = Path(target)
    with tempfile.TemporaryDirectory(prefix=TEMPORARY) as t:
        with zipfile.ZipFile(Path(source).expanduser()) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            if any(n.startswith("/") or ".." in Path(n).parts for n in names):
                raise ValueError("unexpected file names in the design")
            for n in names:
                _check_size(z.getinfo(n), Path(source))
            if sum(z.getinfo(n).file_size for n in names) > 2 * MAX_DATABASE or len(names) > 10000:
                raise ValueError("the design is too large")
            z.extractall(t, names)
        c = sqlite3.connect(Path(t) / "workspace")
        try:
            c.execute("pragma trusted_schema=off")
            for node, (unit, si) in blobs.items():
                old = _bytes(c.execute("select Properties from HistoryTreeNodes where HistoryTreeNodeID=?", (node,)).fetchone()[0])
                if old != _encode_quantity(unit, msgpack(old)[0][0][0][1][1]):  # never write what we do not fully understand
                    raise ValueError("this dimension is stored in an unknown way (it may depend on a variable), so it is left alone")
                c.execute("update HistoryTreeNodes set Properties=? where HistoryTreeNodeID=?", (_encode_quantity(unit, si), node))
            for row, key in c.execute("select RowID,CallKey from PersistedCalls").fetchall():
                if msgpack(_bytes(key))[0][0] in rebuilt_ids:  # the key starts with the id of the step
                    c.execute("delete from PersistedCalls where RowID=?", (row,))
            c.commit()
            c.execute("pragma wal_checkpoint(truncate)")
        finally:
            c.close()
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            for n in names:
                z.write(Path(t) / n, n)
    return done, rebuilt


def details(d, item):
    """Everything known about one history step or sketch, found by id or exact name."""
    item = str(item).strip()
    steps, sketches = d.history(), list(d.sketches.values())
    hits = [x for x in steps + sketches if str(x["id"]) == item] or [x for x in steps + sketches if (x["name"] or "").lower() == item.lower()]
    if not hits:
        raise ValueError(f'no step or sketch "{item}" in this design; the overview lists the ids')
    out = []
    for x in hits:
        if "parameters" in x:
            out.append(f"history step {x['id']}: {x['name']} ({x['operation']})" + (" SUPPRESSED" if x["suppressed"] else ""))
            out += ["- " + (_value_text(p) or f"{p['name']}: " + json.dumps({k: v for k, v in p.items() if k != "name"}, ensure_ascii=False))
                    for p in x["parameters"][:MAX_LINES]]
        else:
            out.append(f"sketch {x['id']}: {x['name']}" + (" (hidden)" if x["hidden"] else ""))
            out.append(f"origin {x['origin_mm']} mm, normal {x['normal']}, x axis {x['x_axis']}; curves are in the sketch plane (mm)")
            out += [f"- {k['type']} {k['id']}: " + json.dumps({a: b for a, b in k.items() if a not in ("id", "type")}, ensure_ascii=False)
                    for k in x["curves"][:MAX_LINES]]
            if len(x["curves"]) > MAX_LINES:
                out.append(f"… and {len(x['curves']) - MAX_LINES} more curves")
    return "\n".join(out)
