"""Create, measure and render parts with build123d (OpenCascade kernel). Millimetres everywhere.

The server runs this module as a separate process: a JSON request on stdin, a JSON result on stdout. A script sees everything
from build123d, `math` and the input parts, and stores its part in `result`.
"""
import contextlib
import io
import json
import math
import os
import re
import sys
import traceback
from pathlib import Path

import numpy as np
from build123d import (Compound, GeomType, Mesher, Shape, Solid, Vector, export_brep, export_step, export_stl, import_brep,
                       import_step)

from . import units

STEP = (".step", ".stp")
MESH = (".stl", ".3mf", ".obj", ".ply")
VIEWS = {"iso": (-45, 30), "front": (-90, 0), "back": (90, 0), "right": (0, 0), "left": (180, 0), "top": (-90, 90), "bottom": (-90, -90)}
UNNAMED = re.compile(r"(?:COMPOUND|SOLID|NONE|=>\[[\d:]*\])?")  # what the CAD kernel writes for a body without a name


def load(path):
    p = Path(path).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"file not found: {p}")
    if p.suffix.lower() in STEP:
        return import_step(str(p))
    if p.suffix.lower() == ".brep":
        return import_brep(str(p))
    raise ValueError(f"{p.suffix or 'a file without extension'} cannot be edited as a solid; use STEP or BREP")


def to_shape(v):
    """The result of a script (part, builder or list of parts) as one shape."""
    for a in ("part", "sketch", "line"):  # BuildPart / BuildSketch / BuildLine
        if not isinstance(v, Shape) and hasattr(v, a):
            v = getattr(v, a)
            break
    if isinstance(v, (list, tuple)):
        parts = [to_shape(x) for x in v]
        for i, x in enumerate(parts, 1):
            if len(parts) > 1 and not x.label:  # Shapr3D would call it COMPOUND
                x.label = f"Body {i:02}"
        v = Compound(children=parts)
    if not isinstance(v, Shape):
        raise ValueError("the script has to store a part in the variable `result`")
    return v


def box(t):
    b = t.bounding_box()
    r = lambda w: [round(x, 4) + 0.0 for x in (w.X, w.Y, w.Z)]  # noqa: E731
    return {"size_mm": r(b.size), "min": r(b.min), "max": r(b.max)}


def cylinders(t):
    """Cylindrical faces merged by axis and diameter: holes, bosses and roundings."""
    groups = {}
    for f in t.faces().filter_by(GeomType.CYLINDER):
        axis, r = f.axis_of_rotation, f.radius
        if axis is None or r is None:
            continue
        d = axis.direction.normalized()
        if next((x for x in (d.X, d.Y, d.Z) if abs(x) > 1e-6), 1) < 0:
            d = -d
        foot = axis.position - d * Vector(axis.position).dot(d)
        at = f.position_at(0.5, 0.5)
        outward = at - axis.position
        outward = outward - d * outward.dot(d)
        inner = f.normal_at(at).dot(outward) < 0
        key = (round(r, 3), inner, *(round(x, 2) + 0.0 for x in (*foot, *d)))
        g = groups.setdefault(key, {"area": 0.0, "z": []})
        g["area"] += f.area
        g["z"] += [Vector(v.X, v.Y, v.Z).dot(d) for v in f.vertices()] or [0]
    out = []
    for (r, inner, px, py, pz, dx, dy, dz), g in groups.items():
        length = max(g["z"]) - min(g["z"])
        angle = min(360.0, math.degrees(g["area"] / (r * length))) if length > 1e-6 else 360.0
        out.append({"kind": ("hole" if inner else "cylinder") if angle > 350 else ("inner rounding" if inner else "outer rounding"),
                    "diameter_mm": round(2 * r, 3), "length_mm": round(length, 3), "angle": round(angle),
                    "axis_point": [px, py, pz], "axis_direction": [dx, dy, dz]})
    return sorted(out, key=lambda v: (v["kind"], -v["diameter_mm"]))


def step_body_names(path):
    """Body names in a STEP file: [(name, volume, centre)]. import_step only returns the names of assemblies."""
    from build123d.topology import downcast
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        return []
    reader.TransferRoots()
    transfer, out, e = reader.WS().TransferReader(), [], TopExp_Explorer(reader.OneShape(), TopAbs_SOLID)
    while e.More():
        s = downcast(e.Current())
        for shape in (s, s.Located(TopLoc_Location())):  # a placed copy has its name at the original shape
            item = transfer.EntityFromShapeResult(shape, 1)
            if item is not None and hasattr(item, "Name") and item.Name() is not None:
                b = Solid(s)
                label = "".join(c if c.isprintable() else " " for c in item.Name().ToCString())[:200].strip()
                out.append((label, b.volume, b.center()))
                break
        e.Next()
    return out


