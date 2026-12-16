import math
from datetime import datetime

import pytest

from shadekit.sky import (air_mass, angle_of_incidence, clear_sky, extraterrestrial,
                          plane_of_array)
from shadekit.sun import julian_day, position

LAT, LON, UTC = 25.42, -101.0, -6.0


def solar_noon_elevation(d: datetime) -> float:
    best = -90.0
    for minute in range(10 * 60, 15 * 60):
        t = d.replace(hour=minute // 60, minute=minute % 60)
        best = max(best, position(t, LAT, LON, UTC).elevation)
    return best


def test_julian_day_reference():
    # J2000.0 = 2000-01-01 12:00 UTC
    assert julian_day(datetime(2000, 1, 1, 12), 0.0) == pytest.approx(2451545.0)


def test_declination_at_solstices_and_equinox():
    assert position(datetime(2025, 6, 21, 12), LAT, LON, UTC).declination == pytest.approx(23.44, abs=0.05)
    assert position(datetime(2025, 12, 21, 12), LAT, LON, UTC).declination == pytest.approx(-23.44, abs=0.05)
    assert abs(position(datetime(2025, 3, 20, 12), LAT, LON, UTC).declination) < 0.5


def test_noon_elevation_is_ninety_minus_latitude_plus_declination():
    for d in (datetime(2025, 3, 20), datetime(2025, 9, 22), datetime(2025, 12, 21)):
        dec = position(d.replace(hour=12), LAT, LON, UTC).declination
        assert solar_noon_elevation(d) == pytest.approx(90 - LAT + dec, abs=0.15)


def test_azimuth_east_morning_south_noon_west_evening():
    d = datetime(2025, 12, 21)
    assert 100 < position(d.replace(hour=8, minute=30), LAT, LON, UTC).azimuth < 140
    assert 170 < position(d.replace(hour=13, minute=0), LAT, LON, UTC).azimuth < 200
    assert 220 < position(d.replace(hour=17), LAT, LON, UTC).azimuth < 260


def test_equation_of_time_range():
    from datetime import timedelta
    days = [datetime(2025, 1, 1, 12) + timedelta(days=d) for d in range(365)]
    eots = [position(d, LAT, LON, UTC).equation_of_time for d in days]
    assert max(eots) == pytest.approx(16.4, abs=0.3)    # early November
    assert min(eots) == pytest.approx(-14.2, abs=0.3)   # mid February


def test_sun_vector_is_unit():
    s = position(datetime(2025, 5, 1, 10), LAT, LON, UTC)
    assert math.fsum(c * c for c in s.vector()) == pytest.approx(1.0)


def test_clear_sky_basics():
    assert extraterrestrial(3) > extraterrestrial(185)
    assert air_mass(0.0) == pytest.approx(1.0, abs=0.01)
    assert air_mass(60.0) == pytest.approx(2.0, abs=0.02)
    noon = position(datetime(2025, 6, 21, 12, 30), LAT, LON, UTC)
    irr = clear_sky(noon, 172)
    assert 900 < irr.ghi < 1100
    assert irr.ghi == pytest.approx(irr.dni * math.cos(math.radians(noon.zenith)) + irr.dhi)
    night = position(datetime(2025, 6, 21, 23), LAT, LON, UTC)
    assert clear_sky(night, 172).ghi == 0.0
    cloudy = clear_sky(noon, 172, clearness=0.5)
    assert cloudy.ghi < irr.ghi and cloudy.dni < 0.5 * irr.dni


def test_plane_of_array():
    # solar noon in Saltillo is near 12:51 local standard time (UTC-6)
    d = datetime(2025, 3, 20)
    sun = max((position(d.replace(hour=12, minute=m), LAT, LON, UTC) for m in range(30, 60)),
              key=lambda s: s.elevation)
    assert 165 < sun.azimuth < 195
    irr = clear_sky(sun, 79)
    flat = plane_of_array(sun, irr, 0.0, 180.0)
    assert flat.total == pytest.approx(irr.ghi, rel=1e-6)
    # at the equinox, a south plane tilted at the latitude faces the noon sun
    assert angle_of_incidence(sun, LAT, 180.0) < 1.0
    tilted = plane_of_array(sun, irr, LAT, 180.0)
    assert tilted.beam == pytest.approx(irr.dni, rel=0.01)
    north = plane_of_array(sun, irr, LAT, 0.0)
    assert north.total < tilted.total
