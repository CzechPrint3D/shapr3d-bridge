"""Units of mesh files. Shapr3D writes STL and 3MF in the unit of the project; a 3MF says which one, an STL does not."""
import re
import zipfile
from pathlib import Path

MM = {"micron": 0.001, "millimeter": 1.0, "centimeter": 10.0, "inch": 25.4, "foot": 304.8, "meter": 1000.0}


def of_3mf(path):
    """The unit a 3MF file declares; millimeter is the default of the format."""
    with zipfile.ZipFile(path) as z:
        name = next((n for n in z.namelist() if n.lower().endswith(".model")), None)
        if not name:
            return "millimeter"
        with z.open(name) as f:
            m = re.search(rb'<model[^>]*?\sunit="([a-z]+)"', f.read(20000))
    unit = m[1].decode() if m else "millimeter"
    return unit if unit in MM else "millimeter"


def scale_stl(path, factor):
    """Multiply every coordinate of an STL file, binary or text. The file is replaced only when the new one is complete."""
    p = Path(path)
    data = p.read_bytes()
    count = int.from_bytes(data[80:84], "little")
    if len(data) == 84 + 50 * count:
        import numpy as np
        t = np.frombuffer(data, dtype=[("normal", "<f4", 3), ("points", "<f4", (3, 3)), ("more", "<u2")], offset=84).copy()
        t["points"] *= factor
        new = data[:84] + t.tobytes()
    elif data.lstrip()[:5] == b"solid":
        new = re.sub(rb"(vertex\s+)(\S+)(\s+)(\S+)(\s+)(\S+)", lambda m: m[1] + b"%.9g" % (float(m[2]) * factor) + m[3]
                     + b"%.9g" % (float(m[4]) * factor) + m[5] + b"%.9g" % (float(m[6]) * factor), data)
    else:
        raise ValueError(f"{p.name} is not a valid STL file")
    part = p.with_name(p.name + ".part")
    part.write_bytes(new)
    part.replace(p)
