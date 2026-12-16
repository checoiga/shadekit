import math
from pathlib import Path

import pytest

from shadekit import catalog, cli
from shadekit.geometry import Box, Cylinder, PlacedModule, Rect, cross, dot, norm, plane_axes
from shadekit.project import baseline, from_dict, load

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("tilt,az", [(0, 180), (25, 180), (20, 215), (35, 90), (10, 0)])
def test_plane_axes_orthonormal_right_handed(tilt, az):
    u, v, n = plane_axes(tilt, az)
    for a in (u, v, n):
        assert norm(a) == pytest.approx(1.0)
    assert dot(u, v) == pytest.approx(0.0, abs=1e-12)
    assert dot(u, n) == pytest.approx(0.0, abs=1e-12)
    c = cross(u, v)
    assert c == pytest.approx(n)
    assert u[2] == 0.0
    assert n[2] == pytest.approx(math.cos(math.radians(tilt)))
    # the normal leans toward the azimuth
    if tilt:
        assert math.degrees(math.atan2(n[0], n[1])) % 360 == pytest.approx(az % 360)


def test_rect_corners_and_local():
    r = Rect((1.0, 2.0, 3.0), 4.0, 2.0, 30.0, 180.0)
    corners = r.corners()
    assert corners[0] == (1.0, 2.0, 3.0)
    assert corners[1] == pytest.approx((5.0, 2.0, 3.0))
    # going up the slope of a south face goes north and up
    assert corners[3][1] > 2.0 and corners[3][2] == pytest.approx(3.0 + 2.0 * math.sin(math.radians(30)))
    s, t, h = r.local(r.point(1.5, 0.5))
    assert (s, t, h) == pytest.approx((1.5, 0.5, 0.0))
    assert r.area == 8.0


def test_obstacles():
    b = Box("b", 0.0, 0.0, 1.0, 2.0, 1.0, 3.0, rotation=90.0)
    xs = sorted(round(x, 9) for x, _ in b.footprint())
    assert xs[0] == -0.5 and xs[-1] == 0.5
    assert b.top_z == 4.0
    assert Cylinder("c", 0, 0, 2.0, 0.5, 1.5).top_z == 3.5


def test_cells_and_substrings():
    mod = catalog.module("CONNERA-645BFC")
    pm = PlacedModule("a", 0, 0, 0, mod.name, Rect((0, 0, 0), mod.width_m, mod.length_m, 0, 180), mod.cells)
    cells = pm.cell_centers()
    assert len(cells) == 132
    assert {c.substring for c in cells} == {0, 1, 2}
    assert sum(1 for c in cells if c.substring == 1) == 44
    # substrings split the short side (x for portrait)
    xs0 = max(c.center[0] for c in cells if c.substring == 0)
    xs1 = min(c.center[0] for c in cells if c.substring == 1)
    assert xs0 < xs1
    land = PlacedModule("a", 0, 0, 0, mod.name, Rect((0, 0, 0), mod.length_m, mod.width_m, 0, 180),
                        mod.cells, landscape=True)
    lc = land.cell_centers()
    ys0 = max(c.center[1] for c in lc if c.substring == 0)
    ys1 = min(c.center[1] for c in lc if c.substring == 1)
    assert ys0 < ys1


def test_catalog():
    m = catalog.module("connera-630bfc")
    assert m.vmp_v * m.imp_a == pytest.approx(m.power_w, rel=0.01)
    with pytest.raises(ValueError):
        catalog.module("nope")
    assert "invented" in catalog.inverter("EXAMPLE-5K-2MPPT").source


def test_examples_have_no_problems():
    for path in EXAMPLES.glob("*.toml"):
        assert load(path).problems == [], path.name


def test_layout_problems_are_reported():
    data = {
        "site": {"latitude": 25.4, "longitude": -101.0, "utc_offset_h": -6},
        "roof": [{"name": "r", "corner": [0, 0, 3], "width": 3.0, "length": 3.0}],
        "obstacle": [{"type": "cylinder", "name": "tank", "center_x": 0.6, "center_y": 1.2,
                      "base_z": 3.0, "radius": 0.5, "height": 1.0}],
        "array": [{"name": "a", "roof": "r", "module": "CONNERA-630BFC", "rows": 1, "columns": 3,
                   "offset_u": 0.1, "offset_v": 0.1}],
    }
    p = from_dict(data)
    assert any("sticks out" in x for x in p.problems)
    assert any("tank" in x for x in p.problems)


def test_racked_rows_spacing():
    p = load(EXAMPLES / "flat_roof_racks.toml")
    mods = p.modules_of("racks")
    r0 = [m for m in mods if m.row == 0][0].surface.corner
    r1 = [m for m in mods if m.row == 1][0].surface.corner
    assert r1[1] - r0[1] == pytest.approx(3.6)
    top = mods[0].surface.corners()[2]
    assert top[2] - mods[0].surface.corner[2] == pytest.approx(2.382 * math.sin(math.radians(25)))


def test_baseline_is_plausible_and_tilt_helps():
    p = load(EXAMPLES / "flat_roof_racks.toml")
    b = baseline(p)
    assert b.dc_kwp == pytest.approx(12 * 0.645)
    assert 1400 < b.specific_yield < 2100
    assert len(b.monthly_kwh) == 12 and sum(b.monthly_kwh) == pytest.approx(b.annual_kwh)
    data = {
        "site": {"latitude": 25.42, "longitude": -101.0, "utc_offset_h": -6},
        "roof": [{"name": "r", "corner": [0, 0, 3], "width": 6.0, "length": 6.0}],
        "array": [{"name": "flat", "roof": "r", "module": "CONNERA-630BFC", "rows": 1, "columns": 1}],
    }
    flat = baseline(from_dict(data)).specific_yield
    data["array"][0]["rack_tilt"] = 25
    tilted = baseline(from_dict(data)).specific_yield
    assert tilted > flat


def test_cli(capsys):
    assert cli.main(["layout", str(EXAMPLES / "flat_roof_racks.toml"), "--strict"]) == 0
    assert cli.main(["baseline", str(EXAMPLES / "pitched_roof.toml")]) == 0
    assert cli.main(["sun", "--lat", "25.42", "--lon", "-101", "--utc", "-6", "--date", "2025-06-21"]) == 0
    out = capsys.readouterr().out
    assert "1584 cells" in out and "kWh/kWp" in out and "azim" in out
