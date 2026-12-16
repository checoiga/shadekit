"""Command line: ``shadekit sun``, ``layout`` and ``baseline``."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime

from . import __version__, catalog
from .project import baseline, load
from .sky import clear_sky
from .sun import position


def cmd_sun(args) -> int:
    d = date.fromisoformat(args.date)
    print(f"{'hour':>5}{'elev':>8}{'azim':>8}{'GHI':>7}{'DNI':>7}{'DHI':>7}")
    for h in range(24):
        t = datetime(d.year, d.month, d.day, h, 30)
        sun = position(t, args.lat, args.lon, args.utc)
        if sun.elevation <= 0:
            continue
        irr = clear_sky(sun, t.timetuple().tm_yday)
        print(f"{h:>4}h{sun.elevation:>8.1f}{sun.azimuth:>8.1f}{irr.ghi:>7.0f}{irr.dni:>7.0f}{irr.dhi:>7.0f}")
    return 0


def cmd_layout(args) -> int:
    p = load(args.project)
    print(f"site {p.site.name}: lat {p.site.latitude}, lon {p.site.longitude}, UTC{p.site.utc_offset_h:+g}")
    for r in p.scene.roofs:
        s = r.surface
        print(f"roof {r.name}: {s.width} x {s.length} m, tilt {s.tilt}, azimuth {s.azimuth}")
    for o in p.scene.obstacles:
        print(f"obstacle {o.name}: {type(o).__name__.lower()}, top at {o.top_z:.2f} m")
    for a in p.arrays:
        mods = p.modules_of(a.name)
        m = catalog.module(a.module)
        print(f"array {a.name}: {len(mods)} x {m.name} ({len(mods) * m.power_w / 1000:.2f} kWp), "
              f"{a.orientation}, tilt {mods[0].surface.tilt}, azimuth {mods[0].surface.azimuth}"
              + (f", inverter {a.inverter}" if a.inverter else ""))
    cells = sum(m.cells.columns * m.cells.rows for m in p.scene.modules)
    print(f"total {len(p.scene.modules)} modules, {p.dc_kwp:.2f} kWp, {cells} cells")
    for prob in p.problems:
        print(f"PROBLEM: {prob}")
    return 1 if (p.problems and args.strict) else 0


def cmd_baseline(args) -> int:
    print(baseline(load(args.project)).render())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="shadekit", description=__doc__)
    parser.add_argument("--version", action="version", version=f"shadekit {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sun", help="hourly sun position and clear-sky irradiance for one day")
    s.add_argument("--lat", type=float, required=True)
    s.add_argument("--lon", type=float, required=True)
    s.add_argument("--utc", type=float, required=True, help="UTC offset in hours, e.g. -6")
    s.add_argument("--date", required=True, help="YYYY-MM-DD")
    s.set_defaults(func=cmd_sun)

    l = sub.add_parser("layout", help="place modules and check the layout")
    l.add_argument("project")
    l.add_argument("--strict", action="store_true", help="exit 1 if there are problems")
    l.set_defaults(func=cmd_layout)

    b = sub.add_parser("baseline", help="unshaded yearly energy (upper bound)")
    b.add_argument("project")
    b.set_defaults(func=cmd_baseline)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
