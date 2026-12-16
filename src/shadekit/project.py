"""Project file (TOML): site, roofs, obstacles and PV arrays.

``build`` places every module and checks the layout; ``baseline`` gives the
unshaded hourly energy for a typical year, which is the reference the shading
engine must reproduce when there are no obstacles.
"""

from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from . import catalog
from .geometry import Box, Cylinder, PlacedModule, Rect, Roof, Scene, add, scale, plane_axes
from .sky import clear_sky, plane_of_array
from .sun import position

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
DEFAULT_CLEARNESS = (0.78, 0.80, 0.80, 0.78, 0.76, 0.72, 0.72, 0.72, 0.70, 0.74, 0.76, 0.78)
DEFAULT_TEMP_C = (13.0, 15.0, 19.0, 22.0, 25.0, 26.0, 25.0, 25.0, 23.0, 20.0, 16.0, 13.0)


@dataclass(frozen=True)
class Site:
    name: str
    latitude: float
    longitude: float
    utc_offset_h: float
    albedo: float = 0.2
    clearness: tuple[float, ...] = DEFAULT_CLEARNESS
    ambient_c: tuple[float, ...] = DEFAULT_TEMP_C


@dataclass(frozen=True)
class ArraySpec:
    name: str
    roof: str
    module: str
    rows: int
    columns: int
    orientation: str = "portrait"
    gap_m: float = 0.02
    offset_u: float = 0.5
    offset_v: float = 0.5
    standoff_m: float = 0.10
    rack_tilt: float | None = None
    rack_azimuth: float | None = None
    row_pitch_m: float | None = None
    inverter: str | None = None


@dataclass
class Project:
    site: Site
    scene: Scene
    arrays: list[ArraySpec]
    problems: list[str] = field(default_factory=list)

    def modules_of(self, array: str) -> list[PlacedModule]:
        return [m for m in self.scene.modules if m.array == array]

    @property
    def dc_kwp(self) -> float:
        return sum(catalog.module(m.model).power_w for m in self.scene.modules) / 1000.0


def _rect(d: dict) -> Rect:
    return Rect(tuple(float(x) for x in d["corner"]), float(d["width"]), float(d["length"]),
                float(d.get("tilt", 0.0)), float(d.get("azimuth", 180.0)))


def _place(spec: ArraySpec, roof: Roof) -> list[PlacedModule]:
    mod = catalog.module(spec.module)
    landscape = spec.orientation == "landscape"
    if spec.orientation not in ("portrait", "landscape"):
        raise ValueError(f"array {spec.name}: orientation must be portrait or landscape")
    w, l = (mod.length_m, mod.width_m) if landscape else (mod.width_m, mod.length_m)
    rs = roof.surface
    racked = spec.rack_tilt is not None
    tilt = spec.rack_tilt if racked else rs.tilt
    az = spec.rack_azimuth if spec.rack_azimuth is not None else rs.azimuth
    _, _, n_roof = plane_axes(rs.tilt, rs.azimuth)
    if racked:
        depth = l * math.cos(math.radians(tilt))
        pitch = spec.row_pitch_m if spec.row_pitch_m is not None else depth + spec.gap_m
    else:
        pitch = l + spec.gap_m
    out = []
    for r in range(spec.rows):
        for c in range(spec.columns):
            base = rs.point(spec.offset_u + c * (w + spec.gap_m), spec.offset_v + r * pitch)
            corner = add(base, scale(n_roof, spec.standoff_m))
            out.append(PlacedModule(spec.name, len(out), r, c, mod.name,
                                    Rect(corner, w, l, tilt, az), mod.cells, landscape))
    return out


def _inside_polygon(x: float, y: float, pts: list[tuple[float, float]]) -> bool:
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _segments_cross(a, b, c, d) -> bool:
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (orient(a, b, c) * orient(a, b, d) < 0) and (orient(c, d, a) * orient(c, d, b) < 0)


def _footprint(ob) -> list[tuple[float, float]]:
    if isinstance(ob, Cylinder):
        return [(ob.center_x + ob.radius * math.cos(k * math.pi / 12),
                 ob.center_y + ob.radius * math.sin(k * math.pi / 12)) for k in range(24)]
    return ob.footprint()


def overlaps(module_xy: list[tuple[float, float]], ob) -> bool:
    """Whether the module's plan view and the obstacle's footprint overlap."""
    fp = _footprint(ob)
    if any(_inside_polygon(x, y, fp) for x, y in module_xy):
        return True
    if any(_inside_polygon(x, y, module_xy) for x, y in fp):
        return True
    n, m = len(module_xy), len(fp)
    return any(_segments_cross(module_xy[i], module_xy[(i + 1) % n], fp[j], fp[(j + 1) % m])
               for i in range(n) for j in range(m))