def describe(t, path=None, max_bodies=60, max_cylinders=80):
    solids = t.solids()
    out = {"bodies": len(solids), "valid": bool(t.is_valid), "volume_mm3": round(sum(x.volume for x in solids), 4),
           "area_mm2": round(t.area, 4), "faces": len(t.faces()), **box(t)}
    names = []
    if path and str(path).lower().endswith(STEP):
        try:
            names = step_body_names(path)
        except Exception as e:  # names are a bonus, measuring must not fail because of them
            print(f"body names are not readable: {e}")

    def name(x):
        c = x.center()
        return next((n for n, v, at in names if not UNNAMED.fullmatch(n) and abs(v - x.volume) <= 1e-4 * max(1, abs(v)) and (c - at).length < 1e-2), "")

    out["body_list"] = [{"name": name(x), "volume_mm3": round(x.volume, 4), **box(x)} for x in solids[:max_bodies]]
    c = cylinders(t)
    out["cylinders"] = c[:max_cylinders]
    out["cylinders_omitted"] = max(0, len(c) - max_cylinders)
    return out


def measure(path):
    p = Path(path).expanduser()
    if p.suffix.lower() not in MESH:
        out = {"file": str(p), **describe(load(p), p)}
        if not out["bodies"]:
            out["warnings"] = ["no solid body found: " + ("it only has surfaces" if out["faces"] else "the file is empty or damaged, or it only has curves")]
        return out
    if not p.is_file():
        raise FileNotFoundError(f"file not found: {p}")
    import trimesh
    m = trimesh.load(str(p), force="mesh")
    unit = units.of_3mf(p) if p.suffix.lower() == ".3mf" else "millimeter"
    if unit != "millimeter":  # trimesh keeps the numbers of the file
        m.apply_scale(units.MM[unit])
    out = {"file": str(p), "mesh": True, "triangles": len(m.faces), "watertight": bool(m.is_watertight),
           "volume_mm3": round(float(m.volume), 3) if m.is_watertight else None, "size_mm": [round(float(x), 4) for x in m.extents]}
    if unit != "millimeter":
        out["unit_of_file"] = unit
    if p.suffix.lower() == ".obj":
        out["warnings"] = ["OBJ has no units, the numbers are taken as mm; Shapr3D writes OBJ in metres"]
    return out


def save(t, path, overwrite):
    p = Path(path).expanduser()
    ext = p.suffix.lower()
    if ext not in (*STEP, ".stl", ".3mf", ".brep"):
        raise ValueError("the output has to end with .step, .stl, .3mf or .brep")
    targets = [p] if ext in STEP else [p.with_suffix(".step"), p]  # a STEP is always written
    for c in targets:
        if c.exists() and not overwrite:
            raise FileExistsError(f"{c} already exists; choose another name or pass overwrite=true")
    p.parent.mkdir(parents=True, exist_ok=True)
    if not os.access(p.parent, os.W_OK):
        raise PermissionError(f"no permission to write into {p.parent}; choose another folder")
    for c in targets:
        s = c.suffix.lower()
        if s in STEP:
            if not export_step(t, str(c)):
                raise RuntimeError(f"writing {c} failed")
        elif s == ".stl":
            export_stl(t, str(c), tolerance=0.01, angular_tolerance=0.1)
        elif s == ".3mf":
            m = Mesher()
            m.add_shape(t, linear_deflection=0.01, angular_deflection=0.1)
            m.write(str(c))
        else:
            export_brep(t, str(c))
    return [str(c) for c in targets]


def create(req):
    ns = {"math": math, "__name__": "script"}
    exec("from build123d import *", ns)
    inputs = {k: load(c) for k, c in (req.get("inputs") or {}).items()}
    ns.update(inputs)
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed):
            exec(compile(req["script"], "script", "exec"), ns)
    except (Exception, SystemExit) as e:
        lines = [f"line {f.lineno}" for f in traceback.extract_tb(e.__traceback__) if f.filename == "script"]
        if isinstance(e, SyntaxError) and e.lineno:
            lines = [f"line {e.lineno}"]
        raise RuntimeError(f"the script failed ({', '.join(lines) or 'no line'}): {type(e).__name__}: {e}") from e
    if "result" not in ns:
        raise ValueError("the script has to store a part in the variable `result`")
    t = to_shape(ns["result"])
    if not t.solids():
        raise ValueError("the result has no solid body (only faces or curves)")
    files = save(t, req["output"], bool(req.get("overwrite")))
    # Check what really is on disk, not what was in memory.
    back = import_step(files[0])
    before, after = sum(x.volume for x in t.solids()), sum(x.volume for x in back.solids())
    out = {"files": files, **describe(back, files[0]), "warnings": []}
    if not out["valid"]:
        out["warnings"].append("the geometry is not valid: fix the script before using this part")
    if abs(before - after) > max(1e-3, 1e-6 * abs(before)) or len(t.solids()) != len(back.solids()):
        out["warnings"].append(f"the STEP differs from the model (volume {before:.4f} -> {after:.4f} mm³)")
    out["printed"] = printed.getvalue()[:4000]
    out["change"] = {k: {"volume_mm3": round(after - sum(x.volume for x in v.solids()), 4), "bodies": len(back.solids()) - len(v.solids())}
                     for k, v in inputs.items()}
    if req.get("preview"):
        render(back, req["preview"])
    return out