def from_dict(data: dict) -> Project:
    s = data["site"]
    site = Site(
        s.get("name", "site"), float(s["latitude"]), float(s["longitude"]),
        float(s["utc_offset_h"]), float(s.get("albedo", 0.2)),
        tuple(float(x) for x in s.get("clearness", DEFAULT_CLEARNESS)),
        tuple(float(x) for x in s.get("ambient_c", DEFAULT_TEMP_C)),
    )
    if len(site.clearness) != 12 or len(site.ambient_c) != 12:
        raise ValueError("clearness and ambient_c need 12 monthly values")
    scene = Scene()
    for roof_data in data.get("roof", []):
        scene.roofs.append(Roof(roof_data["name"], _rect(roof_data)))
    for o in data.get("obstacle", []):
        kind = o.get("type", "box")
        args = {k: v for k, v in o.items() if k != "type"}
        scene.obstacles.append(Box(**args) if kind == "box" else Cylinder(**args))
    roofs = {r.name: r for r in scene.roofs}
    arrays = [ArraySpec(**a) for a in data.get("array", [])]
    project = Project(site, scene, arrays)
    for spec in arrays:
        if spec.roof not in roofs:
            raise ValueError(f"array {spec.name}: unknown roof {spec.roof!r}")
        if spec.inverter:
            catalog.inverter(spec.inverter)
        placed = _place(spec, roofs[spec.roof])
        rs = roofs[spec.roof].surface
        for m in placed:
            for corner in m.surface.corners():
                s_, t_, _ = rs.local(corner)
                if not rs.contains_local(s_, t_, tol=0.01):
                    project.problems.append(
                        f"{spec.name} module r{m.row}c{m.column} sticks out of roof {spec.roof}")
                    break
            for ob in scene.obstacles:
                if overlaps([(c[0], c[1]) for c in m.surface.corners()], ob):
                    project.problems.append(
                        f"{spec.name} module r{m.row}c{m.column} sits on obstacle {ob.name}")
        scene.modules.extend(placed)
    return project


def load(path: str | Path) -> Project:
    with open(path, "rb") as fh:
        return from_dict(tomllib.load(fh))


@dataclass(frozen=True)
class Baseline:
    monthly_kwh: tuple[float, ...]
    annual_kwh: float
    dc_kwp: float
    annual_poa_kwh_m2: dict[str, float]

    @property
    def specific_yield(self) -> float:
        return self.annual_kwh / self.dc_kwp if self.dc_kwp else 0.0

    def render(self) -> str:
        lines = [f"DC size            {self.dc_kwp:.2f} kWp",
                 f"Unshaded DC energy {self.annual_kwh:,.0f} kWh/yr ({self.specific_yield:,.0f} kWh/kWp)"]
        for name, poa in self.annual_poa_kwh_m2.items():
            lines.append(f"  POA {name:<14} {poa:,.0f} kWh/m2/yr")
        lines.append("  " + "  ".join(f"{m} {v:,.0f}" for m, v in zip(MONTHS, self.monthly_kwh)))
        return "\n".join(lines)


def baseline(project: Project, year: int = 2025) -> Baseline:
    """Hourly unshaded DC energy for one year (cell temperature from NOCT).

    No shading, no mismatch, no inverter: the upper bound for the layout.
    """
    site = project.site
    monthly = [0.0] * 12
    poa_year = {a.name: 0.0 for a in project.arrays}
    planes = {}
    for a in project.arrays:
        mods = project.modules_of(a.name)
        if mods:
            mod = catalog.module(mods[0].model)
            planes[a.name] = (mods[0].surface.tilt, mods[0].surface.azimuth,
                              len(mods) * mod.power_w, mod)
    t = datetime(year, 1, 1, 0, 30)
    end = datetime(year + 1, 1, 1)
    while t < end:
        sun = position(t, site.latitude, site.longitude, site.utc_offset_h)
        if sun.elevation > 0:
            mi = t.month - 1
            irr = clear_sky(sun, t.timetuple().tm_yday, site.clearness[mi])
            for name, (tilt, az, p_stc, mod) in planes.items():
                poa = plane_of_array(sun, irr, tilt, az, site.albedo).total
                poa_year[name] += poa / 1000.0
                tc = site.ambient_c[mi] + (mod.noct_c - 20.0) / 800.0 * poa
                monthly[mi] += p_stc * poa / 1000.0 * (1 + mod.gamma_pmax_per_c * (tc - 25.0)) / 1000.0
        t += timedelta(hours=1)
    return Baseline(tuple(monthly), sum(monthly), project.dc_kwp, poa_year)