# --- preview: a small z-buffer renderer, so no VTK and no window is needed ---
COLORS = [(0.62, 0.68, 0.75), (0.85, 0.62, 0.42), (0.55, 0.74, 0.58), (0.78, 0.58, 0.72), (0.80, 0.76, 0.48), (0.50, 0.70, 0.80)]


def mesh(t):
    d = max(tuple(t.bounding_box().size)) or 1.0
    parts = []
    for i, x in enumerate(t.solids() or [t]):
        v, f = x.tessellate(d / 800, 0.25)
        parts.append((np.array([tuple(w) for w in v]), np.array(f, dtype=int), np.array(COLORS[i % len(COLORS)])))
    edges = []
    for e in t.edges():
        n = 2 if e.geom_type == GeomType.LINE else 40
        edges.append(np.array([tuple(e.position_at(k / (n - 1))) for k in range(n)]))
    return parts, edges


def draw(parts, edges, view, n):
    az, el = (math.radians(x) for x in VIEWS[view])
    to_eye = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    right = np.array([-math.sin(az), math.cos(az), 0.0])
    M = np.stack([right, np.cross(to_eye, right), to_eye])
    every = np.concatenate([p[0] for p in parts]) @ M.T
    lo, hi = every.min(0), every.max(0)
    scale = 0.88 * n / max(hi[0] - lo[0], hi[1] - lo[1], 1e-9)
    mid = (lo + hi) / 2
    project = lambda p: np.stack([(p[:, 0] - mid[0]) * scale + n / 2, n / 2 - (p[:, 1] - mid[1]) * scale, p[:, 2] * scale], 1)  # noqa: E731
    img, zb = np.ones((n, n, 3)), np.full((n, n), -np.inf)
    light = np.array([-0.35, 0.45, 0.82])
    light /= np.linalg.norm(light)
    for v, f, color in parts:
        p = v @ M.T
        s = project(p)
        for a, b, c in f:
            A, B, C = s[a], s[b], s[c]
            x0, x1 = max(int(min(A[0], B[0], C[0])), 0), min(int(max(A[0], B[0], C[0])) + 1, n - 1)
            y0, y1 = max(int(min(A[1], B[1], C[1])), 0), min(int(max(A[1], B[1], C[1])) + 1, n - 1)
            det = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
            if x1 < x0 or y1 < y0 or abs(det) < 1e-9:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            l1 = ((B[1] - C[1]) * (X - C[0]) + (C[0] - B[0]) * (Y - C[1])) / det
            l2 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / det
            l3 = 1 - l1 - l2
            z = l1 * A[2] + l2 * B[2] + l3 * C[2]
            win = zb[y0:y1 + 1, x0:x1 + 1]
            m = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6) & (z > win)
            if m.any():
                nor = np.cross(p[b] - p[a], p[c] - p[a])
                d = np.linalg.norm(nor)
                win[m] = z[m]
                img[y0:y1 + 1, x0:x1 + 1][m] = color * (0.45 + 0.55 * abs(float(nor @ light) / d) if d else 0.5)
    for e in edges:
        s = project(e @ M.T)
        for a, b in zip(s[:-1], s[1:]):
            k = max(int(np.hypot(*(b - a)[:2])) * 2, 1)
            q = a + (b - a) * np.linspace(0, 1, k + 1)[:, None]
            x, y = q[:, 0].astype(int), q[:, 1].astype(int)
            ok = (x >= 0) & (x < n) & (y >= 0) & (y < n)
            x, y, z = x[ok], y[ok], q[ok, 2]
            ok = z > zb[y, x] - 2.5
            img[y[ok], x[ok]] = (0.12, 0.14, 0.17)
    return img


def render(t, path, views=("iso", "front", "top", "right")):
    from PIL import Image, ImageDraw
    unknown = [v for v in views if v not in VIEWS]
    if unknown or not views:
        raise ValueError(f"views have to be from: {', '.join(VIEWS)}")
    n = 900 if len(views) == 1 else 480
    parts, edges = mesh(t)
    cols = 1 if len(views) == 1 else 2
    sheet = Image.new("RGB", (cols * n, math.ceil(len(views) / cols) * n), "white")
    for i, v in enumerate(views):
        o = Image.fromarray((draw(parts, edges, v, n) * 255).clip(0, 255).astype("uint8"))
        ImageDraw.Draw(o).text((8, 6), v, fill=(90, 90, 90))
        sheet.paste(o, ((i % cols) * n, (i // cols) * n))
    sheet.save(path)


def main():
    sys.stdin.reconfigure(encoding="utf-8")  # not the default on Windows
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)  # the CAD kernel prints its messages straight to stdout, where they would break the JSON
    req = json.load(sys.stdin)
    with contextlib.redirect_stdout(sys.stderr):  # library messages must not break the JSON
        try:
            if req["action"] == "create":
                r = create(req)
            elif req["action"] == "measure":
                r = measure(req["file"])
            else:
                render(load(req["file"]), req["preview"], req.get("views") or ("iso", "front", "top", "right"))
                r = {}
            r = {"ok": True, **r}
        except Exception as e:
            r = {"ok": False, "error": str(e) or type(e).__name__}
    json.dump(r, out, ensure_ascii=False)
    out.close()


if __name__ == "__main__":
    main()
